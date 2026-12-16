<script lang="ts">
	// Fun admin heads-up: a guest is using the Wyvern. Rendered through
	// svelte-sonner's toast.custom() — the socket payload (never guest prompt
	// content) is passed in as componentProps by the root layout.
	import { formatGuestCountdown } from '$lib/stores/guest';

	export let action: string = 'session';
	export let model: string = '';
	export let used: number | null = null;
	export let limit: number = 3;
	export let remaining: number | null = null;
	// Seconds until the guest's pass refills (prompt events only).
	export let reset_in: number | null = null;

	$: isPrompt = action === 'prompt';
	$: title = isPrompt ? `Guest prompt ${used ?? '?'}/${limit}` : 'A wild guest appears!';
	$: content = isPrompt
		? `A guest just asked ${model || 'the Wyvern'} something.${
				remaining === 0
					? ` That was their last free message${
							typeof reset_in === 'number'
								? ` — their pass refills in ${formatGuestCountdown(reset_in * 1000)}.`
								: '.'
						}`
					: ` ${remaining} free message${remaining === 1 ? '' : 's'} left.`
			}`
		: `Someone just wandered into the lair. ${limit} messages on the house.`;
</script>

<div
	class="pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-2xl border border-orange-500/30 bg-gray-950/95 p-4 text-gray-100 shadow-xl shadow-orange-500/10 backdrop-blur"
>
	<div
		class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-orange-500 to-cyan-500 shadow-md shadow-orange-500/25"
	>
		<svg viewBox="0 0 44 44" class="h-6 w-6 text-white" aria-hidden="true">
			<path
				d="M12 3.5h20L40.5 12v20L32 40.5H12L3.5 32V12z"
				fill="none"
				stroke="currentColor"
				stroke-width="2.4"
				stroke-linejoin="round"
			/>
			<path d="m25.5 27.5 13 13" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" />
		</svg>
	</div>

	<div class="min-w-0 flex-1">
		<div class="text-sm font-semibold text-orange-300">{title}</div>
		<div class="mt-0.5 text-xs leading-relaxed text-gray-300">{content}</div>
	</div>
</div>
