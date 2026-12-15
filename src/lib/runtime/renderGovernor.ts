// What is held here reflects what the browser can breathe through.
// A slow device should not run the same constellation as a flagship phone,
// so the tier is adjusted against observed frame timing once the page is up.
// Boot hints are read once and sealed; only runtime frames are load-bearing.

import { writable, type Writable } from 'svelte/store';

export type RenderTier = 'static' | 'light' | 'full';

export const TIER_RANK: Record<RenderTier, number> = {
	static: 0,
	light: 1,
	full: 2
};

// Hysteresis gap between promote and demote thresholds prevents oscillation
// when the device sits at the boundary.
export const TIER_DEMOTE_FPS = 42;
export const TIER_PROMOTE_FPS = 57;
export const DEMOTE_WINDOW_MS = 2000;
export const PROMOTE_WINDOW_MS = 10000;
export const PROMOTE_CHECK_INTERVAL_MS = 250;
export const MIN_DEMOTE_SAMPLES = 20;
export const MIN_PROMOTE_SAMPLES = 30;
export const LONGTASK_DEMOTE_THRESHOLD = 3;
export const LONGTASK_DURATION_MS = 50;

type BrowserHints = {
	deviceMemory: number | undefined;
	hardwareConcurrency: number | undefined;
	saveData: boolean | undefined;
	prefersReducedMotion: boolean;
};

function detectBootHints(): Readonly<BrowserHints> {
	if (typeof navigator === 'undefined' || typeof window === 'undefined') {
		return Object.freeze({
			deviceMemory: undefined,
			hardwareConcurrency: undefined,
			saveData: undefined,
			prefersReducedMotion: false
		});
	}
	const nav = navigator as Navigator & {
		deviceMemory?: number;
		connection?: { saveData?: boolean };
	};
	const motionQuery =
		typeof window.matchMedia === 'function'
			? window.matchMedia('(prefers-reduced-motion: reduce)')
			: null;
	return Object.freeze({
		deviceMemory: nav.deviceMemory,
		hardwareConcurrency: nav.hardwareConcurrency,
		saveData: nav.connection?.saveData,
		prefersReducedMotion: Boolean(motionQuery?.matches)
	});
}

export const bootHints: Readonly<BrowserHints> = detectBootHints();

function pickInitialTier(hints: Readonly<BrowserHints>): RenderTier {
	if (hints.prefersReducedMotion) return 'static';
	if (hints.saveData) return 'static';
	return 'light';
}

export const renderTier: Writable<RenderTier> = writable(pickInitialTier(bootHints));

let currentTier: RenderTier = pickInitialTier(bootHints);
renderTier.subscribe((value) => {
	currentTier = value;
});

export function setRenderTier(next: RenderTier, reason: string): void {
	if (next === currentTier) return;
	renderTier.set(next);
	if (typeof window !== 'undefined') {
		try {
			window.dispatchEvent(
				new CustomEvent('qwythos:render-tier-change', {
					detail: { tier: next, reason, hints: bootHints }
				})
			);
		} catch {
			// CustomEvent may fail to construct in some test harnesses; ignore.
		}
	}
}

type StopFn = () => void;
let started = false;

type Sample = { t: number; dt: number };

// A frame gap this long is not jank: the page was frozen (screen locked, app
// switched, bfcache) and the next rAF carries the whole pause as one "frame".
// Recording it would read as ~0 FPS and demote the tier on every wake-up.
export const FRAME_GAP_RESET_MS = 250;

// Waking from standby is the worst moment to judge a device: the socket
// reconnects, lists refetch and the compositor rebuilds layers. Frames in this
// window say nothing about steady-state capability, so they are not sampled.
export const RESUME_GRACE_MS = 3000;

/** True when a frame delta should be recorded as a sample (not a pause or grace frame). */
export function isSampleableFrame(dt: number, now: number, graceUntil: number): boolean {
	return now >= graceUntil && dt > 0 && dt < FRAME_GAP_RESET_MS;
}

/** Long tasks that landed inside the sliding window ending at `now`. */
export function countRecentLongTasks(stamps: number[], now: number, windowMs: number): number {
	const cutoff = now - windowMs;
	while (stamps.length && stamps[0] < cutoff) {
		stamps.shift();
	}
	return stamps.length;
}

export function startFrameGovernor(): StopFn {
	if (started || typeof window === 'undefined') {
		return () => {};
	}
	started = true;

	const samples: Sample[] = [];
	const longTaskStamps: number[] = [];
	let lastFrame = performance.now();
	let graceUntil = lastFrame + RESUME_GRACE_MS;
	let rafId = 0;
	let promoteTimer: ReturnType<typeof setInterval> | null = null;

	const resetBaseline = () => {
		samples.length = 0;
		longTaskStamps.length = 0;
		lastFrame = performance.now();
		graceUntil = lastFrame + RESUME_GRACE_MS;
	};

	const onVisibility = () => {
		if (document.hidden) {
			cancelAnimationFrame(rafId);
			rafId = 0;
			return;
		}
		resetBaseline();
		if (!rafId && currentTier !== 'static') rafId = requestAnimationFrame(onFrame);
	};
	const onPageShow = (event: PageTransitionEvent) => {
		if (event.persisted) resetBaseline();
	};
	document.addEventListener('visibilitychange', onVisibility);
	window.addEventListener('pageshow', onPageShow);

	let observer: PerformanceObserver | null = null;
	try {
		observer = new PerformanceObserver((list) => {
			for (const entry of list.getEntries()) {
				if (entry.duration > LONGTASK_DURATION_MS && entry.startTime >= graceUntil) {
					longTaskStamps.push(entry.startTime);
				}
			}
		});
		observer.observe({ entryTypes: ['longtask'] });
	} catch {
		observer = null;
	}

	const prune = (cutoff: number) => {
		while (samples.length && samples[0].t < cutoff) {
			samples.shift();
		}
	};

	const measureFps = (windowMs: number, minSamples: number): number | null => {
		const now = lastFrame;
		prune(now - windowMs);
		if (samples.length < minSamples) return null;
		const span = samples[samples.length - 1].t - samples[0].t;
		if (span < windowMs * 0.9) return null;
		const total = samples.reduce((acc, s) => acc + s.dt, 0);
		return (1000 * samples.length) / total;
	};

	const evaluateDemote = () => {
		const fps = measureFps(DEMOTE_WINDOW_MS, MIN_DEMOTE_SAMPLES);
		if (fps === null) return;
		const longTasks = countRecentLongTasks(longTaskStamps, lastFrame, DEMOTE_WINDOW_MS);

		if (currentTier === 'full' && fps < TIER_DEMOTE_FPS) {
			setRenderTier('light', `fps-${fps.toFixed(1)}-longtask-${longTasks}`);
			resetBaseline();
			return;
		}
		if (
			currentTier === 'light' &&
			(fps < TIER_DEMOTE_FPS || longTasks >= LONGTASK_DEMOTE_THRESHOLD)
		) {
			setRenderTier('static', `fps-${fps.toFixed(1)}-longtask-${longTasks}`);
			resetBaseline();
		}
	};

	function onFrame(now: number) {
		if (currentTier === 'static') {
			// Lowest tier and nothing promotes from it: stop waking every frame.
			rafId = 0;
			return;
		}
		rafId = requestAnimationFrame(onFrame);
		if (document.hidden) {
			lastFrame = now;
			return;
		}
		const dt = now - lastFrame;
		lastFrame = now;
		if (dt >= FRAME_GAP_RESET_MS) {
			// The page was paused, not slow: start a fresh window with a grace period.
			resetBaseline();
			return;
		}
		if (!isSampleableFrame(dt, now, graceUntil)) return;
		samples.push({ t: now, dt });
		evaluateDemote();
	}
	rafId = requestAnimationFrame(onFrame);

	const evaluatePromote = () => {
		if (document.hidden || currentTier !== 'light') return;
		const fps = measureFps(PROMOTE_WINDOW_MS, MIN_PROMOTE_SAMPLES);
		if (fps !== null && fps > TIER_PROMOTE_FPS) {
			setRenderTier('full', `promoted-fps-${fps.toFixed(1)}`);
		}
	};
	promoteTimer = setInterval(evaluatePromote, PROMOTE_CHECK_INTERVAL_MS);

	return () => {
		cancelAnimationFrame(rafId);
		if (promoteTimer !== null) clearInterval(promoteTimer);
		document.removeEventListener('visibilitychange', onVisibility);
		window.removeEventListener('pageshow', onPageShow);
		if (observer) observer.disconnect();
		samples.length = 0;
		longTaskStamps.length = 0;
		started = false;
	};
}
