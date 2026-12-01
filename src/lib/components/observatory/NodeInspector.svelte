<script lang="ts">
	import {
		formatDurationMs,
		formatNumber,
		formatObservatoryDate,
		formatObservatoryLabel,
		formatObservatoryStatus,
		type ObservatoryEvent,
		type ObservatoryProvenance,
		type ObservatoryUsage
	} from '$lib/apis/observatory';

	export let events: ObservatoryEvent[] = [];
	export let selectedEvent: ObservatoryEvent | null = null;
	export let provenance: ObservatoryProvenance | undefined = undefined;
	export let onSelect: (event: ObservatoryEvent) => void = () => {};

	const handleSelectChange = (e: Event) => {
		const id = (e.currentTarget as HTMLSelectElement).value;
		const match = events.find((item) => item.id === id);
		if (match) onSelect(match);
	};

	const optionLabel = (event: ObservatoryEvent): string => {
		if (event.type === 'model' && typeof event.metadata?.model_id === 'string') {
			return `${event.label} — ${event.metadata.model_id}`;
		}
		return event.label;
	};

	const categoryTag = (type: string): string => {
		switch (type) {
			case 'input':
				return 'INPUT';
			case 'context':
				return 'STATE';
			case 'web_search':
			case 'tool':
				return 'TOOL';
			case 'retrieval':
				return 'RETRIEVER';
			case 'model':
				return 'LLM';
			case 'response':
				return 'OUTPUT';
			default:
				return (type || 'EVENT').toUpperCase();
		}
	};

	const categoryTone = (type: string): string => {
		switch (type) {
			case 'context':
				return 'context';
			case 'web_search':
			case 'tool':
				return 'tool';
			case 'retrieval':
				return 'retrieval';
			case 'model':
			case 'response':
				return 'model';
			default:
				return 'input';
		}
	};

	const statusTone = (status?: string | null): 'ok' | 'err' | 'warn' | 'neutral' => {
		if (status === 'completed') return 'ok';
		if (status === 'error' || status === 'failed') return 'err';
		if (status === 'not_completed' || status === 'in_progress') return 'warn';
		return 'neutral';
	};

	const formatValue = (value: unknown): string => {
		if (typeof value === 'boolean') return value ? 'Yes' : 'No';
		if (typeof value === 'number') return formatNumber(value);
		if (typeof value === 'object' && value !== null) return JSON.stringify(value, null, 2);
		return String(value);
	};

	$: currentIndex = selectedEvent ? events.findIndex((item) => item.id === selectedEvent?.id) : -1;
	$: canStepPrev = currentIndex > 0;
	$: canStepNext = currentIndex >= 0 && currentIndex < events.length - 1;

	const stepNode = (delta: number) => {
		if (currentIndex < 0) return;
		const target = events[currentIndex + delta];
		if (target) onSelect(target);
	};

	$: usage = (selectedEvent?.metadata?.usage ?? null) as ObservatoryUsage | null;
	$: durationLabel = formatDurationMs(usage?.duration_ms);
	$: extraMetadata = Object.entries(selectedEvent?.metadata ?? {}).filter(
		([key, value]) => key !== 'usage' && value !== null && value !== undefined && value !== ''
	);
</script>

<aside class="inspector-card" aria-label="Event details">
	<div class="inspector-header">
		<label for="observatory-node-select" class="inspector-title">Inspect node</label>
		<div class="step-controls">
			<button
				type="button"
				class="step-btn"
				disabled={!canStepPrev}
				aria-label="Previous node"
				title="Previous node"
				on:click={() => stepNode(-1)}
			>
				<svg viewBox="0 0 16 16" class="size-3.5" fill="none" stroke="currentColor" stroke-width="1.8">
					<path d="M10 3.5L5.5 8 10 12.5" stroke-linecap="round" stroke-linejoin="round" />
				</svg>
			</button>
			<button
				type="button"
				class="step-btn"
				disabled={!canStepNext}
				aria-label="Next node"
				title="Next node"
				on:click={() => stepNode(1)}
			>
				<svg viewBox="0 0 16 16" class="size-3.5" fill="none" stroke="currentColor" stroke-width="1.8">
					<path d="M6 3.5L10.5 8 6 12.5" stroke-linecap="round" stroke-linejoin="round" />
				</svg>
			</button>
		</div>
	</div>

	<div class="inspector-body">
		{#if events.length}
			<select
				id="observatory-node-select"
				class="node-select"
				value={selectedEvent?.id ?? ''}
				on:change={handleSelectChange}
			>
				{#each events as item (item.id)}
					<option value={item.id}>{optionLabel(item)}</option>
				{/each}
			</select>
		{/if}

		{#if selectedEvent}
			<div class="node-section">
				<div class="node-tag tone-{categoryTone(selectedEvent.type)}">
					<span class="tag-dot" aria-hidden="true"></span>
					<span>{categoryTag(selectedEvent.type)}</span>
				</div>
				<h4 class="node-name">
					{selectedEvent.type === 'model' && typeof selectedEvent.metadata?.model_id === 'string'
						? selectedEvent.metadata.model_id
						: selectedEvent.label}
				</h4>
				{#if selectedEvent.description}
					<p class="node-desc">{selectedEvent.description}</p>
				{/if}
			</div>

			<dl class="kv-grid">
				{#if typeof usage?.input_tokens === 'number'}
					<div class="kv-row">
						<dt>Input</dt>
						<dd class="tabular-nums">{formatNumber(usage.input_tokens)} tokens</dd>
					</div>
				{/if}
				{#if typeof usage?.output_tokens === 'number'}
					<div class="kv-row">
						<dt>Output</dt>
						<dd class="tabular-nums">{formatNumber(usage.output_tokens)} tokens</dd>
					</div>
				{/if}
				{#if typeof usage?.total_tokens === 'number' && typeof usage?.input_tokens !== 'number'}
					<div class="kv-row">
						<dt>Tokens</dt>
						<dd class="tabular-nums">{formatNumber(usage.total_tokens)}</dd>
					</div>
				{/if}
				{#if durationLabel}
					<div class="kv-row">
						<dt>Duration</dt>
						<dd class="tabular-nums">{durationLabel}</dd>
					</div>
				{/if}
				{#if typeof usage?.tokens_per_second === 'number'}
					<div class="kv-row">
						<dt>Speed</dt>
						<dd class="tabular-nums">{usage.tokens_per_second} tok/s</dd>
					</div>
				{/if}
				{#if typeof usage?.total_cost === 'number'}
					<div class="kv-row">
						<dt>Cost</dt>
						<dd class="tabular-nums">${usage.total_cost.toFixed(4)}</dd>
					</div>
				{/if}
				<div class="kv-row">
					<dt>Status</dt>
					<dd>
						<span class="status-pill status-{statusTone(selectedEvent.status)}">
							<span class="pill-dot" aria-hidden="true"></span>
							{formatObservatoryStatus(selectedEvent.status)}
						</span>
					</dd>
				</div>
			</dl>

			<div class="details-block">
				<h5 class="details-heading">Details</h5>
				<dl class="kv-grid">
					<div class="kv-row">
						<dt>{selectedEvent.type === 'response' ? 'Created' : 'Recorded'}</dt>
						<dd>{formatObservatoryDate(selectedEvent.timestamp)}</dd>
					</div>
					{#each extraMetadata as [key, value] (key)}
						<div class="kv-row">
							<dt>{formatObservatoryLabel(key)}</dt>
							<dd><pre>{formatValue(value)}</pre></dd>
						</div>
					{/each}
				</dl>
			</div>
		{:else}
			<p class="inspector-empty">Select a recorded node to inspect its details.</p>
		{/if}

		<p class="provenance-footnote">
			{provenance?.note ??
				'Summarized from saved chat messages. Stage grouping does not prove exact execution order or span parentage.'}
		</p>
	</div>
</aside>

<style>
	.inspector-card {
		min-width: 0;
		display: flex;
		flex-direction: column;
		border: 1px solid #e5e7eb;
		border-radius: 1rem;
		overflow: hidden;
		background: rgba(255, 255, 255, 0.72);
	}
	:global(.dark) .inspector-card {
		border-color: #23293a;
		background: #10131c;
	}

	.inspector-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.75rem;
		padding: 0.9rem 1.05rem;
		border-bottom: 1px solid #e5e7eb;
	}
	:global(.dark) .inspector-header {
		border-color: #1f2534;
	}
	.inspector-title {
		font-size: 0.88rem;
		font-weight: 650;
		color: #0f172a;
	}
	:global(.dark) .inspector-title {
		color: #f1f5f9;
	}

	.step-controls {
		display: inline-flex;
		gap: 0.3rem;
	}
	.step-btn {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		width: 1.7rem;
		height: 1.7rem;
		border-radius: 0.45rem;
		border: 1px solid #e2e8f0;
		background: #ffffff;
		color: #475569;
		transition: background 0.12s ease, color 0.12s ease;
	}
	:global(.dark) .step-btn {
		border-color: #262d3f;
		background: #161b27;
		color: #cbd5e1;
	}
	.step-btn:hover:not(:disabled) {
		background: #f1f5f9;
		color: #0f172a;
	}
	:global(.dark) .step-btn:hover:not(:disabled) {
		background: #202738;
		color: #ffffff;
	}
	.step-btn:disabled {
		opacity: 0.38;
		cursor: not-allowed;
	}

	.inspector-body {
		flex: 1;
		display: flex;
		flex-direction: column;
		gap: 0.95rem;
		padding: 1rem 1.05rem;
	}

	.node-select {
		width: 100%;
		min-height: 2.3rem;
		border-radius: 0.65rem;
		border: 1px solid #d1d5db;
		background: #ffffff;
		padding: 0.35rem 0.65rem;
		font-size: 0.8rem;
		font-weight: 500;
		color: #111827;
	}
	:global(.dark) .node-select {
		border-color: #293145;
		background: #151925;
		color: #f3f4f6;
	}
	.node-select:focus-visible {
		outline: 2px solid #6366f1;
		outline-offset: 2px;
	}

	.node-section {
		padding-bottom: 0.85rem;
		border-bottom: 1px solid #e5e7eb;
	}
	:global(.dark) .node-section {
		border-color: #1f2534;
	}
	.node-tag {
		--tag-color: #64748b;
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		font-size: 0.66rem;
		font-weight: 700;
		letter-spacing: 0.06em;
		color: var(--tag-color);
	}
	.tone-context { --tag-color: #6366f1; }
	.tone-tool { --tag-color: #d97706; }
	.tone-retrieval { --tag-color: #7c3aed; }
	.tone-model { --tag-color: #059669; }
	:global(.dark) .tone-input { --tag-color: #94a3b8; }
	:global(.dark) .tone-context { --tag-color: #8b95ff; }
	:global(.dark) .tone-tool { --tag-color: #fbbf24; }
	:global(.dark) .tone-retrieval { --tag-color: #c4b5fd; }
	:global(.dark) .tone-model { --tag-color: #34d399; }

	.tag-dot {
		width: 0.42rem;
		height: 0.42rem;
		border-radius: 999px;
		background: var(--tag-color);
	}
	.node-name {
		margin-top: 0.3rem;
		font-size: 0.96rem;
		font-weight: 650;
		color: #0f172a;
		overflow-wrap: anywhere;
	}
	:global(.dark) .node-name {
		color: #f8fafc;
	}
	.node-desc {
		margin-top: 0.35rem;
		font-size: 0.77rem;
		line-height: 1.25rem;
		color: #64748b;
		overflow-wrap: anywhere;
	}
	:global(.dark) .node-desc {
		color: #9ca3af;
	}

	.kv-grid {
		display: flex;
		flex-direction: column;
		gap: 0.55rem;
	}
	.kv-row {
		display: grid;
		grid-template-columns: minmax(76px, 92px) minmax(0, 1fr);
		align-items: center;
		gap: 0.65rem;
		font-size: 0.78rem;
	}
	.kv-row dt {
		color: #64748b;
	}
	:global(.dark) .kv-row dt {
		color: #8b95a8;
	}
	.kv-row dd {
		color: #0f172a;
		font-weight: 500;
		overflow-wrap: anywhere;
	}
	:global(.dark) .kv-row dd {
		color: #e2e8f0;
	}
	.kv-row pre {
		white-space: pre-wrap;
		font: inherit;
	}

	.status-pill {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		padding: 0.16rem 0.6rem;
		border-radius: 999px;
		font-size: 0.7rem;
		font-weight: 600;
	}
	.pill-dot {
		width: 0.38rem;
		height: 0.38rem;
		border-radius: 999px;
		background: currentColor;
	}
	.status-ok {
		background: #ecfdf5;
		color: #047857;
		border: 1px solid #a7f3d0;
	}
	:global(.dark) .status-ok {
		background: rgba(16, 185, 129, 0.14);
		color: #34d399;
		border-color: rgba(16, 185, 129, 0.32);
	}
	.status-err {
		background: #fef2f2;
		color: #b91c1c;
		border: 1px solid #fecaca;
	}
	:global(.dark) .status-err {
		background: rgba(239, 68, 68, 0.15);
		color: #f87171;
		border-color: rgba(239, 68, 68, 0.32);
	}
	.status-warn {
		background: #fffbeb;
		color: #b45309;
		border: 1px solid #fde68a;
	}
	:global(.dark) .status-warn {
		background: rgba(245, 158, 11, 0.15);
		color: #fbbf24;
		border-color: rgba(245, 158, 11, 0.32);
	}
	.status-neutral {
		background: #f1f5f9;
		color: #475569;
		border: 1px solid #cbd5e1;
	}
	:global(.dark) .status-neutral {
		background: rgba(148, 163, 184, 0.12);
		color: #cbd5e1;
		border-color: rgba(148, 163, 184, 0.25);
	}

	.details-block {
		padding-top: 0.85rem;
		border-top: 1px solid #e5e7eb;
	}
	:global(.dark) .details-block {
		border-color: #1f2534;
	}
	.details-heading {
		margin-bottom: 0.6rem;
		font-size: 0.78rem;
		font-weight: 650;
		color: #0f172a;
	}
	:global(.dark) .details-heading {
		color: #e2e8f0;
	}

	.inspector-empty {
		font-size: 0.8rem;
		color: #64748b;
	}
	:global(.dark) .inspector-empty {
		color: #94a3b8;
	}

	.provenance-footnote {
		margin-top: auto;
		padding-top: 0.65rem;
		border-top: 1px solid #f1f5f9;
		font-size: 0.7rem;
		line-height: 1.1rem;
		color: #64748b;
	}
	:global(.dark) .provenance-footnote {
		border-color: #1c2230;
		color: #818ca0;
	}
</style>
