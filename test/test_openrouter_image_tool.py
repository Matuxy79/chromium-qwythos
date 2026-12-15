"""OpenRouter server tool routing and Responses image result handling."""

import ast
import hashlib
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import AsyncMock


root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('openrouter_image_test', root / 'backend/qwythos/utils/openrouter.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ImageServerToolTest(unittest.TestCase):
    def test_replaces_only_generation_and_retains_edit_and_other_tools(self):
        payload = {'tools': [
            {'type': 'function', 'function': {'name': 'generate_image'}},
            {'type': 'function', 'function': {'name': 'edit_image'}},
            {'type': 'openrouter:web_search'},
        ]}
        result, swapped = module.apply_openrouter_image_generation_to_payload(payload, model='bytedance-seed/seedream-5-5')
        self.assertTrue(swapped)
        self.assertIn({'type': 'openrouter:image_generation', 'parameters': {'model': 'bytedance-seed/seedream-5-5'}}, result['tools'])
        self.assertIn({'type': 'function', 'function': {'name': 'edit_image'}}, result['tools'])
        self.assertIn({'type': 'openrouter:web_search'}, result['tools'])

    def test_absent_or_existing_tool_and_missing_model_are_left_unchanged(self):
        for payload, model in (
            ({'tools': []}, 'seedream'),
            ({'tools': [{'type': 'function', 'function': {'name': 'generate_image'}}]}, ''),
            ({'tools': [{'type': 'openrouter:image_generation'}]}, 'seedream'),
        ):
            with self.subTest(payload=payload, model=model):
                self.assertFalse(module.apply_openrouter_image_generation_to_payload(payload, model=model)[1])

    def test_nonstream_response_keeps_image_items(self):
        source = root / 'backend/qwythos/routers/openai.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'convert_responses_result')
        namespace = {}
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), 'exec'), namespace)
        response = namespace['convert_responses_result']({'output': [
            {'type': 'openrouter:image_generation', 'result': 'data:image/png;base64,aW1hZ2U='},
            {'type': 'message', 'content': [{'type': 'output_text', 'text': 'Done'}]},
        ]})
        self.assertEqual(response['choices'][0]['message']['content'], 'Done')
        self.assertEqual(response['choices'][0]['message']['images'][0]['image_url']['url'], 'data:image/png;base64,aW1hZ2U=')


class ImageServerResultTest(unittest.IsolatedAsyncioTestCase):
    async def test_stream_result_persists_once_and_removes_inline_bytes(self):
        source = root / 'backend/qwythos/utils/middleware.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        function = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == 'materialize_openrouter_image_items')
        persist = AsyncMock(return_value='/api/v1/files/image/content')
        namespace = {'hashlib': hashlib, 'get_image_url_from_base64': persist}
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), 'exec'), namespace)
        seen = {}
        first = {'id': 'ig_1', 'type': 'openrouter:image_generation', 'result': 'data:image/jpeg;base64,aW1hZ2U=', 'imageUrl': 'data:image/jpeg;base64,aW1hZ2U='}
        second = dict(first)
        urls = await namespace['materialize_openrouter_image_items']([first], None, {}, None, seen)
        self.assertEqual(urls, ['/api/v1/files/image/content'])
        self.assertEqual(first['result'], '/api/v1/files/image/content')
        self.assertEqual(first['imageUrl'], '/api/v1/files/image/content')
        self.assertEqual(await namespace['materialize_openrouter_image_items']([second], None, {}, None, seen), [])
        persist.assert_awaited_once()

    async def test_url_result_is_copied_to_local_storage(self):
        source = root / 'backend/qwythos/utils/middleware.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        function = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == 'materialize_openrouter_image_items')
        save = AsyncMock(return_value='/api/v1/files/image/content')
        namespace = {'hashlib': hashlib, 'save_openrouter_image_url': save}
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), 'exec'), namespace)
        item = {'id': 'ig_2', 'type': 'openrouter:image_generation', 'result': 'https://example.com/image.png'}
        self.assertEqual(await namespace['materialize_openrouter_image_items']([item], None, {}, None, {}), ['/api/v1/files/image/content'])
        self.assertEqual(item['result'], '/api/v1/files/image/content')
        save.assert_awaited_once()


if __name__ == '__main__':
    unittest.main()
