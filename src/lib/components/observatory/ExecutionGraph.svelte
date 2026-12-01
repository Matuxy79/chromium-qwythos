<script lang="ts">
	import {
		formatDurationMs,
		formatNumber,
		formatObservatoryStatus,
		formatTokenSummary,
		type ObservatoryEvent,
		type ObservatoryUsage
	} from '$lib/apis/observatory';

	export let events: ObservatoryEvent[] = [];
	export let selectedEventId: string | null = null;
	export let zoom = 1;
	export let onSelect: (event: ObservatoryEvent) => void = () => {};

	type NodeTone = 'input' | 'context' | 'tool' | 'retrieval' | 'model' | 'response' | 'other';

	type PositionedNode = {
		event: ObservatoryEvent;
		tone: NodeTone;
		badge: string;
		title: string;
		subtitle: string;
		layer: number;
		x: number;
		y: number;
		w: number;
		h: number;
	};

	type GraphEdge = {
		id: string;
		d: string;
		tone: NodeTone;
		dashed: boolean;
	};

	const NODE_W = 156;
	const NODE_H = 70;
	const COL_GAP = 14;
	const ROW_GAP = 36;
	const PAD_X = 16;
	const PAD_Y = 20;
	const MAX_PER_ROW = 3;

	const toneForType = (type: string): NodeTone => {
		switch (type) {
			case 'input':
				return 'input';
			case 'context':
				return 'context';
			case 'web_search':
			case 'tool':
				return 'tool';
			case 'retrieval':
				return 'retrieval';
			case 'model':
				return 'model';
			case 'response':
				return 'response';
			default:
				return 'other';
		}
	};

	const badgeForType = (type: string): string => {
		switch (type) {
			case 'input':
				return 'INPUT';
			case 'context':
				return 'STATE';
			case 'web_search':
				return 'TOOL';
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

	const nodeTitle = (event: ObservatoryEvent): string => {
		if (event.type === 'model') {
			const modelId = event.metadata?.model_id;
			if (typeof modelId === 'string' && modelId.trim()) return modelId.trim();
		}
		return event.label;
	};

	const nodeSubtitle = (event: ObservatoryEvent): string => {
		const meta = event.metadata ?? {};
		const usage = (meta.usage ?? null) as ObservatoryUsage | null;
		if (event.type === 'model' && usage) {
			const duration = formatDurationMs(usage.duration_ms);
			const tokens = formatTokenSummary(usage);
			if (duration && tokens) return `${duration} · ${tokens}`;
			if (duration) return duration;
			if (tokens) return tokens;
		}
		if (typeof meta.count === 'number') {
			const unit = event.type === 'retrieval' ? 'sources' : event.type === 'context' ? 'files' : 'items';
			return `${formatNumber(meta.count)} ${meta.count === 1 ? unit.slice(0, -1) : unit}`;
		}
		if (event.type === 'response' && usage) {
			const tokens = formatTokenSummary(usage);
			if (tokens) return tokens;
		}
		return formatObservatoryStatus(event.status);
	};

	const stageForEvent = (event: ObservatoryEvent): number => {
		switch (event.type) {
			case 'input':
				return 0;
			case 'context':
				return 1;
			case 'web_search':
			case 'tool':
			case 'retrieval':
				return 2;
			case 'model':
				return 3;
			case 'response':
				return 4;
			default:
				return 3;
		}
	};

	$: layout = (() => {
		const stageMap = new Map<number, ObservatoryEvent[]>();
		for (const event of events) {
			const stage = stageForEvent(event);
			const bucket = stageMap.get(stage) ?? [];
			bucket.push(event);
			stageMap.set(stage, bucket);
		}

		const rows: Array<{ stage: number; items: ObservatoryEvent[] }> = [];
		const sortedStages = [...stageMap.keys()].sort((a, b) => a - b);
		for (const stage of sortedStages) {
			const stageItems = stageMap.get(stage) ?? [];
			for (let i = 0; i < stageItems.length; i += MAX_PER_ROW) {
				rows.push({ stage, items: stageItems.slice(i, i + MAX_PER_ROW) });
			}
		}

		const maxCols = Math.max(1, ...rows.map((row) => row.items.length));
		const innerWidth = maxCols * NODE_W + (maxCols - 1) * COL_GAP;
		const stageWidth = Math.max(300, innerWidth + PAD_X * 2);
		const stageHeight =
			rows.length > 0 ? PAD_Y * 2 + rows.length * NODE_H + (rows.length - 1) * ROW_GAP : 200;

		const positioned: PositionedNode[] = [];
		const rowGroups: PositionedNode[][] = [];

		rows.forEach((row, rowIndex) => {
			const rowWidth = row.items.length * NODE_W + (row.items.length - 1) * COL_GAP;
			const startX = (stageWidth - rowWidth) / 2;
			const y = PAD_Y + rowIndex * (NODE_H + ROW_GAP);
			const group: PositionedNode[] = [];

			row.items.forEach((event, colIndex) => {
				const node: PositionedNode = {
					event,
					tone: toneForType(event.type),
					badge: badgeForType(event.type),
					title: nodeTitle(event),
					subtitle: nodeSubtitle(event),
					layer: row.stage,
					x: startX + colIndex * (NODE_W + COL_GAP),
					y,
					w: NODE_W,
					h: NODE_H
				};
				positioned.push(node);
				group.push(node);
			});
			rowGroups.push(group);
		});

		const edges: GraphEdge[] = [];
		for (let i = 0; i < rowGroups.length - 1; i++) {
			const sources = rowGroups[i];
			const targets = rowGroups[i + 1];
			for (const src of sources) {
				for (const dst of targets) {
					const x1 = src.x + src.w / 2;
					const y1 = src.y + src.h;
					const x2 = dst.x + dst.w / 2;
					const y2 = dst.y;
					const dy = Math.max(18, (y2 - y1) * 0.55);
					const d = `M ${x1} ${y1} C ${x1} ${y1 + dy}, ${x2} ${y2 - dy}, ${x2} ${y2 - 2}`;
					edges.push({
						id: `${src.event.id}->${dst.event.id}`,
						d,
						tone: src.tone,
						dashed: src.layer === dst.layer
					});
				}
			}
		}

		return { positioned, edges, stageWidth, stageHeight };
	})();

	$: scaledWidth = Math.round(layout.stageWidth * zoom);
	$: scaledHeight = Math.round(layout.stageHeight * zoom);
</script>

<div class="graph-canvas" aria-label="Execution graph">
	<div class="canvas-toolbar">
		<span class="provenance-pill" title="Built from saved chat messages, not a live trace.">
			<span class="provenance-dot" aria-hidden="true"></span>
			Reconstructed from saved records
		</span>
		<span class="node-count tabular-nums">{events.length} {events.length === 1 ? 'node' : 'nodes'}</span>
	</div>

	<p class="graph-note" data-testid="graph-note">
		Arrows join stages (input, context, tools and retrieval, model, response). They show how saved
		records are grouped, not recorded execution order or parentage, and temporary chats are not
		included.
	</p>

	<div class="graph-scroll">
		<div class="graph-zoom-box" style="width: {scaledWidth}px; height: {scaledHeight}px;">
			<div
				class="graph-stage"
				style="width: {layout.stageWidth}px; height: {layout.stageHeight}px; transform: scale({zoom}); transform-origin: top left;"
			>
				<svg
					class="graph-edges"
					width={layout.stageWidth}
					height={layout.stageHeight}
					viewBox="0 0 {layout.stageWidth} {layout.stageHeight}"
					aria-hidden="true"
				>
					<defs>
						{#each ['input', 'context', 'tool', 'retrieval', 'model', 'response', 'other'] as tone}
							<marker
								id="arrow-{tone}"
								viewBox="0 0 10 10"
								refX="8"
								refY="5"
								markerWidth="6"
								markerHeight="6"
								orient="auto-start-reverse"
							>
								<path d="M 1 1.5 L 8.5 5 L 1 8.5 z" class="marker-{tone}" />
							</marker>
						{/each}
					</defs>
					{#each layout.edges as edge (edge.id)}
						<path
							d={edge.d}
							class="edge-path edge-{edge.tone}"
							class:edge-dashed={edge.dashed}
							marker-end="url(#arrow-{edge.tone})"
						/>
					{/each}
				</svg>

				{#each layout.positioned as node (node.event.id)}
					<button
						type="button"
						class="graph-node tone-{node.tone}"
						class:node-selected={selectedEventId === node.event.id}
						class:node-error={node.event.status === 'error' || node.event.status === 'failed'}
						aria-pressed={selectedEventId === node.event.id}
						style="left: {node.x}px; top: {node.y}px; width: {node.w}px; height: {node.h}px;"
						on:click={() => onSelect(node.event)}
					>
						<span class="node-kind">
							<span class="node-dot" aria-hidden="true"></span>
							<span>{node.badge}</span>
						</span>
						<strong class="node-title" title={node.title}>{node.title}</strong>
						<span class="node-sub" title={node.subtitle}>{node.subtitle}</span>
					</button>
				{/each}
			</div>
		</div>
	</div>

</div>

<style>
	.graph-canvas {
		position: relative;
		min-width: 0;
		flex: 1;
		display: flex;
		flex-direction: column;
		min-height: 28rem;
		padding: 0.95rem 1rem 1.35rem;
		background-color: #f8fafc;
		background-image: radial-gradient(#d4dce6 0.9px, transparent 0.9px);
		background-size: 16px 16px;
	}
	:global(.dark) .graph-canvas {
		background-color: #090c12;
		background-image: radial-gradient(#222938 0.9px, transparent 0.9px);
	}

	.canvas-toolbar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.75rem;
		margin-bottom: 0.5rem;
	}

	.provenance-pill {
		display: inline-flex;
		align-items: center;
		gap: 0.45rem;
		padding: 0.22rem 0.65rem;
		border-radius: 999px;
		border: 1px solid #dbe2ec;
		background: rgba(255, 255, 255, 0.85);
		color: #475569;
		font-size: 0.7rem;
		font-weight: 500;
	}
	:global(.dark) .provenance-pill {
		border-color: #242b3c;
		background: rgba(16, 20, 30, 0.9);
		color: #9aa5b8;
	}

	.provenance-dot {
		width: 0.4rem;
		height: 0.4rem;
		border-radius: 999px;
		background: #6366f1;
	}
	:global(.dark) .provenance-dot {
		background: #818cf8;
	}

	.node-count {
		font-size: 0.72rem;
		font-weight: 500;
		color: #64748b;
	}
	:global(.dark) .node-count {
		color: #8b95a8;
	}

	.graph-scroll {
		flex: 1;
		overflow: auto;
	}

	.graph-note {
		margin: 0 0 0.6rem;
		font-size: 0.72rem;
		line-height: 1.45;
		color: #64748b;
	}
	:global(.dark) .graph-note {
		color: #8b95a8;
	}

	.graph-zoom-box {
		margin-inline: auto;
		position: relative;
	}

	.graph-stage {
		position: relative;
	}

	.graph-edges {
		position: absolute;
		inset: 0;
		pointer-events: none;
		overflow: visible;
	}

	.edge-path {
		fill: none;
		stroke: #94a3b8;
		stroke-width: 1.5;
		stroke-opacity: 0.65;
	}
	:global(.dark) .edge-path {
		stroke: #4c566a;
		stroke-opacity: 0.8;
	}
	.edge-dashed {
		stroke-dasharray: 4 4;
	}
	.edge-tool {
		stroke: #d97706;
		stroke-opacity: 0.75;
	}
	:global(.dark) .edge-tool {
		stroke: #f59e0b;
		stroke-opacity: 0.8;
	}
	.edge-retrieval {
		stroke: #7c3aed;
		stroke-opacity: 0.7;
	}
	:global(.dark) .edge-retrieval {
		stroke: #a78bfa;
		stroke-opacity: 0.75;
	}
	.edge-model,
	.edge-response {
		stroke: #059669;
		stroke-opacity: 0.75;
	}
	:global(.dark) .edge-model,
	:global(.dark) .edge-response {
		stroke: #34d399;
		stroke-opacity: 0.78;
	}

	.marker-input,
	.marker-context,
	.marker-other {
		fill: #94a3b8;
	}
	:global(.dark) .marker-input,
	:global(.dark) .marker-context,
	:global(.dark) .marker-other {
		fill: #64748b;
	}
	.marker-tool {
		fill: #d97706;
	}
	:global(.dark) .marker-tool {
		fill: #f59e0b;
	}
	.marker-retrieval {
		fill: #7c3aed;
	}
	:global(.dark) .marker-retrieval {
		fill: #a78bfa;
	}
	.marker-model,
	.marker-response {
		fill: #059669;
	}
	:global(.dark) .marker-model,
	:global(.dark) .marker-response {
		fill: #34d399;
	}

	.graph-node {
		--node-color: #64748b;
		position: absolute;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 0.16rem;
		padding: 0.45rem 0.65rem;
		border-radius: 0.7rem;
		border: 1.25px solid color-mix(in srgb, var(--node-color) 55%, transparent);
		background: #ffffff;
		box-shadow: 0 3px 10px rgba(15, 23, 42, 0.06);
		text-align: center;
		transition:
			transform 0.14s ease,
			box-shadow 0.14s ease,
			border-color 0.14s ease;
		cursor: pointer;
	}
	:global(.dark) .graph-node {
		--node-color: #94a3b8;
		background: #131823;
		box-shadow: 0 4px 16px rgba(0, 0, 0, 0.4);
	}

	.tone-input {
		--node-color: #475569;
	}
	:global(.dark) .tone-input {
		--node-color: #93a3ba;
	}
	.tone-context {
		--node-color: #6366f1;
	}
	:global(.dark) .tone-context {
		--node-color: #8b95ff;
	}
	.tone-tool {
		--node-color: #b45309;
	}
	:global(.dark) .tone-tool {
		--node-color: #fbbf24;
	}
	.tone-retrieval {
		--node-color: #7c3aed;
	}
	:global(.dark) .tone-retrieval {
		--node-color: #c4b5fd;
	}
	.tone-model,
	.tone-response {
		--node-color: #047857;
	}
	:global(.dark) .tone-model,
	:global(.dark) .tone-response {
		--node-color: #34d399;
	}
	.graph-node.node-error {
		--node-color: #dc2626;
	}
	:global(.dark) .graph-node.node-error {
		--node-color: #f87171;
	}

	.graph-node:hover {
		transform: translateY(-1px);
		border-color: var(--node-color);
	}
	.graph-node:focus-visible {
		outline: 2px solid #6366f1;
		outline-offset: 2px;
	}
	.graph-node.node-selected {
		border-color: var(--node-color);
		box-shadow:
			0 0 0 2px var(--node-color),
			0 6px 22px color-mix(in srgb, var(--node-color) 28%, transparent);
	}

	.node-kind {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		font-size: 0.6rem;
		font-weight: 700;
		letter-spacing: 0.06em;
		color: var(--node-color);
	}
	.node-dot {
		width: 0.38rem;
		height: 0.38rem;
		border-radius: 999px;
		background: var(--node-color);
	}
	.node-title {
		max-width: 100%;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-size: 0.78rem;
		font-weight: 600;
		color: #0f172a;
	}
	:global(.dark) .node-title {
		color: #f1f5f9;
	}
	.node-sub {
		max-width: 100%;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-size: 0.66rem;
		color: #64748b;
	}
	:global(.dark) .node-sub {
		color: #94a3b8;
	}

	@media (max-width: 640px) {
		.graph-canvas {
			padding: 0.85rem;
			min-height: 22rem;
		}
	}
</style>
