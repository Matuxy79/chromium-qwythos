<script lang="ts">
	import type { QwythSurfaceState } from './runtime.store';

	export let state: QwythSurfaceState = 'idle';

	const labels: Partial<Record<QwythSurfaceState, string>> = {
		streaming: 'Streaming',
		reasoning: 'Reasoning',
		imagen: 'Imagen',
		executing: 'Executing',
		error: 'Error'
	};

	$: badgeLabel = labels[state] ?? '';
</script>

{#if badgeLabel}
	<span
		class="inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider select-none {state ===
		'error'
			? 'border-red-500/60 bg-red-500/15 text-red-300'
			: 'border-orange-500/50 bg-orange-500/15 text-amber-200'}"
	>
		<span
			class="size-1.5 rounded-full {state === 'error'
				? 'bg-red-400'
				: 'bg-amber-300 animate-pulse'}"
			aria-hidden="true"
		></span>
		{badgeLabel}
	</span>
{/if}
