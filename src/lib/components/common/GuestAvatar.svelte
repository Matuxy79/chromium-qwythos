<script lang="ts">
	// "Wyvern sigil" avatar for the stateless guest. Guests have no profile
	// image, so the brand stands in: a slowly rotating conic gradient ring
	// (ember → rose → violet → cyan) around a dark glassy core with a
	// sweeping light sheen and a bold G. Sizing is driven by the className
	// at the call site; the letter scales with the container via cqw units.
	export let className = 'size-5';
</script>

<div
	class={`guest-avatar relative flex shrink-0 select-none items-center justify-center rounded-full ${className}`}
	title="Guest"
	aria-label="Guest"
>
	<div class="guest-avatar__ring" aria-hidden="true"></div>
	<div class="guest-avatar__core">
		<span class="guest-avatar__letter">G</span>
	</div>
	<div class="guest-avatar__shine" aria-hidden="true"></div>
</div>

<style>
	.guest-avatar {
		isolation: isolate;
		container-type: size;
		transition:
			transform 180ms ease,
			filter 180ms ease;
	}

	.guest-avatar:hover {
		transform: scale(1.08);
		filter: saturate(1.2) brightness(1.05);
	}

	/* Rotating multicolour ring — the whole badge sits on top of it. */
	.guest-avatar__ring {
		position: absolute;
		inset: 0;
		z-index: -1;
		border-radius: 9999px;
		background: conic-gradient(
			from 180deg,
			#fb923c,
			#f43f5e,
			#d946ef,
			#22d3ee,
			#fb923c
		);
		box-shadow:
			0 0 10px rgba(34, 211, 238, 0.35),
			0 0 6px rgba(251, 146, 60, 0.35);
		animation: guest-avatar-spin 7s linear infinite;
	}

	/* Dark glassy core with a top-left highlight. */
	.guest-avatar__core {
		position: absolute;
		inset: 8%;
		border-radius: 9999px;
		display: flex;
		align-items: center;
		justify-content: center;
		background:
			radial-gradient(120% 120% at 30% 20%, rgba(255, 255, 255, 0.16), transparent 45%),
			#0a0e13;
		box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.08);
	}

	.guest-avatar__letter {
		font-size: 11px; /* fallback when container queries are unavailable */
		font-size: 52cqw;
		font-weight: 800;
		line-height: 1;
		color: #ffffff;
		text-shadow: 0 1px 2px rgba(0, 0, 0, 0.4);
	}

	/* Light sheen sweeping across the badge. */
	.guest-avatar__shine {
		position: absolute;
		inset: 0;
		border-radius: 9999px;
		overflow: hidden;
		pointer-events: none;
	}

	.guest-avatar__shine::after {
		content: '';
		position: absolute;
		top: -25%;
		bottom: -25%;
		left: -45%;
		width: 35%;
		background: linear-gradient(105deg, transparent, rgba(255, 255, 255, 0.35), transparent);
		transform: skewX(-18deg);
		animation: guest-avatar-shine 3.4s ease-in-out infinite;
	}

	@keyframes guest-avatar-spin {
		to {
			transform: rotate(360deg);
		}
	}

	@keyframes guest-avatar-shine {
		0%,
		55% {
			left: -45%;
		}
		100% {
			left: 115%;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.guest-avatar__ring,
		.guest-avatar__shine::after {
			animation: none;
		}
	}
</style>

