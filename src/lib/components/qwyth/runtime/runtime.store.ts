import { writable, type Writable } from 'svelte/store';

/**
 * Runtime state vector x_t = (m_t, e_t, f_t, s_t) mapped to visual state y_t.
 * Driven strictly by real conversation/execution signals, never fake timers.
 */
export type QwythSurfaceState =
	| 'idle'
	| 'hover'
	| 'focused'
	| 'reasoning'
	| 'streaming'
	| 'imagen'
	| 'executing'
	| 'completed'
	| 'error'
	| 'cancelled';

export interface QwythRuntimeSnapshot {
	/** m_t: active model name or identifier */
	modelName: string;
	/** s_t: response streaming in progress */
	streaming: boolean;
	/** e_t: Imagen generation or edit in progress */
	imagenActive: boolean;
	/** e_t: Code execution / interpreter in progress */
	codeExecActive: boolean;
	/** f_t: prompt composer focused */
	composerFocused: boolean;
	/** Last observed error flag */
	hasError: boolean;
}

export const INITIAL_QWYTH_RUNTIME: QwythRuntimeSnapshot = {
	modelName: '',
	streaming: false,
	imagenActive: false,
	codeExecActive: false,
	composerFocused: false,
	hasError: false
};

export const qwythRuntime: Writable<QwythRuntimeSnapshot> = writable({
	...INITIAL_QWYTH_RUNTIME
});

export function updateQwythRuntime(partial: Partial<QwythRuntimeSnapshot>): void {
	qwythRuntime.update((current) => ({ ...current, ...partial }));
}

export interface MessageLike {
	done?: boolean;
	error?: unknown;
	content?: string;
	statusHistory?: Array<{
		action?: string;
		description?: string;
		done?: boolean;
		hidden?: boolean;
	}>;
	code_executions?: Array<{
		result?: unknown;
	}>;
}

/**
 * Derive a deterministic surface illumination state from a real message record.
 */
export function deriveMessageSurfaceState(message: MessageLike | null | undefined): QwythSurfaceState {
	if (!message) return 'idle';
	if (message.error) return 'error';

	const statuses = Array.isArray(message.statusHistory) ? message.statusHistory : [];
	const activeStatus = [...statuses].reverse().find((status) => status && status.done === false);

	if (activeStatus) {
		const action = String(activeStatus.action ?? '').toLowerCase();
		const desc = String(activeStatus.description ?? '').toLowerCase();
		if (
			action.includes('image') ||
			desc.includes('creating image') ||
			desc.includes('editing image') ||
			desc.includes('generating image')
		) {
			return 'imagen';
		}
		if (
			action.includes('code') ||
			action.includes('exec') ||
			desc.includes('executing') ||
			desc.includes('running code')
		) {
			return 'executing';
		}
		if (
			action.includes('reason') ||
			action.includes('think') ||
			action.includes('web_search') ||
			desc.includes('searching') ||
			desc.includes('thinking')
		) {
			return 'reasoning';
		}
	}

	const codeExecs = Array.isArray(message.code_executions) ? message.code_executions : [];
	if (codeExecs.some((exec) => exec && exec.result == null)) {
		return 'executing';
	}

	if (message.done === false) {
		return 'streaming';
	}

	return 'idle';
}

/**
 * Derive the prompt composer's visual state from live composer + generation signals.
 */
export function deriveComposerSurfaceState(opts: {
	generating?: boolean;
	imageGenerationEnabled?: boolean;
	codeInterpreterEnabled?: boolean;
	focused?: boolean;
}): QwythSurfaceState {
	if (opts.generating) {
		if (opts.imageGenerationEnabled) return 'imagen';
		if (opts.codeInterpreterEnabled) return 'executing';
		return 'streaming';
	}
	if (opts.imageGenerationEnabled) return 'imagen';
	if (opts.focused) return 'focused';
	return 'idle';
}

export type FollowUpIconKind = 'image' | 'code' | 'music' | 'spark' | 'layout' | 'cursor' | 'question';

/**
 * Classify a follow-up prompt into a crisp contextual icon without external dependencies.
 */
export function classifyFollowUpIcon(prompt: string): FollowUpIconKind {
	const text = (prompt || '').toLowerCase();
	if (/\b(music|audio|sound|voice|sfx|effect)\b/.test(text)) return 'music';
	if (/\b(image|illustration|artwork|photo|portrait|picture|background|theme|colour|color)\b/.test(text))
		return 'image';
	if (/\b(code|component|svelte|html|css|script|function|api|compile|python|sql|refactor|test)\b/.test(text))
		return 'code';
	if (/\b(mobile|responsive|layout|grid|screen|viewport|menu|sidebar|panel|dialog|modal)\b/.test(text))
		return 'layout';
	if (/\b(cursor|hover|animate|animation|click|interactive|button)\b/.test(text)) return 'cursor';
	if (/\b(optimise|optimize|improve|enhance|upgrade|create|generate|add)\b/.test(text))
		return 'spark';
	return 'question';
}
