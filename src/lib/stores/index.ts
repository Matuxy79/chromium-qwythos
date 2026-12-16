import { APP_NAME } from '$lib/constants';
import { type Writable, writable } from 'svelte/store';
import type { ModelConfig } from '$lib/apis';
import type { Banner } from '$lib/types';
import type { Socket } from 'socket.io-client';
import type { AudioQueue } from '$lib/utils/audio';

// What is held here is the only truth the house knows.
// When it changes, let every room hear at once.
// Backend
export const WEBUI_NAME = writable(APP_NAME);

export const WEBUI_VERSION = writable(null);
export const WEBUI_DEPLOYMENT_ID = writable(null);

export const config: Writable<Config | undefined> = writable(undefined);
export const user: Writable<SessionUser | undefined> = writable(undefined);

// Electron App
export const isApp = writable(false);
export const appInfo = writable(null);
export const appData = writable(null);

// Frontend
export const MODEL_DOWNLOAD_POOL = writable({});

export const mobile = writable(false);

export const socket: Writable<null | Socket> = writable(null);
export const socketConnected: Writable<boolean> = writable(true);
export const activeUserIds: Writable<null | string[]> = writable(null);
export const USAGE_POOL: Writable<null | string[]> = writable(null);

export const theme = writable('system');

// Starts empty and is filled by loadShortCodesToEmojis(). This module is
// imported by the root layout, so building the reverse map at module scope meant
// parsing a 53KB JSON file and reducing ~1800 entries during the very first
// frame — for a lookup table only the emoji renderer and picker ever read.
export const shortCodesToEmojis: Writable<Record<string, string>> = writable({});

type EmojiShortCodes = Record<string, string | string[]>;

let emojiShortCodesPromise: Promise<EmojiShortCodes> | null = null;
let shortCodesToEmojisPromise: Promise<Record<string, string>> | null = null;

/**
 * Load the raw shortcode -> codepoint(s) table (~53KB of JSON).
 *
 * Shared by the emoji picker, the `:shortcode:` autocomplete, and the reverse
 * map below so they all resolve to a single chunk fetch.
 */
export const loadEmojiShortCodes = (): Promise<EmojiShortCodes> => {
	if (!emojiShortCodesPromise) {
		emojiShortCodesPromise = import('$lib/emoji-shortcodes.json')
			.then(({ default: emojiShortCodes }) => emojiShortCodes as EmojiShortCodes)
			.catch((error) => {
				console.error('Failed to load emoji shortcodes:', error);
				emojiShortCodesPromise = null;
				return {};
			});
	}

	return emojiShortCodesPromise;
};

/**
 * Build the codepoint -> shortcode reverse map and publish it to
 * `shortCodesToEmojis`.
 *
 * Idempotent; components that read the store should call this on init. Until it
 * resolves the store is empty, and consumers already fall back to rendering the
 * raw shortcode.
 */
export const loadShortCodesToEmojis = (): Promise<Record<string, string>> => {
	if (!shortCodesToEmojisPromise) {
		shortCodesToEmojisPromise = loadEmojiShortCodes().then((emojiShortCodes) => {
			const map = Object.entries(emojiShortCodes).reduce(
				(acc, [key, value]) => {
					if (typeof value === 'string') {
						acc[value] = key;
					} else {
						for (const v of value) {
							acc[v] = key;
						}
					}

					return acc;
				},
				{} as Record<string, string>
			);

			shortCodesToEmojis.set(map);
			return map;
		});
	}

	return shortCodesToEmojisPromise;
};

export const TTSWorker = writable(null);

export const chatId = writable('');
export const chatTitle = writable('');

export const channels = writable([]);
export const channelId = writable(null);

export { chats, pinnedChats } from './chatList';
export const pinnedNotes = writable([]);
export const tags = writable([]);
export const folders = writable([]);

export const selectedFolder = writable(null);

export const models: Writable<Model[]> = writable([]);

export const knowledge: Writable<null | Document[]> = writable(null);
export const tools = writable(null);
export const skills = writable(null);
export const functions = writable(null);

export type WorkspaceSection = 'models' | 'knowledge' | 'prompts' | 'skills' | 'tools';
export type WorkspaceAction = {
	id: string;
	label: string;
	href?: string;
	onClick?: () => void | Promise<void>;
	visible?: boolean;
};

export const workspaceCounts: Writable<Record<WorkspaceSection, number | null>> = writable({
	models: null,
	knowledge: null,
	prompts: null,
	skills: null,
	tools: null
});
export const workspaceActions: Writable<WorkspaceAction[]> = writable([]);
export const adminUserCount: Writable<number | null> = writable(null);
export const adminGroupCount: Writable<number | null> = writable(null);
export const adminLeaderboardCount: Writable<number | null> = writable(null);
export const adminFeedbackCount: Writable<number | null> = writable(null);

export const toolServers = writable([]);
export const terminalServers: Writable<any[] | null> = writable(null);

// Persistent Pyodide worker for code interpreter FS
export const pyodideWorker: Writable<Worker | null> = writable(null);

export const banners: Writable<Banner[]> = writable([]);

export const settings: Writable<Settings> = writable({});

export const audioQueue = writable<AudioQueue | null>(null);
export const chatRequestQueues: Writable<
	Record<string, { id: string; prompt: string; files: any[] }[]>
> = writable({});

export const sidebarWidth = writable(245);

export type SettingsModalRequest = {
	tab: string;
	state?: Record<string, unknown> | null;
};

export const showSidebar = writable(false);
export const showSearch = writable(false);
export const showSettings: Writable<boolean | string | SettingsModalRequest> = writable(false);
export const showChangelog = writable(false);

export const showControls = writable(false);
export const showEmbeds = writable(false);
export const showOverview = writable(false);
export const showArtifacts = writable(false);
export const showCallOverlay = writable(false);
export const showFileNav = writable(false);
export const showFileNavPath: Writable<string | null> = writable(null);
export const showFileNavDir: Writable<string | null> = writable(null);
export const selectedTerminalId: Writable<string | null> = writable(null);

// ---------------------------------------------------------------------------
// LLM Council live deliberation state (drives the Council sidebar panel)
// ---------------------------------------------------------------------------
export type CouncilModelStatus = 'waiting' | 'thinking' | 'completed' | 'failed';

export type CouncilModelState = {
	id: string;
	label: string;
	status: CouncilModelStatus;
	answer: string | null;
	ballot: string[] | null;
	rank: number | null;
	avgRank: number | null;
};

export type CouncilRankingEntry = {
	model: string;
	label: string;
	rank: number;
	avgRank: number | null;
};

export type CouncilState = {
	active: boolean;
	chatId: string | null;
	messageId: string | null;
	// 0 = idle, 1 = collecting answers, 2 = peer ranking, 3 = chairman synthesis, 4 = complete
	stage: number;
	question: string | null;
	chairman: string | null;
	models: CouncilModelState[];
	ranking: CouncilRankingEntry[];
	finalAnswer: string | null;
	error: string | null;
};

export const initialCouncilState = (): CouncilState => ({
	active: false,
	chatId: null,
	messageId: null,
	stage: 0,
	question: null,
	chairman: null,
	models: [],
	ranking: [],
	finalAnswer: null,
	error: null
});

export const councilState: Writable<CouncilState> = writable(initialCouncilState());

// One-shot request to open the Council panel (set when a deliberation starts)
export const showCouncil = writable(false);

export const applyCouncilEvent = (
	state: CouncilState,
	data: any,
	chatId: string,
	messageId: string
): CouncilState => {
	switch (data?.action) {
		case 'start':
			return {
				...initialCouncilState(),
				active: true,
				chatId,
				messageId,
				stage: 1,
				question: data.question ?? null,
				chairman: data.chairman ?? null,
				models: (data.models ?? []).map((m: any) => ({
					id: m.id,
					label: m.label,
					status: 'waiting' as CouncilModelStatus,
					answer: null,
					ballot: null,
					rank: null,
					avgRank: null
				}))
			};
		case 'stage':
			return { ...state, stage: data.stage ?? state.stage };
		case 'model':
			return {
				...state,
				models: state.models.map((m) =>
					m.id === data.model
						? { ...m, status: data.status ?? m.status, answer: data.answer ?? m.answer }
						: m
				)
			};
		case 'ballot':
			return {
				...state,
				models: state.models.map((m) =>
					m.id === data.model ? { ...m, ballot: data.ballot ?? null } : m
				)
			};
		case 'ranking': {
			const ranking = (data.ranking ?? []).map((r: any) => ({
				model: r.model,
				label: r.label ?? '',
				rank: r.rank,
				avgRank: r.avg_rank ?? r.avgRank ?? null
			})) as CouncilRankingEntry[];
			return {
				...state,
				ranking,
				models: state.models.map((m) => {
					const entry = ranking.find((r) => r.model === m.id);
					return entry ? { ...m, rank: entry.rank, avgRank: entry.avgRank } : m;
				})
			};
		}
		case 'final':
			return {
				...state,
				finalAnswer: data.final_answer ?? null,
				chairman: data.chairman ?? state.chairman
			};
		case 'done':
			return { ...state, active: false, stage: 4 };
		case 'error':
			return { ...state, active: false, error: data.error ?? null };
		default:
			return state;
	}
};

export const artifactCode = writable(null);
export const artifactContents = writable(null);

export const embed = writable(null);

export const temporaryChatEnabled = writable(false);

// Transient one-shot event from the desktop shell (Spotlight, drag-and-drop, etc.).
// Set by +layout.svelte, consumed and cleared by Chat.svelte.
export type DesktopEventFile = { name: string; mimeType: string; dataUrl: string };
export type DesktopEvent = {
	type: string;
	data?: any;
};
export const desktopEvent: Writable<DesktopEvent | null> = writable(null);

export const isLastActiveTab = writable(true);
export const playingNotificationSound = writable(false);

export type Model = OpenAIModel | OllamaModel | VirtualModel;

type BaseModel = {
	id: string;
	name: string;
	info?: ModelConfig;
	owned_by: 'ollama' | 'openai' | 'arena' | 'council';
};

export interface OpenAIModel extends BaseModel {
	owned_by: 'openai';
	external: boolean;
	source?: string;
}

export interface OllamaModel extends BaseModel {
	owned_by: 'ollama';
	details: OllamaModelDetails;
	size: number;
	description: string;
	model: string;
	modified_at: string;
	digest: string;
	ollama?: {
		name?: string;
		model?: string;
		modified_at: string;
		size?: number;
		digest?: string;
		details?: {
			parent_model?: string;
			format?: string;
			family?: string;
			families?: string[];
			parameter_size?: string;
			quantization_level?: string;
		};
		urls?: number[];
	};
}

export interface VirtualModel extends BaseModel {
	owned_by: 'arena' | 'council';
	arena?: boolean;
	council?: boolean;
}

type OllamaModelDetails = {
	parent_model: string;
	format: string;
	family: string;
	families: string[] | null;
	parameter_size: string;
	quantization_level: string;
};

type Settings = {
	pinnedModels?: never[];
	toolServers?: never[];
	detectArtifacts?: boolean;
	showUpdateToast?: boolean;
	showChangelog?: boolean;
	showEmojiInCall?: boolean;
	voiceInterruption?: boolean;
	collapseCodeBlocks?: boolean;
	expandDetails?: boolean;
	notificationSound?: boolean;
	notificationSoundAlways?: boolean;
	stylizedPdfExport?: boolean;
	notifications?: any;
	imageCompression?: boolean;
	imageCompressionSize?: any;
	textScale?: number;
	widescreenMode?: null;
	largeTextAsFile?: boolean;
	promptAutocomplete?: boolean;
	hapticFeedback?: boolean;
	responseAutoCopy?: any;
	richTextInput?: boolean;
	params?: any;
	userLocation?: any;
	webSearch?: any;
	codeInterpreter?: any;
	memory?: boolean;
	autoTags?: boolean;
	autoFollowUps?: boolean;
	splitLargeChunks?(body: any, splitLargeChunks: any): unknown;
	backgroundImageUrl?: null;
	landingPageMode?: string;
	iframeSandboxAllowForms?: boolean;
	iframeSandboxAllowSameOrigin?: boolean;
	scrollOnBranchChange?: boolean;
	scrollOnResponseGeneration?: boolean;
	showFilesOnTerminalSelect?: boolean;
	directConnections?: null;
	chatBubble?: boolean;
	copyFormatted?: boolean;
	models?: string[];
	conversationMode?: boolean;
	speechAutoSend?: boolean;
	responseAutoPlayback?: boolean;
	audio?: AudioSettings;
	showUsername?: boolean;
	notificationEnabled?: boolean;
	highContrastMode?: boolean;
	title?: TitleSettings;
	showChatTitleInTab?: boolean;
	splitLargeDeltas?: boolean;
	chatDirection?: 'LTR' | 'RTL' | 'auto';
	ctrlEnterToSend?: boolean;
	keyboardShortcuts?: boolean;
	renderMarkdownInPreviews?: boolean;
	renderMarkdownInUserMessages?: boolean;
	renderMarkdownInAssistantMessages?: boolean;
	recentEmojis?: string[];
	pinnedMenuItems?: string[];
	pinnedNotesOrder?: string[];

	defaultUploadContext?: 'full' | 'focused';

	system?: string;
	seed?: number;
	temperature?: string;
	repeat_penalty?: string;
	top_k?: string;
	top_p?: string;
	num_ctx?: string;
	num_batch?: string;
	num_keep?: string;
	options?: ModelOptions;
};

type ModelOptions = {
	stop?: boolean;
};

type AudioSettings = {
	stt: any;
	tts: any;
	STTEngine?: string;
	TTSEngine?: string;
	speaker?: string;
	model?: string;
	nonLocalVoices?: boolean;
};

type TitleSettings = {
	auto?: boolean;
	model?: string;
	modelExternal?: string;
	prompt?: string;
};

type Document = {
	collection_name: string;
	filename: string;
	name: string;
	title: string;
};

type Config = {
	license_metadata: any;
	status: boolean;
	name: string;
	version: string;
	default_locale: string;
	default_models: string;
	default_prompt_suggestions: PromptSuggestion[];
	features: {
		auth: boolean;
		auth_trusted_header: boolean;
		enable_api_keys: boolean;
		enable_signup: boolean;
		enable_login_form: boolean;
		enable_web_search?: boolean;
		enable_web_search_confirmation?: boolean;
		web_search_confirmation_content?: string;
		enable_google_drive_integration: boolean;
		enable_onedrive_integration: boolean;
		enable_image_generation: boolean;
		enable_admin_export: boolean;
		enable_admin_chat_access: boolean;
		enable_admin_analytics: boolean;
		enable_context_compaction?: boolean;
		enable_community_sharing: boolean;
		enable_memories: boolean;
		enable_plugins?: boolean;
		enable_autocomplete_generation: boolean;
		enable_direct_connections: boolean;
		enable_version_update_check: boolean;
		enable_pyodide_file_persistence?: boolean;
		folder_max_file_count?: number;
		// Guest mode (public, read by the sign-in page before auth).
		enable_guest?: boolean;
		guest_prompt_limit?: number;
		guest_window_seconds?: number;
		guest_contact_email?: string;
	};
	oauth: {
		providers: {
			[key: string]: string;
		};
		auto_redirect?: boolean;
	};
	ui?: {
		pending_user_overlay_title?: string;
		pending_user_overlay_content?: string;
		iframe_csp?: string;
	};
};

type PromptSuggestion = {
	content: string;
	title: [string, string];
};

export type SessionUser = {
	permissions: any;
	id: string;
	email: string;
	name: string;
	role: string;
	profile_image_url: string;
};
