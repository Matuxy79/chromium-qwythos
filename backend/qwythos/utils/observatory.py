"""Safe, recorded observations for the Model Observatory.

These events summarize saved chat messages; they are not OTEL spans and do not
establish the order or causal links between the different recording sources.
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
}


def public_usage(value: Any) -> dict | None:
    """Return only supported numeric token counts; absent values stay absent."""
    if not isinstance(value, dict):
        return None
    result = {}
    for target, keys in (
        ('input_tokens', ('input_tokens', 'prompt_tokens')),
        ('output_tokens', ('output_tokens', 'completion_tokens')),
        ('total_tokens', ('total_tokens',)),
    ):
        for key in keys:
            count = value.get(key)
            if isinstance(count, int) and not isinstance(count, bool) and count >= 0:
                result[target] = count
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
    if not isinstance(chat_snapshot, dict):
        return []
    history = chat_snapshot.get('history')
    if not isinstance(history, dict):
        return []
    messages = history.get('messages')
    if not isinstance(messages, dict):
        return []
    message = messages.get(message_id)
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


def recorded_events(message: Any, has_user_input: bool, legacy_statuses: Any = None) -> list[dict]:
    """Summarize saved observations; group sources without implying execution order."""
    events = []
    if has_user_input:
        events.append(_event('input', 'input', 'User input', 'A parent user message is saved.'))

    normalized = _status_events(message.status_history, 'status')
    legacy = _status_events(legacy_statuses, 'legacy-status')
    events.extend(event for event, _ in normalized)
    fingerprints = Counter(fingerprint for _, fingerprint in normalized if fingerprint is not None)
    for event, fingerprint in legacy:
        if fingerprint is not None and fingerprints[fingerprint] > 0:
            fingerprints[fingerprint] -= 1
        else:
            events.append(event)

    output = message.output if isinstance(message.output, list) else []
    for index, item in enumerate(output[:200]):
        if not isinstance(item, dict) or item.get('type') not in ('function_call', 'tool_call'):
            continue
        function = item.get('function') if isinstance(item.get('function'), dict) else {}
        name = item.get('name') or function.get('name') or item.get('tool_name')
        if not isinstance(name, str) or not name.strip():
            name = 'Tool call'
        else:
            name = name.strip()[:128]
        original_state = item.get('status')
        state = original_state if original_state in ('completed', 'in_progress', 'failed') else 'recorded'
        events.append(_event(f'tool-{index}', 'tool', name, 'A tool call was recorded in the message output.', state))

    if message.model_id:
        events.append(
            _event(
                'model', 'model', 'Model', 'The model recorded for this assistant message.',
                metadata={'model_id': message.model_id},
            )
        )
    if isinstance(message.sources, list) and message.sources:
        events.append(
            _event(
                'sources', 'retrieval', 'Recorded sources', 'Sources were saved with this message.',
                metadata={'count': min(len(message.sources), 10000)},
            )
        )
    usage = public_usage(message.usage)
    events.append(
        _event(
            'response', 'response', 'Assistant response',
            'The saved assistant message; the timestamp is its creation time.',
            recorded_run_status(message.done, message.error), message.created_at,
            {'usage': usage} if usage else {},
        )
    )
    return events
