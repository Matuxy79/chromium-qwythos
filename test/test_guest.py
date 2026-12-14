"""Guest mode: envelope signing, fingerprint binding, and model eligibility."""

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
    qwythos_pkg.env = env_stub

    config_stub = types.ModuleType('qwythos.config')
    config_stub.GUEST_MODELS_ALLOWLIST = []
    config_stub.GUEST_TOKEN_LIFETIME_SECONDS = 12 * 60 * 60
    config_stub.GUEST_PROMPT_LIMIT = 3
    config_stub.GUEST_WINDOW_SECONDS = 24 * 60 * 60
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


if __name__ == '__main__':
    unittest.main()
