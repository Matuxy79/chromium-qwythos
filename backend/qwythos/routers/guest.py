"""Guest mode endpoints: mint a stateless session and report its allowance.

A guest session is a signed token carrying a session id, a fingerprint and
an issue time. The prompt allowance lives server-side, keyed by fingerprint,
so the browser cannot widen it by clearing storage. See
``qwythos/utils/guest.py`` for the envelope math.
"""

from __future__ import annotations

import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from qwythos.env import WEBUI_AUTH_COOKIE_SAME_SITE, WEBUI_AUTH_COOKIE_SECURE
from qwythos.models.users import UserModel
from qwythos.utils.auth import get_guest_user
from qwythos.utils.guest import (
    GUEST_COOKIE,
    client_fingerprint,
    get_guest_prompt_limiter,
    sign_guest_session,
)
from qwythos.utils.rate_limit import RateLimiter
from qwythos.utils.redis import get_redis_client

router = APIRouter()

# A guest session is free to mint, but not infinitely so.
session_mint_rate_limiter = RateLimiter(redis_client=get_redis_client(), limit=10, window=60)


async def _guest_enabled() -> bool:
    """Guest mode switch: stored config first, env default as fallback."""
    from qwythos.config import ENABLE_GUEST
    from qwythos.models.config import Config

    return bool(await Config.get('guest.enable', ENABLE_GUEST))


def _limit_and_contact() -> tuple[int, str]:
    from qwythos.config import GUEST_CONTACT_EMAIL, GUEST_PROMPT_LIMIT

    return GUEST_PROMPT_LIMIT, GUEST_CONTACT_EMAIL


@router.get('/config')
async def get_guest_config():
    """Public guest flags consumed by the sign-in page before auth."""
    enabled = await _guest_enabled()
    limit, contact = _limit_and_contact()
    return {
        'enabled': enabled,
        'prompt_limit': limit,
        'contact_email': contact,
    }


@router.post('/session')
async def create_guest_session(request: Request):
    if not await _guest_enabled():
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail='Guest mode is disabled')

    fingerprint = client_fingerprint(request)
    if session_mint_rate_limiter.is_limited(fingerprint):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail='Too many guest sessions. Please try again later.',
        )

    limiter = get_guest_prompt_limiter()
    if limiter.used(fingerprint) >= limiter.limit:
        # The visitor exhausted this browser's allowance in a previous
        # session; issuing a fresh token would not grant more prompts.
        # (Check via a side-effect-free count — never is_limited(), which
        # increments the rolling window.)
        limit, contact = _limit_and_contact()
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail={
                'code': 'guest_limit',
                'contact': contact,
                'limit': limit,
                'used': limiter.used(fingerprint),
            },
        )

    session_id = uuid.uuid4().hex
    token = sign_guest_session(session_id=session_id, fingerprint=fingerprint, issued_at=int(time.time()))
    limit, contact = _limit_and_contact()
    remaining = limiter.remaining(fingerprint)

    # Fun heads-up to the admin: someone just walked into the lair.
    try:
        from qwythos.socket.main import emit_guest_activity

        await emit_guest_activity({'action': 'session', 'limit': limit, 'remaining': remaining})
    except Exception:
        pass  # never block a guest session because the admin is offline

    response = {'token': token, 'limit': limit, 'remaining': remaining}
    from qwythos.config import GUEST_TOKEN_LIFETIME_SECONDS

    # Avatar <img> requests are plain browser requests: no custom headers.
    # Mint an httpOnly twin of the token so image endpoints (which resolve
    # guests via header OR cookie) authenticate the same browser session.
    json_response = JSONResponse(
        status_code=200,
        content=response,
        headers={'Cache-Control': 'no-store'},
    )
    json_response.set_cookie(
        key=GUEST_COOKIE,
        value=token,
        max_age=GUEST_TOKEN_LIFETIME_SECONDS,
        httponly=True,
        secure=WEBUI_AUTH_COOKIE_SECURE,
        samesite=WEBUI_AUTH_COOKIE_SAME_SITE,
        path='/',
    )
    return json_response


@router.post('/signout')
async def sign_out_guest_session():
    """Clear the httpOnly guest cookie (localStorage is cleared client-side)."""
    response = JSONResponse(status_code=200, content={'status': True})
    response.delete_cookie(key=GUEST_COOKIE, path='/')
    return response


@router.get('/status')
async def get_guest_status(request: Request, user: UserModel = Depends(get_guest_user)):
    limiter = get_guest_prompt_limiter()
    limit, contact = _limit_and_contact()
    used = limiter.used(client_fingerprint(request))
    return {
        'used': used,
        'limit': limit,
        'remaining': max(0, limit - used),
        'contact_email': contact,
    }
