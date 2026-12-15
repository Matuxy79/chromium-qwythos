<script lang="ts">
	import QwythSurface from '../surfaces/QwythSurface.svelte';
	import QwythInsignia from './QwythInsignia.svelte';
	import CapabilityIndicator from './CapabilityIndicator.svelte';
	import { qwythRuntime } from '../runtime/runtime.store';

	export let version = '0.13';
	export let imagenEnabled = true;
	export let codeExecEnabled = true;
	export let className = '';

	$: shortVersion = (() => {
		const parts = String(version || '0.13').split('.');
		return parts.length >= 2 ? `v${parts[0]}.${parts[1]}` : `v${version || '0.13'}`;
	})();

	$: bannerState = $qwythRuntime.imagenActive
		? 'imagen'
		: $qwythRuntime.codeExecActive
			? 'executing'
			: $qwythRuntime.streaming
				? 'streaming'
				: 'idle';
</script>

<QwythSurface
	variant="banner"
	state={bannerState}
	ornaments={true}
	sideAnchors={true}
	className="w-full {className}"
	contentClassName="px-4 py-2.5 sm:px-5 sm:py-3"
>
	<div class="flex flex-wrap items-center justify-between gap-2.5 sm:gap-4">
		<div class="flex min-w-0 items-center gap-3">
			<QwythInsignia size={36} active={$qwythRuntime.streaming || $qwythRuntime.imagenActive} />
			<div class="min-w-0 text-left">
				<div class="flex flex-wrap items-center gap-2">
					<span
						class="truncate text-base font-semibold tracking-tight text-amber-200 sm:text-lg qwyth-banner-title"
					>
						QwythDream – Byte13
					</span>
					<span
						class="inline-flex items-center rounded-full border border-orange-500/60 bg-orange-500/15 px-2.5 py-0.5 text-[11px] font-semibold tracking-wide text-amber-200 qwyth-banner-pill"
					>
						{shortVersion} Update
					</span>
				</div>
				<div
					class="mt-0.5 truncate text-[11px] tracking-wide text-amber-200/70 sm:text-xs qwyth-banner-sub"
				>
					Qwythos · Imagen Generation · Code Execution · Full Runtime
				</div>
			</div>
		</div>

		<div class="flex shrink-0 items-center gap-2">
			<CapabilityIndicator
				kind="imagen"
				label="Imagen"
				available={imagenEnabled}
				active={$qwythRuntime.imagenActive}
			/>
			<CapabilityIndicator
				kind="code"
				label="Code Exec"
				available={codeExecEnabled}
				active={$qwythRuntime.codeExecActive}
			/>
		</div>
	</div>
</QwythSurface>

<style>
	:global(html:not(.dark)) .qwyth-banner-title {
		color: #7c2d12;
	}

	:global(html:not(.dark)) .qwyth-banner-pill {
		color: #9a3412;
		background-color: rgb(255 237 213 / 90%);
		border-color: rgb(234 88 12 / 45%);
	}

	:global(html:not(.dark)) .qwyth-banner-sub {
		color: #9a3412;
		opacity: 0.78;
	}
</style>
