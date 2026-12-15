<script lang="ts">
	export let className = '';
</script>

<div class="qwyth-footer-divider flex items-center gap-2.5 my-2.5 {className}" aria-hidden="true">
	<div
		class="h-px flex-1 bg-linear-to-r from-transparent via-orange-500/55 to-amber-300/75"
	></div>
	<svg width="14" height="10" viewBox="0 0 14 10" fill="none" class="shrink-0">
		<path
			d="M7 1 L12.5 5 L7 9 L1.5 5 Z"
			fill="var(--qwyth-ember, #ff6500)"
			stroke="var(--qwyth-heading, #ffc16b)"
			stroke-width="1"
		/>
	</svg>
	<div
		class="h-px flex-1 bg-linear-to-l from-transparent via-orange-500/55 to-amber-300/75"
	></div>
</div>
