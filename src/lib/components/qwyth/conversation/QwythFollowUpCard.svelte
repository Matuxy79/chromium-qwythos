<script lang="ts">
	import { classifyFollowUpIcon } from '../runtime/runtime.store';

	export let text = '';
	export let ariaLabel = '';
	export let onClick: () => void = () => {};

	$: iconKind = classifyFollowUpIcon(text);
</script>

<button
	type="button"
	class="qwyth-surface qwyth-followup-card group flex w-full items-center gap-2.5 px-3 py-2.5 text-left transition-colors cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-amber-300"
	data-variant="followup"
	data-state="idle"
	aria-label={ariaLabel || text}
	on:click={onClick}
>
	<span
		class="flex size-6 shrink-0 items-center justify-center rounded-md border border-orange-500/30 bg-orange-500/10 text-amber-300 group-hover:border-orange-400/70 group-hover:text-amber-200 transition-colors qwyth-followup-icon"
		aria-hidden="true"
	>
		{#if iconKind === 'music'}
			<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" class="size-3.5">
				<path d="M9 18V5l12-2v13" stroke-linecap="round" stroke-linejoin="round" />
				<circle cx="6" cy="18" r="3" />
				<circle cx="18" cy="16" r="3" />
			</svg>
		{:else if iconKind === 'image'}
			<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" class="size-3.5">
				<rect x="3" y="4" width="18" height="16" rx="2" />
				<circle cx="8.5" cy="9.5" r="1.5" />
				<path d="m21 15-4.5-4.5-6.5 6.5" stroke-linecap="round" stroke-linejoin="round" />
			</svg>
		{:else if iconKind === 'code'}
			<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" class="size-3.5">
				<path d="m8 8-4 4 4 4m8-8 4 4-4 4m-2.5-11-3 14" stroke-linecap="round" stroke-linejoin="round" />
			</svg>
		{:else if iconKind === 'layout'}
			<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" class="size-3.5">
				<rect x="3" y="4" width="18" height="16" rx="2" />
				<path d="M9 4v16M3 10h18" />
			</svg>
		{:else if iconKind === 'cursor'}
			<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" class="size-3.5">
				<path d="m4 4 7 16 2.5-6.5L20 11 4 4Z" stroke-linecap="round" stroke-linejoin="round" />
			</svg>
		{:else if iconKind === 'spark'}
			<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" class="size-3.5">
				<path d="m12 3 2.4 6.6L21 12l-6.6 2.4L12 21l-2.4-6.6L3 12l6.6-2.4L12 3Z" stroke-linejoin="round" />
			</svg>
		{:else}
			<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" class="size-3.5">
				<path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5Z" stroke-linecap="round" stroke-linejoin="round" />
			</svg>
		{/if}
	</span>

	<span
		class="min-w-0 flex-1 line-clamp-2 text-[13px] leading-snug text-amber-200/90 group-hover:text-amber-100 transition-colors qwyth-followup-text"
	>
		{text}
	</span>

	<svg
		xmlns="http://www.w3.org/2000/svg"
		viewBox="0 0 20 20"
		fill="none"
		stroke="currentColor"
		stroke-width="2"
		aria-hidden="true"
		class="size-3.5 shrink-0 text-orange-400/75 group-hover:text-amber-300 transition-colors"
	>
		<path stroke-linecap="round" stroke-linejoin="round" d="m7.5 4.5 5.5 5.5-5.5 5.5" />
	</svg>
</button>

<style>
	:global(html:not(.dark)) .qwyth-followup-text {
		color: #431407;
	}

	:global(html:not(.dark)) .qwyth-followup-icon {
		color: #c2410c;
		background-color: rgb(255 237 213 / 90%);
	}
</style>
