<script lang="ts">
	import { onDestroy, onMount } from 'svelte';
	import {
		formatNumber,
		formatObservatoryDate,
		getObservatoryMemory,
		type ObservatoryMemoryPath,
		type ObservatoryMemoryResponse,
		type ObservatoryRun
	} from '$lib/apis/observatory';
	import ArrowPath from '$lib/components/icons/ArrowPath.svelte';
	import Spinner from '$lib/components/common/Spinner.svelte';

	export let onInspectRun: (run: ObservatoryRun) => void = () => {};

	let data: ObservatoryMemoryResponse | null = null;
	let selectedPath: ObservatoryMemoryPath | null = null;
	let loading = true;
	let error = '';
	let requestId = 0;
	let destroyed = false;

	const load = async () => {
		const id = ++requestId;
		loading = true;
		error = '';
		try {
			const res = await getObservatoryMemory();
			if (destroyed || id !== requestId) return;
			data = res;
			selectedPath = res.paths?.[0] ?? null;
		} catch (err) {
			if (destroyed || id !== requestId) return;
			data = null;
			error = err instanceof Error ? err.message : 'Could not load memory observations.';
		} finally {
			if (!destroyed && id === requestId) loading = false;
		}
	};

	$: maxPathTokens = Math.max(1, ...(data?.paths ?? []).map((p) => p.estimated_tokens || 1));

	const intensityLevel = (tokens: number): number => {
		const ratio = tokens / maxPathTokens;
		if (ratio >= 0.75) return 4;
		if (ratio >= 0.45) return 3;
		if (ratio >= 0.2) return 2;
		return 1;
	};

	onMount(() => {
		void load();
	});

	onDestroy(() => {
		destroyed = true;
		requestId += 1;
	});
</script>

<section aria-labelledby="memory-observatory-title" class="space-y-6">
	<div class="flex flex-wrap items-start justify-between gap-4">
		<div>
			<h2 id="memory-observatory-title" class="text-lg font-semibold text-gray-950 dark:text-gray-50">
				Memory Observatory
			</h2>
			<p class="mt-1 max-w-2xl text-sm leading-6 text-gray-600 dark:text-gray-300">
				Stored memory footprint by path and type, plus recorded context-compaction checkpoints.
			</p>
		</div>
		<button
			type="button"
			class="flex size-10 items-center justify-center rounded-xl border border-gray-200 text-gray-600 transition hover:bg-gray-100 focus-visible:outline-2 focus-visible:outline-blue-500 disabled:opacity-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
			on:click={load}
			disabled={loading}
			aria-label="Refresh memory observations"
			title="Refresh"
		>
			<ArrowPath className="size-4" />
		</button>
	</div>

	{#if loading}
		<div
			class="flex min-h-48 items-center justify-center gap-3 rounded-2xl border border-gray-200 text-sm text-gray-600 dark:border-gray-800 dark:text-gray-300"
			role="status"
		>
			<Spinner className="size-4" />
			<span>Loading memory observations…</span>
		</div>
	{:else if error}
		<div
			class="rounded-2xl border border-red-200 bg-red-50 p-5 text-sm text-red-900 dark:border-red-900/60 dark:bg-red-950/20 dark:text-red-200"
			role="alert"
		>
			<p class="font-medium">{error}</p>
			<button type="button" class="mt-3 font-medium underline underline-offset-4" on:click={load}>
				Try again
			</button>
		</div>
	{:else if data}
		<div class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Stored memories</p>
				<p class="mt-2 text-2xl font-semibold tabular-nums text-gray-950 dark:text-gray-50">
					{formatNumber(data.totals.total_memories)}
				</p>
				<p class="mt-1 text-xs tabular-nums text-gray-600 dark:text-gray-400">
					{formatNumber(data.totals.user_memories)} user · {formatNumber(data.totals.context_memories)} context
				</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Estimated footprint</p>
				<p class="mt-2 text-2xl font-semibold tabular-nums text-gray-950 dark:text-gray-50">
					~{formatNumber(data.totals.estimated_tokens)}
				</p>
				<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">
					Approx. tokens across {formatNumber(data.totals.path_groups_count)} path groups
				</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Compacted checkpoints</p>
				<p class="mt-2 text-2xl font-semibold tabular-nums text-gray-950 dark:text-gray-50">
					{formatNumber(data.totals.compacted_runs)}
				</p>
				<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">
					{data.compaction_enabled
						? data.compaction_token_threshold
							? `Enabled · ${formatNumber(data.compaction_token_threshold)} tok threshold`
							: 'Context compaction enabled'
						: 'Context compaction disabled'}
				</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Memory subsystem</p>
				<p class="mt-2 text-lg font-semibold text-gray-950 dark:text-gray-50">
					{data.enabled ? 'Enabled' : 'Disabled'}
				</p>
				<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">
					Raw memory text stays private
				</p>
			</div>
		</div>

		<div class="grid grid-cols-1 gap-4 lg:grid-cols-5">
			<section
				aria-labelledby="memory-matrix-title"
				class="rounded-2xl border border-gray-200 bg-white/70 p-5 lg:col-span-3 dark:border-gray-800 dark:bg-[#10141b]"
			>
				<div class="flex flex-wrap items-center justify-between gap-2">
					<div>
						<h3 id="memory-matrix-title" class="text-sm font-semibold text-gray-950 dark:text-gray-100">
							Memory path matrix
						</h3>
						<p class="mt-0.5 text-xs text-gray-600 dark:text-gray-400">
							Select a cell to inspect path-level counts and estimated token footprint.
						</p>
					</div>
					<div class="flex items-center gap-3 text-[11px] text-gray-500 dark:text-gray-400">
						<span class="inline-flex items-center gap-1.5">
							<span class="size-2.5 rounded-sm bg-violet-500"></span> User
						</span>
						<span class="inline-flex items-center gap-1.5">
							<span class="size-2.5 rounded-sm bg-indigo-500"></span> Context
						</span>
					</div>
				</div>

				{#if data.paths.length === 0}
					<p class="mt-6 rounded-xl border border-dashed border-gray-200 px-5 py-8 text-center text-sm text-gray-600 dark:border-gray-800 dark:text-gray-400">
						No stored memories found for your account.
					</p>
				{:else}
					<div class="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-4">
						{#each data.paths as item (`${item.type}:${item.path}`)}
							{@const level = intensityLevel(item.estimated_tokens)}
							{@const isSelected = selectedPath?.path === item.path && selectedPath?.type === item.type}
							<button
								type="button"
								class="memory-cell cell-{item.type} level-{level}"
								class:cell-selected={isSelected}
								aria-pressed={isSelected}
								on:click={() => (selectedPath = item)}
							>
								<span class="cell-path" title={item.path}>{item.path}</span>
								<span class="cell-meta tabular-nums">{formatNumber(item.count)} · ~{formatNumber(item.estimated_tokens)}t</span>
							</button>
						{/each}
					</div>

					{#if selectedPath}
						<div class="mt-4 rounded-xl border border-gray-200 bg-gray-50/70 p-4 text-xs dark:border-gray-800 dark:bg-[#0b0e13]">
							<div class="flex flex-wrap items-center justify-between gap-2">
								<strong class="text-sm font-semibold text-gray-900 dark:text-gray-100">
									{selectedPath.path}
								</strong>
								<span class="rounded-full bg-violet-100 px-2.5 py-0.5 text-[11px] font-medium text-violet-800 dark:bg-violet-500/20 dark:text-violet-300">
									{selectedPath.type === 'user' ? 'User memory' : 'Context memory'}
								</span>
							</div>
							<div class="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-gray-600 dark:text-gray-400">
								<span>Entries: <strong class="tabular-nums text-gray-900 dark:text-gray-200">{formatNumber(selectedPath.count)}</strong></span>
								<span>Est. tokens: <strong class="tabular-nums text-gray-900 dark:text-gray-200">~{formatNumber(selectedPath.estimated_tokens)}</strong></span>
								<span>Last updated: <strong class="text-gray-900 dark:text-gray-200">{formatObservatoryDate(selectedPath.updated_at)}</strong></span>
							</div>
						</div>
					{/if}
				{/if}
			</section>

			<section
				aria-labelledby="memory-compactions-title"
				class="rounded-2xl border border-gray-200 bg-white/70 lg:col-span-2 dark:border-gray-800 dark:bg-[#10141b]"
			>
				<div class="border-b border-gray-200 px-5 py-4 dark:border-gray-800">
					<h3 id="memory-compactions-title" class="text-sm font-semibold text-gray-950 dark:text-gray-100">
						Recent context compactions
					</h3>
					<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">
						Assistant messages with a saved context summary checkpoint.
					</p>
				</div>
				{#if data.recent_compactions.length === 0}
					<p class="px-5 py-6 text-sm text-gray-600 dark:text-gray-300">
						No context-compaction checkpoints have been recorded yet.
					</p>
				{:else}
					<ul class="divide-y divide-gray-200 dark:divide-gray-800">
						{#each data.recent_compactions as run (`${run.chat_id}:${run.message_id}`)}
							<li class="flex items-center justify-between gap-3 px-5 py-3.5">
								<div class="min-w-0">
									<p class="truncate text-sm font-medium text-gray-900 dark:text-gray-100">
										{run.chat_title || 'Untitled conversation'}
									</p>
									<p class="truncate text-xs text-gray-500 dark:text-gray-400">
										{run.model_id || 'Model not recorded'} · {formatObservatoryDate(run.created_at)}
									</p>
								</div>
								<button
									type="button"
									class="shrink-0 text-xs font-semibold text-blue-600 hover:underline dark:text-blue-400"
									on:click={() => onInspectRun(run)}
								>
									Inspect
								</button>
							</li>
						{/each}
					</ul>
				{/if}
			</section>
		</div>

		<p class="text-xs leading-5 text-gray-600 dark:text-gray-400">
			{data.provenance?.note} {data.provenance?.limitations}
		</p>
	{/if}
</section>

<style>
	.memory-cell {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 0.25rem;
		border-radius: 0.65rem;
		border: 1px solid transparent;
		padding: 0.6rem 0.7rem;
		text-align: left;
		transition: transform 0.12s ease, border-color 0.12s ease;
	}
	.memory-cell:hover {
		transform: translateY(-1px);
	}
	.memory-cell:focus-visible {
		outline: 2px solid #3b82f6;
		outline-offset: 2px;
	}
	.cell-user.level-1 { background: rgba(139, 92, 246, 0.1); border-color: rgba(139, 92, 246, 0.22); }
	.cell-user.level-2 { background: rgba(139, 92, 246, 0.18); border-color: rgba(139, 92, 246, 0.34); }
	.cell-user.level-3 { background: rgba(139, 92, 246, 0.28); border-color: rgba(139, 92, 246, 0.48); }
	.cell-user.level-4 { background: rgba(139, 92, 246, 0.38); border-color: rgba(139, 92, 246, 0.65); }

	.cell-context.level-1 { background: rgba(99, 102, 241, 0.1); border-color: rgba(99, 102, 241, 0.22); }
	.cell-context.level-2 { background: rgba(99, 102, 241, 0.18); border-color: rgba(99, 102, 241, 0.34); }
	.cell-context.level-3 { background: rgba(99, 102, 241, 0.28); border-color: rgba(99, 102, 241, 0.48); }
	.cell-context.level-4 { background: rgba(99, 102, 241, 0.38); border-color: rgba(99, 102, 241, 0.65); }

	.cell-selected {
		outline: 2px solid #8b5cf6;
		outline-offset: 1px;
	}
	.cell-path {
		max-width: 100%;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-size: 0.76rem;
		font-weight: 600;
		color: #1e1b4b;
	}
	:global(.dark) .cell-path {
		color: #ede9fe;
	}
	.cell-meta {
		font-size: 0.68rem;
		color: #4c1d95;
		opacity: 0.85;
	}
	:global(.dark) .cell-meta {
		color: #c4b5fd;
	}
</style>
