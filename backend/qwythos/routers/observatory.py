"""Read-only, user-scoped view of recorded chat observations."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from qwythos.internal.db import get_async_session
from qwythos.models.chat_messages import ChatMessage
from qwythos.models.chats import Chat
from qwythos.utils.auth import get_verified_user
from qwythos.utils.observatory import recorded_events, serialize_run

router = APIRouter()

# These fields deliberately exclude message contents, tool arguments, tool results,
# source URLs and other private text. The detail endpoint adds only fields needed
# to derive event summaries, and never sends those raw fields to the client.
_RUN_COLUMNS = (
    ChatMessage.id, ChatMessage.chat_id, ChatMessage.model_id, ChatMessage.created_at,
    ChatMessage.done, ChatMessage.error, ChatMessage.usage,
    Chat.title.label('chat_title'),
)


def owned_assistant_runs(user_id: str):
    """Every query begins with both conversation and message ownership checks."""
    return (
        select(*_RUN_COLUMNS)
        .join(Chat, Chat.id == ChatMessage.chat_id)
        .where(Chat.user_id == user_id, ChatMessage.user_id == user_id, ChatMessage.role == 'assistant')
    )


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
        .add_columns(ChatMessage.parent_id, ChatMessage.status_history, ChatMessage.output, ChatMessage.sources)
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

    return {
        'run': serialize_run(row, row.chat_title),
        'events': recorded_events(row, has_user_input),
        'provenance': {
            'source': 'persisted_chat_messages',
            'live': False,
            'ordering': 'grouped_by_record_source',
            'note': (
                'Events summarize saved chat messages. Display order does not establish execution order or parentage.'
            ),
            'limitations': (
                'Not a complete trace. Temporary chats and chats without saved message records are not shown; '
                'saved observations may omit older or recent activity.'
            ),
        },
    }
