"""Exercise the OpenRouter image adapter without network access."""

import ast
import base64
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock


class HTTPException(Exception):
    def __init__(self, status_code, detail):
        self.status_code = status_code
        self.detail = detail


class Response:
    status = 200

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass

    async def json(self, **kwargs):
        return {'data': [{'b64_json': base64.b64encode(b'image bytes').decode(), 'media_type': 'image/jpeg'}]}


class Session:
    response_status = 200

    def post(self, **kwargs):
        self.request = kwargs
        response = Response()
        response.status = self.response_status
        return response


source = Path(__file__).resolve().parents[1] / 'backend' / 'qwythos' / 'routers' / 'images.py'
tree = ast.parse(source.read_text(encoding='utf-8'))
func = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == 'openrouter_image_request')


class OpenRouterImageTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.session = Session()
        self.upload = AsyncMock(return_value=(None, '/api/v1/files/image/content'))
        self.namespace = {
            'get_openrouter_runtime': AsyncMock(return_value=('https://openrouter.ai/api/v1', 'test-key')),
            'get_session': AsyncMock(return_value=self.session),
            'with_openrouter_headers': lambda headers, url: headers,
            'upload_image': self.upload,
            'base64': base64,
            'HTTPException': HTTPException,
            'aiohttp': SimpleNamespace(ClientTimeout=lambda **kwargs: kwargs, ContentTypeError=ValueError),
            'AIOHTTP_CLIENT_SESSION_SSL': True,
        }
        exec(compile(ast.Module(body=[func], type_ignores=[]), str(source), 'exec'), self.namespace)
        self.call = self.namespace['openrouter_image_request']

    async def test_create_saves_image_and_uses_dedicated_endpoint(self):
        images = await self.call('request', 'a lighthouse', 'seedream', {'chat_id': 'c'}, 'user')
        self.assertEqual(images, [{'url': '/api/v1/files/image/content'}])
        self.assertEqual(self.session.request['url'], 'https://openrouter.ai/api/v1/images')
        self.assertEqual(self.session.request['json'], {'model': 'seedream', 'prompt': 'a lighthouse'})
        self.assertEqual(self.upload.await_args.args[1:3], (b'image bytes', 'image/jpeg'))
        self.assertEqual(self.upload.await_args.args[3]['chat_id'], 'c')

    async def test_edit_sends_references_without_storing_them_in_metadata(self):
        await self.call('request', 'make it blue', 'seedream', {}, 'user', ['data:image/png;base64,aW1hZ2U='])
        self.assertEqual(self.session.request['json']['input_references'][0]['image_url']['url'], 'data:image/png;base64,aW1hZ2U=')
        self.assertNotIn('input_references', self.upload.await_args.args[3])

    async def test_missing_credentials_fails_before_request(self):
        self.namespace['get_openrouter_runtime'].return_value = ('https://openrouter.ai/api/v1', '')
        with self.assertRaises(HTTPException) as error:
            await self.call('request', 'a lighthouse', 'seedream', {}, 'user')
        self.assertEqual(error.exception.status_code, 503)
        self.upload.assert_not_awaited()

    async def test_billing_and_access_errors_are_actionable(self):
        for status, text in ((402, 'credits'), (403, 'permissions')):
            with self.subTest(status=status):
                self.session.response_status = status
                with self.assertRaises(HTTPException) as error:
                    await self.call('request', 'a lighthouse', 'seedream', {}, 'user')
                self.assertEqual(error.exception.status_code, status)
                self.assertIn(text, error.exception.detail)
        self.upload.assert_not_awaited()

    async def test_requested_count_is_forwarded(self):
        await self.call('request', 'a lighthouse', 'seedream', {}, 'user', n=2)
        self.assertEqual(self.session.request['json']['n'], 2)


if __name__ == '__main__':
    unittest.main()
