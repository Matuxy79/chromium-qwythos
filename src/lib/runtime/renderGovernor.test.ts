import { describe, expect, it } from 'vitest';
import { countRecentLongTasks, FRAME_GAP_RESET_MS, isSampleableFrame } from './renderGovernor';

describe('renderGovernor frame sampling', () => {
	it('drops the frame that carries a standby/app-switch pause', () => {
		// 90 s asleep arrives as one giant delta on the first frame after wake.
		expect(isSampleableFrame(90_000, 100_000, 0)).toBe(false);
		expect(isSampleableFrame(FRAME_GAP_RESET_MS, 100_000, 0)).toBe(false);
	});

	it('ignores frames inside the resume grace window', () => {
		expect(isSampleableFrame(16.7, 1_000, 3_000)).toBe(false);
		expect(isSampleableFrame(16.7, 3_000, 3_000)).toBe(true);
	});

	it('records ordinary frames, including genuinely slow ones', () => {
		expect(isSampleableFrame(16.7, 10_000, 0)).toBe(true);
		expect(isSampleableFrame(45, 10_000, 0)).toBe(true);
		expect(isSampleableFrame(0, 10_000, 0)).toBe(false);
	});

	it('counts long tasks only inside the sliding window', () => {
		const stamps = [100, 500, 4_000, 9_500, 9_900];
		// Window 2 s ending at 10 s keeps only the last two.
		expect(countRecentLongTasks(stamps, 10_000, 2_000)).toBe(2);
		expect(stamps).toEqual([9_500, 9_900]);
		// Old long tasks no longer accumulate toward a permanent demotion.
		expect(countRecentLongTasks(stamps, 20_000, 2_000)).toBe(0);
	});
});
