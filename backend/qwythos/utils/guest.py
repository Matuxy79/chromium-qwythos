"""Guest mode: a stateless, non-database chat session for visitors.

A guest is not a user. It is a signed envelope (HMAC-SHA256) carrying:

  - a random session id,
  - a fingerprint hash derived from the client IP + user-agent,
  - its issue time.

The envelope is checked on every guest request and is never accepted where a
real JWT is required (``get_verified_user`` stays untouched). The per-prompt
ledger and the OpenRouter connection index live on the server, so the browser
never sees the API key and cannot reset the counter by clearing storage
beyond what its fingerprint already exposes.

This module is import-light on purpose so it can be unit-tested without
booting FastAPI.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - typing only, keeps the module import-light
    from fastapi import Request

log = logging.getLogger(__name__)

GUEST_ROLE = 'guest'
GUEST_ID_PREFIX = 'guest:'
GUEST_HEADER = 'X-Guest-Session'
GUEST_COOKIE = 'guest_session'


def _secret() -> str:
    """Resolve the HMAC secret, preferring a dedicated one when configured."""
    from qwythos.env import WEBUI_SECRET_KEY

    from qwythos.config import GUEST_SESSION_SECRET

    return (GUEST_SESSION_SECRET or '').strip() or WEBUI_SECRET_KEY


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode('ascii').rstrip('=')


def _b64decode(value: str) -> bytes:
    padding = '=' * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def _fingerprint_from_parts(host: str, user_agent: str) -> str:
    raw = f'{host.strip()}|{user_agent.strip()}'.encode('utf-8')
    return hashlib.sha256(raw).hexdigest()[:32]


def client_fingerprint(request: Request) -> str:
    """A stable, non-reversible hash of the client's IP and user-agent.

    The fingerprint is the key for the prompt ledger and is embedded in the
    signed token so a token cannot be replayed from a different browser.
    Raw IP addresses are never stored or returned.
    """
    client = getattr(request, 'client', None)
    host = getattr(client, 'host', '') if client is not None else ''
    user_agent = request.headers.get('user-agent', '') if request is not None else ''
    return _fingerprint_from_parts(host or '', user_agent)


def fingerprint_of(host: str, user_agent: str) -> str:
    """Public helper used by tests and non-request call sites."""
    return _fingerprint_from_parts(host, user_agent)


@dataclass
class GuestSession:
    session_id: str
    fingerprint: str
    issued_at: int


def sign_guest_session(session_id: str, fingerprint: str, issued_at: int) -> str:
    """Return a signed guest-session token.

    Format: ``<base64url(json)>.<base64url(hmac-sha256)>``.
    """
    payload = {
        'sid': session_id,
        'fpr': fingerprint,
        'iat': int(issued_at),
    }
    encoded = _b64encode(json.dumps(payload, separators=(',', ':')).encode('utf-8'))
    signature = hmac.new(_secret().encode('utf-8'), encoded.encode('ascii'), hashlib.sha256).digest()
    return f'{encoded}.{_b64encode(signature)}'


def decode_guest_session(token: str | None, verify_expiry: bool = True) -> dict | None:
    """Verify a guest token and return its claims, or ``None`` when invalid."""
    if not token or '.' not in token:
        return None

    encoded, signature = token.split('.', 1)
    try:
        expected = hmac.new(_secret().encode('utf-8'), encoded.encode('ascii'), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _b64decode(signature)):
            return None

        claims = json.loads(_b64decode(encoded).decode('utf-8'))
    except Exception:
        return None

    if not isinstance(claims, dict) or 'sid' not in claims or 'fpr' not in claims:
        return None

    if verify_expiry:
        from qwythos.config import GUEST_TOKEN_LIFETIME_SECONDS

        issued_at = int(claims.get('iat') or 0)
        if issued_at > 0 and (time.time() - issued_at) > GUEST_TOKEN_LIFETIME_SECONDS:
            return None

    return claims


def extract_guest_token(request: Request) -> str | None:
    """Pull the guest token from the header, falling back to the cookie."""
    header = request.headers.get(GUEST_HEADER) or ''
    if header.strip():
        return header.strip()
    cookie_token = request.cookies.get(GUEST_COOKIE)
    if cookie_token:
        return cookie_token.strip()
    return None


def resolve_guest_session(request: Request) -> GuestSession | None:
    """Return a valid guest session bound to this request, or ``None``.

    The token's embedded fingerprint must match the caller's current
    fingerprint, otherwise the token is treated as replayed and rejected.
    """
    claims = decode_guest_session(extract_guest_token(request))
    if not claims:
        return None

    current_fingerprint = client_fingerprint(request)
    if not hmac.compare_digest(str(claims.get('fpr') or ''), current_fingerprint):
        return None

    return GuestSession(
        session_id=str(claims['sid']),
        fingerprint=current_fingerprint,
        issued_at=int(claims.get('iat') or 0),
    )


def extract_guest_token_from_auth(auth: dict | None) -> str | None:
    """Socket.IO handshakes carry auth payloads rather than request headers."""
    if not isinstance(auth, dict):
        return None
    for key in ('guest_token', 'guest', GUEST_HEADER, GUEST_HEADER.lower()):
        value = auth.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def verify_guest_session_token(token: str | None) -> GuestSession | None:
    """Verify a raw guest token without a request (socket path).

    Unlike ``resolve_guest_session`` there is no request to fingerprint, so
    the fingerprint embedded in the token is returned as-is.
    """
    claims = decode_guest_session(token)
    if not claims:
        return None
    return GuestSession(
        session_id=str(claims['sid']),
        fingerprint=str(claims.get('fpr') or ''),
        issued_at=int(claims.get('iat') or 0),
    )


def build_guest_user(session: GuestSession):
    """Construct an in-memory ``UserModel`` for a guest. Never persisted."""
    from qwythos.config import GUEST_CONTACT_EMAIL
    from qwythos.models.users import UserModel

    now = int(time.time())
    return UserModel(
        id=f'{GUEST_ID_PREFIX}{session.session_id}',
        email=GUEST_CONTACT_EMAIL,
        name='Guest',
        role=GUEST_ROLE,
        last_active_at=now,
        updated_at=now,
        created_at=now,
    )


def is_guest_user(user) -> bool:
    return bool(user is not None and getattr(user, 'role', None) == GUEST_ROLE)


class GuestPromptLimiter:
    """Guest pass ledger keyed by fingerprint.

    A pass opens with a fingerprint's first prompt and lasts ``window``
    seconds. Every prompt inside it counts against ``limit``; when the pass
    lapses the whole allowance comes back at once, so the UI can show a
    single "resets in" countdown. Redis keeps the ledger when it is
    configured (shared by every worker, survives restarts); otherwise, or
    when a Redis call fails, an in-process dict does.
    """

    def __init__(self, redis_client, limit: int, window: int):
        self.r = redis_client
        self.limit = limit
        self.window = window
        # Fallback ledger: fingerprint -> (pass opened at, prompts used).
        self._memory: dict[str, tuple[int, int]] = {}

    @property
    def window_seconds(self) -> int:
        return self.window

    def _now(self) -> int:
        return int(time.time())

    def _redis_key(self, fingerprint: str) -> str:
        from qwythos.env import REDIS_KEY_PREFIX

        return f'{REDIS_KEY_PREFIX}:guest-pass:{fingerprint}'

    def _state(self, fingerprint: str) -> tuple[int, int | None]:
        """Prompts used in the open pass, and the unix time it lapses
        (None when no pass is open)."""
        if self.r is not None:
            try:
                return self._state_redis(fingerprint)
            except Exception:
                log.debug('Guest pass: Redis read failed, using memory', exc_info=True)
        return self._state_memory(fingerprint)

    def _state_redis(self, fingerprint: str) -> tuple[int, int | None]:
        key = self._redis_key(fingerprint)
        raw = self.r.get(key)
        if raw is None:
            return 0, None
        ttl = int(self.r.ttl(key))
        if ttl == -1:
            # A pass with no expiry would block this guest forever.
            self.r.expire(key, self.window)
            ttl = self.window
        if ttl < 0:  # lapsed between the two calls
            return 0, None
        return int(raw), self._now() + ttl

    def _state_memory(self, fingerprint: str) -> tuple[int, int | None]:
        entry = self._memory.get(fingerprint)
        if entry is None:
            return 0, None
        opened_at, used = entry
        reset_at = opened_at + self.window
        if self._now() >= reset_at:
            del self._memory[fingerprint]
            return 0, None
        return used, reset_at

    def _register_redis(self, fingerprint: str) -> int:
        key = self._redis_key(fingerprint)
        # Open the pass and set its expiry in one step, then count: INCR
        # keeps the TTL that SET NX EX gave the key.
        self.r.set(key, 0, ex=self.window, nx=True)
        used = int(self.r.incr(key))
        if int(self.r.ttl(key)) == -1:
            # The pass lapsed between SET and INCR, so INCR made a key with
            # no expiry: this prompt opens the next pass.
            self.r.expire(key, self.window)
        return used

    def _register_memory(self, fingerprint: str) -> int:
        now = self._now()
        lapsed = [fp for fp, (opened_at, _) in self._memory.items() if now >= opened_at + self.window]
        for fp in lapsed:
            del self._memory[fp]
        opened_at, used = self._memory.get(fingerprint, (now, 0))
        self._memory[fingerprint] = (opened_at, used + 1)
        return used + 1

    def used(self, fingerprint: str) -> int:
        return self._state(fingerprint)[0]

    def remaining(self, fingerprint: str) -> int:
        return max(0, self.limit - self.used(fingerprint))

    def is_limited(self, fingerprint: str) -> bool:
        return self.used(fingerprint) >= self.limit

    def reset_at(self, fingerprint: str) -> int | None:
        """Unix time the open pass lapses, or None when no pass is open."""
        return self._state(fingerprint)[1]

    def status(self, fingerprint: str) -> dict:
        """Allowance snapshot for API payloads. ``reset_in`` is seconds from
        now, so a client whose clock is off still counts down correctly."""
        used, reset_at = self._state(fingerprint)
        return {
            'used': used,
            'limit': self.limit,
            'remaining': max(0, self.limit - used),
            'window_seconds': self.window,
            'reset_at': reset_at,
            'reset_in': max(0, reset_at - self._now()) if reset_at is not None else None,
        }

    def register(self, fingerprint: str) -> int:
        """Record one prompt, opening a pass if none is open, and return the
        remaining allowance afterwards."""
        if self.r is not None:
            try:
                return max(0, self.limit - self._register_redis(fingerprint))
            except Exception:
                log.debug('Guest pass: Redis write failed, using memory', exc_info=True)
        return max(0, self.limit - self._register_memory(fingerprint))


_limiter_singleton: GuestPromptLimiter | None = None


def get_guest_prompt_limiter() -> GuestPromptLimiter:
    global _limiter_singleton
    if _limiter_singleton is None:
        from qwythos.config import GUEST_PROMPT_LIMIT, GUEST_WINDOW_SECONDS
        from qwythos.utils.redis import get_redis_client

        _limiter_singleton = GuestPromptLimiter(
            redis_client=get_redis_client(),
            limit=GUEST_PROMPT_LIMIT,
            window=GUEST_WINDOW_SECONDS,
        )
    return _limiter_singleton


async def get_openrouter_connection_index() -> int:
    """Index of the OpenRouter entry inside ``openai.api_base_urls``."""
    from qwythos.models.config import Config
    from qwythos.utils.openrouter import (
        OPENROUTER_DEFAULT_BASE_URL,
        is_openrouter_url,
        normalize_base_url,
    )

    values = await Config.get_many('openai.api_base_urls', 'openrouter.base_url')
    urls = [normalize_base_url(url) for url in (values.get('openai.api_base_urls') or [])]
    preferred = normalize_base_url(values.get('openrouter.base_url')) or OPENROUTER_DEFAULT_BASE_URL

    for idx, url in enumerate(urls):
        if is_openrouter_url(url):
            return idx
    if preferred in urls:
        return urls.index(preferred)
    # The OpenRouter connection is normally seeded at index 0 by
    # ensure_openrouter_openai_connection(); fall back to it.
    if urls:
        return 0
    raise RuntimeError('no OpenAI-compatible connection configured')


async def is_guest_model_eligible(model: dict | None) -> bool:
    """True when ``model`` may be used by a guest.

    Guests may select any profile-enabled model that routes to the
    OpenRouter connection. Custom copies (``base_model_id``) and models
    served by any other connection are rejected. An optional allowlist can
    narrow this further via ``GUEST_MODELS_ALLOWLIST``.
    """
    from qwythos.config import GUEST_MODELS_ALLOWLIST

    if not isinstance(model, dict):
        return False

    model_id = model.get('id')
    if GUEST_MODELS_ALLOWLIST and model_id not in GUEST_MODELS_ALLOWLIST:
        return False

    info = model.get('info') or {}
    if info.get('base_model_id'):
        return False

    try:
        openrouter_idx = await get_openrouter_connection_index()
    except Exception:
        return False

    url_idx = model.get('urlIdx')
    if url_idx is None:
        # Ollama and virtual models never carry urlIdx; guests cannot use them.
        return False

    return int(url_idx) == int(openrouter_idx)


def filter_models_for_guest(models_list: list[dict], openrouter_idx: int) -> list[dict]:
    """Keep only models served by the OpenRouter connection for guests."""
    from qwythos.config import GUEST_MODELS_ALLOWLIST

    allowed = []
    for model in models_list:
        if not isinstance(model, dict):
            continue
        if GUEST_MODELS_ALLOWLIST and model.get('id') not in GUEST_MODELS_ALLOWLIST:
            continue
        info = model.get('info') or {}
        if info.get('base_model_id'):
            continue
        url_idx = model.get('urlIdx')
        if url_idx is None or int(url_idx) != int(openrouter_idx):
            continue
        allowed.append(model)
    return allowed



