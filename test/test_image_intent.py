"""Conservative image intent routing for models without tool calling."""

import ast
import re
import unittest
from pathlib import Path


source = Path(__file__).resolve().parents[1] / 'backend' / 'qwythos' / 'utils' / 'middleware.py'
tree = ast.parse(source.read_text(encoding='utf-8'))
function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'is_explicit_image_intent')
namespace = {'re': re}
exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), 'exec'), namespace)
is_explicit_image_intent = namespace['is_explicit_image_intent']


class ImageIntentTest(unittest.TestCase):
    def test_clear_image_requests(self):
        for prompt in ('Draw a lighthouse', 'Please generate an image of a cat', 'Edit this photo'):
            with self.subTest(prompt=prompt):
                self.assertTrue(is_explicit_image_intent(prompt))

    def test_conversation_and_code_requests_do_not_generate(self):
        for prompt in ('Explain image generation', 'Write code to create an image', 'Make a menu', 'Draw a conclusion', ''):
            with self.subTest(prompt=prompt):
                self.assertFalse(is_explicit_image_intent(prompt))


if __name__ == '__main__':
    unittest.main()
