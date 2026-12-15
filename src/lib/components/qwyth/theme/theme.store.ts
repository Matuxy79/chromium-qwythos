import { derived, writable, type Readable, type Writable } from 'svelte/store';
import { renderTier, type RenderTier } from '$lib/runtime/renderGovernor';

export type QwythProfilePreference = 'auto' | 'lite' | 'standard' | 'cinematic';
export type QwythResolvedProfile = 'lite' | 'standard' | 'cinematic';

export interface QwythThemeSettings {
	/** Multiplier 0..1.5 applied to border/surface ember glow */
	glowIntensity: number;
	/** Backdrop artwork opacity 0..0.75 */
	artworkOpacity: number;
	/** Use Ember & Midnight warm orange (#F59A36) for assistant prose in dark mode */
	warmResponseText: boolean;
	/** Show the persistent QwythDream release banner above chats */
	showReleaseBanner: boolean;
}

export const DEFAULT_QWYTH_THEME_SETTINGS: QwythThemeSettings = {
	glowIntensity: 1,
	artworkOpacity: 0.36,
	warmResponseText: true,
	showReleaseBanner: true
};

const PROFILE_STORAGE_KEY = 'qwyth.renderProfile';
const SETTINGS_STORAGE_KEY = 'qwyth.themeSettings';

const VALID_PREFERENCES: readonly QwythProfilePreference[] = [
	'auto',
	'lite',
	'standard',
	'cinematic'
];

export function resolveQwythProfile(
	preference: QwythProfilePreference,
	tier: RenderTier
): QwythResolvedProfile {
	if (preference !== 'auto') {
		return preference;
	}
	// Auto only ever steps *down*. Escalating to Cinematic on its own restyled
	// every surface mid-session (glow, artwork opacity) — visible as a flash —
	// and spent GPU on phones; Cinematic stays an explicit opt-in.
	if (tier === 'static') return 'lite';
	return 'standard';
}

function readStoredProfile(): QwythProfilePreference {
	if (typeof localStorage === 'undefined') return 'auto';
	try {
		const raw = localStorage.getItem(PROFILE_STORAGE_KEY);
		if (raw && (VALID_PREFERENCES as readonly string[]).includes(raw)) {
			return raw as QwythProfilePreference;
		}
	} catch {
		// Partitioned storage or SSR
	}
	return 'auto';
}

function readStoredSettings(): QwythThemeSettings {
	if (typeof localStorage === 'undefined') return { ...DEFAULT_QWYTH_THEME_SETTINGS };
	try {
		const raw = localStorage.getItem(SETTINGS_STORAGE_KEY);
		if (!raw) return { ...DEFAULT_QWYTH_THEME_SETTINGS };
		const parsed = JSON.parse(raw);
		if (parsed && typeof parsed === 'object') {
			return {
				glowIntensity:
					typeof parsed.glowIntensity === 'number'
						? Math.min(1.5, Math.max(0, parsed.glowIntensity))
						: DEFAULT_QWYTH_THEME_SETTINGS.glowIntensity,
				artworkOpacity:
					typeof parsed.artworkOpacity === 'number'
						? Math.min(0.75, Math.max(0, parsed.artworkOpacity))
						: DEFAULT_QWYTH_THEME_SETTINGS.artworkOpacity,
				warmResponseText:
					typeof parsed.warmResponseText === 'boolean'
						? parsed.warmResponseText
						: DEFAULT_QWYTH_THEME_SETTINGS.warmResponseText,
				showReleaseBanner:
					typeof parsed.showReleaseBanner === 'boolean'
						? parsed.showReleaseBanner
						: DEFAULT_QWYTH_THEME_SETTINGS.showReleaseBanner
			};
		}
	} catch {
		// Ignore malformed settings
	}
	return { ...DEFAULT_QWYTH_THEME_SETTINGS };
}

export const qwythProfilePreference: Writable<QwythProfilePreference> = writable(
	readStoredProfile()
);

export const qwythThemeSettings: Writable<QwythThemeSettings> = writable(readStoredSettings());

export const qwythProfile: Readable<QwythResolvedProfile> = derived(
	[qwythProfilePreference, renderTier],
	([$pref, $tier]) => resolveQwythProfile($pref, $tier)
);

export function setQwythProfilePreference(next: QwythProfilePreference): void {
	if (!(VALID_PREFERENCES as readonly string[]).includes(next)) return;
	qwythProfilePreference.set(next);
	if (typeof localStorage !== 'undefined') {
		try {
			localStorage.setItem(PROFILE_STORAGE_KEY, next);
		} catch {
			// Ignore storage failures
		}
	}
}

export function updateQwythThemeSettings(partial: Partial<QwythThemeSettings>): void {
	qwythThemeSettings.update((current) => {
		const updated: QwythThemeSettings = {
			glowIntensity:
				typeof partial.glowIntensity === 'number'
					? Math.min(1.5, Math.max(0, partial.glowIntensity))
					: current.glowIntensity,
			artworkOpacity:
				typeof partial.artworkOpacity === 'number'
					? Math.min(0.75, Math.max(0, partial.artworkOpacity))
					: current.artworkOpacity,
			warmResponseText:
				typeof partial.warmResponseText === 'boolean'
					? partial.warmResponseText
					: current.warmResponseText,
			showReleaseBanner:
				typeof partial.showReleaseBanner === 'boolean'
					? partial.showReleaseBanner
					: current.showReleaseBanner
		};
		if (typeof localStorage !== 'undefined') {
			try {
				localStorage.setItem(SETTINGS_STORAGE_KEY, JSON.stringify(updated));
			} catch {
				// Ignore storage failures
			}
		}
		return updated;
	});
}

export function resetQwythThemeSettings(): void {
	setQwythProfilePreference('auto');
	updateQwythThemeSettings(DEFAULT_QWYTH_THEME_SETTINGS);
}
