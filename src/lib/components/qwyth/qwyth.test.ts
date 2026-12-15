import { describe, expect, it } from 'vitest';
import { get } from 'svelte/store';
import {
	resolveQwythProfile,
	setQwythProfilePreference,
	qwythProfilePreference,
	updateQwythThemeSettings,
	resetQwythThemeSettings,
	qwythThemeSettings,
	DEFAULT_QWYTH_THEME_SETTINGS
} from './theme/theme.store';
import {
	deriveMessageSurfaceState,
	deriveComposerSurfaceState,
	classifyFollowUpIcon
} from './runtime/runtime.store';

describe('QwythDream rendering profile resolution', () => {
	it('maps renderGovernor tiers in auto mode and never escalates to cinematic', () => {
		expect(resolveQwythProfile('auto', 'static')).toBe('lite');
		expect(resolveQwythProfile('auto', 'light')).toBe('standard');
		expect(resolveQwythProfile('auto', 'full')).toBe('standard');
	});

	it('respects explicit user profile overrides regardless of renderTier', () => {
		expect(resolveQwythProfile('lite', 'full')).toBe('lite');
		expect(resolveQwythProfile('standard', 'static')).toBe('standard');
		expect(resolveQwythProfile('cinematic', 'static')).toBe('cinematic');
	});

	it('clamps theme intensity settings and resets cleanly', () => {
		setQwythProfilePreference('cinematic');
		expect(get(qwythProfilePreference)).toBe('cinematic');

		updateQwythThemeSettings({
			glowIntensity: 99,
			artworkOpacity: -1,
			warmResponseText: false,
			showReleaseBanner: false
		});
		expect(get(qwythThemeSettings)).toEqual({
			glowIntensity: 1.5,
			artworkOpacity: 0,
			warmResponseText: false,
			showReleaseBanner: false
		});

		resetQwythThemeSettings();
		expect(get(qwythProfilePreference)).toBe('auto');
		expect(get(qwythThemeSettings)).toEqual(DEFAULT_QWYTH_THEME_SETTINGS);
	});
});

describe('QwythDream runtime state derivation', () => {
	it('derives idle, streaming, reasoning, imagen, executing, and error states from messages', () => {
		expect(deriveMessageSurfaceState(null)).toBe('idle');
		expect(deriveMessageSurfaceState({ done: true })).toBe('idle');
		expect(deriveMessageSurfaceState({ done: false })).toBe('streaming');
		expect(deriveMessageSurfaceState({ done: false, error: { content: 'boom' } })).toBe('error');
		expect(
			deriveMessageSurfaceState({
				done: false,
				statusHistory: [{ action: 'web_search', description: 'Searching web', done: false }]
			})
		).toBe('reasoning');
		expect(
			deriveMessageSurfaceState({
				done: false,
				statusHistory: [{ action: 'image_generation', description: 'Creating image', done: false }]
			})
		).toBe('imagen');
		expect(
			deriveMessageSurfaceState({
				done: false,
				code_executions: [{ result: null }]
			})
		).toBe('executing');
		expect(
			deriveMessageSurfaceState({
				done: true,
				statusHistory: [{ action: 'image_generation', description: 'Creating image', done: true }]
			})
		).toBe('idle');
	});

	it('derives composer illumination state from real composer/runtime flags', () => {
		expect(deriveComposerSurfaceState({})).toBe('idle');
		expect(deriveComposerSurfaceState({ focused: true })).toBe('focused');
		expect(deriveComposerSurfaceState({ imageGenerationEnabled: true })).toBe('imagen');
		expect(deriveComposerSurfaceState({ generating: true })).toBe('streaming');
		expect(deriveComposerSurfaceState({ generating: true, codeInterpreterEnabled: true })).toBe(
			'executing'
		);
		expect(deriveComposerSurfaceState({ generating: true, imageGenerationEnabled: true })).toBe(
			'imagen'
		);
	});

	it('classifies follow-up prompts into contextual icon kinds', () => {
		expect(classifyFollowUpIcon('Can you add background music and sound effects?')).toBe('music');
		expect(classifyFollowUpIcon('Generate a matching background illustration')).toBe('image');
		expect(classifyFollowUpIcon('Implement this as a Svelte component')).toBe('code');
		expect(classifyFollowUpIcon('Can you modify this menu to be responsive for mobile devices?')).toBe(
			'layout'
		);
		expect(classifyFollowUpIcon('Can you add a medieval-style custom cursor?')).toBe('cursor');
		expect(classifyFollowUpIcon('Optimise the interface for low-power devices')).toBe('spark');
		expect(classifyFollowUpIcon('How does this work?')).toBe('question');
	});
});
