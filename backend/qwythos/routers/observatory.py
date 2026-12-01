"""Read-only, user-scoped views of recorded Qwythos observations."""
from __future__ import annotations

from collections import Counter
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from qwythos.config import DEFAULT_USER_PERMISSIONS, VECTOR_DB
from qwythos.env import (
    AUDIT_LOG_LEVEL,
    ENABLE_OTEL_METRICS,
    ENABLE_OTEL_TRACES,
    LANGFUSE_PUBLIC_KEY,
    LANGFUSE_SECRET_KEY,
)
from qwythos.internal.db import get_async_session
from qwythos.models.chat_messages import ChatMessage
from qwythos.models.chats import Chat
from qwythos.models.config import Config
from qwythos.models.files import File
from qwythos.models.knowledge import Knowledge, KnowledgeFile
from qwythos.models.memories import Memory
from qwythos.utils.access_control import get_permissions
from qwythos.utils.auth import get_verified_user
from qwythos.utils.observatory import (
    bounded_list_count,
    extract_tool_calls,
    legacy_status_history,
    parse_council_roster,
    public_usage,
    recorded_events,
    sanitize_permissions,
    serialize_run,
    summarize_memories,
)

router = APIRouter()

# These fields deliberately exclude message contents, tool arguments, tool results,
# source URLs and other private text. Detail and subsystem endpoints add only fields
# needed to derive safe summaries, and never send raw private fields to the client.
_RUN_COLUMNS = (
    ChatMessage.id, ChatMessage.chat_id, ChatMessage.model_id, ChatMessage.created_at,
    ChatMessage.done, ChatMessage.error, ChatMessage.usage,
    Chat.title.label('chat_title'),
)

_SUBSYSTEM_SCAN_LIMIT = 200


def owned_assistant_runs(user_id: str):
    """Every query begins with both conversation and message ownership checks."""
    return (
        select(*_RUN_COLUMNS)
        .join(Chat, Chat.id == ChatMessage.chat_id)
        .where(Chat.user_id == user_id, ChatMessage.user_id == user_id, ChatMessage.role == 'assistant')
    )


async def _read_config(*keys: str) -> dict[str, Any]:
    try:
        values = await Config.get_many(*keys)
        return values if isinstance(values, dict) else {}
    except Exception:
        return {}


@router.get('/runs')
async def list_runs(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=10000),
    user=Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    result = await db.execute(
        owned_assistant_runs(user.id)
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .offset(offset)
        .limit(limit + 1)
    )
    rows = result.all()
    return {
        'runs': [serialize_run(row, row.chat_title) for row in rows[:limit]],
        'limit': limit,
        'offset': offset,
        'has_more': len(rows) > limit,
    }


@router.get('/runs/{chat_id}/{message_id}')
async def get_run(
    chat_id: str,
    message_id: str,
    user=Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    if not chat_id or not message_id or len(chat_id) > 256 or len(message_id) > 256:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Run not found')

    # IDs are stored as {chat_id}-{message_id}; both route values are scoped by
    # the database predicates below, so an invented composite ID cannot cross users.
    result = await db.execute(
        owned_assistant_runs(user.id)
        .add_columns(
            ChatMessage.parent_id,
            ChatMessage.status_history,
            ChatMessage.output,
            ChatMessage.sources,
            ChatMessage.files,
            ChatMessage.context_summary,
            Chat.chat.label('chat_snapshot'),
        )
        .where(ChatMessage.chat_id == chat_id, ChatMessage.id == f'{chat_id}-{message_id}')
        .limit(1)
    )
    row = result.one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Run not found')

    has_user_input = False
    if row.parent_id:
        parent = await db.execute(
            select(ChatMessage.id)
            .where(
                ChatMessage.id == f'{chat_id}-{row.parent_id}',
                ChatMessage.chat_id == chat_id,
                ChatMessage.user_id == user.id,
                ChatMessage.role == 'user',
            )
            .limit(1)
        )
        has_user_input = parent.scalar_one_or_none() is not None

    legacy_statuses = legacy_status_history(row.chat_snapshot, message_id)

    return {
        'run': serialize_run(row, row.chat_title),
        'events': recorded_events(row, has_user_input, legacy_statuses=legacy_statuses),
        'provenance': {
            'source': 'persisted_chat_messages',
            'live': False,
            'ordering': 'grouped_by_record_source',
            'note': (
                'Events summarize saved chat messages and legacy chat status records. '
                'Stage layout does not establish exact execution order or span parentage.'
            ),
            'limitations': (
                'Not a complete trace. Temporary chats and chats without saved message records are not shown; '
                'timings and intermediate steps may not have been recorded.'
            ),
        },
    }


@router.get('/memory')
async def get_memory_observatory(
    user=Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    cfg = await _read_config(
        'memories.enable',
        'chat.context_compaction.enable',
        'chat.context_compaction.token_threshold',
    )

    total_memories_result = await db.execute(
        select(func.count(Memory.id)).where(Memory.user_id == user.id)
    )
    total_memories_count = int(total_memories_result.scalar_one() or 0)

    mem_result = await db.execute(
        select(Memory.type, Memory.path, Memory.content, Memory.updated_at)
        .where(Memory.user_id == user.id)
        .order_by(Memory.updated_at.desc())
        .limit(500)
    )
    summary = summarize_memories(mem_result.all(), max_paths=50)

    compacted_count_result = await db.execute(
        select(func.count(ChatMessage.id))
        .join(Chat, Chat.id == ChatMessage.chat_id)
        .where(
            Chat.user_id == user.id,
            ChatMessage.user_id == user.id,
            ChatMessage.role == 'assistant',
            ChatMessage.context_summary.is_not(None),
            ChatMessage.context_summary != '',
        )
    )
    compacted_runs_count = int(compacted_count_result.scalar_one() or 0)

    compacted_result = await db.execute(
        owned_assistant_runs(user.id)
        .where(
            ChatMessage.context_summary.is_not(None),
            ChatMessage.context_summary != '',
        )
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(20)
    )
    recent_compactions = [serialize_run(row, row.chat_title) for row in compacted_result.all()]

    threshold = cfg.get('chat.context_compaction.token_threshold')
    if not isinstance(threshold, int) or isinstance(threshold, bool) or threshold <= 0:
        threshold = None

    return {
        'enabled': bool(cfg.get('memories.enable', True)),
        'compaction_enabled': bool(cfg.get('chat.context_compaction.enable', False)),
        'compaction_token_threshold': threshold,
        'totals': {
            'total_memories': total_memories_count,
            'inspected_memories': summary['total_memories'],
            'user_memories': summary['user_memories'],
            'context_memories': summary['context_memories'],
            'estimated_tokens': summary['estimated_tokens'],
            'path_groups_count': summary['path_groups_count'],
            'compacted_runs': compacted_runs_count,
        },
        'paths': summary['paths'],
        'recent_compactions': recent_compactions,
        'provenance': {
            'source': 'persisted_memories_and_messages',
            'live': False,
            'note': (
                'Summarizes your stored memory entries and saved context-compaction checkpoints. '
                'Raw memory text and compacted summaries are omitted from this endpoint.'
            ),
            'limitations': (
                'Per-turn memory injection events and TASIP retrieval scores require additional runtime tracing.'
            ),
        },
    }


@router.get('/rag')
async def get_rag_observatory(
    user=Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    cfg = await _read_config(
        'rag.embedding_engine',
        'rag.chunk_size',
        'rag.chunk_overlap',
        'rag.top_k',
        'rag.enable_hybrid_search',
        'web.search.enable',
        'web.search.engine',
    )

    kb_count_result = await db.execute(
        select(func.count(Knowledge.id)).where(Knowledge.user_id == user.id)
    )
    kb_total_count = int(kb_count_result.scalar_one() or 0)

    kb_result = await db.execute(
        select(Knowledge.id, Knowledge.name, Knowledge.updated_at)
        .where(Knowledge.user_id == user.id)
        .order_by(Knowledge.updated_at.desc())
        .limit(50)
    )
    kb_rows = kb_result.all()
    kb_ids = [row.id for row in kb_rows]

    file_counts: dict[str, int] = {}
    if kb_ids:
        kf_result = await db.execute(
            select(KnowledgeFile.knowledge_id, func.count(KnowledgeFile.id))
            .where(KnowledgeFile.knowledge_id.in_(kb_ids), KnowledgeFile.user_id == user.id)
            .group_by(KnowledgeFile.knowledge_id)
        )
        file_counts = {kb_id: int(count or 0) for kb_id, count in kf_result.all()}

    indexed_files_result = await db.execute(
        select(func.count(KnowledgeFile.id)).where(KnowledgeFile.user_id == user.id)
    )
    indexed_files_count = int(indexed_files_result.scalar_one() or 0)

    uploaded_files_result = await db.execute(
        select(func.count(File.id)).where(File.user_id == user.id)
    )
    uploaded_files_count = int(uploaded_files_result.scalar_one() or 0)

    recent_result = await db.execute(
        owned_assistant_runs(user.id)
        .add_columns(ChatMessage.sources, ChatMessage.files)
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(_SUBSYSTEM_SCAN_LIMIT)
    )
    recent_rows = recent_result.all()

    runs_with_sources = 0
    runs_with_files = 0
    total_recorded_sources = 0
    recent_retrieval_runs = []

    for row in recent_rows:
        source_count = bounded_list_count(row.sources)
        file_count = bounded_list_count(row.files)
        if source_count > 0:
            runs_with_sources += 1
            total_recorded_sources += source_count
        if file_count > 0:
            runs_with_files += 1
        if (source_count > 0 or file_count > 0) and len(recent_retrieval_runs) < 20:
            run_data = serialize_run(row, row.chat_title)
            run_data['source_count'] = source_count
            run_data['file_count'] = file_count
            recent_retrieval_runs.append(run_data)

    def _safe_int(val: Any) -> int | None:
        return val if isinstance(val, int) and not isinstance(val, bool) and val >= 0 else None

    def _safe_str(val: Any, default: str) -> str:
        return val.strip()[:64] if isinstance(val, str) and val.strip() else default

    return {
        'config': {
            'vector_db': _safe_str(VECTOR_DB, 'default'),
            'embedding_engine': _safe_str(cfg.get('rag.embedding_engine'), 'local/default'),
            'chunk_size': _safe_int(cfg.get('rag.chunk_size')),
            'chunk_overlap': _safe_int(cfg.get('rag.chunk_overlap')),
            'top_k': _safe_int(cfg.get('rag.top_k')),
            'hybrid_search': bool(cfg.get('rag.enable_hybrid_search', False)),
            'web_search_enabled': bool(cfg.get('web.search.enable', True)),
            'web_search_engine': _safe_str(cfg.get('web.search.engine'), 'duckduckgo'),
        },
        'totals': {
            'knowledge_bases': kb_total_count,
            'indexed_files': indexed_files_count,
            'uploaded_files': uploaded_files_count,
            'inspected_runs': len(recent_rows),
            'runs_with_sources': runs_with_sources,
            'runs_with_files': runs_with_files,
            'total_recorded_sources': total_recorded_sources,
        },
        'knowledge_bases': [
            {
                'id': row.id,
                'name': (row.name or 'Untitled collection')[:120],
                'file_count': file_counts.get(row.id, 0),
                'updated_at': row.updated_at,
            }
            for row in kb_rows
        ],
        'recent_retrieval_runs': recent_retrieval_runs,
        'provenance': {
            'source': 'persisted_knowledge_and_messages',
            'live': False,
            'note': (
                f'Summarizes your knowledge bases, uploaded file counts, and the last {len(recent_rows)} '
                'saved assistant responses. Document text, filenames, and source URLs are omitted.'
            ),
            'limitations': (
                'Embedding-space projections, retrieved chunk text, and vector similarity scores require '
                'dedicated retrieval span logging.'
            ),
        },
    }


@router.get('/consensus')
async def get_consensus_observatory(
    user=Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    cfg = await _read_config('council.enable', 'council.models', 'council.chairman_model')
    roster, chairman = parse_council_roster(
        cfg.get('council.models'),
        cfg.get('council.chairman_model'),
    )

    recent_result = await db.execute(
        owned_assistant_runs(user.id)
        .add_columns(ChatMessage.output)
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(_SUBSYSTEM_SCAN_LIMIT)
    )
    recent_rows = recent_result.all()

    council_runs = 0
    completed_runs = 0
    error_runs = 0
    total_tokens = 0
    recent_council_runs = []

    for row in recent_rows:
        tool_names = [name for name, _ in extract_tool_calls(row.output)]
        is_council_model = row.model_id == 'llm-council'
        is_council_tool = 'run_llm_council' in tool_names
        if not is_council_model and not is_council_tool:
            continue

        council_runs += 1
        if row.error:
            error_runs += 1
        elif row.done is True:
            completed_runs += 1

        usage = public_usage(row.usage)
        if usage:
            tokens = usage.get('total_tokens')
            if isinstance(tokens, int):
                total_tokens += tokens
            else:
                total_tokens += int(usage.get('input_tokens', 0)) + int(usage.get('output_tokens', 0))

        if len(recent_council_runs) < 20:
            run_data = serialize_run(row, row.chat_title)
            run_data['via'] = 'model' if is_council_model else 'tool'
            recent_council_runs.append(run_data)

    return {
        'council_enabled': bool(cfg.get('council.enable', True)),
        'council_configured': len(roster) >= 2,
        'chairman_model': chairman,
        'roster': roster,
        'totals': {
            'inspected_runs': len(recent_rows),
            'council_runs': council_runs,
            'completed_runs': completed_runs,
            'error_runs': error_runs,
            'total_tokens': total_tokens,
        },
        'recent_runs': recent_council_runs,
        'provenance': {
            'source': 'council_config_and_persisted_messages',
            'live': False,
            'note': (
                f'Shows the configured LLM Council roster and council activity found in your last {len(recent_rows)} '
                'saved assistant responses.'
            ),
            'limitations': (
                'Stage-2 peer rankings and pairwise model agreement scores currently stream live during '
                'deliberation and are not yet persisted as structured consensus telemetry.'
            ),
        },
    }


@router.get('/security')
async def get_security_observatory(
    user=Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    cfg = await _read_config('user.permissions')
    default_perms = cfg.get('user.permissions')
    if not isinstance(default_perms, dict):
        default_perms = DEFAULT_USER_PERMISSIONS

    is_admin = getattr(user, 'role', None) == 'admin'
    if is_admin:
        raw_permissions = default_perms
    else:
        try:
            raw_permissions = await get_permissions(user.id, default_perms, db=db)
        except Exception:
            raw_permissions = default_perms

    permissions = sanitize_permissions(raw_permissions, is_admin=is_admin)

    recent_result = await db.execute(
        owned_assistant_runs(user.id)
        .add_columns(ChatMessage.output)
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(_SUBSYSTEM_SCAN_LIMIT)
    )
    recent_rows = recent_result.all()

    completed_runs = 0
    error_runs = 0
    incomplete_runs = 0
    tool_counts: Counter[str] = Counter()
    recent_errors = []

    for row in recent_rows:
        if row.error:
            error_runs += 1
            if len(recent_errors) < 20:
                recent_errors.append(serialize_run(row, row.chat_title))
        elif row.done is True:
            completed_runs += 1
        elif row.done is False:
            incomplete_runs += 1

        for name, _ in extract_tool_calls(row.output):
            tool_counts[name] += 1

    return {
        'role': getattr(user, 'role', 'user') or 'user',
        'permissions': permissions,
        'telemetry': {
            'otel_traces_enabled': bool(ENABLE_OTEL_TRACES),
            'otel_metrics_enabled': bool(ENABLE_OTEL_METRICS),
            'langfuse_configured': bool(LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY),
            'audit_log_level': str(AUDIT_LOG_LEVEL or 'NONE').upper()[:32],
        },
        'activity': {
            'inspected_runs': len(recent_rows),
            'completed_runs': completed_runs,
            'error_runs': error_runs,
            'incomplete_runs': incomplete_runs,
            'tool_calls_recorded': sum(tool_counts.values()),
            'distinct_tools': [
                {'name': name, 'count': count}
                for name, count in tool_counts.most_common(20)
            ],
        },
        'recent_errors': recent_errors,
        'provenance': {
            'source': 'user_permissions_and_persisted_messages',
            'live': False,
            'note': (
                f'Summarizes your effective permissions, server telemetry posture, and errors/tools recorded '
                f'across your last {len(recent_rows)} saved assistant responses. Raw error details and tool '
                'arguments are omitted.'
            ),
            'limitations': (
                'Prompt-injection detection alerts and searchable per-request audit trails require dedicated '
                'security middleware and audit log storage.'
            ),
        },
    }
