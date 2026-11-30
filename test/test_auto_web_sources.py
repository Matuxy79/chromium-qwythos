import ast
import asyncio
import logging
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


path = Path(__file__).resolve().parents[1] / 'backend/qwythos/utils/middleware.py'
tree = ast.parse(path.read_text(encoding='utf-8'))
node = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == 'load_auto_web_sources')
namespace = {'asyncio': asyncio, 'log': logging.getLogger(__name__)}
exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), 'exec'), namespace)
load_auto_web_sources = namespace['load_auto_web_sources']


class TestAutoWebSources(unittest.IsolatedAsyncioTestCase):
    async def test_loads_pages_and_falls_back_to_snippets(self):
        calls = []

        async def fetch(request, url):
            calls.append(url)
            if url.endswith('broken'):
                raise RuntimeError('unavailable')
            return 'verified page text', []

        fake_module = types.ModuleType('qwythos.retrieval.utils')
        fake_module.get_content_from_url = fetch
        items = [
            {'title': 'Table', 'link': 'https://example.com/table', 'snippet': 'short'},
            {'title': 'Other', 'link': 'https://example.com/broken', 'snippet': 'fallback'},
            {'title': 'No URL', 'snippet': 'snippet only'},
            {'title': 'Beyond limit', 'link': 'https://example.com/fourth'},
        ]
        with patch.dict(sys.modules, {'qwythos.retrieval.utils': fake_module}):
            sources = await load_auto_web_sources(None, items)
        self.assertEqual([s['document'][0] for s in sources], ['verified page text', 'fallback', 'snippet only'])
        self.assertEqual(calls, ['https://example.com/table', 'https://example.com/broken'])
        self.assertEqual(sources[0]['metadata'][0]['source'], 'https://example.com/table')

    async def test_bypass_loader_keeps_snippets_without_fetching(self):
        async def fetch(request, url):
            self.fail('loader should not be called')

        fake_module = types.ModuleType('qwythos.retrieval.utils')
        fake_module.get_content_from_url = fetch
        with patch.dict(sys.modules, {'qwythos.retrieval.utils': fake_module}):
            sources = await load_auto_web_sources(
                None, [{'link': 'https://example.com', 'snippet': 'configured snippet'}], bypass_loader=True
            )
        self.assertEqual(sources[0]['document'], ['configured snippet'])

    async def test_page_content_is_bounded(self):
        async def fetch(request, url):
            return 'x' * 15000, []

        fake_module = types.ModuleType('qwythos.retrieval.utils')
        fake_module.get_content_from_url = fetch
        with patch.dict(sys.modules, {'qwythos.retrieval.utils': fake_module}):
            sources = await load_auto_web_sources(None, [{'link': 'https://example.com'}])
        self.assertEqual(len(sources[0]['document'][0]), 12000)


if __name__ == '__main__':
    unittest.main()
