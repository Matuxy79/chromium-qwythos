"""One-time upgrades for the default chat model and image service."""

import ast
import os
import unittest
from pathlib import Path
from unittest.mock import patch


source = Path(__file__).resolve().parents[1] / 'backend' / 'qwythos' / 'config.py'
tree = ast.parse(source.read_text(encoding='utf-8'))
needed = (
    '_is_legacy_venice_model_id',
    '_is_legacy_venice_or_empty',
    '_migrate_legacy_venice_user_and_folder_defaults',
    'sync_baseline_defaults',
)
nodes = [
    next(n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)
    for name in needed
]
SEED = 'bytedance-seed/seed-2-1-turbo'
IMAGE = 'bytedance-seed/seedream-5-5'


class MemoryConfig:
    def __init__(self, values):
        self.values = values

    async def get(self, key):
        return self.values.get(key)

    async def get_many(self, *keys):
        return {key: self.values[key] for key in keys if key in self.values}

    async def upsert(self, updates):
        self.values.update(updates)


class BaselineDefaultsTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.values = {
            'ui.default_models': 'venice-uncensored',
            'ui.default_pinned_models': 'venice-uncensored',
            'image_generation.enable': False,
            'image_generation.engine': 'openai',
            'image_generation.model': '',
            'image_generation.openai.api_base_url': '',
            'image_generation.openai.api_key': '',
            'images.edit.enable': False,
            'images.edit.engine': 'openai',
            'images.edit.model': '',
            'images.edit.openai.api_base_url': '',
            'images.edit.openai.api_key': '',
            'user.permissions': {'features': {'image_generation': False, 'web_search': False}},
        }
        self.config = MemoryConfig(self.values)
        self.migrated_calls = []

        async def fake_migrate(target_model, target_pinned):
            self.migrated_calls.append((target_model, target_pinned))

        namespace = {
            'os': os, 'Config': self.config, 'DEFAULT_MODELS': SEED,
            'DEFAULT_PINNED_MODELS': SEED, 'IMAGE_GENERATION_ENGINE': 'openrouter',
            'IMAGE_GENERATION_MODEL': IMAGE, 'IMAGE_EDIT_ENGINE': 'openrouter',
            'IMAGE_EDIT_MODEL': IMAGE,
        }
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), 'exec'), namespace)
        namespace['_migrate_legacy_venice_user_and_folder_defaults'] = fake_migrate
        self.namespace = namespace
        self.sync = namespace['sync_baseline_defaults']

    async def test_old_defaults_upgrade_and_keep_other_permissions(self):
        await self.sync()
        self.assertEqual(self.values['ui.default_models'], SEED)
        self.assertEqual(self.values['ui.default_pinned_models'], SEED)
        self.assertEqual(self.values['image_generation.model'], IMAGE)
        self.assertEqual(self.values['image_generation.engine'], 'openrouter')
        self.assertIs(self.values['image_generation.enable'], True)
        self.assertEqual(self.values['images.edit.model'], IMAGE)
        self.assertEqual(self.values['images.edit.engine'], 'openrouter')
        self.assertIs(self.values['images.edit.enable'], True)
        self.assertEqual(self.values['user.permissions']['features'], {'image_generation': True, 'web_search': False})

    async def test_later_admin_changes_persist(self):
        await self.sync()
        self.values.update({
            'ui.default_models': 'venice-uncensored',
            'image_generation.enable': False,
            'images.edit.enable': False,
        })
        await self.sync()
        self.assertEqual(self.values['ui.default_models'], 'venice-uncensored')
        self.assertIs(self.values['image_generation.enable'], False)
        self.assertIs(self.values['images.edit.enable'], False)

    async def test_custom_model_and_image_config_are_preserved(self):
        self.values.update({
            'ui.default_models': 'custom/model',
            'image_generation.engine': 'gemini',
            'images.edit.engine': 'gemini',
        })
        await self.sync()
        self.assertEqual(self.values['ui.default_models'], 'custom/model')
        self.assertEqual(self.values['image_generation.engine'], 'gemini')
        self.assertIs(self.values['image_generation.enable'], False)
        self.assertEqual(self.values['images.edit.engine'], 'gemini')
        self.assertIs(self.values['images.edit.enable'], False)

    async def test_explicit_environment_takes_precedence(self):
        with patch.dict(
            os.environ,
            {
                'DEFAULT_MODELS': 'custom/model',
                'ENABLE_IMAGE_GENERATION': 'false',
                'ENABLE_IMAGE_EDIT': 'false',
            },
        ):
            await self.sync()
        self.assertEqual(self.values['ui.default_models'], 'custom/model')
        self.assertIs(self.values['image_generation.enable'], False)
        self.assertIs(self.values['images.edit.enable'], False)

    async def test_environment_is_honored_after_the_one_time_upgrade(self):
        await self.sync()
        with patch.dict(os.environ, {'DEFAULT_MODELS': 'custom/model', 'IMAGE_EDIT_MODEL': 'custom/edit'}):
            await self.sync()
        self.assertEqual(self.values['ui.default_models'], 'custom/model')
        self.assertEqual(self.values['images.edit.model'], 'custom/edit')

    async def test_nonempty_image_credentials_are_not_replaced(self):
        self.values['image_generation.openai.api_key'] = 'configured'
        self.values['images.edit.openai.api_key'] = 'configured'
        await self.sync()
        self.assertEqual(self.values['image_generation.engine'], 'openai')
        self.assertIs(self.values['image_generation.enable'], False)
        self.assertEqual(self.values['images.edit.engine'], 'openai')
        self.assertIs(self.values['images.edit.enable'], False)

    async def test_placeholder_openai_base_url_with_empty_key_still_upgrades(self):
        self.values['image_generation.openai.api_base_url'] = 'https://api.openai.com/v1/'
        self.values['images.edit.openai.api_base_url'] = 'https://api.openai.com/v1'
        await self.sync()
        self.assertEqual(self.values['image_generation.engine'], 'openrouter')
        self.assertIs(self.values['image_generation.enable'], True)
        self.assertEqual(self.values['images.edit.engine'], 'openrouter')
        self.assertIs(self.values['images.edit.enable'], True)

    async def test_guest_cannot_receive_image_tools_even_if_requested(self):
        tools_source = source.parent / 'utils' / 'tools.py'
        tools_tree = ast.parse(tools_source.read_text(encoding='utf-8'))
        builtin_tools = next(
            n for n in tools_tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == 'get_builtin_tools'
        )
        namespace = {'Request': object}
        exec(compile(ast.Module(body=[builtin_tools], type_ignores=[]), str(tools_source), 'exec'), namespace)
        tools = await namespace['get_builtin_tools'](
            None, {'__user__': {'role': 'guest'}}, {'image_generation': True}, {}
        )
        self.assertEqual(tools, {})

    def test_guest_app_config_receives_default_models_without_authenticated_tools(self):
        main_source = (source.parent / 'main.py').read_text(encoding='utf-8')
        self.assertIn("if user is None and config.get('guest.enable', ENABLE_GUEST)", main_source)

    async def test_openrouter_venice_id_and_empty_defaults_upgrade_even_after_image_marker(self):
        self.values.update({
            'ui.seed_image_baseline_applied': True,
            'ui.default_models': 'cognitivecomputations/dolphin-mistral-24b-venice-edition:free',
            'ui.default_pinned_models': '',
        })
        await self.sync()
        self.assertEqual(self.values['ui.default_models'], SEED)
        self.assertEqual(self.values['ui.default_pinned_models'], SEED)
        self.assertEqual(self.migrated_calls, [(SEED, SEED)])
        # Second startup does not re-run migration or override a later admin choice
        self.values['ui.default_models'] = 'cognitivecomputations/dolphin-mistral-24b-venice-edition'
        await self.sync()
        self.assertEqual(self.values['ui.default_models'], 'cognitivecomputations/dolphin-mistral-24b-venice-edition')
        self.assertEqual(len(self.migrated_calls), 1)

    def test_legacy_venice_matcher(self):
        is_venice = self.namespace['_is_legacy_venice_model_id']
        self.assertTrue(is_venice('venice-uncensored'))
        self.assertTrue(is_venice('cognitivecomputations/dolphin-mistral-24b-venice-edition'))
        self.assertTrue(is_venice('cognitivecomputations/dolphin-mistral-24b-venice-edition:free'))
        self.assertTrue(is_venice('openrouter.cognitivecomputations/dolphin-mistral-24b-venice-edition'))
        self.assertFalse(is_venice('bytedance-seed/seed-2-1-turbo'))
        self.assertFalse(is_venice('anthropic/claude-sonnet-4'))


if __name__ == '__main__':
    unittest.main()
