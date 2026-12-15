"""Provider output modalities describe native output, without overriding settings."""

import ast
import unittest
from pathlib import Path


source = Path(__file__).resolve().parents[1] / 'backend' / 'qwythos' / 'utils' / 'models.py'
tree = ast.parse(source.read_text(encoding='utf-8'))
function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'apply_output_modality_capabilities')
namespace = {}
exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), 'exec'), namespace)


class OutputModalitiesTest(unittest.TestCase):
    def test_provider_output_and_explicit_overrides(self):
        models = [
            {'id': 'seed', 'architecture': {'output_modalities': ['text']}},
            {'id': 'image', 'openai': {'architecture': {'output_modalities': ['text', 'image']}}},
            {'id': 'custom', 'info': {'base_model_id': 'image'}},
            {'id': 'override', 'architecture': {'output_modalities': ['text']},
             'info': {'meta': {'capabilities': {'image_generation': True}}}},
            {'id': 'unknown'},
        ]
        namespace['apply_output_modality_capabilities'](models)
        self.assertIs(models[0]['info']['meta']['capabilities']['image_generation'], False)
        self.assertIs(models[1]['info']['meta']['capabilities']['image_generation'], True)
        self.assertIs(models[2]['info']['meta']['capabilities']['image_generation'], True)
        self.assertIs(models[3]['info']['meta']['capabilities']['image_generation'], True)
        self.assertNotIn('info', models[4])


if __name__ == '__main__':
    unittest.main()
