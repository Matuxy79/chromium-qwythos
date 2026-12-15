import { describe, expect, it } from 'vitest';
import {
	DEFAULT_SEED_MODEL_ID,
	parseModelIdList,
	resolveModelId,
	resolveModelIds
} from './defaultModels';

describe('defaultModels resolution', () => {
	it('parses comma-separated model IDs with trimming', () => {
		expect(parseModelIdList(' bytedance-seed/seed-2-1-turbo , , gpt-4o ')).toEqual([
			'bytedance-seed/seed-2-1-turbo',
			'gpt-4o'
		]);
		expect(parseModelIdList('')).toEqual([]);
		expect(parseModelIdList(undefined)).toEqual([]);
	});

	it('matches exact, dot-separated, prefixed, tagged, and name variants for Seed 2.1 Turbo', () => {
		expect(
			resolveModelId(DEFAULT_SEED_MODEL_ID, [
				{ id: 'venice-uncensored', name: 'Venice: Uncensored' },
				{ id: 'bytedance-seed/seed-2-1-turbo', name: 'ByteDance Seed: Seed 2.1 Turbo' }
			])
		).toBe('bytedance-seed/seed-2-1-turbo');

		expect(
			resolveModelId(DEFAULT_SEED_MODEL_ID, [
				{ id: 'bytedance-seed/seed-2.1-turbo', name: 'ByteDance Seed: Seed 2.1 Turbo' }
			])
		).toBe('bytedance-seed/seed-2.1-turbo');

		expect(
			resolveModelId(DEFAULT_SEED_MODEL_ID, [
				{ id: 'openrouter.bytedance-seed/seed-2-1-turbo', name: 'ByteDance Seed: Seed 2.1 Turbo' }
			])
		).toBe('openrouter.bytedance-seed/seed-2-1-turbo');

		expect(
			resolveModelId(DEFAULT_SEED_MODEL_ID, [
				{ id: 'bytedance-seed/seed-2-1-turbo:free', name: 'ByteDance Seed: Seed 2.1 Turbo (free)' }
			])
		).toBe('bytedance-seed/seed-2-1-turbo:free');

		expect(
			resolveModelId(DEFAULT_SEED_MODEL_ID, [
				{ id: 'custom-seed-alias', name: 'ByteDance Seed: Seed 2.1 Turbo' }
			])
		).toBe('custom-seed-alias');
	});

	it('skips hidden models and deduplicates resolved lists', () => {
		const models = [
			{
				id: 'bytedance-seed/seed-2-1-turbo',
				name: 'Hidden Seed',
				info: { meta: { hidden: true } }
			},
			{ id: 'openrouter.bytedance-seed/seed-2-1-turbo', name: 'Visible Seed 2.1 Turbo' }
		];
		expect(
			resolveModelIds([DEFAULT_SEED_MODEL_ID, 'bytedance-seed/seed-2.1-turbo'], models)
		).toEqual(['openrouter.bytedance-seed/seed-2-1-turbo']);
	});
});
