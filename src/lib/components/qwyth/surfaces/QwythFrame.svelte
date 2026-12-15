<script lang="ts">
	import QwythCorner from './QwythCorner.svelte';
	import type { QwythSurfaceState } from '../runtime/runtime.store';

	export let variant: 'assistant' | 'user' | 'composer' | 'banner' | 'followup' = 'assistant';
	export let state: QwythSurfaceState = 'idle';
	export let ornaments = true;
	export let sideAnchors = true;

	$: cornerSize = variant === 'followup' ? 18 : variant === 'user' ? 20 : 28;
	$: subtleCorners = variant === 'user' || variant === 'followup';
	$: showSideDiamonds = sideAnchors && (variant === 'assistant' || variant === 'banner' || variant === 'composer');
	$: showTopSweep = state === 'streaming' || state === 'reasoning';
	$: showBottomSweep = state === 'executing' || state === 'streaming';
</script>

<div class="qwyth-surface__ornament" aria-hidden="true">
	{#if ornaments}
		<QwythCorner position="tl" size={cornerSize} subtle={subtleCorners} />
		<QwythCorner position="tr" size={cornerSize} subtle={subtleCorners} />
		<QwythCorner position="bl" size={cornerSize} subtle={subtleCorners} />
		<QwythCorner position="br" size={cornerSize} subtle={subtleCorners} />
	{/if}

	{#if showSideDiamonds}
		<!-- Illuminated mid-height diamond anchors along vertical borders (Spec §4) -->
		<svg
			width="10"
			height="16"
			viewBox="0 0 10 16"
			fill="none"
			class="qwyth-side-anchor pointer-events-none absolute top-1/2 -left-[1px] -translate-y-1/2 opacity-85"
		>
			<path
				d="M1 8 L5 3 L9 8 L5 13 Z"
				fill="var(--qwyth-midnight, #0d132a)"
				stroke="var(--qwyth-heading, #ffc16b)"
				stroke-width="1.2"
			/>
			<circle cx="5" cy="8" r="1.4" fill="var(--qwyth-ember, #ff6500)" />
		</svg>

		<svg
			width="10"
			height="16"
			viewBox="0 0 10 16"
			fill="none"
			class="qwyth-side-anchor pointer-events-none absolute top-1/2 -right-[1px] -translate-y-1/2 opacity-85"
		>
			<path
				d="M1 8 L5 3 L9 8 L5 13 Z"
				fill="var(--qwyth-midnight, #0d132a)"
				stroke="var(--qwyth-heading, #ffc16b)"
				stroke-width="1.2"
			/>
			<circle cx="5" cy="8" r="1.4" fill="var(--qwyth-ember, #ff6500)" />
		</svg>
	{/if}

	{#if showTopSweep}
		<div class="qwyth-surface__sweep qwyth-surface__sweep--top"></div>
	{/if}

	{#if showBottomSweep}
		<div class="qwyth-surface__sweep qwyth-surface__sweep--bottom"></div>
	{/if}
</div>
