import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { get } from 'svelte/store';

const api = vi.hoisted(() => ({
	createGuestSession: vi.fn(),
	getGuestStatus: vi.fn()
}));

vi.mock('$lib/apis/guest', () => api);

const NOW = Date.UTC(2026, 11, 16, 12, 0, 0);
const HOUR = 60 * 60 * 1000;

const memoryStorage = () => {
	const data = new Map<string, string>();
	return {
		getItem: (key: string) => (data.has(key) ? data.get(key)! : null),
		setItem: (key: string, value: string) => void data.set(key, String(value)),
		removeItem: (key: string) => void data.delete(key),
		clear: () => data.clear()
	};
};

describe('guest pass store', () => {
	beforeEach(() => {
		vi.resetModules();
		vi.useFakeTimers();
		vi.setSystemTime(NOW);
		vi.stubGlobal('localStorage', memoryStorage());
		api.getGuestStatus.mockReset();
		vi.spyOn(console, 'warn').mockImplementation(() => {});
	});

	afterEach(() => {
		vi.useRealTimers();
		vi.unstubAllGlobals();
	});

	it('formats the countdown rounded up to the minute', async () => {
		const { formatGuestCountdown } = await import('./guest');
		expect(formatGuestCountdown(0)).toBe('0m');
		expect(formatGuestCountdown(-5_000)).toBe('0m');
		expect(formatGuestCountdown(59_000)).toBe('1m');
		expect(formatGuestCountdown(61_000)).toBe('2m');
		expect(formatGuestCountdown(HOUR + 3 * 60_000)).toBe('1h 03m');
		expect(formatGuestCountdown(2 * HOUR + 41 * 60_000)).toBe('2h 41m');
		expect(formatGuestCountdown(4 * HOUR)).toBe('4h 00m');
	});

	it('names the pass length for prose', async () => {
		const { formatGuestWindow } = await import('./guest');
		expect(formatGuestWindow(4 * 60 * 60)).toBe('4 hours');
		expect(formatGuestWindow(60 * 60)).toBe('hour');
		expect(formatGuestWindow(90 * 60)).toBe('90 minutes');
	});

	it("adopts the server's pass, timing the refill from reset_in (not the device clock)", async () => {
		const { applyGuestPass, guestUsed, guestLimit, guestResetAt, guestWindowSeconds } =
			await import('./guest');

		applyGuestPass({ used: 1, limit: 3, remaining: 2, window_seconds: 14_400, reset_in: 3_600 });

		expect(get(guestUsed)).toBe(1);
		expect(get(guestLimit)).toBe(3);
		expect(get(guestWindowSeconds)).toBe(14_400);
		expect(get(guestResetAt)).toBe(NOW + HOUR);
		expect(localStorage.getItem('guest_reset_at')).toBe(String(NOW + HOUR));
		expect(localStorage.getItem('guest_blocked')).toBeNull();
	});

	it('blocks when the pass is spent and unblocks when the server says it refilled', async () => {
		const { applyGuestPass, guestResetAt } = await import('./guest');

		applyGuestPass({ used: 3, limit: 3, remaining: 0, reset_in: 600 });
		expect(localStorage.getItem('guest_blocked')).toBe('1');

		applyGuestPass({ used: 0, limit: 3, remaining: 3, reset_in: null });
		expect(localStorage.getItem('guest_blocked')).toBeNull();
		expect(get(guestResetAt)).toBe(0);
		expect(localStorage.getItem('guest_reset_at')).toBeNull();
	});

	it('keeps a pass about to lapse open for a second instead of reading as "no pass"', async () => {
		const { applyGuestPass, guestResetAt } = await import('./guest');
		applyGuestPass({ used: 3, limit: 3, remaining: 0, reset_in: 0 });
		expect(get(guestResetAt)).toBe(NOW + 1_000);
	});

	it('reads an older server payload (no used / reset_in) from remaining', async () => {
		const { applyGuestPass, guestUsed, guestResetAt } = await import('./guest');
		guestResetAt.set(NOW + HOUR);

		applyGuestPass({ limit: 3, remaining: 1 });

		expect(get(guestUsed)).toBe(2);
		expect(get(guestResetAt)).toBe(NOW + HOUR);
	});

	it('starts the timer with the first send and keeps it on later sends', async () => {
		const { recordGuestSend, guestUsed, guestResetAt } = await import('./guest');

		recordGuestSend();
		expect(get(guestUsed)).toBe(1);
		expect(get(guestResetAt)).toBe(NOW + 4 * HOUR);

		vi.setSystemTime(NOW + HOUR);
		recordGuestSend();
		recordGuestSend();
		expect(get(guestUsed)).toBe(3);
		expect(get(guestResetAt)).toBe(NOW + 4 * HOUR);
		expect(localStorage.getItem('guest_blocked')).toBe('1');
	});

	it('refills locally on boot when the saved timer ran out while the tab was closed', async () => {
		localStorage.setItem('guest_limit', '3');
		localStorage.setItem('guest_used', '3');
		localStorage.setItem('guest_reset_at', String(NOW - 1_000));
		localStorage.setItem('guest_blocked', '1');
		const { restoreGuestPass, guestUsed, guestResetAt } = await import('./guest');

		restoreGuestPass();

		expect(get(guestUsed)).toBe(0);
		expect(get(guestResetAt)).toBe(0);
		expect(localStorage.getItem('guest_blocked')).toBeNull();
	});

	it('keeps a spent pass blocked on boot while its timer is still running', async () => {
		localStorage.setItem('guest_limit', '3');
		localStorage.setItem('guest_used', '3');
		localStorage.setItem('guest_reset_at', String(NOW + HOUR));
		localStorage.setItem('guest_blocked', '1');
		const { restoreGuestPass, guestUsed, guestResetAt } = await import('./guest');

		restoreGuestPass();

		expect(get(guestUsed)).toBe(3);
		expect(get(guestResetAt)).toBe(NOW + HOUR);
		expect(localStorage.getItem('guest_blocked')).toBe('1');
	});

	it('spaces out unforced syncs after failures, but a forced sync always asks', async () => {
		localStorage.setItem('guest_session', 'tok');
		const { syncGuestStatus } = await import('./guest');
		api.getGuestStatus.mockRejectedValue(new TypeError('Load failed'));

		expect(await syncGuestStatus()).toBe(false);
		expect(api.getGuestStatus).toHaveBeenCalledTimes(1);

		// Within the backoff (20 s after one failure): skipped.
		vi.setSystemTime(NOW + 15_000);
		expect(await syncGuestStatus()).toBe(false);
		expect(api.getGuestStatus).toHaveBeenCalledTimes(1);

		// Forced (boot, after a send): asks regardless.
		expect(await syncGuestStatus({ force: true })).toBe(false);
		expect(api.getGuestStatus).toHaveBeenCalledTimes(2);

		api.getGuestStatus.mockResolvedValueOnce({ used: 0, limit: 3, remaining: 3, reset_in: null });
		vi.setSystemTime(NOW + 15_000 + 41_000);
		expect(await syncGuestStatus()).toBe(true);
		expect(api.getGuestStatus).toHaveBeenCalledTimes(3);
	});
});
