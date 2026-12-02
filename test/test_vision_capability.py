"""Tests for the vision gate: provider-declared input modalities and image stripping.

The functions are extracted from the source with ast, so the tests run without booting
the FastAPI app, the same way test_tool_auto_mode.py works.
"""

import ast
import base64
import re
import time
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / 'backend' / 'qwythos'
VENICE_ID = 'cognitivecomputations/dolphin-mistral-24b-venice-edition'


def load_names(path: Path, names: set[str], namespace: dict | None = None) -> dict:
    """Execute the top-level functions and simple assignments named in `names` from `path`."""
    tree = ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
    nodes = []
    found = set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            nodes.append(node)
            found.add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name) and target.id in names:
                    nodes.append(node)
                    found.add(target.id)
    missing = names - found
    if missing:
        raise AssertionError(f'{sorted(missing)} not found in {path}')
    namespace = {} if namespace is None else namespace
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), namespace)
    return namespace


_models = load_names(
    BACKEND / 'utils' / 'models.py',
    {
        'get_declared_input_modalities',
        'model_supports_vision',
        'apply_input_modality_capabilities',
        'IMAGE_REFUSAL_MESSAGE',
        'IMAGE_REFUSAL_TTL_SECONDS',
        '_image_refusals',
        'is_image_refusal',
        'mark_images_refused',
        'images_refused',
    },
    namespace={'time': time},
)
_misc = load_names(BACKEND / 'utils' / 'misc.py', {'strip_image_parts'})

get_declared_input_modalities = _models['get_declared_input_modalities']
model_supports_vision = _models['model_supports_vision']
apply_input_modality_capabilities = _models['apply_input_modality_capabilities']
is_image_refusal = _models['is_image_refusal']
mark_images_refused = _models['mark_images_refused']
images_refused = _models['images_refused']
image_refusals = _models['_image_refusals']
strip_image_parts = _misc['strip_image_parts']
perception = load_names(
    BACKEND / 'utils' / 'perception.py',
    {
        '_is_image_part',
        'image_url_of',
        'parse_data_url',
        '_truncate',
        'parse_description',
        'render_attachment',
        '_IMAGE_TYPES',
        '_OCR_TAG',
        '_SUMMARY_TAG',
        'OCR_MAX_CHARS',
        'SUMMARY_MAX_CHARS',
    },
    namespace={'re': re, 'base64': base64},
)


def venice_entry(**extra):
    return {
        'id': VENICE_ID,
        'name': 'Venice: Uncensored',
        'architecture': {'input_modalities': ['text'], 'output_modalities': ['text']},
        **extra,
    }


def vision_entry(**extra):
    return {
        'id': 'openai/gpt-4o',
        'name': 'GPT-4o',
        'architecture': {'input_modalities': ['text', 'image'], 'output_modalities': ['text']},
        **extra,
    }


def capabilities_of(model):
    return model['info']['meta']['capabilities']


class TestDeclaredInputModalities(unittest.TestCase):
    def test_reads_top_level_architecture(self):
        self.assertEqual(get_declared_input_modalities(venice_entry()), ['text'])

    def test_reads_catalog_entry_kept_under_openai(self):
        self.assertEqual(get_declared_input_modalities({'id': 'x', 'openai': venice_entry()}), ['text'])

    def test_unknown_without_architecture(self):
        self.assertIsNone(get_declared_input_modalities({'id': 'ollama-model:latest'}))

    def test_empty_list_counts_as_unknown(self):
        self.assertIsNone(get_declared_input_modalities({'id': 'x', 'architecture': {'input_modalities': []}}))


class TestModelSupportsVision(unittest.TestCase):
    def test_missing_setting_counts_as_supported(self):
        self.assertTrue(model_supports_vision({'id': 'x'}))

    def test_explicit_false_is_unsupported(self):
        self.assertFalse(model_supports_vision({'id': 'x', 'info': {'meta': {'capabilities': {'vision': False}}}}))

    def test_explicit_true_is_supported(self):
        self.assertTrue(model_supports_vision({'id': 'x', 'info': {'meta': {'capabilities': {'vision': True}}}}))

    def test_missing_model_is_supported(self):
        self.assertTrue(model_supports_vision(None))


class TestApplyInputModalityCapabilities(unittest.TestCase):
    def test_text_only_declaration_overrides_saved_true(self):
        model = venice_entry(info={'meta': {'capabilities': {'vision': True, 'web_search': True}}})
        apply_input_modality_capabilities([model])
        self.assertFalse(model_supports_vision(model))
        self.assertIs(capabilities_of(model)['vision'], False)
        self.assertIs(capabilities_of(model)['web_search'], True)

    def test_text_only_declaration_without_settings(self):
        model = venice_entry()
        apply_input_modality_capabilities([model])
        self.assertIs(capabilities_of(model)['vision'], False)

    def test_image_model_keeps_explicit_off(self):
        model = vision_entry(info={'meta': {'capabilities': {'vision': False}}})
        apply_input_modality_capabilities([model])
        self.assertFalse(model_supports_vision(model))

    def test_image_model_is_not_touched(self):
        model = vision_entry()
        apply_input_modality_capabilities([model])
        self.assertNotIn('info', model)
        self.assertTrue(model_supports_vision(model))

    def test_model_without_declaration_is_not_touched(self):
        model = {'id': 'ollama-model:latest'}
        apply_input_modality_capabilities([model])
        self.assertEqual(model, {'id': 'ollama-model:latest'})

    def test_custom_model_inherits_base_declaration(self):
        base = venice_entry()
        custom = {
            'id': 'venice-uncensored',
            'name': 'Venice: Uncensored',
            'info': {'base_model_id': VENICE_ID, 'meta': {'capabilities': {'vision': True}}},
        }
        apply_input_modality_capabilities([base, custom])
        self.assertFalse(model_supports_vision(custom))


class TestStripImageParts(unittest.TestCase):
    def test_removes_image_and_keeps_text(self):
        messages = [
            {
                'role': 'user',
                'content': [
                    {'type': 'text', 'text': 'Whats hv?'},
                    {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,AAAA'}},
                ],
            }
        ]
        cleaned, removed = strip_image_parts(messages, 'Venice: Uncensored')
        self.assertEqual(removed, 1)
        self.assertEqual(
            cleaned[0]['content'],
            [
                {'type': 'text', 'text': 'Whats hv?'},
                {'type': 'text', 'text': '[1 image omitted: Venice: Uncensored cannot read images.]'},
            ],
        )
        # The caller's messages are left untouched.
        self.assertEqual(messages[0]['content'][1]['type'], 'image_url')

    def test_counts_several_images(self):
        messages = [
            {
                'role': 'user',
                'content': [
                    {'type': 'image_url', 'image_url': {'url': 'a'}},
                    {'type': 'image_url', 'image_url': {'url': 'b'}},
                ],
            }
        ]
        cleaned, removed = strip_image_parts(messages, 'Venice: Uncensored')
        self.assertEqual(removed, 2)
        self.assertEqual(
            cleaned[0]['content'],
            [{'type': 'text', 'text': '[2 images omitted: Venice: Uncensored cannot read images.]'}],
        )

    def test_plain_messages_pass_through(self):
        messages = [{'role': 'user', 'content': 'hello'}, {'role': 'assistant', 'content': 'hi'}]
        cleaned, removed = strip_image_parts(messages, 'Venice: Uncensored')
        self.assertEqual(removed, 0)
        self.assertEqual(cleaned, messages)

    def test_responses_style_input_image_is_removed(self):
        messages = [{'role': 'user', 'content': [{'type': 'input_image', 'image_url': 'data:image/png;base64,AAAA'}]}]
        cleaned, removed = strip_image_parts(messages, 'Venice: Uncensored')
        self.assertEqual(removed, 1)
        self.assertEqual(cleaned[0]['content'][0]['type'], 'text')


class TestImageRefusalMemory(unittest.TestCase):
    def setUp(self):
        image_refusals.clear()

    def test_recognises_the_openrouter_refusal(self):
        self.assertTrue(is_image_refusal('{"error": {"message": "No endpoints found that support image input"}}'))
        self.assertTrue(is_image_refusal('No Endpoints Found That Support Image Input'))

    def test_other_errors_are_not_refusals(self):
        self.assertFalse(is_image_refusal('No endpoints found that support tool use'))
        self.assertFalse(is_image_refusal(''))
        self.assertFalse(is_image_refusal(None))

    def test_refusal_holds_for_the_ttl_then_expires(self):
        ttl = _models['IMAGE_REFUSAL_TTL_SECONDS']
        mark_images_refused(VENICE_ID, now=1000.0)
        self.assertTrue(images_refused(VENICE_ID, now=1000.0 + ttl - 1))
        self.assertFalse(images_refused(VENICE_ID, now=1000.0 + ttl))
        self.assertNotIn(VENICE_ID, image_refusals)

    def test_refusal_is_per_model(self):
        mark_images_refused(VENICE_ID, now=1000.0)
        self.assertFalse(images_refused('openai/gpt-4o', now=1001.0))


class TestPerceptionHelpers(unittest.TestCase):
    def test_parses_a_base64_image_data_url(self):
        mime, data = perception['parse_data_url']('data:image/png;base64,aGVsbG8=')
        self.assertEqual(mime, 'image/png')
        self.assertEqual(data, b'hello')

    def test_rejects_urls_that_are_not_base64_images(self):
        self.assertIsNone(perception['parse_data_url']('https://example.com/a.png'))
        self.assertIsNone(perception['parse_data_url']('data:text/plain;base64,aGVsbG8='))
        self.assertIsNone(perception['parse_data_url']('data:image/png,not-base64'))

    def test_reads_both_image_part_shapes(self):
        image_url_of = perception['image_url_of']
        url = 'data:image/png;base64,AA=='
        self.assertEqual(image_url_of({'type': 'image_url', 'image_url': {'url': url}}), url)
        self.assertEqual(image_url_of({'type': 'input_image', 'image_url': url}), url)
        self.assertIsNone(image_url_of({'type': 'text', 'text': 'hi'}))

    def test_parses_both_sections(self):
        text = '<ocr>HV 7.00 kV</ocr>\n<visual_summary>A micrograph with a data bar.</visual_summary>'
        self.assertEqual(
            perception['parse_description'](text),
            {'ocr': 'HV 7.00 kV', 'visual_summary': 'A micrograph with a data bar.'},
        )

    def test_none_marker_and_missing_sections_are_filled(self):
        parsed = perception['parse_description']('<ocr>(none)</ocr><visual_summary>A blank sheet.</visual_summary>')
        self.assertEqual(parsed['ocr'], '(no text visible)')
        self.assertEqual(perception['parse_description']('<ocr>Label</ocr>')['visual_summary'], '(no summary)')

    def test_refusals_and_free_text_are_not_descriptions(self):
        self.assertIsNone(perception['parse_description']("I can't help with that request."))
        self.assertIsNone(perception['parse_description'](None))

    def test_long_ocr_is_truncated(self):
        parsed = perception['parse_description']('<ocr>' + 'x' * 7000 + '</ocr>')
        self.assertTrue(parsed['ocr'].endswith('…[truncated]'))
        self.assertLessEqual(len(parsed['ocr']), perception['OCR_MAX_CHARS'] + len(' …[truncated]'))

    def test_rendered_attachment_says_what_it_is(self):
        text = perception['render_attachment'](
            'img_1', 'image/png', {'ocr': 'HV 7.00 kV', 'visual_summary': 'A screen.'}
        )
        self.assertTrue(
            text.startswith('[attachment img_1 · image/png · machine-generated description, may contain errors]')
        )
        self.assertIn('<ocr>\nHV 7.00 kV\n</ocr>', text)
        self.assertIn('<visual_summary>\nA screen.\n</visual_summary>', text)


class TestVeniceSeed(unittest.TestCase):
    def test_openrouter_id_is_seeded_with_vision_off(self):
        tree = ast.parse((BACKEND / 'config.py').read_text(encoding='utf-8'))
        seed = None
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == 'DEFAULT_MODEL_METADATA' for target in node.targets
            ):
                seed = node.value
        self.assertIsInstance(seed, ast.Dict)
        entries = {key.value: value for key, value in zip(seed.keys, seed.values) if isinstance(key, ast.Constant)}
        self.assertEqual(ast.literal_eval(entries[VENICE_ID]), {'capabilities': {'vision': False}})
        self.assertIs(ast.literal_eval(entries['venice-uncensored'])['capabilities']['vision'], False)


if __name__ == '__main__':
    unittest.main()
