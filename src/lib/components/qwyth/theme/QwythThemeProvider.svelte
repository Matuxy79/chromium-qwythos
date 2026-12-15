<script lang="ts">
	import { onDestroy } from 'svelte';
	import { qwythProfile, qwythThemeSettings } from './theme.store';

	$: if (typeof document !== 'undefined') {
		const root = document.documentElement;
		root.setAttribute('data-qwyth-profile', $qwythProfile);
		root.setAttribute('data-qwyth-warm-text', String($qwythThemeSettings.warmResponseText));

		const profileGlowMultiplier =
			$qwythProfile === 'lite' ? 0.4 : $qwythProfile === 'cinematic' ? 1.3 : 1;
		const profileArtMultiplier =
			$qwythProfile === 'lite' ? 0.55 : $qwythProfile === 'cinematic' ? 1.25 : 1;

		root.style.setProperty(
			'--qwyth-glow-scale',
			String(Number(($qwythThemeSettings.glowIntensity * profileGlowMultiplier).toFixed(2)))
		);
		root.style.setProperty(
			'--qwyth-backdrop-opacity',
			String(
				Number(
					Math.min(0.75, $qwythThemeSettings.artworkOpacity * profileArtMultiplier).toFixed(2)
				)
			)
		);
	}

	onDestroy(() => {
		if (typeof document !== 'undefined') {
			document.documentElement.removeAttribute('data-qwyth-profile');
			document.documentElement.removeAttribute('data-qwyth-warm-text');
		}
	});
</script>
