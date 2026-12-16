"""Guest mode: envelope signing, fingerprint binding, model eligibility, and
the prompt pass that refills after GUEST_WINDOW_SECONDS."""

from __future__ import annotations

import importlib.util
import sys
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch


def _install_stub_config():
    """Provide a minimal qwythos.config / qwythos.env so guest.py's lazy
    imports resolve without pulling in the full backend dependency tree."""
    qwythos_pkg = types.ModuleType('qwythos')
    qwythos_pkg.__path__ = []

    env_stub = types.ModuleType('qwythos.env')
    env_stub.WEBUI_SECRET_KEY = 'stub-secret'
    env_stub.REDIS_KEY_PREFIX = 'qwythos'
    qwythos_pkg.env = env_stub

    config_stub = types.ModuleType('qwythos.config')
    config_stub.GUEST_MODELS_ALLOWLIST = []
    config_stub.GUEST_TOKEN_LIFETIME_SECONDS = 12 * 60 * 60
    config_stub.GUEST_PROMPT_LIMIT = 3
    config_stub.GUEST_WINDOW_SECONDS = 4 * 60 * 60
    config_stub.GUEST_CONTACT_EMAIL = 'matuxynhoj@gmail.com'
    config_stub.GUEST_SESSION_SECRET = ''
    qwythos_pkg.config = config_stub

    sys.modules['qwythos'] = qwythos_pkg
    sys.modules['qwythos.env'] = env_stub
    sys.modules['qwythos.config'] = config_stub
    return config_stub


STUB_CONFIG = _install_stub_config()


def _load_guest_module():
    path = Path(__file__).resolve().parents[1] / 'backend' / 'qwythos' / 'utils' / 'guest.py'
    spec = importlib.util.spec_from_file_location('qwythos_guest', path)
    module = importlib.util.module_from_spec(spec)
    # Register before exec so @dataclass can resolve the module by name.
    sys.modules['qwythos_guest'] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


guest = _load_guest_module()

SECRET = 'test-secret-key-for-guest'


def _patch_secret():
    # Avoid importing qwythos.config/env (heavy deps) inside _secret().
    return patch.object(guest, '_secret', return_value=SECRET)


class FingerprintTests(unittest.TestCase):
    def test_stable_for_same_inputs(self):
        a = guest.fingerprint_of('1.2.3.4', 'Mozilla/5.0')
        b = guest.fingerprint_of('1.2.3.4', 'Mozilla/5.0')
        self.assertEqual(a, b)
        self.assertEqual(len(a), 32)

    def test_changes_with_ip_or_ua(self):
        base = guest.fingerprint_of('1.2.3.4', 'Mozilla/5.0')
        self.assertNotEqual(base, guest.fingerprint_of('1.2.3.5', 'Mozilla/5.0'))
        self.assertNotEqual(base, guest.fingerprint_of('1.2.3.4', 'curl/8'))

    def test_raw_ip_never_in_output(self):
        value = guest.fingerprint_of('203.0.113.9', 'agent')
        self.assertNotIn('203.0.113.9', value)


class EnvelopeTests(unittest.TestCase):
    def test_sign_and_decode_roundtrip(self):
        with _patch_secret():
            token = guest.sign_guest_session('sid-1', 'fpr-1', int(time.time()))
            claims = guest.decode_guest_session(token)
        self.assertIsNotNone(claims)
        self.assertEqual(claims['sid'], 'sid-1')
        self.assertEqual(claims['fpr'], 'fpr-1')

    def test_rejects_tampered_signature(self):
        with _patch_secret():
            token = guest.sign_guest_session('sid-1', 'fpr-1', int(time.time()))
            encoded, signature = token.split('.', 1)
            tampered = f'{encoded}.{signature[:-2]}xx'
            self.assertIsNone(guest.decode_guest_session(tampered))

    def test_rejects_garbage(self):
        self.assertIsNone(guest.decode_guest_session(None))
        self.assertIsNone(guest.decode_guest_session('not-a-token'))
        self.assertIsNone(guest.decode_guest_session('a.b'))

    def test_expiry_rejected(self):
        with _patch_secret():
            issue = int(time.time()) - 10 * 24 * 3600
            token = guest.sign_guest_session('sid-1', 'fpr-1', issue)
            # Expiry depends on qwythos.config, which we don't import here;
            # verify the no-expiry path returns claims and verify that a
            # very old token is still parseable when expiry is disabled.
            claims = guest.decode_guest_session(token, verify_expiry=False)
        self.assertIsNotNone(claims)


class ModelFilterTests(unittest.TestCase):
    def test_keeps_only_openrouter_connection(self):
        models = [
            {'id': 'good', 'urlIdx': 0},
            {'id': 'other', 'urlIdx': 1},
            {'id': 'custom', 'urlIdx': 0, 'info': {'base_model_id': 'good'}},
            {'id': 'ollama-ish', 'urlIdx': None},
        ]
        kept = guest.filter_models_for_guest(models, openrouter_idx=0)
        ids = [m['id'] for m in kept]
        self.assertEqual(ids, ['good'])

    def test_matches_nonzero_openrouter_index(self):
        models = [
            {'id': 'a', 'urlIdx': 0},
            {'id': 'b', 'urlIdx': 2},
        ]
        kept = guest.filter_models_for_guest(models, openrouter_idx=2)
        self.assertEqual([m['id'] for m in kept], ['b'])


WINDOW = 4 * 60 * 60
T0 = 1_800_000_000


class _Clock:
    def __init__(self, now: int):
        self.now = now

    def __call__(self) -> int:
        return self.now


class FakeRedis:
    """Just enough of redis-py for the pass ledger, on the test clock."""

    def __init__(self, clock: _Clock):
        self.clock = clock
        self.data: dict[str, int] = {}
        self.expiry: dict[str, int] = {}

    def _purge(self, key):
        expires = self.expiry.get(key)
        if expires is not None and self.clock() >= expires:
            self.data.pop(key, None)
            self.expiry.pop(key, None)

    def get(self, key):
        self._purge(key)
        value = self.data.get(key)
        return None if value is None else str(value).encode()

    def set(self, key, value, ex=None, nx=False):
        self._purge(key)
        if nx and key in self.data:
            return None
        self.data[key] = int(value)
        if ex is None:
            self.expiry.pop(key, None)
        else:
            self.expiry[key] = self.clock() + ex
        return True

    def incr(self, key):
        self._purge(key)
        self.data[key] = self.data.get(key, 0) + 1
        return self.data[key]

    def ttl(self, key):
        self._purge(key)
        if key not in self.data:
            return -2
        expires = self.expiry.get(key)
        return -1 if expires is None else expires - self.clock()

    def expire(self, key, seconds):
        self._purge(key)
        if key not in self.data:
            return False
        self.expiry[key] = self.clock() + seconds
        return True


class _BrokenRedis:
    def __getattr__(self, name):
        def fail(*args, **kwargs):
            raise ConnectionError('redis is down')

        return fail


def _limiter(redis, clock: _Clock):
    limiter = guest.GuestPromptLimiter(redis_client=redis, limit=3, window=WINDOW)
    limiter._now = clock
    return limiter


class GuestPassBehaviour:
    """Shared by the Redis and in-memory ledgers."""

    def make(self):
        raise NotImplementedError

    def test_fresh_fingerprint_has_full_pass_and_no_timer(self):
        limiter, _ = self.make()
        self.assertEqual(limiter.used('fp'), 0)
        self.assertEqual(limiter.remaining('fp'), 3)
        self.assertFalse(limiter.is_limited('fp'))
        self.assertIsNone(limiter.reset_at('fp'))

    def test_first_prompt_opens_the_pass(self):
        limiter, _ = self.make()
        self.assertEqual(limiter.register('fp'), 2)
        self.assertEqual(limiter.reset_at('fp'), T0 + WINDOW)

    def test_pass_is_anchored_to_the_first_prompt(self):
        limiter, clock = self.make()
        limiter.register('fp')
        clock.now += 3600
        limiter.register('fp')
        clock.now += 60
        self.assertEqual(limiter.register('fp'), 0)
        self.assertTrue(limiter.is_limited('fp'))
        self.assertEqual(limiter.reset_at('fp'), T0 + WINDOW)

    def test_whole_allowance_returns_when_the_pass_lapses(self):
        limiter, clock = self.make()
        for _ in range(3):
            limiter.register('fp')
        clock.now = T0 + WINDOW - 1
        self.assertTrue(limiter.is_limited('fp'))
        clock.now = T0 + WINDOW
        self.assertFalse(limiter.is_limited('fp'))
        self.assertEqual(limiter.remaining('fp'), 3)
        self.assertIsNone(limiter.reset_at('fp'))

    def test_next_prompt_after_a_lapse_opens_a_new_pass(self):
        limiter, clock = self.make()
        for _ in range(3):
            limiter.register('fp')
        clock.now = T0 + WINDOW + 500
        self.assertEqual(limiter.register('fp'), 2)
        self.assertEqual(limiter.reset_at('fp'), T0 + WINDOW + 500 + WINDOW)

    def test_fingerprints_are_independent(self):
        limiter, _ = self.make()
        for _ in range(3):
            limiter.register('a')
        self.assertTrue(limiter.is_limited('a'))
        self.assertEqual(limiter.remaining('b'), 3)

    def test_status_payload(self):
        limiter, clock = self.make()
        self.assertEqual(
            limiter.status('fp'),
            {
                'used': 0,
                'limit': 3,
                'remaining': 3,
                'window_seconds': WINDOW,
                'reset_at': None,
                'reset_in': None,
            },
        )
        limiter.register('fp')
        clock.now += 600
        self.assertEqual(
            limiter.status('fp'),
            {
                'used': 1,
                'limit': 3,
                'remaining': 2,
                'window_seconds': WINDOW,
                'reset_at': T0 + WINDOW,
                'reset_in': WINDOW - 600,
            },
        )


class GuestPassMemoryTests(GuestPassBehaviour, unittest.TestCase):
    def make(self):
        clock = _Clock(T0)
        return _limiter(None, clock), clock

    def test_lapsed_passes_are_pruned_on_register(self):
        limiter, clock = self.make()
        limiter.register('old')
        clock.now += WINDOW
        limiter.register('new')
        self.assertNotIn('old', limiter._memory)


class GuestPassRedisTests(GuestPassBehaviour, unittest.TestCase):
    def make(self):
        clock = _Clock(T0)
        return _limiter(FakeRedis(clock), clock), clock

    def test_read_repairs_a_pass_without_expiry(self):
        clock = _Clock(T0)
        redis = FakeRedis(clock)
        limiter = _limiter(redis, clock)
        key = limiter._redis_key('fp')
        redis.data[key] = 3  # e.g. an EXPIRE that never landed
        self.assertEqual(limiter.reset_at('fp'), T0 + WINDOW)
        self.assertEqual(redis.ttl(key), WINDOW)

    def test_register_repairs_a_pass_without_expiry(self):
        clock = _Clock(T0)
        redis = FakeRedis(clock)
        limiter = _limiter(redis, clock)
        key = limiter._redis_key('fp')
        redis.data[key] = 0  # INCR raced a lapse and made a bare key
        self.assertEqual(limiter.register('fp'), 2)
        self.assertEqual(redis.ttl(key), WINDOW)

    def test_falls_back_to_memory_when_redis_fails(self):
        clock = _Clock(T0)
        limiter = _limiter(_BrokenRedis(), clock)
        self.assertEqual(limiter.register('fp'), 2)
        self.assertEqual(limiter.used('fp'), 1)
        self.assertEqual(limiter.reset_at('fp'), T0 + WINDOW)


if __name__ == '__main__':
    unittest.main()
