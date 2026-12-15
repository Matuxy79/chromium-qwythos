<script lang="ts">
	export let size = 28;
	export let active = false;
	export let className = '';
</script>

<svg
	width={size}
	height={size}
	viewBox="0 0 48 48"
	fill="none"
	aria-hidden="true"
	class="qwyth-insignia shrink-0 {active ? 'qwyth-insignia--active' : ''} {className}"
>
	<defs>
		<radialGradient id="qwyth-insignia-glow" cx="50%" cy="50%" r="50%">
			<stop offset="0%" stop-color="#ffe19e" />
			<stop offset="45%" stop-color="#ff8c24" />
			<stop offset="100%" stop-color="#c93e00" />
		</radialGradient>
	</defs>
	<!-- Outer subtle halo ring -->
	<circle
		cx="24"
		cy="24"
		r="21"
		stroke="url(#qwyth-insignia-glow)"
		stroke-width="1.2"
		stroke-opacity="0.45"
	/>
	<!-- Six curved ember vortex blades evoking the QwythDream spiral sigil -->
	<g
		stroke="url(#qwyth-insignia-glow)"
		stroke-width="2.6"
		stroke-linecap="round"
		stroke-linejoin="round"
	>
		<path d="M24 9 C30 9 34.5 13 35.5 18.5 C31.5 16 27.5 16 24 19" />
		<path d="M37 16.5 C40 21.5 38.8 27.6 34.6 31.2 C34.8 26.6 32.8 23.2 28.4 21.5" />
		<path d="M37 31.5 C34 36.7 28 39 22.8 37.5 C26.8 35.2 28.8 31.8 28.3 27.2" />
		<path d="M24 39 C18 39 13.5 35 12.5 29.5 C16.5 32 20.5 32 24 29" />
		<path d="M11 31.5 C8 26.5 9.2 20.4 13.4 16.8 C13.2 21.4 15.2 24.8 19.6 26.5" />
		<path d="M11 16.5 C14 11.3 20 9 25.2 10.5 C21.2 12.8 19.2 16.2 19.7 20.8" />
	</g>
	<!-- Core solar ember -->
	<circle cx="24" cy="24" r="3.4" fill="#ffd894" />
</svg>

<style>
	.qwyth-insignia {
		filter: drop-shadow(0 0 6px rgb(255 101 0 / 45%));
	}

	.qwyth-insignia--active {
		animation: qwyth-insignia-spin 9s linear infinite;
	}

	@keyframes qwyth-insignia-spin {
		from {
			transform: rotate(0deg);
		}
		to {
			transform: rotate(360deg);
		}
	}

	:global(:root[data-qwyth-profile='lite']) .qwyth-insignia--active {
		animation: none;
	}

	@media (prefers-reduced-motion: reduce) {
		.qwyth-insignia--active {
			animation: none;
		}
	}
</style>
