<script lang="ts">
	export let position: 'tl' | 'tr' | 'bl' | 'br' = 'tl';
	export let size = 28;
	export let subtle = false;

	const positionClasses: Record<'tl' | 'tr' | 'bl' | 'br', string> = {
		tl: 'top-0 left-0',
		tr: 'top-0 right-0 -scale-x-100',
		bl: 'bottom-0 left-0 -scale-y-100',
		br: 'bottom-0 right-0 -scale-x-100 -scale-y-100'
	};
</script>

<svg
	width={size}
	height={size}
	viewBox="0 0 32 32"
	fill="none"
	aria-hidden="true"
	class="qwyth-corner pointer-events-none absolute {positionClasses[position]} {subtle
		? 'opacity-55'
		: 'opacity-90'}"
>
	<!-- Outer illuminated L-corner filigree -->
	<path
		d="M3 25 V11 C3 6.58 6.58 3 11 3 H25"
		stroke="var(--qwyth-ember, #ff6500)"
		stroke-width="1.6"
		stroke-linecap="round"
	/>
	<!-- Inner nested double-line manuscript accent -->
	<path
		d="M6.5 21 V12.5 C6.5 9.18 9.18 6.5 12.5 6.5 H21"
		stroke="var(--qwyth-heading, #ffc16b)"
		stroke-width="1"
		stroke-opacity="0.72"
		stroke-linecap="round"
	/>
	<!-- Geometric corner jewel node -->
	<path
		d="M9.5 6.5 L12.5 9.5 L9.5 12.5 L6.5 9.5 Z"
		fill="var(--qwyth-heading, #ffc16b)"
		fill-opacity="0.85"
	/>
	<!-- Terminal filigree dots -->
	<circle cx="26.5" cy="3" r="1.2" fill="var(--qwyth-heading, #ffc16b)" fill-opacity="0.8" />
	<circle cx="3" cy="26.5" r="1.2" fill="var(--qwyth-heading, #ffc16b)" fill-opacity="0.8" />
</svg>
