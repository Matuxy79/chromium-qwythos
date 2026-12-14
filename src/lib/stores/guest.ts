import { writable, type Writable } from 'svelte/store';

// Guest mode state. A guest never receives a JWT; the session is a signed
// token persisted in localStorage and sent as the X-Guest-Session header.

export const isGuest: Writable<boolean> = writable(false);
export const guestSession: Writable<string> = writable('');
export const guestUsed: Writable<number> = writable(0);
export const guestLimit: Writable<number> = writable(3);
export const guestContactEmail: Writable<string> = writable('matuxynhoj@gmail.com');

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
};
