"""Safe, recorded observations for the Model Observatory.

These events summarize saved chat messages and user-owned records; they are not
OTEL spans and do not establish causal links between different recording sources.
"""
from __future__ import annotations

import json
import math
from collections import Counter
from typing import Any


_STATUS_ACTIONS = {
    'web_search': ('web_search', 'Web search', 'A web search status was recorded.'),
    'web_search_queries_generated': ('web_search', 'Search queries', 'A search query generation status was recorded.'),
    'knowledge_search': ('retrieval', 'Knowledge search', 'A knowledge search status was recorded.'),
    'sources_retrieved': ('retrieval', 'Sources retrieved', 'A source retrieval status was recorded.'),
    'queries_generated': ('retrieval', 'Retrieval queries', 'A retrieval query generation status was recorded.'),
    'context_compaction': ('context', 'Context compaction', 'A context compaction status was recorded.'),
}

_SAFE_PERMISSION_KEYS: dict[str, tuple[str, ...]] = {
    'features': (
        'web_search',
        'code_interpreter',
        'image_generation',
        'memories',
        'direct_tool_servers',
        'api_keys',
        'automations',
        'notes',
    ),
    'workspace': (
        'models',
        'knowledge',
        'prompts',
        'tools',
        'skills',
    ),
    'chat': (
        'file_upload',
        'web_upload',
        'controls',
        'system_prompt',
        'multiple_models',
        'temporary',
        'temporary_enforced',
    ),
}


def _finite_number(value: Any) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        as_float = float(value)
        if math.isfinite(as_float):
            return as_float
    return None


def public_usage(value: Any) -> dict | None:
    """Return only supported numeric token, timing, and cost metrics; absent values stay absent."""
    if not isinstance(value, dict):
        return None
    result: dict[str, int | float] = {}
    for target, keys in (
        ('input_tokens', ('input_tokens', 'prompt_tokens', 'prompt_eval_count')),
        ('output_tokens', ('output_tokens', 'completion_tokens', 'eval_count')),
        ('total_tokens', ('total_tokens',)),
    ):
        for key in keys:
            count = value.get(key)
            if isinstance(count, int) and not isinstance(count, bool) and count >= 0:
                result[target] = count
                break

    # Optional duration in milliseconds (supports direct duration_ms or Ollama nanosecond fields).
    direct_ms = _finite_number(value.get('duration_ms'))
    if direct_ms is not None and 0 <= direct_ms <= 86_400_000:
        result['duration_ms'] = round(direct_ms)
    else:
        for ns_key in ('total_duration', 'eval_duration'):
            ns_val = _finite_number(value.get(ns_key))
            if ns_val is not None and 0 < ns_val <= 86_400_000_000_000:
                result['duration_ms'] = max(1, round(ns_val / 1_000_000))
                break

    tps = _finite_number(value.get('response_token/s'))
    if tps is not None and 0 < tps <= 100_000:
        result['tokens_per_second'] = round(tps, 1)

    for cost_key in ('total_cost', 'cost'):
        cost = _finite_number(value.get(cost_key))
        if cost is not None and 0 <= cost <= 10_000:
            result['total_cost'] = round(cost, 6)
            break

    return result or None


def recorded_run_status(done: Any, error: Any) -> str:
    if error:
        return 'error'
    if done is True:
        return 'completed'
    if done is False:
        return 'not_completed'
    return 'unknown'


def public_message_id(chat_id: str, stored_id: str) -> str:
    prefix = f'{chat_id}-'
    return stored_id[len(prefix):] if stored_id.startswith(prefix) else stored_id


def serialize_run(message: Any, title: str | None) -> dict:
    return {
        'chat_id': message.chat_id,
        'message_id': public_message_id(message.chat_id, message.id),
        'chat_title': title,
        'model_id': message.model_id,
        'created_at': message.created_at,
        'status': recorded_run_status(message.done, message.error),
        'usage': public_usage(message.usage),
    }


def _event(event_id: str, kind: str, label: str, description: str, status: str = 'recorded',
           timestamp: int | float | None = None, metadata: dict | None = None) -> dict:
    return {'id': event_id, 'type': kind, 'label': label, 'description': description,
            'status': status, 'timestamp': timestamp, 'metadata': metadata or {}}


def legacy_status_history(chat_snapshot: Any, message_id: str) -> list:
    """Read a message's embedded statuses only when the saved structure is valid."""
    if not isinstance(chat_snapshot, dict) or not isinstance(message_id, str) or not message_id:
        return []
    message = None
    history = chat_snapshot.get('history')
    if isinstance(history, dict):
        messages = history.get('messages')
        if isinstance(messages, dict):
            candidate = messages.get(message_id)
            if isinstance(candidate, dict):
                message = candidate
    if message is None:
        flat_messages = chat_snapshot.get('messages')
        if isinstance(flat_messages, list):
            for candidate in flat_messages[-2000:]:
                if isinstance(candidate, dict) and candidate.get('id') == message_id:
                    message = candidate
                    break
    if not isinstance(message, dict):
        return []
    statuses = message.get('statusHistory')
    if not isinstance(statuses, list):
        statuses = message.get('status_history')
    return statuses if isinstance(statuses, list) else []


def _status_fingerprint(item: dict) -> str | None:
    """Canonicalize a bounded JSON object for exact cross-store de-duplication."""
    stack = [item]
    remaining_nodes, remaining_text = 1000, 65536
    while stack:
        remaining_nodes -= 1
        if remaining_nodes < 0:
            return None
        value = stack.pop()
        if isinstance(value, dict):
            if len(value) > remaining_nodes or any(not isinstance(key, str) for key in value):
                return None
            remaining_text -= sum(len(key) for key in value)
            stack.extend(value.values())
        elif isinstance(value, list):
            if len(value) > remaining_nodes:
                return None
            stack.extend(value)
        elif isinstance(value, str):
            remaining_text -= len(value)
        elif isinstance(value, float) and not math.isfinite(value):
            return None
        elif value is not None and not isinstance(value, (bool, int, float)):
            return None
        if remaining_text < 0:
            return None
    try:
        fingerprint = json.dumps(item, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        return fingerprint if len(fingerprint) <= 65536 else None
    except (TypeError, ValueError, RecursionError):
        return None


def _status_events(statuses: Any, prefix: str) -> list[tuple[dict, str | None]]:
    if not isinstance(statuses, list):
        return []
    selected = statuses[-200:]
    first_index = len(statuses) - len(selected)
    events = []
    for index, item in enumerate(selected, start=first_index):
        if not isinstance(item, dict):
            continue
        action = item.get('action')
        info = _STATUS_ACTIONS.get(action) if isinstance(action, str) else None
        if not info:
            continue
        kind, label, description = info
        state = 'error' if item.get('error') else ('completed' if item.get('done') is True else 'recorded')
        metadata = {}
        count = item.get('count')
        if isinstance(count, int) and not isinstance(count, bool) and 0 <= count <= 10000:
            metadata['count'] = count
        elif isinstance(item.get('urls'), list):
            metadata['count'] = min(len(item['urls']), 10000)
        stamp = item.get('timestamp')
        if (not isinstance(stamp, (int, float)) or isinstance(stamp, bool)
                or (isinstance(stamp, float) and not math.isfinite(stamp))):
            stamp = None
        event = _event(f'{prefix}-{index}', kind, label, description, state, stamp, metadata)
        events.append((event, _status_fingerprint(item)))
    return events


def extract_tool_calls(output: Any) -> list[tuple[str, str]]:
    """Return bounded (tool_name, status) pairs from saved message output items."""
    if not isinstance(output, list):
        return []
    calls: list[tuple[str, str]] = []
    for item in output[:200]:
        if not isinstance(item, dict) or item.get('type') not in ('function_call', 'tool_call'):
            continue
        function = item.get('function') if isinstance(item.get('function'), dict) else {}
        name = item.get('name') or function.get('name') or item.get('tool_name')
        if not isinstance(name, str) or not name.strip():
            clean_name = 'Tool call'
        else:
            clean_name = name.strip()[:128]
        original_state = item.get('status')
        state = original_state if original_state in ('completed', 'in_progress', 'failed') else 'recorded'
        calls.append((clean_name, state))
    return calls


def recorded_events(message: Any, has_user_input: bool, legacy_statuses: Any = None) -> list[dict]:
    """Summarize saved observations; group sources without implying execution order."""
    events = []
    if has_user_input:
        events.append(_event('input', 'input', 'User input', 'A parent user message is saved.'))

    context_summary = getattr(message, 'context_summary', None)
    if isinstance(context_summary, str) and context_summary.strip():
        events.append(
            _event(
                'context-summary',
                'context',
                'Context compaction',
                'A compacted conversation summary checkpoint was saved with this message.',
                'completed',
                metadata={'checkpoint_saved': True},
            )
        )

    files = getattr(message, 'files', None)
    if isinstance(files, list) and files:
        events.append(
            _event(
                'files',
                'context',
                'Attached files',
                'File attachments were recorded with this message.',
                metadata={'count': min(len(files), 10000)},
            )
        )

    normalized = _status_events(message.status_history, 'status')
    legacy = _status_events(legacy_statuses, 'legacy-status')
    events.extend(event for event, _ in normalized)
    fingerprints = Counter(fingerprint for _, fingerprint in normalized if fingerprint is not None)
    for event, fingerprint in legacy:
        if fingerprint is not None and fingerprints[fingerprint] > 0:
            fingerprints[fingerprint] -= 1
        else:
            events.append(event)

    for index, (name, state) in enumerate(extract_tool_calls(message.output)):
        events.append(_event(f'tool-{index}', 'tool', name, 'A tool call was recorded in the message output.', state))

    usage = public_usage(message.usage)
    if message.model_id:
        model_meta: dict[str, Any] = {'model_id': message.model_id}
        if usage:
            model_meta['usage'] = usage
        events.append(
            _event(
                'model', 'model', 'Model', 'The model recorded for this assistant message.',
                recorded_run_status(message.done, message.error),
                metadata=model_meta,
            )
        )
    if isinstance(message.sources, list) and message.sources:
        events.append(
            _event(
                'sources', 'retrieval', 'Recorded sources', 'Sources were saved with this message.',
                metadata={'count': min(len(message.sources), 10000)},
            )
        )
    events.append(
        _event(
            'response', 'response', 'Assistant response',
            'The saved assistant message; the timestamp is its creation time.',
            recorded_run_status(message.done, message.error), message.created_at,
            {'usage': usage} if usage else {},
        )
    )
    return events


def bounded_list_count(value: Any, cap: int = 10000) -> int:
    return min(len(value), cap) if isinstance(value, list) else 0


def summarize_memories(rows: list[Any], max_paths: int = 50) -> dict:
    """Aggregate memory metadata by path and type without returning raw memory text."""
    user_count = 0
    context_count = 0
    estimated_tokens = 0
    path_buckets: dict[tuple[str, str], dict[str, Any]] = {}

    for row in rows:
        mem_type = 'user' if getattr(row, 'type', None) == 'user' else 'context'
        if mem_type == 'user':
            user_count += 1
        else:
            context_count += 1

        content = getattr(row, 'content', None)
        char_len = len(content) if isinstance(content, str) else 0
        row_tokens = max(1, (char_len + 3) // 4) if char_len > 0 else 0
        estimated_tokens += row_tokens

        raw_path = getattr(row, 'path', None)
        clean_path = raw_path.strip()[:120] if isinstance(raw_path, str) and raw_path.strip() else 'unassigned'
        updated_at = getattr(row, 'updated_at', None)
        if not isinstance(updated_at, int) or isinstance(updated_at, bool):
            updated_at = None

        bucket_key = (clean_path, mem_type)
        bucket = path_buckets.get(bucket_key)
        if bucket is None:
            path_buckets[bucket_key] = {
                'path': clean_path,
                'type': mem_type,
                'count': 1,
                'estimated_tokens': row_tokens,
                'updated_at': updated_at,
            }
        else:
            bucket['count'] += 1
            bucket['estimated_tokens'] += row_tokens
            if updated_at is not None and (bucket['updated_at'] is None or updated_at > bucket['updated_at']):
                bucket['updated_at'] = updated_at

    sorted_paths = sorted(
        path_buckets.values(),
        key=lambda item: (-item['count'], -(item['updated_at'] or 0), item['path']),
    )
    return {
        'total_memories': len(rows),
        'user_memories': user_count,
        'context_memories': context_count,
        'estimated_tokens': estimated_tokens,
        'path_groups_count': len(path_buckets),
        'paths': sorted_paths[:max_paths],
    }


def parse_council_roster(models_raw: Any, chairman_raw: Any, max_models: int = 10) -> tuple[list[dict], str | None]:
    """Parse configured LLM Council model roster without exposing provider secrets."""
    if isinstance(models_raw, str):
        raw_items = [item.strip() for item in models_raw.split(',') if item.strip()]
    elif isinstance(models_raw, list):
        raw_items = [item.strip() for item in models_raw if isinstance(item, str) and item.strip()]
    else:
        raw_items = []

    deduped = list(dict.fromkeys(item[:160] for item in raw_items))[:max_models]
    chairman = chairman_raw.strip()[:160] if isinstance(chairman_raw, str) and chairman_raw.strip() else None
    if not chairman and deduped:
        chairman = deduped[0]

    roster = [{'model_id': model_id, 'is_chairman': model_id == chairman} for model_id in deduped]
    return roster, chairman


def sanitize_permissions(permissions: Any, is_admin: bool = False) -> dict[str, dict[str, bool]]:
    """Extract only known boolean permission flags for the signed-in user."""
    source = permissions if isinstance(permissions, dict) else {}
    sanitized: dict[str, dict[str, bool]] = {}
    for group, keys in _SAFE_PERMISSION_KEYS.items():
        group_source = source.get(group) if isinstance(source.get(group), dict) else {}
        sanitized[group] = {}
        for key in keys:
            if is_admin and key != 'temporary_enforced':
                sanitized[group][key] = True
            else:
                sanitized[group][key] = bool(group_source.get(key, False))
    return sanitized
