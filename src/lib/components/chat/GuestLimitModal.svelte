<script lang="ts">
	import { getContext, onMount } from 'svelte';
	import { get } from 'svelte/store';
	import Modal from '$lib/components/common/Modal.svelte';
	import {
		guestLimit,
		guestUsed,
		guestResetAt,
		guestContactEmail,
		guestNow,
		guestMailto,
		syncGuestStatus,
		formatGuestCountdown
	} from '$lib/stores/guest';

	const i18n = getContext('i18n');

	export let show = false;

	$: mailtoHref = guestMailto($guestContactEmail);
	$: msLeft = $guestResetAt ? $guestResetAt - $guestNow : 0;
	$: due = $guestResetAt > 0 && msLeft <= 0;

	// The timer ran out while the popup is open: fetch the refilled pass.
	$: if (show && due && $guestNow) {
		syncGuestStatus();
	}

	// Close on its own once the pass refills (exhausted → messages left).
	onMount(() => {
		let wasExhausted = get(guestUsed) >= get(guestLimit);
		return guestUsed.subscribe((used) => {
			const exhausted = used >= get(guestLimit);
			if (wasExhausted && !exhausted) {
				show = false;
			}
			wasExhausted = exhausted;
		});
	});
</script>

<Modal size="sm" bind:show>
	<div class="px-6 py-7 text-center">
		<div class="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-orange-500 to-cyan-500 shadow-lg shadow-orange-500/20">
			<svg viewBox="0 0 44 44" class="h-9 w-9 text-white" aria-hidden="true">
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

		<h2 class="text-lg font-semibold text-gray-900 dark:text-gray-100">
			{$i18n.t('The Wyvern has spoken its {{limit}}', { limit: $guestLimit })}
		</h2>

		<p class="mt-2 text-sm text-gray-600 dark:text-gray-400">
			{$i18n.t(
				"You've used all {{limit}} guest messages on this pass. A fresh pass arrives on its own — or write to the keeper to unlock more now.",
				{ limit: $guestLimit }
			)}
		</p>

		{#if $guestResetAt}
			<div
				class="mx-auto mt-4 inline-flex items-center gap-2 rounded-full border border-orange-500/40 bg-orange-500/10 px-4 py-1.5 text-sm font-semibold tabular-nums text-orange-700 dark:text-amber-200"
			>
				<svg
					xmlns="http://www.w3.org/2000/svg"
					viewBox="0 0 24 24"
					fill="none"
					stroke="currentColor"
					stroke-width="1.8"
					stroke-linecap="round"
					stroke-linejoin="round"
					class="size-4 shrink-0 text-orange-500"
					aria-hidden="true"
				>
					<path d="M6 3h12M6 21h12" />
					<path d="M7 3v2.5a5 5 0 0 0 2.2 4.1L12 12l2.8-2.4A5 5 0 0 0 17 5.5V3" />
					<path d="M7 21v-2.5a5 5 0 0 1 2.2-4.1L12 12l2.8 2.4a5 5 0 0 1 2.2 4.1V21" />
				</svg>
				{due
					? $i18n.t('Refilling your pass…')
					: $i18n.t('Fresh pass in {{time}}', { time: formatGuestCountdown(msLeft) })}
			</div>
		{/if}

		<a
			href={mailtoHref}
			class="mt-5 inline-flex w-full items-center justify-center rounded-full bg-gray-900 px-5 py-3 text-sm font-semibold text-white transition hover:bg-gray-700 dark:bg-white dark:text-gray-900 dark:hover:bg-gray-200"
		>
			{$i18n.t('Write to the keeper')}: {$guestContactEmail}
		</a>

		<button
			type="button"
			class="mt-3 w-full rounded-full px-5 py-2.5 text-sm font-medium text-gray-500 transition hover:text-gray-800 dark:text-gray-400 dark:hover:text-gray-100"
			on:click={() => (show = false)}
		>
			{$i18n.t('Stay a while')}
		</button>
	</div>
</Modal>
