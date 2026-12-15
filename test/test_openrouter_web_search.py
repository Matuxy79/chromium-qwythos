"""Pure-function tests for the OpenRouter web_search server tool swap."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

_MODULE_PATH = Path(__file__).resolve().parents[1] / 'backend' / 'qwythos' / 'utils' / 'openrouter.py'
_SPEC = importlib.util.spec_from_file_location('qwythos_openrouter', _MODULE_PATH)
openrouter = importlib.util.module_from_spec(_SPEC)
assert _SPEC.loader is not None
_SPEC.loader.exec_module(openrouter)

apply_openrouter_web_search_to_payload = openrouter.apply_openrouter_web_search_to_payload
build_openrouter_web_search_tool = openrouter.build_openrouter_web_search_tool
is_openrouter_web_search_tool = openrouter.is_openrouter_web_search_tool


def search_web_tool(name: str = 'search_web') -> dict:
    return {
        'type': 'function',
        'function': {
            'name': name,
            'description': 'Search the web',
            'parameters': {'type': 'object', 'properties': {'query': {'type': 'string'}}},
        },
    }


class BuildToolTests(unittest.TestCase):
    def test_defaults_match_openrouter_doc_shape(self):
        tool = build_openrouter_web_search_tool()
        self.assertEqual(tool['type'], 'openrouter:web_search')
        self.assertEqual(tool['parameters']['engine'], 'auto')
        self.assertEqual(tool['parameters']['max_results'], 5)
        self.assertEqual(tool['parameters']['max_uses'], 5)
        self.assertNotIn('allowed_domains', tool['parameters'])
        self.assertNotIn('excluded_domains', tool['parameters'])

    def test_zero_and_empty_parameters_are_omitted(self):
        tool = build_openrouter_web_search_tool(max_results=0, max_uses=0)
        self.assertEqual(tool['parameters'], {'engine': 'auto'})

    def test_domain_filters_are_forwarded(self):
        tool = build_openrouter_web_search_tool(allowed_domains=['arxiv.org'], excluded_domains=['reddit.com'])
        self.assertEqual(tool['parameters']['allowed_domains'], ['arxiv.org'])
        self.assertEqual(tool['parameters']['excluded_domains'], ['reddit.com'])

    def test_blank_engine_falls_back_to_auto(self):
        tool = build_openrouter_web_search_tool(engine='')
        self.assertEqual(tool['parameters']['engine'], 'auto')


class ApplySwapTests(unittest.TestCase):
    def test_search_web_is_swapped_for_the_server_tool(self):
        payload = {
            'model': 'anthropic/claude-sonnet-4',
            'tools': [
                search_web_tool(),
                {
                    'type': 'function',
                    'function': {'name': 'fetch_url', 'description': 'Fetch a page', 'parameters': {}},
                },
            ],
        }
        payload, swapped = apply_openrouter_web_search_to_payload(payload, engine='exa', max_results=3, max_uses=2)
        self.assertTrue(swapped)

        tools = payload['tools']
        names = [t.get('function', {}).get('name') for t in tools if t.get('type') == 'function']
        self.assertNotIn('search_web', names)
        self.assertIn('fetch_url', names)

        server_tools = [t for t in tools if is_openrouter_web_search_tool(t)]
        self.assertEqual(len(server_tools), 1)
        self.assertEqual(server_tools[0]['parameters']['engine'], 'exa')
        self.assertEqual(server_tools[0]['parameters']['max_results'], 3)
        self.assertEqual(server_tools[0]['parameters']['max_uses'], 2)

    def test_noop_when_tools_missing(self):
        payload = {'model': 'm'}
        payload, swapped = apply_openrouter_web_search_to_payload(payload)
        self.assertFalse(swapped)
        self.assertNotIn('tools', payload)

    def test_noop_when_tools_empty(self):
        payload = {'model': 'm', 'tools': []}
        payload, swapped = apply_openrouter_web_search_to_payload(payload)
        self.assertFalse(swapped)
        self.assertEqual(payload['tools'], [])

    def test_noop_without_builtin_search_web(self):
        payload = {'model': 'm', 'tools': [search_web_tool('fetch_url')]}
        payload, swapped = apply_openrouter_web_search_to_payload(payload)
        self.assertFalse(swapped)
        self.assertEqual(len(payload['tools']), 1)

    def test_noop_when_server_tool_already_present(self):
        payload = {
            'model': 'm',
            'tools': [
                search_web_tool(),
                {'type': 'openrouter:web_search', 'parameters': {'engine': 'native'}},
            ],
        }
        payload, swapped = apply_openrouter_web_search_to_payload(payload)
        self.assertFalse(swapped)
        self.assertEqual(len(payload['tools']), 2)

    def test_original_payload_dict_is_mutated_in_place(self):
        payload = {'model': 'm', 'tools': [search_web_tool()]}
        returned, swapped = apply_openrouter_web_search_to_payload(payload)
        self.assertTrue(swapped)
        self.assertIs(returned, payload)
        self.assertTrue(any(is_openrouter_web_search_tool(t) for t in payload['tools']))


if __name__ == '__main__':
    unittest.main()
