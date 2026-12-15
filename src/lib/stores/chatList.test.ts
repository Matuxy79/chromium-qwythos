import { beforeEach, describe, expect, it, vi } from 'vitest';
import { get } from 'svelte/store';

const api = vi.hoisted(() => ({
	getChatList: vi.fn(),
	getPinnedChatList: vi.fn()
}));

vi.mock('$lib/apis/chats', () => api);

describe('refreshChatList on a flaky network (phone waking from standby)', () => {
	beforeEach(() => {
		vi.resetModules();
		api.getChatList.mockReset();
		api.getPinnedChatList.mockReset();
		vi.spyOn(console, 'error').mockImplementation(() => {});
	});

	it('seeds an empty list when the very first load fails, so the sidebar never spins forever', async () => {
		const { refreshChatList, chats } = await import('./chatList');
		api.getChatList.mockRejectedValueOnce(new TypeError('Load failed'));

		const result = await refreshChatList('t');

		expect(result.accepted).toBe(false);
		expect(get(chats)).toEqual([]);
	});

	it('keeps the list on screen when a later refresh fails instead of blanking it', async () => {
		const { refreshChatList, chats } = await import('./chatList');
		const shown = [{ id: 'a' }, { id: 'b' }];
		api.getChatList.mockResolvedValueOnce(shown);
		await refreshChatList('t');

		api.getChatList.mockRejectedValueOnce(new TypeError('Load failed'));
		const result = await refreshChatList('t');

		expect(result.accepted).toBe(false);
		expect(get(chats)).toEqual(shown);
	});
});
