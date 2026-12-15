<script lang="ts">
	import { createEventDispatcher } from 'svelte';
	import { fade } from 'svelte/transition';

	// QwythDream Byte 13 launch intro — shown once per version after sign-in
	// (or guest entry). Dismissal is remembered per version by the root layout.
	export let show = false;
	export let version = '';

	const dispatch = createEventDispatcher();

	const handleKeydown = (e: KeyboardEvent) => {
		if (show && e.key === 'Escape') {
			dispatch('dismiss');
		}
	};

	const features = [
		{
			icon: 'user',
			title: 'Guest mode',
			body: 'Anyone can try the Wyvern from the sign-in page — a few free messages, no account needed, with live alerts to you when guests chat.'
		},
		{
			icon: 'bolt',
			title: 'Seed 2.1 Turbo by default',
			body: 'New chats now open on bytedance-seed/seed-2-1-turbo — an absolute cost-efficient workhorse.'
		},
		{
			icon: 'image',
			title: 'Image generation',
			body: 'Generate images right from the composer through the OpenRouter image engine, on by default for signed-in users.'
		},
		{
			icon: 'spark',
			title: 'Ember & Midnight',
			body: 'A restyled chat: midnight-navy surfaces for your prompts and the composer, with a fiery orange accent.'
		}
	];
</script>

<svelte:window on:keydown={handleKeydown} />

{#if show}
	<!-- The overlay scrolls, and the card centres only when it fits: on a phone
	     the card is taller than the screen, and centring it in a non-scrolling
	     box cut off the emblem at the top and Skip at the bottom. Full-screen
	     backdrop blur is desktop-only; on phones it costs a blur pass per frame. -->
	<div
		class="qwyth-intro-overlay fixed inset-0 z-[9999] overflow-y-auto overscroll-contain bg-black/80 sm:bg-black/70 sm:backdrop-blur-sm"
		transition:fade={{ duration: 180 }}
	>
		<div class="flex min-h-full items-center justify-center px-4 py-4">
			<div
				class="relative w-full max-w-2xl overflow-hidden rounded-3xl border qwyth-surface-2"
				role="dialog"
				aria-modal="true"
				aria-label="QwythDream Byte 13"
			>
				<!-- Ember bloom -->
				<div
					class="pointer-events-none absolute -bottom-24 left-1/2 h-64 w-[120%] -translate-x-1/2 rounded-full bg-orange-500/20 blur-3xl"
					aria-hidden="true"
				></div>

				<div class="relative px-5 py-7 text-center sm:px-8 sm:py-10">
					<div
						class="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl sm:mb-5 sm:h-20 sm:w-20 bg-gradient-to-br from-orange-500 to-cyan-500 shadow-lg shadow-orange-500/30"
					>
						<svg viewBox="0 0 44 44" class="h-11 w-11 text-white" aria-hidden="true">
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

					<div class="flex flex-wrap items-center justify-center gap-x-3 gap-y-2">
						<h1 class="whitespace-nowrap text-2xl font-bold tracking-tight text-white sm:text-3xl">
							QwythDream
						</h1>
						<span
							class="whitespace-nowrap rounded-full border border-orange-500/60 bg-orange-500/10 px-3 py-1 text-xs font-semibold text-orange-300"
						>
							Byte 13{version ? ` · v${version}` : ''}
						</span>
					</div>
					<p class="qwyth-muted mt-2 text-sm">Imagine. Reason. Execute.</p>

					<div class="mt-6 grid grid-cols-1 gap-2.5 text-left sm:mt-8 sm:grid-cols-2 sm:gap-3">
						{#each features as feature}
							<div class="rounded-2xl border border-orange-500/25 bg-black/20 p-3.5 sm:p-4">
								<div class="flex items-center gap-2">
									<span class="qwyth-heading text-base font-semibold">{feature.title}</span>
								</div>
								<p class="mt-1.5 text-xs leading-relaxed text-gray-300">{feature.body}</p>
							</div>
						{/each}
					</div>

					<div class="mt-6 flex flex-col items-center gap-1 sm:mt-8 sm:gap-3">
						<button
							type="button"
							class="w-full rounded-full bg-orange-600 px-6 py-3 text-sm font-semibold text-white shadow-[0_0_18px_rgba(255,101,0,0.4)] transition hover:bg-orange-500 sm:w-auto sm:min-w-[16rem]"
							on:click={() => dispatch('dismiss')}
						>
							Start dreaming
						</button>
						<button
							type="button"
							class="px-4 py-2 text-xs text-gray-400 underline underline-offset-2 hover:text-gray-200"
							on:click={() => dispatch('dismiss')}
						>
							Skip
						</button>
					</div>
				</div>
			</div>
		</div>
	</div>
{/if}

<style>
	.qwyth-intro-overlay {
		padding-top: env(safe-area-inset-top, 0px);
		padding-bottom: env(safe-area-inset-bottom, 0px);
	}
</style>
