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
	contentClassName="px-3 py-2 sm:px-5 sm:py-3"
>
	<!-- One row on phones (~46px tall instead of ~100px wrapped): the subtitle and
	     version pill only appear from `sm` up, where there is room for them. -->
	<div class="flex items-center justify-between gap-2 sm:flex-wrap sm:gap-4">
		<div class="flex min-w-0 flex-1 items-center gap-2 sm:gap-3">
			<span class="qwyth-banner-insignia shrink-0">
				<QwythInsignia size={36} active={$qwythRuntime.streaming || $qwythRuntime.imagenActive} />
			</span>
			<div class="min-w-0 text-left">
				<div class="flex min-w-0 items-center gap-2 sm:flex-wrap">
					<span
						class="truncate text-sm font-semibold tracking-tight text-amber-200 sm:text-lg qwyth-banner-title"
					>
						QwythDream – Byte13
					</span>
					<span
						class="hidden sm:inline-flex items-center rounded-full border border-orange-500/60 bg-orange-500/15 px-2.5 py-0.5 text-[11px] font-semibold tracking-wide text-amber-200 qwyth-banner-pill"
					>
						{shortVersion} Update
					</span>
				</div>
				<div
					class="mt-0.5 hidden truncate text-[11px] tracking-wide sm:block text-amber-200/70 sm:text-xs qwyth-banner-sub"
				>
					Qwythos · Imagen Generation · Code Execution · Full Runtime
				</div>
			</div>
		</div>

		<div class="flex shrink-0 items-center gap-1.5 sm:gap-2">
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
	@media (max-width: 639px) {
		.qwyth-banner-insignia :global(svg) {
			width: 28px;
			height: 28px;
		}
	}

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
