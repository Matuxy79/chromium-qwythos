import { get, readable, writable, type Writable } from 'svelte/store';
import { getGuestStatus } from '$lib/apis/guest';

// Guest mode state. A guest never receives a JWT; the session is a signed
// token persisted in localStorage and sent as the X-Guest-Session header.

export const isGuest: Writable<boolean> = writable(false);
export const guestSession: Writable<string> = writable('');
export const guestUsed: Writable<number> = writable(0);
export const guestLimit: Writable<number> = writable(3);
export const guestContactEmail: Writable<string> = writable('matuxynhoj@gmail.com');

// The guest pass: `guestLimit` messages that refill together when the pass
// lapses. The server opens a pass with the first message and owns the clock;
// `guestResetAt` is when the open pass refills, as a local epoch-ms deadline
// (0 = no pass open yet). It is derived from the server's `reset_in`, so a
// device whose clock is off still counts down correctly.
export const guestResetAt: Writable<number> = writable(0);
export const guestWindowSeconds: Writable<number> = writable(4 * 60 * 60);

const STORAGE_KEYS = {
	limit: 'guest_limit',
	used: 'guest_used',
	resetAt: 'guest_reset_at',
	windowSeconds: 'guest_window_seconds',
	blocked: 'guest_blocked'
};

export const guestLimitReached = () => {
	let used = 0;
	let limit = 3;
	guestUsed.subscribe((value) => (used = value))();
	guestLimit.subscribe((value) => (limit = value))();
	return used >= limit;
};

export const recordGuestPrompt = () => {
	guestUsed.update((value) => value + 1);
};

export const guestRemaining = () => {
	let used = 0;
	let limit = 3;
	guestUsed.subscribe((value) => (used = value))();
	guestLimit.subscribe((value) => (limit = value))();
	return Math.max(0, limit - used);
};

export const resetGuest = () => {
	isGuest.set(false);
	guestSession.set('');
	guestUsed.set(0);
	guestLimit.set(3);
	guestResetAt.set(0);
};

const persist = (key: string, value: string | null) => {
	try {
		if (value === null) {
			localStorage.removeItem(key);
		} else {
			localStorage.setItem(key, value);
		}
	} catch (e) {
		// Private mode / storage full: the stores still hold the truth.
	}
};

/** Mirror the pass to localStorage so a reload starts from the same place. */
const persistPass = () => {
	const used = get(guestUsed);
	const limit = get(guestLimit);
	const resetAt = get(guestResetAt);
	persist(STORAGE_KEYS.limit, String(limit));
	persist(STORAGE_KEYS.used, String(used));
	persist(STORAGE_KEYS.resetAt, resetAt ? String(resetAt) : null);
	persist(STORAGE_KEYS.windowSeconds, String(get(guestWindowSeconds)));
	persist(STORAGE_KEYS.blocked, used >= limit ? '1' : null);
};

export type GuestPassPayload = {
	used?: number | null;
	limit?: number | null;
	remaining?: number | null;
	window_seconds?: number | null;
	reset_in?: number | null;
};

/**
 * Adopt the server's view of the pass (the ledger is the authority) from a
 * /guest/session, /guest/status or 402 guest_limit payload.
 */
export const applyGuestPass = (pass: GuestPassPayload | null | undefined) => {
	if (!pass || typeof pass !== 'object') {
		return;
	}

	const limit = Number(pass.limit) > 0 ? Number(pass.limit) : get(guestLimit);
	const used = Number.isFinite(Number(pass.used ?? NaN))
		? Math.max(0, Number(pass.used))
		: Math.max(0, limit - (Number(pass.remaining ?? limit) || 0));

	guestLimit.set(limit);
	guestUsed.set(used);
	if (Number(pass.window_seconds) > 0) {
		guestWindowSeconds.set(Number(pass.window_seconds));
	}
	if (pass.reset_in === undefined) {
		// Payload from a server without the pass clock: keep the local timer.
	} else if (pass.reset_in === null) {
		guestResetAt.set(0);
	} else {
		// At least a second out, so a pass that is about to lapse still reads
		// as open (and triggers one more sync) rather than "no pass".
		guestResetAt.set(Date.now() + Math.max(1, Number(pass.reset_in) || 0) * 1000);
	}

	persistPass();
};

/**
 * Restore the pass saved by the last visit. When its timer ran out while the
 * tab was closed, refill locally right away; the boot sync confirms it.
 */
export const restoreGuestPass = () => {
	const read = (key: string) => {
		try {
			return localStorage.getItem(key);
		} catch (e) {
			return null;
		}
	};

	const limit = Number(read(STORAGE_KEYS.limit) ?? 3) || 3;
	let used = Number(read(STORAGE_KEYS.used) ?? 0) || 0;
	let resetAt = Number(read(STORAGE_KEYS.resetAt) ?? 0) || 0;
	const windowSeconds = Number(read(STORAGE_KEYS.windowSeconds) ?? 0) || 0;

	if (resetAt && Date.now() >= resetAt) {
		used = 0;
		resetAt = 0;
	}

	guestLimit.set(limit);
	guestUsed.set(used);
	guestResetAt.set(resetAt);
	if (windowSeconds > 0) {
		guestWindowSeconds.set(windowSeconds);
	}
	if (used < limit) {
		persist(STORAGE_KEYS.blocked, null);
	}
};

/** Count one sent message locally, opening the pass timer if none is open. */
export const recordGuestSend = () => {
	guestUsed.update((value) => value + 1);
	if (!get(guestResetAt)) {
		guestResetAt.set(Date.now() + get(guestWindowSeconds) * 1000);
	}
	persistPass();
};

let inflight: Promise<boolean> | null = null;
let lastSyncAt = 0;
let failedSyncs = 0;

/**
 * Ask the server for the pass. Unforced calls (countdown expiry) are spaced
 * at least 10 s apart, doubling after each failure up to 5 minutes, so a
 * failing request cannot loop. Resolves true when the server answered.
 */
export const syncGuestStatus = async ({ force = false } = {}): Promise<boolean> => {
	let token = get(guestSession);
	if (!token) {
		try {
			token = localStorage.getItem('guest_session') ?? '';
		} catch (e) {
			token = '';
		}
	}
	if (!token) {
		return false;
	}
	if (inflight) {
		return inflight;
	}
	if (!force && Date.now() - lastSyncAt < Math.min(300_000, 10_000 * 2 ** failedSyncs)) {
		return false;
	}

	lastSyncAt = Date.now();
	inflight = getGuestStatus(token)
		.then((pass) => {
			failedSyncs = 0;
			applyGuestPass(pass);
			return true;
		})
		.catch((error) => {
			failedSyncs += 1;
			console.warn('Guest pass status unavailable:', error);
			return false;
		})
		.finally(() => {
			inflight = null;
		});
	return inflight;
};

/**
 * Coarse clock for the pass countdowns: ticks every 15 s, and at once when
 * the tab becomes visible again (mobile browsers pause timers in the
 * background). Runs only while a countdown is on screen.
 */
export const guestNow = readable(Date.now(), (set) => {
	if (typeof document === 'undefined') {
		return;
	}
	const tick = () => set(Date.now());
	const interval = setInterval(tick, 15_000);
	const onVisible = () => {
		if (document.visibilityState === 'visible') {
			tick();
		}
	};
	document.addEventListener('visibilitychange', onVisible);
	return () => {
		clearInterval(interval);
		document.removeEventListener('visibilitychange', onVisible);
	};
});

/** "2h 41m", "1h 03m", "41m" — the pass countdown, rounded up to the minute. */
export const formatGuestCountdown = (ms: number) => {
	const minutes = Math.ceil(Math.max(0, ms) / 60_000);
	const hours = Math.floor(minutes / 60);
	const rest = minutes % 60;
	return hours > 0 ? `${hours}h ${String(rest).padStart(2, '0')}m` : `${rest}m`;
};

/** mailto: link for a guest who wants more messages. */
export const guestMailto = (email: string) =>
	`mailto:${email}?subject=${encodeURIComponent('Qwythos guest access')}&body=${encodeURIComponent(
		"Hey! I ran out of my guest messages on Qwythos and would love a few more. Here's what I was working on: "
	)}`;

/** "4 hours", "hour", "90 minutes" — the pass length for prose ("every …"). */
export const formatGuestWindow = (seconds: number) => {
	const minutes = Math.round(Math.max(60, seconds) / 60);
	if (minutes % 60 === 0) {
		const hours = minutes / 60;
		return hours === 1 ? 'hour' : `${hours} hours`;
	}
	return `${minutes} minutes`;
};
