<script lang="ts">
	import type { QwythSurfaceState } from '../runtime/runtime.store';

	export let variant: 'assistant' | 'user' | 'composer' | 'banner' | 'followup' = 'assistant';
	export let state: QwythSurfaceState = 'idle';
	export let art: 'midnight' | 'ember' | 'composer' | 'none' = 'midnight';

	$: showOrbits = variant === 'assistant' || variant === 'banner';
	$: showParticles = variant === 'assistant' || variant === 'banner' || variant === 'composer';
</script>

<div class="qwyth-surface__backdrop" aria-hidden="true">
	{#if art !== 'none'}
		<div class="qwyth-surface__art qwyth-surface__art--{art}"></div>
	{/if}

	{#if showOrbits}
		<svg
			class="qwyth-surface__orbits"
			viewBox="0 0 800 320"
			preserveAspectRatio="xMaxYMid slice"
			fill="none"
		>
			<!-- Subtle celestial orbital arcs concentrated away from left text column -->
			<ellipse
				cx="690"
				cy="110"
				rx="230"
				ry="118"
				transform="rotate(-14 690 110)"
				stroke="var(--qwyth-heading, #ffc16b)"
				stroke-opacity="0.35"
				stroke-width="0.9"
				stroke-dasharray="4 6"
			/>
			<ellipse
				cx="710"
				cy="126"
				rx="156"
				ry="74"
				transform="rotate(9 710 126)"
				stroke="var(--qwyth-ember, #ff6500)"
				stroke-opacity="0.32"
				stroke-width="0.8"
			/>
			<!-- 4-point celestial star glints -->
			<path
				d="M542 46 L544 52 L550 54 L544 56 L542 62 L540 56 L534 54 L540 52 Z"
				fill="var(--qwyth-heading, #ffc16b)"
				fill-opacity="0.65"
			/>
			<path
				d="M622 24 L623.5 28 L627.5 29.5 L623.5 31 L622 35 L620.5 31 L616.5 29.5 L620.5 28 Z"
				fill="var(--qwyth-heading, #ffc16b)"
				fill-opacity="0.55"
			/>
			<circle cx="485" cy="76" r="1.4" fill="var(--qwyth-heading, #ffc16b)" fill-opacity="0.5" />
			<circle cx="745" cy="48" r="1.6" fill="var(--qwyth-ember-hot, #ff7b1a)" fill-opacity="0.6" />
		</svg>
	{/if}

	{#if showParticles}
		<div class="qwyth-surface__particles"></div>
	{/if}

	{#if state === 'imagen'}
		<div class="qwyth-surface__nebula"></div>
	{/if}
</div>

<!-- Contrast gradient overlay (z-index: 10) guarantees crisp readability over illustrated backdrops -->
<div class="qwyth-surface__veil" aria-hidden="true"></div>
