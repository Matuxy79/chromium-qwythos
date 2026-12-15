<script lang="ts">
	export let kind: 'imagen' | 'code' | 'runtime' = 'imagen';
	export let label = '';
	export let available = true;
	export let active = false;
</script>

<div
	class="qwyth-cap-chip inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-[11px] font-medium whitespace-nowrap sm:gap-1.5 sm:px-2.5 sm:text-xs tracking-wide transition-colors select-none {active
		? 'border-orange-400 bg-orange-500/20 text-amber-100 shadow-[0_0_12px_rgba(255,101,0,0.42)]'
		: available
			? 'border-orange-500/45 bg-black/30 text-amber-200/90 dark:text-amber-200/90'
			: 'border-orange-900/40 bg-black/15 text-amber-200/45'}"
	data-active={active}
	data-available={available}
	title={active ? `${label}: active` : available ? `${label}: ready` : `${label}: unavailable`}
>
	{#if kind === 'imagen'}
		<svg
			xmlns="http://www.w3.org/2000/svg"
			viewBox="0 0 24 24"
			fill="none"
			stroke="currentColor"
			stroke-width="1.8"
			class="size-3.5 shrink-0 text-orange-400"
			aria-hidden="true"
		>
			<rect x="3" y="4" width="18" height="16" rx="2.5" />
			<circle cx="8.5" cy="9.5" r="1.5" />
			<path d="m21 15-4.5-4.5a1.5 1.5 0 0 0-2.1 0L7 18" />
		</svg>
	{:else if kind === 'code'}
		<svg
			xmlns="http://www.w3.org/2000/svg"
			viewBox="0 0 24 24"
			fill="none"
			stroke="currentColor"
			stroke-width="1.9"
			stroke-linecap="round"
			stroke-linejoin="round"
			class="size-3.5 shrink-0 text-orange-400"
			aria-hidden="true"
		>
			<path d="m8 8-4 4 4 4" />
			<path d="m16 8 4 4-4 4" />
			<path d="m13.5 5-3 14" />
		</svg>
	{:else}
		<svg
			xmlns="http://www.w3.org/2000/svg"
			viewBox="0 0 24 24"
			fill="none"
			stroke="currentColor"
			stroke-width="1.8"
			class="size-3.5 shrink-0 text-orange-400"
			aria-hidden="true"
		>
			<circle cx="12" cy="12" r="8" />
			<circle cx="12" cy="12" r="2.5" fill="currentColor" />
		</svg>
	{/if}

	<span>{label}</span>

	{#if active}
		<span
			class="ml-0.5 size-1.5 rounded-full bg-amber-300 shadow-[0_0_8px_#ffc16b] animate-pulse"
			aria-hidden="true"
		></span>
	{/if}
</div>

<style>
	:global(html:not(.dark)) .qwyth-cap-chip {
		background-color: rgb(255 247 237 / 80%);
		color: #7c2d12;
		border-color: rgb(234 88 12 / 40%);
	}
</style>
