<script lang="ts">
	import Tooltip from '$lib/components/common/Tooltip.svelte';
	import QwythFollowUpCard from '$lib/components/qwyth/conversation/QwythFollowUpCard.svelte';
	import { getContext } from 'svelte';

	const i18n = getContext('i18n');

	export let followUps: string[] = [];
	export let onClick: (followUp: string) => void = () => {};
</script>

<div class="mt-4">
	<div class="flex items-center gap-1.5 text-sm font-semibold qwyth-followup-heading">
		<svg
			xmlns="http://www.w3.org/2000/svg"
			viewBox="0 0 24 24"
			fill="currentColor"
			class="size-4 text-orange-500 shrink-0"
			aria-hidden="true"
		>
			<path
				fill-rule="evenodd"
				d="M12.963 2.286a.75.75 0 0 0-1.071-.136 9.742 9.742 0 0 0-3.539 6.176 7.547 7.547 0 0 1-1.705-1.715.75.75 0 0 0-1.152-.082A9 9 0 1 0 15.68 4.534a7.46 7.46 0 0 1-2.717-2.248ZM15.75 14.25a3.75 3.75 0 1 1-7.313-1.172c.628.465 1.35.81 2.133 1a5.99 5.99 0 0 1 1.925-3.546 3.75 3.75 0 0 1 3.255 3.718Z"
				clip-rule="evenodd"
			/>
		</svg>
		<span>{$i18n.t('Follow up')}</span>
	</div>

	<div class="grid grid-cols-1 sm:grid-cols-2 gap-2 mt-2">
		{#each followUps as followUp, idx (idx)}
			<Tooltip content={followUp} placement="top-start" className="w-full">
				<QwythFollowUpCard
					text={followUp}
					ariaLabel={$i18n.t('Follow up: {{question}}', { question: followUp })}
					onClick={() => onClick(followUp)}
				/>
			</Tooltip>
		{/each}
	</div>
</div>

<style>
	.qwyth-followup-heading {
		color: var(--qwyth-heading, #ffc16b);
	}

	:global(html:not(.dark)) .qwyth-followup-heading {
		color: #9a3412;
	}
</style>
