<script lang="ts">
	import QwythBackdrop from './QwythBackdrop.svelte';
	import QwythFrame from './QwythFrame.svelte';
	import type { QwythSurfaceState } from '../runtime/runtime.store';

	export let variant: 'assistant' | 'user' | 'composer' | 'banner' | 'followup' = 'assistant';
	export let state: QwythSurfaceState = 'idle';
	export let ornaments = true;
	export let sideAnchors = true;
	export let art: 'midnight' | 'ember' | 'composer' | 'none' | undefined = undefined;
	export let id: string | undefined = undefined;
	export let dir: string | undefined = undefined;
	export let className = '';
	export let contentClassName = '';

	$: resolvedArt =
		art ??
		(variant === 'banner'
			? 'ember'
			: variant === 'composer'
				? 'composer'
				: variant === 'assistant'
					? 'midnight'
					: 'none');
</script>

<div
	{id}
	{dir}
	class="qwyth-surface {className}"
	data-variant={variant}
	data-state={state}
>
	<div class="qwyth-surface__layers" aria-hidden="true">
		<QwythBackdrop {variant} {state} art={resolvedArt} />
		<QwythFrame {variant} {state} {ornaments} {sideAnchors} />
	</div>

	<div class="qwyth-surface__content {contentClassName}">
		<slot />
	</div>
</div>
