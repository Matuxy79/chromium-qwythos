"""Exercise explicit image routing and its chat events without a provider."""

import ast
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock


source = Path(__file__).resolve().parents[1] / 'backend' / 'qwythos' / 'utils' / 'middleware.py'
tree = ast.parse(source.read_text(encoding='utf-8'))
nodes = [next(n for n in tree.body if getattr(n, 'name', None) == name) for name in
         ('get_images_from_messages', 'chat_image_generation_handler')]


class ChatImageRouteTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.events = AsyncMock()
        self.create = AsyncMock(return_value=[{'url': '/api/v1/files/created/content'}])
        self.edit = AsyncMock(return_value=[{'url': '/api/v1/files/edited/content'}])
        self.namespace = {
            'Request': object,
            're': re,
            'is_saved_chat_id': lambda chat_id: False,
            'get_last_user_message': lambda messages: next(m['content'] for m in reversed(messages) if m['role'] == 'user'),
            'Config': SimpleNamespace(get=AsyncMock(side_effect=lambda key: key == 'images.edit.enable')),
            'CreateImageForm': lambda **kwargs: SimpleNamespace(**kwargs),
            'EditImageForm': lambda **kwargs: SimpleNamespace(**kwargs),
            'image_generations': self.create,
            'image_edits': self.edit,
            'add_or_update_system_message': lambda content, messages: messages + [{'role': 'system', 'content': content}],
            'HTTPException': type('HTTPException', (Exception,), {}),
            'log': SimpleNamespace(debug=lambda *args: None),
        }
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), 'exec'), self.namespace)
        self.handler = self.namespace['chat_image_generation_handler']
        self.extra = {'__metadata__': {'chat_id': 'local:1', 'message_id': 'm'}, '__event_emitter__': self.events}

    async def test_create_emits_saved_image(self):
        data = {'messages': [{'role': 'user', 'content': 'Draw a lighthouse'}]}
        await self.handler(None, data, self.extra, SimpleNamespace(id='user'))
        self.create.assert_awaited_once()
        self.assertEqual(self.create.await_args.kwargs['metadata']['message_id'], 'm')
        self.assertTrue(any(call.args[0].get('type') == 'files' for call in self.events.await_args_list))
        self.edit.assert_not_awaited()

    async def test_edit_uses_attached_image(self):
        data = {'messages': [{'role': 'user', 'content': 'Change the background', 'files': [
            {'type': 'image', 'url': '/api/v1/files/source/content'}
        ]}]}
        await self.handler(None, data, self.extra, SimpleNamespace(id='user'))
        self.assertEqual(self.edit.await_args.kwargs['form_data'].image, ['/api/v1/files/source/content'])
        self.create.assert_not_awaited()

    async def test_edit_without_source_asks_for_image(self):
        data = {'messages': [{'role': 'user', 'content': 'Edit this image'}]}
        result = await self.handler(None, data, self.extra, SimpleNamespace(id='user'))
        self.assertIn('attach or select', result['messages'][-1]['content'])
        self.edit.assert_not_awaited()
        self.create.assert_not_awaited()


if __name__ == '__main__':
    unittest.main()
