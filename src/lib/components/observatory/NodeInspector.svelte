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

	$: usage = (selectedEvent?.metadata?.usage ?? null) as ObservatoryUsage | null;
	$: durationLabel = formatDurationMs(usage?.duration_ms);
	$: extraMetadata = Object.entries(selectedEvent?.metadata ?? {}).filter(
		([key, value]) => key !== 'usage' && value !== null && value !== undefined && value !== ''
	);
</script>

<aside class="inspector" aria-label="Event details">
	<div class="inspector-top">
		<label for="observatory-node-select" class="inspector-heading">Inspect node</label>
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
	</div>

	{#if selectedEvent}
		<div class="node-card">
			<div class="node-card-head">
				<div class="min-w-0">
					<div class="inspector-label">{formatObservatoryLabel(selectedEvent.type || 'event')}</div>
					<h4>{selectedEvent.type === 'model' && typeof selectedEvent.metadata?.model_id === 'string' ? selectedEvent.metadata.model_id : selectedEvent.label}</h4>
				</div>
				<span class="status-pill status-{statusTone(selectedEvent.status)}">
					{formatObservatoryStatus(selectedEvent.status)}
				</span>
			</div>

			{#if selectedEvent.description}
				<p class="inspector-description">{selectedEvent.description}</p>
			{/if}

			{#if usage}
				<div class="telemetry-box">
					{#if durationLabel}
						<div class="telemetry-row">
							<span>Duration</span>
							<strong class="tabular-nums">{durationLabel}</strong>
						</div>
					{/if}
					{#if typeof usage.tokens_per_second === 'number'}
						<div class="telemetry-row">
							<span>Generation speed</span>
							<strong class="tabular-nums">{usage.tokens_per_second} tok/s</strong>
						</div>
					{/if}
					{#if typeof usage.input_tokens === 'number' || typeof usage.output_tokens === 'number'}
						<div class="telemetry-tokens tabular-nums">
							{formatNumber(usage.input_tokens ?? 0)} input / {formatNumber(usage.output_tokens ?? 0)} output tokens
							{#if typeof usage.total_tokens === 'number'}
								<span class="token-total">({formatNumber(usage.total_tokens)} total)</span>
							{/if}
						</div>
					{:else if typeof usage.total_tokens === 'number'}
						<div class="telemetry-tokens tabular-nums">
							{formatNumber(usage.total_tokens)} total tokens
						</div>
					{/if}
					{#if typeof usage.total_cost === 'number'}
						<div class="telemetry-row">
							<span>Recorded cost</span>
							<strong class="tabular-nums">${usage.total_cost.toFixed(4)}</strong>
						</div>
					{/if}
				</div>
			{/if}

			<dl class="detail-list">
				<div>
					<dt>Status</dt>
					<dd>{formatObservatoryStatus(selectedEvent.status)}</dd>
				</div>
				<div>
					<dt>{selectedEvent.type === 'response' ? 'Message created' : 'Recorded time'}</dt>
					<dd>{formatObservatoryDate(selectedEvent.timestamp)}</dd>
				</div>
				{#each extraMetadata as [key, value] (key)}
					<div>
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
			'Summarized from saved chat messages. Display order does not establish execution order or span parentage.'}
	</p>
</aside>

<style>
	.inspector {
		display: flex;
		flex-direction: column;
		gap: 0.9rem;
		border-left: 1px solid #e5e7eb;
		padding: 1.15rem;
		background: rgba(255, 255, 255, 0.55);
	}
	:global(.dark) .inspector {
		border-color: #232934;
		background: #10141b;
	}

	.inspector-top {
		display: flex;
		flex-direction: column;
		gap: 0.45rem;
	}
	.inspector-heading {
		font-size: 0.74rem;
		font-weight: 600;
		text-transform: uppercase;
		letter-spacing: 0.05em;
		color: #64748b;
	}
	:global(.dark) .inspector-heading {
		color: #94a3b8;
	}

	.node-select {
		width: 100%;
		min-height: 2.35rem;
		border-radius: 0.65rem;
		border: 1px solid #d1d5db;
		background: #ffffff;
		padding: 0.35rem 0.65rem;
		font-size: 0.82rem;
		font-weight: 500;
		color: #111827;
	}
	:global(.dark) .node-select {
		border-color: #2c3442;
		background: #161b24;
		color: #f3f4f6;
	}
	.node-select:focus-visible {
		outline: 2px solid #3b82f6;
		outline-offset: 2px;
	}

	.node-card {
		border-radius: 0.85rem;
		border: 1px solid #e5e7eb;
		background: #ffffff;
		padding: 0.95rem;
	}
	:global(.dark) .node-card {
		border-color: #252d3a;
		background: #141922;
	}

	.node-card-head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 0.65rem;
	}
	.inspector-label {
		color: #64748b;
		font-size: 0.68rem;
		font-weight: 700;
		text-transform: uppercase;
		letter-spacing: 0.05em;
	}
	:global(.dark) .inspector-label {
		color: #94a3b8;
	}
	.node-card h4 {
		margin-top: 0.2rem;
		font-size: 0.92rem;
		font-weight: 650;
		color: #0f172a;
		overflow-wrap: anywhere;
	}
	:global(.dark) .node-card h4 {
		color: #f8fafc;
	}

	.status-pill {
		flex-shrink: 0;
		padding: 0.18rem 0.55rem;
		border-radius: 999px;
		font-size: 0.68rem;
		font-weight: 600;
		white-space: nowrap;
	}
	.status-ok {
		background: #ecfdf5;
		color: #047857;
	}
	:global(.dark) .status-ok {
		background: rgba(16, 185, 129, 0.15);
		color: #34d399;
	}
	.status-err {
		background: #fef2f2;
		color: #b91c1c;
	}
	:global(.dark) .status-err {
		background: rgba(239, 68, 68, 0.16);
		color: #f87171;
	}
	.status-warn {
		background: #fffbeb;
		color: #b45309;
	}
	:global(.dark) .status-warn {
		background: rgba(245, 158, 11, 0.16);
		color: #fbbf24;
	}
	.status-neutral {
		background: #f1f5f9;
		color: #475569;
	}
	:global(.dark) .status-neutral {
		background: rgba(148, 163, 184, 0.14);
		color: #cbd5e1;
	}

	.inspector-description {
		margin-top: 0.55rem;
		font-size: 0.78rem;
		line-height: 1.35rem;
		color: #64748b;
		overflow-wrap: anywhere;
	}
	:global(.dark) .inspector-description {
		color: #9ca3af;
	}

	.telemetry-box {
		margin-top: 0.85rem;
		border-radius: 0.65rem;
		border: 1px solid #e2e8f0;
		background: #f8fafc;
		padding: 0.65rem 0.75rem;
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
	}
	:global(.dark) .telemetry-box {
		border-color: #252f3d;
		background: #0e131a;
	}
	.telemetry-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.5rem;
		font-size: 0.76rem;
		color: #64748b;
	}
	:global(.dark) .telemetry-row {
		color: #94a3b8;
	}
	.telemetry-row strong {
		color: #0f172a;
		font-weight: 600;
	}
	:global(.dark) .telemetry-row strong {
		color: #f8fafc;
	}
	.telemetry-tokens {
		font-size: 0.75rem;
		color: #334155;
		line-height: 1.25rem;
	}
	:global(.dark) .telemetry-tokens {
		color: #cbd5e1;
	}
	.token-total {
		color: #64748b;
	}
	:global(.dark) .token-total {
		color: #94a3b8;
	}

	.detail-list {
		margin-top: 0.85rem;
		border-top: 1px solid #e5e7eb;
	}
	:global(.dark) .detail-list {
		border-color: #242c38;
	}
	.detail-list div {
		padding: 0.6rem 0;
		border-bottom: 1px solid #e5e7eb;
	}
	.detail-list div:last-child {
		border-bottom: 0;
		padding-bottom: 0;
	}
	:global(.dark) .detail-list div {
		border-color: #242c38;
	}
	.detail-list dt {
		color: #64748b;
		font-size: 0.72rem;
	}
	:global(.dark) .detail-list dt {
		color: #94a3b8;
	}
	.detail-list dd {
		margin-top: 0.22rem;
		font-size: 0.79rem;
		color: #0f172a;
		overflow-wrap: anywhere;
	}
	:global(.dark) .detail-list dd {
		color: #e2e8f0;
	}
	.detail-list pre {
		white-space: pre-wrap;
		font: inherit;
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
		font-size: 0.72rem;
		line-height: 1.15rem;
		color: #64748b;
	}
	:global(.dark) .provenance-footnote {
		color: #8b95a5;
	}

	@media (max-width: 960px) {
		.inspector {
			border-left: 0;
			border-top: 1px solid #e5e7eb;
		}
		:global(.dark) .inspector {
			border-top-color: #232934;
		}
	}
</style>
