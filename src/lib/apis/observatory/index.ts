import { WEBUI_API_BASE_URL } from '$lib/constants';

export type ObservatoryUsage = {
	input_tokens?: number;
	output_tokens?: number;
	total_tokens?: number;
	duration_ms?: number;
	tokens_per_second?: number;
	total_cost?: number;
};

export type ObservatoryRun = {
	chat_id: string;
	message_id: string;
	chat_title?: string | null;
	model_id?: string | null;
	created_at?: number | string | null;
	status?: string | null;
	usage?: ObservatoryUsage | null;
	source_count?: number;
	file_count?: number;
	via?: 'model' | 'tool';
};

export type ObservatoryEvent = {
	id: string;
	type: string;
	label: string;
	description?: string | null;
	status?: string | null;
	timestamp?: number | string | null;
	metadata?: Record<string, unknown> | null;
};

export type ObservatoryProvenance = {
	source?: string;
	live?: boolean;
	ordering?: string;
	note?: string;
	limitations?: string;
};

export type ObservatoryRunPage = {
	runs: ObservatoryRun[];
	has_more: boolean;
	offset: number;
	limit: number;
};

export type ObservatoryRunDetails = {
	run: ObservatoryRun;
	events: ObservatoryEvent[];
	provenance?: ObservatoryProvenance;
};

export type ObservatoryMemoryPath = {
	path: string;
	type: 'user' | 'context';
	count: number;
	estimated_tokens: number;
	updated_at: number | null;
};

export type ObservatoryMemoryResponse = {
	enabled: boolean;
	compaction_enabled: boolean;
	compaction_token_threshold: number | null;
	totals: {
		total_memories: number;
		inspected_memories: number;
		user_memories: number;
		context_memories: number;
		estimated_tokens: number;
		path_groups_count: number;
		compacted_runs: number;
	};
	paths: ObservatoryMemoryPath[];
	recent_compactions: ObservatoryRun[];
	provenance?: ObservatoryProvenance;
};

export type ObservatoryRagResponse = {
	config: {
		vector_db: string;
		embedding_engine: string;
		chunk_size: number | null;
		chunk_overlap: number | null;
		top_k: number | null;
		hybrid_search: boolean;
		web_search_enabled: boolean;
		web_search_engine: string;
	};
	totals: {
		knowledge_bases: number;
		indexed_files: number;
		uploaded_files: number;
		inspected_runs: number;
		runs_with_sources: number;
		runs_with_files: number;
		total_recorded_sources: number;
	};
	knowledge_bases: Array<{
		id: string;
		name: string;
		file_count: number;
		updated_at: number | null;
	}>;
	recent_retrieval_runs: ObservatoryRun[];
	provenance?: ObservatoryProvenance;
};

export type ObservatoryConsensusResponse = {
	council_enabled: boolean;
	council_configured: boolean;
	chairman_model: string | null;
	roster: Array<{
		model_id: string;
		is_chairman: boolean;
	}>;
	totals: {
		inspected_runs: number;
		council_runs: number;
		completed_runs: number;
		error_runs: number;
		total_tokens: number;
	};
	recent_runs: ObservatoryRun[];
	provenance?: ObservatoryProvenance;
};

export type ObservatorySecurityResponse = {
	role: string;
	permissions: {
		features: Record<string, boolean>;
		workspace: Record<string, boolean>;
		chat: Record<string, boolean>;
	};
	telemetry: {
		otel_traces_enabled: boolean;
		otel_metrics_enabled: boolean;
		langfuse_configured: boolean;
		audit_log_level: string;
	};
	activity: {
		inspected_runs: number;
		completed_runs: number;
		error_runs: number;
		incomplete_runs: number;
		tool_calls_recorded: number;
		distinct_tools: Array<{ name: string; count: number }>;
	};
	recent_errors: ObservatoryRun[];
	provenance?: ObservatoryProvenance;
};

async function observatoryRequest<T>(path: string, token?: string): Promise<T> {
	const authToken = token ?? (typeof localStorage !== 'undefined' ? (localStorage.token ?? '') : '');
	const response = await fetch(`${WEBUI_API_BASE_URL}/observatory${path}`, {
		headers: { authorization: `Bearer ${authToken}` }
	});
	if (!response.ok) {
		if (response.status === 401 || response.status === 403) {
			throw new Error('You do not have access to this activity.');
		}
		if (response.status === 404) {
			throw new Error('This activity could not be found.');
		}
		throw new Error('Could not load recorded activity. Please try again.');
	}
	return await response.json();
}

export const getObservatoryRuns = (limit = 50, offset = 0, token?: string) =>
	observatoryRequest<ObservatoryRunPage>(`/runs?limit=${limit}&offset=${offset}`, token);

export const getObservatoryRunDetails = (chatId: string, messageId: string, token?: string) =>
	observatoryRequest<ObservatoryRunDetails>(
		`/runs/${encodeURIComponent(chatId)}/${encodeURIComponent(messageId)}`,
		token
	);

export const getObservatoryMemory = (token?: string) =>
	observatoryRequest<ObservatoryMemoryResponse>('/memory', token);

export const getObservatoryRag = (token?: string) =>
	observatoryRequest<ObservatoryRagResponse>('/rag', token);

export const getObservatoryConsensus = (token?: string) =>
	observatoryRequest<ObservatoryConsensusResponse>('/consensus', token);

export const getObservatorySecurity = (token?: string) =>
	observatoryRequest<ObservatorySecurityResponse>('/security', token);

export const formatObservatoryDate = (value?: number | string | null): string => {
	if (value === null || value === undefined || value === '') return 'Time not recorded';
	const numeric = typeof value === 'number' ? value : Number(value);
	const date = new Date(
		Number.isFinite(numeric) ? (numeric < 1e12 ? numeric * 1000 : numeric) : value
	);
	return Number.isNaN(date.getTime())
		? 'Time not recorded'
		: date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
};

export const formatObservatoryLabel = (value: string): string =>
	value.replace(/[_-]+/g, ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());

export const formatObservatoryStatus = (value?: string | null): string => {
	if (!value) return 'Not recorded';
	if (value === 'not_completed') return 'Incomplete when saved';
	if (value === 'running' || value === 'in_progress') return 'In progress when last saved';
	if (value === 'completed') return 'Completed';
	return formatObservatoryLabel(value);
};

export const formatNumber = (value: number): string => new Intl.NumberFormat().format(value);

export const formatDurationMs = (ms?: number | null): string | null => {
	if (typeof ms !== 'number' || !Number.isFinite(ms) || ms < 0) return null;
	if (ms < 1000) return `${Math.round(ms)} ms`;
	if (ms < 60_000) return `${(ms / 1000).toFixed(2)} s`;
	const minutes = Math.floor(ms / 60_000);
	const seconds = Math.round((ms % 60_000) / 1000);
	return `${minutes}m ${seconds}s`;
};

export const formatTokenSummary = (usage?: ObservatoryUsage | null): string | null => {
	if (!usage) return null;
	const parts: string[] = [];
	if (typeof usage.input_tokens === 'number') parts.push(`${formatNumber(usage.input_tokens)} in`);
	if (typeof usage.output_tokens === 'number') parts.push(`${formatNumber(usage.output_tokens)} out`);
	if (parts.length) return parts.join(' / ');
	if (typeof usage.total_tokens === 'number') return `${formatNumber(usage.total_tokens)} tokens`;
	return null;
};
