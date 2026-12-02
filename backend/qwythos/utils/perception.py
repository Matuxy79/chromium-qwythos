"""Describe image attachments for models that cannot read images.

A hosted vision model reads each image once and returns the text it shows (OCR) and a short
visual summary. Those descriptions take the place of the image parts in the request, so a
text-only model can still answer about the picture. Results are cached on disk by image hash,
so one image costs one call, in any chat and on any later turn.
"""

import asyncio
import base64
import hashlib
import json
import logging
import os
import re
import time
from pathlib import Path

import aiohttp
from qwythos.env import (
    DATA_DIR,
    PERCEPTION_ENABLED,
    PERCEPTION_MAX_CALLS_PER_REQUEST,
    PERCEPTION_MAX_TOKENS,
    PERCEPTION_MODEL,
    PERCEPTION_TIMEOUT_SECONDS,
)
from qwythos.utils.misc import strip_image_parts
from qwythos.utils.openrouter import (
    get_resolved_openai_compatible,
    is_openrouter_url,
    openrouter_attribution_headers,
)
from qwythos.utils.session_pool import get_session

log = logging.getLogger(__name__)

# Bump when the prompt or the parsing changes, so older cache entries are not reused.
PIPELINE_VERSION = 'v1'
OCR_MAX_CHARS = 6000  # about 2k tokens
SUMMARY_MAX_CHARS = 1600  # about 400 tokens
CACHE_DIR = DATA_DIR / 'perception'

_IMAGE_TYPES = ('image_url', 'input_image')
_OCR_TAG = re.compile(r'<ocr>(.*?)</ocr>', re.IGNORECASE | re.DOTALL)
_SUMMARY_TAG = re.compile(r'<visual_summary>(.*?)</visual_summary>', re.IGNORECASE | re.DOTALL)

SYSTEM_PROMPT = (
    'You describe one image for a text-only assistant that cannot see it. Reply with exactly two '
    'sections. Inside <ocr></ocr>, copy all text visible in the image verbatim, in reading order, '
    'including small labels and overlays; write (none) if there is no text. Inside '
    '<visual_summary></visual_summary>, describe what the image shows in at most six factual '
    'sentences. Do not answer questions about the image and do not add anything it does not show.'
)
USER_PROMPT = 'Describe this image as instructed.'


def _is_image_part(part) -> bool:
    return isinstance(part, dict) and part.get('type') in _IMAGE_TYPES


def image_url_of(part) -> str | None:
    """The URL of an image part, in either the Chat Completions or the Responses shape."""
    if not _is_image_part(part):
        return None
    value = part.get('image_url')
    if isinstance(value, dict):
        value = value.get('url')
    return value if isinstance(value, str) else None


def parse_data_url(url) -> tuple[str, bytes] | None:
    """Return (mime type, bytes) for a base64 image data URL, or None for anything else."""
    if not isinstance(url, str) or not url.startswith('data:image/'):
        return None
    header, separator, payload = url.partition(',')
    if not separator or ';base64' not in header:
        return None
    mime = header[len('data:') :].split(';', 1)[0]
    try:
        return mime, base64.b64decode(payload)
    except ValueError:
        return None


def _truncate(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit].rstrip() + ' …[truncated]'


def parse_description(text) -> dict | None:
    """Pull the OCR and visual-summary sections out of a model reply.

    Returns None when neither tag is present, so a refusal or free-form reply is never
    stored as if it were a description.
    """
    if not isinstance(text, str):
        return None
    ocr_match = _OCR_TAG.search(text)
    summary_match = _SUMMARY_TAG.search(text)
    if not ocr_match and not summary_match:
        return None
    ocr = (ocr_match.group(1) if ocr_match else '').strip()
    summary = (summary_match.group(1) if summary_match else '').strip()
    if not ocr or ocr.lower() == '(none)':
        ocr = '(no text visible)'
    return {
        'ocr': _truncate(ocr, OCR_MAX_CHARS),
        'visual_summary': _truncate(summary, SUMMARY_MAX_CHARS) or '(no summary)',
    }


def render_attachment(label: str, mime: str, description: dict) -> str:
    """The text that stands in for an image. It says what kind of evidence it is."""
    return (
        f'[attachment {label} · {mime} · machine-generated description, may contain errors]\n'
        f'<ocr>\n{description["ocr"]}\n</ocr>\n'
        f'<visual_summary>\n{description["visual_summary"]}\n</visual_summary>'
    )


def _cache_path(image_digest: str) -> Path:
    key = hashlib.sha256(f'{PIPELINE_VERSION}|{PERCEPTION_MODEL}|{image_digest}'.encode()).hexdigest()
    return CACHE_DIR / f'{key}.json'


def _read_cache(path: Path) -> dict | None:
    try:
        with path.open('r', encoding='utf-8') as handle:
            record = json.load(handle)
    except (OSError, ValueError):
        return None
    if not isinstance(record, dict):
        return None
    ocr, summary = record.get('ocr'), record.get('visual_summary')
    if isinstance(ocr, str) and isinstance(summary, str):
        return {'ocr': ocr, 'visual_summary': summary}
    return None


def _write_cache(path: Path, description: dict, image_digest: str) -> None:
    record = {
        **description,
        'version': PIPELINE_VERSION,
        'model': PERCEPTION_MODEL,
        'sha256': image_digest,
        'created_at': int(time.time()),
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix('.tmp')
        with temporary.open('w', encoding='utf-8') as handle:
            json.dump(record, handle, ensure_ascii=False)
        os.replace(temporary, path)
    except OSError as e:
        log.warning(f'Could not cache an image description: {e}')


async def call_hosted_vision(image_url: str, model: str) -> dict | None:
    """Ask the hosted vision model for the OCR text and summary of one image."""
    try:
        base_url, api_key = await get_resolved_openai_compatible()
        session = await get_session()
    except Exception as e:
        log.warning(f'Image description unavailable: {e}')
        return None
    if not is_openrouter_url(base_url) or not (api_key or '').strip():
        log.info('Image description skipped: no OpenRouter connection is configured.')
        return None

    payload = {
        'model': model,
        'messages': [
            {'role': 'system', 'content': SYSTEM_PROMPT},
            {
                'role': 'user',
                'content': [
                    {'type': 'text', 'text': USER_PROMPT},
                    {'type': 'image_url', 'image_url': {'url': image_url}},
                ],
            },
        ],
        'max_tokens': PERCEPTION_MAX_TOKENS,
        'temperature': 0,
        'stream': False,
    }
    headers = {
        'Authorization': f'Bearer {api_key.strip()}',
        'Content-Type': 'application/json',
        **openrouter_attribution_headers(base_url),
    }
    try:
        async with session.post(
            f'{base_url.rstrip("/")}/chat/completions',
            json=payload,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=PERCEPTION_TIMEOUT_SECONDS),
        ) as response:
            if response.status != 200:
                log.warning(f'Image description failed for {model}: HTTP {response.status}')
                return None
            data = await response.json(content_type=None)
    except Exception as e:
        log.warning(f'Image description failed for {model}: {e}')
        return None

    try:
        text = data['choices'][0]['message']['content']
    except (KeyError, IndexError, TypeError):
        return None
    if isinstance(text, list):  # some providers return content parts instead of a string
        text = ''.join(part.get('text', '') for part in text if isinstance(part, dict))
    return parse_description(text)


def _number_images(messages) -> tuple[dict, list]:
    """Label every image part in request order. Returns (label by part id, [(part, url)])."""
    labels = {}
    images = []
    for message in messages or []:
        content = message.get('content') if isinstance(message, dict) else None
        if isinstance(content, list):
            for part in content:
                if _is_image_part(part):
                    labels[id(part)] = f'img_{len(images) + 1}'
                    images.append((part, image_url_of(part)))
    return labels, images


def _look_up(images) -> tuple[dict, dict, dict, dict]:
    """Split the readable images into cached descriptions and cache misses, keyed by image digest."""
    digest_of = {}  # id(part) -> digest
    mime_of = {}  # id(part) -> mime type
    resolved = {}  # digest -> description, from the cache
    to_describe = {}  # digest -> data URL, for cache misses
    for part, url in images:
        decoded = parse_data_url(url)
        if decoded is None:
            continue
        mime, data = decoded
        digest = hashlib.sha256(data).hexdigest()
        digest_of[id(part)] = digest
        mime_of[id(part)] = mime
        if digest in resolved or digest in to_describe:
            continue
        cached = _read_cache(_cache_path(digest))
        if cached is not None:
            resolved[digest] = cached
        else:
            to_describe[digest] = url
    return digest_of, mime_of, resolved, to_describe


async def _describe_misses(to_describe: dict, budget: int, resolved: dict) -> None:
    """Call the hosted model for up to `budget` images, concurrently, and cache what comes back."""
    batch = list(to_describe.items())[: max(budget, 0)]
    if not batch:
        return
    results = await asyncio.gather(*(call_hosted_vision(url, PERCEPTION_MODEL) for _, url in batch))
    for (digest, _url), description in zip(batch, results):
        if description is not None:
            resolved[digest] = description
            _write_cache(_cache_path(digest), description, digest)


def _rebuild(messages, model_name: str, labels: dict, digest_of: dict, mime_of: dict, resolved: dict):
    """Replace each image part with its description, or with a note. Returns (messages, described, omitted)."""
    described = omitted = 0
    rebuilt = []
    for message in messages:
        content = message.get('content') if isinstance(message, dict) else None
        if not isinstance(content, list) or not any(_is_image_part(part) for part in content):
            rebuilt.append(message)
            continue
        parts = []
        for part in content:
            if not _is_image_part(part):
                parts.append(part)
                continue
            digest = digest_of.get(id(part))
            description = resolved.get(digest) if digest else None
            if description is None:
                omitted += 1
                parts.append({'type': 'text', 'text': f'[1 image omitted: {model_name} cannot read images.]'})
            else:
                described += 1
                text = render_attachment(labels[id(part)], mime_of[id(part)], description)
                parts.append({'type': 'text', 'text': text})
        rebuilt.append({**message, 'content': parts})
    return rebuilt, described, omitted


async def describe_images(
    messages: list, model_name: str, *, max_new_calls: int | None = None
) -> tuple[list, int, int]:
    """Swap each image part for its description, or for a note when none is available.

    Returns the rebuilt messages, how many images were described, and how many were omitted.
    Cached descriptions cost nothing. At most `max_new_calls` distinct images per request go to
    the hosted model; the rest are omitted until a later request describes them.
    """
    if not PERCEPTION_ENABLED:
        cleaned, removed = strip_image_parts(messages, model_name)
        return cleaned, 0, removed

    labels, images = _number_images(messages)
    if not images:
        return messages, 0, 0

    digest_of, mime_of, resolved, to_describe = _look_up(images)
    budget = PERCEPTION_MAX_CALLS_PER_REQUEST if max_new_calls is None else max_new_calls
    await _describe_misses(to_describe, budget, resolved)

    rebuilt, described, omitted = _rebuild(messages, model_name, labels, digest_of, mime_of, resolved)
    log.info(f'Images for {model_name}: {described} described, {omitted} omitted')
    return rebuilt, described, omitted
