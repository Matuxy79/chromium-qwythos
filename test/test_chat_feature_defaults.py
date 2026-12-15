"""Check the server-side defaults used when processing chat requests."""

import ast
import unittest
from pathlib import Path
from types import SimpleNamespace


middleware = Path(__file__).resolve().parents[1] / 'backend' / 'qwythos' / 'utils' / 'middleware.py'
tree = ast.parse(middleware.read_text(encoding='utf-8'))
function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'resolve_chat_features')
namespace = {}
exec(compile(ast.Module(body=[function], type_ignores=[]), str(middleware), 'exec'), namespace)
resolve_chat_features = namespace['resolve_chat_features']


class ChatFeatureDefaultsTest(unittest.TestCase):
    def setUp(self):
        self.user = SimpleNamespace(role='user')
        self.session = {'session_id': 'socket-id'}

    def test_chat_defaults_to_web_search(self):
        self.assertTrue(resolve_chat_features({}, self.session, self.user, None)['web_search'])

    def test_explicit_toggle_is_respected(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                features = {'web_search': enabled, 'voice': True}
                self.assertEqual(resolve_chat_features(features, self.session, self.user, None), features)

    def test_guests_api_requests_and_explicit_tools_do_not_gain_search(self):
        for metadata, user, tools in (
            (self.session, SimpleNamespace(role='guest'), None),
            ({}, self.user, None),
            (self.session, self.user, []),
        ):
            with self.subTest(metadata=metadata, role=user.role, tools=tools):
                self.assertEqual(resolve_chat_features({}, metadata, user, tools), {})


if __name__ == '__main__':
    unittest.main()
