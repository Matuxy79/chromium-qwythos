<script lang="ts">
	// Stands in for the release banner while a guest is signed in: how many
	// messages are left on the guest pass and when it refills. Same surface,
	// insignia and one-row phone layout as QwythReleaseBanner.
	import { getContext } from 'svelte';
	import QwythSurface from '../surfaces/QwythSurface.svelte';
	import QwythInsignia from './QwythInsignia.svelte';
	import { qwythRuntime, type QwythSurfaceState } from '../runtime/runtime.store';
	import {
		guestUsed,
		guestLimit,
		guestResetAt,
		guestWindowSeconds,
		guestContactEmail,
		guestNow,
		guestMailto,
		syncGuestStatus,
		formatGuestCountdown,
		formatGuestWindow
	} from '$lib/stores/guest';

	const i18n = getContext('i18n');

	export let className = '';

	$: limit = Math.max(1, $guestLimit);
	$: remaining = Math.max(0, limit - $guestUsed);
	$: exhausted = remaining <= 0;
	$: msLeft = $guestResetAt ? $guestResetAt - $guestNow : 0;
	$: due = $guestResetAt > 0 && msLeft <= 0;
	$: countdown = formatGuestCountdown(msLeft);
	$: windowLabel = formatGuestWindow($guestWindowSeconds);
	$: windowShort =
		$guestWindowSeconds % 3600 === 0
			? `${$guestWindowSeconds / 3600}h`
			: `${Math.round($guestWindowSeconds / 60)}m`;
	// Wall-clock refill time for the subtitle ("1:52 PM"), in the guest's locale.
	$: refillClock = $guestResetAt
		? new Date($guestResetAt).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
		: '';

	// The timer ran out, so the server has refilled the pass: fetch it. Re-runs
	// on every clock tick while due; the store spaces retries out.
	$: if (due && $guestNow) {
		syncGuestStatus();
	}

	let bannerState: QwythSurfaceState = 'idle';
	$: bannerState = exhausted ? 'error' : $qwythRuntime.streaming ? 'streaming' : 'idle';

	$: timerTitle = due
		? $i18n.t('Refilling your guest pass…')
		: $guestResetAt
			? $i18n.t('Your guest pass refills in {{time}}', { time: countdown })
			: $i18n.t('{{limit}} messages every {{window}}. The timer starts with your first message.', {
					limit,
					window: windowLabel
				});
</script>

<QwythSurface
	variant="banner"
	state={bannerState}
	ornaments={true}
	sideAnchors={true}
	className="w-full {className}"
	contentClassName="px-3 py-2 sm:px-5 sm:py-3"
>
	<!-- One row on phones, like the release banner: the "N of M left" pill and
	     the subtitle only appear from `sm` up; the pips carry the count below it. -->
	<div class="flex items-center justify-between gap-2 sm:gap-4">
		<div class="flex min-w-0 flex-1 items-center gap-2 sm:gap-3">
			<span class="guest-pass-insignia shrink-0">
				<QwythInsignia size={36} active={$qwythRuntime.streaming} />
			</span>
			<div class="min-w-0 text-left">
				<div class="flex min-w-0 items-center gap-2">
					<span
						class="truncate text-sm font-semibold tracking-tight text-amber-200 sm:text-lg guest-pass-title"
					>
						{#if exhausted}
							<span class="sm:hidden">{$i18n.t('Out of messages')}</span>
							<span class="hidden sm:inline">{$i18n.t('Out of guest messages')}</span>
						{:else}
							{$i18n.t('Guest Pass')}
						{/if}
					</span>
					<span
						class="flex shrink-0 items-center gap-1"
						role="img"
						aria-label={$i18n.t('{{remaining}} of {{limit}} guest messages left', {
							remaining,
							limit
						})}
					>
						{#each Array(limit) as _, i}
							<span
								class="guest-pass-pip size-2 rounded-full transition-colors duration-300"
								class:guest-pass-pip--left={i < remaining}
							></span>
						{/each}
					</span>
					<span
						class="hidden sm:inline-flex items-center rounded-full border border-orange-500/60 bg-orange-500/15 px-2.5 py-0.5 text-[11px] font-semibold tracking-wide whitespace-nowrap text-amber-200 guest-pass-pill"
						aria-hidden="true"
					>
						{$i18n.t('{{remaining}} of {{limit}} left', { remaining, limit })}
					</span>
				</div>
				<div
					class="mt-0.5 hidden truncate text-[11px] tracking-wide sm:block text-amber-200/70 sm:text-xs guest-pass-sub"
				>
					{#if exhausted}
						{$i18n.t('The keeper can grant more: {{email}}', { email: $guestContactEmail })}
					{:else if refillClock && !due}
						{$i18n.t('{{limit}} messages every {{window}} · all {{limit}} back at {{time}}', {
							limit,
							window: windowLabel,
							time: refillClock
						})}
					{:else}
						{$i18n.t(
							'{{limit}} messages every {{window}} · the timer starts with your first message',
							{
								limit,
								window: windowLabel
							}
						)}
					{/if}
				</div>
			</div>
		</div>

		<div class="flex shrink-0 items-center gap-1.5 sm:gap-2">
			<span
				class="guest-pass-chip inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-[11px] font-medium whitespace-nowrap tabular-nums tracking-wide select-none sm:gap-1.5 sm:px-2.5 sm:text-xs"
				title={timerTitle}
			>
				<svg
					xmlns="http://www.w3.org/2000/svg"
					viewBox="0 0 24 24"
					fill="none"
					stroke="currentColor"
					stroke-width="1.8"
					stroke-linecap="round"
					stroke-linejoin="round"
					class="size-3.5 shrink-0 text-orange-400"
					aria-hidden="true"
				>
					<path d="M6 3h12M6 21h12" />
					<path d="M7 3v2.5a5 5 0 0 0 2.2 4.1L12 12l2.8-2.4A5 5 0 0 0 17 5.5V3" />
					<path d="M7 21v-2.5a5 5 0 0 1 2.2-4.1L12 12l2.8 2.4a5 5 0 0 1 2.2 4.1V21" />
				</svg>
				{#if due}
					<span>{$i18n.t('Refilling…')}</span>
				{:else if $guestResetAt}
					<span>
						<span class="sr-only sm:not-sr-only"
							>{exhausted ? $i18n.t('Fresh pass in') : $i18n.t('Resets in')}</span
						>
						{countdown}
					</span>
				{:else}
					<span class="sm:hidden">{$i18n.t('every {{window}}', { window: windowShort })}</span>
					<span class="hidden sm:inline"
						>{$i18n.t('Refills every {{window}}', { window: windowLabel })}</span
					>
				{/if}
			</span>

			{#if exhausted}
				<a
					href={guestMailto($guestContactEmail)}
					class="guest-pass-chip guest-pass-chip--action inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-[11px] font-semibold whitespace-nowrap tracking-wide sm:gap-1.5 sm:px-2.5 sm:text-xs"
					aria-label={$i18n.t('Write to the keeper')}
					title={$guestContactEmail}
				>
					<svg
						xmlns="http://www.w3.org/2000/svg"
						viewBox="0 0 24 24"
						fill="none"
						stroke="currentColor"
						stroke-width="1.8"
						stroke-linecap="round"
						stroke-linejoin="round"
						class="size-3.5 shrink-0"
						aria-hidden="true"
					>
						<rect x="3" y="5" width="18" height="14" rx="2.5" />
						<path d="m4 7 8 6 8-6" />
					</svg>
					<span class="hidden sm:inline">{$i18n.t('Write to the keeper')}</span>
				</a>
			{/if}
		</div>
	</div>
</QwythSurface>

<style>
	@media (max-width: 639px) {
		.guest-pass-insignia :global(svg) {
			width: 28px;
			height: 28px;
		}
	}

	.guest-pass-pip {
		border: 1px solid rgb(253 230 138 / 45%);
	}

	.guest-pass-pip--left {
		border-color: transparent;
		background-color: #fcd34d;
		box-shadow: 0 0 6px rgb(255 193 107 / 70%);
	}

	.guest-pass-chip {
		border-color: rgb(249 115 22 / 45%);
		background-color: rgb(0 0 0 / 30%);
		color: rgb(253 230 138 / 90%);
	}

	.guest-pass-chip--action {
		border-color: rgb(251 146 60 / 80%);
		background-color: rgb(249 115 22 / 18%);
		color: #fef3c7;
		transition:
			background-color 150ms ease,
			border-color 150ms ease;
	}

	.guest-pass-chip--action:hover {
		background-color: rgb(249 115 22 / 30%);
	}

	:global(html:not(.dark)) .guest-pass-title {
		color: #7c2d12;
	}

	:global(html:not(.dark)) .guest-pass-pill {
		color: #9a3412;
		background-color: rgb(255 237 213 / 90%);
		border-color: rgb(234 88 12 / 45%);
	}

	:global(html:not(.dark)) .guest-pass-sub {
		color: #9a3412;
		opacity: 0.78;
	}

	:global(html:not(.dark)) .guest-pass-pip {
		border-color: rgb(154 52 18 / 45%);
	}

	:global(html:not(.dark)) .guest-pass-pip--left {
		border-color: transparent;
		background-color: #ea580c;
		box-shadow: 0 0 5px rgb(234 88 12 / 45%);
	}

	:global(html:not(.dark)) .guest-pass-chip {
		background-color: rgb(255 247 237 / 80%);
		color: #7c2d12;
		border-color: rgb(234 88 12 / 40%);
	}

	:global(html:not(.dark)) .guest-pass-chip--action {
		background-color: rgb(255 237 213 / 95%);
		border-color: rgb(234 88 12 / 60%);
		color: #9a3412;
	}
</style>
