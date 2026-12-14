<script lang="ts">
	import { getContext } from 'svelte';
	import Modal from '$lib/components/common/Modal.svelte';
	import { guestLimit, guestContactEmail } from '$lib/stores/guest';

	const i18n = getContext('i18n');

	export let show = false;

	$: mailtoHref = `mailto:${$guestContactEmail}?subject=${encodeURIComponent(
		'Qwythos guest access'
	)}&body=${encodeURIComponent(
		"Hey! I ran out of my guest messages on Qwythos and would love a few more. Here's what I was working on: "
	)}`;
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
				"You've used all {{limit}} guest messages for this browser. The keeper loves visitors — write to unlock more.",
				{ limit: $guestLimit }
			)}
		</p>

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
