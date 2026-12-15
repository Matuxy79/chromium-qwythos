"""Large image SSE lines survive aiohttp streaming and chunk boundaries."""

import ast
import unittest
from pathlib import Path
from types import SimpleNamespace


source = Path(__file__).resolve().parents[1] / 'backend' / 'qwythos' / 'utils' / 'misc.py'
tree = ast.parse(source.read_text(encoding='utf-8'))
function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'stream_chunks_handler')
namespace = {'aiohttp': SimpleNamespace(StreamReader=object), 'CHAT_STREAM_RESPONSE_CHUNK_MAX_BUFFER_SIZE': None}
exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), 'exec'), namespace)


class Stream:
    async def iter_any(self):
        for chunk in (b'data: ', b'x' * 200_000, b'\n\ndata: [DONE]\n\n'):
            yield chunk


class LargeImageStreamTest(unittest.IsolatedAsyncioTestCase):
    async def test_large_event_is_complete_and_following_events_survive(self):
        lines = [line async for line in namespace['stream_chunks_handler'](Stream())]
        self.assertEqual(lines, [b'data: ' + b'x' * 200_000 + b'\n', b'\n', b'data: [DONE]\n', b'\n'])


if __name__ == '__main__':
    unittest.main()
