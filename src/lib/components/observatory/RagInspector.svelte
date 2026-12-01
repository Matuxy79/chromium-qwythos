<script lang="ts">
	import { onDestroy, onMount } from 'svelte';
	import {
		formatNumber,
		formatObservatoryDate,
		getObservatoryRag,
		type ObservatoryRagResponse,
		type ObservatoryRun
	} from '$lib/apis/observatory';
	import ArrowPath from '$lib/components/icons/ArrowPath.svelte';
	import Spinner from '$lib/components/common/Spinner.svelte';

	export let onInspectRun: (run: ObservatoryRun) => void = () => {};

	let data: ObservatoryRagResponse | null = null;
	let loading = true;
	let error = '';
	let requestId = 0;
	let destroyed = false;

	const load = async () => {
		const id = ++requestId;
		loading = true;
		error = '';
		try {
			const res = await getObservatoryRag();
			if (destroyed || id !== requestId) return;
			data = res;
		} catch (err) {
			if (destroyed || id !== requestId) return;
			data = null;
			error = err instanceof Error ? err.message : 'Could not load RAG observations.';
		} finally {
			if (!destroyed && id === requestId) loading = false;
		}
	};

	onMount(() => {
		void load();
	});

	onDestroy(() => {
		destroyed = true;
		requestId += 1;
	});
</script>

<section aria-labelledby="rag-inspector-title" class="space-y-6">
	<div class="flex flex-wrap items-start justify-between gap-4">
		<div>
			<h2 id="rag-inspector-title" class="text-lg font-semibold text-gray-950 dark:text-gray-50">
				RAG Inspector
			</h2>
			<p class="mt-1 max-w-2xl text-sm leading-6 text-gray-600 dark:text-gray-300">
				Retrieval pipeline configuration, your knowledge bases, and recent responses with recorded sources or file attachments.
			</p>
		</div>
		<button
			type="button"
			class="flex size-10 items-center justify-center rounded-xl border border-gray-200 text-gray-600 transition hover:bg-gray-100 focus-visible:outline-2 focus-visible:outline-blue-500 disabled:opacity-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
			on:click={load}
			disabled={loading}
			aria-label="Refresh RAG observations"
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
			<span>Loading retrieval observations…</span>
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
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Knowledge bases</p>
				<p class="mt-2 text-2xl font-semibold tabular-nums text-gray-950 dark:text-gray-50">
					{formatNumber(data.totals.knowledge_bases)}
				</p>
				<p class="mt-1 text-xs tabular-nums text-gray-600 dark:text-gray-400">
					{formatNumber(data.totals.indexed_files)} indexed · {formatNumber(data.totals.uploaded_files)} uploaded files
				</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Runs with sources</p>
				<p class="mt-2 text-2xl font-semibold tabular-nums text-gray-950 dark:text-gray-50">
					{formatNumber(data.totals.runs_with_sources)}
				</p>
				<p class="mt-1 text-xs tabular-nums text-gray-600 dark:text-gray-400">
					{formatNumber(data.totals.total_recorded_sources)} total sources in last {formatNumber(data.totals.inspected_runs)} runs
				</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Vector & embeddings</p>
				<p class="mt-2 truncate text-lg font-semibold text-gray-950 dark:text-gray-50">
					{data.config.vector_db}
				</p>
				<p class="mt-1 truncate text-xs text-gray-600 dark:text-gray-400">
					Engine: {data.config.embedding_engine}
				</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Chunking & search</p>
				<p class="mt-2 text-lg font-semibold tabular-nums text-gray-950 dark:text-gray-50">
					{data.config.chunk_size ? `${formatNumber(data.config.chunk_size)} / ${formatNumber(data.config.chunk_overlap ?? 0)}` : 'Default'}
				</p>
				<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">
					Top-K {data.config.top_k ?? '—'} · {data.config.hybrid_search ? 'Hybrid on' : 'Vector only'} · Web: {data.config.web_search_enabled ? data.config.web_search_engine : 'off'}
				</p>
			</div>
		</div>

		<div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
			<section
				aria-labelledby="rag-kb-list"
				class="rounded-2xl border border-gray-200 bg-white/70 dark:border-gray-800 dark:bg-[#10141b]"
			>
				<div class="border-b border-gray-200 px-5 py-4 dark:border-gray-800">
					<h3 id="rag-kb-list" class="text-sm font-semibold text-gray-950 dark:text-gray-100">
						Your knowledge collections
					</h3>
					<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">
						Owned collections and indexed document counts.
					</p>
				</div>
				{#if data.knowledge_bases.length === 0}
					<p class="px-5 py-6 text-sm text-gray-600 dark:text-gray-300">
						No knowledge collections created for your account yet.
					</p>
				{:else}
					<ul class="divide-y divide-gray-200 dark:divide-gray-800">
						{#each data.knowledge_bases as kb (kb.id)}
							<li class="flex items-center justify-between gap-4 px-5 py-3.5">
								<div class="min-w-0">
									<p class="truncate text-sm font-medium text-gray-900 dark:text-gray-100">{kb.name}</p>
									<p class="text-xs text-gray-500 dark:text-gray-400">
										Updated {formatObservatoryDate(kb.updated_at)}
									</p>
								</div>
								<span class="shrink-0 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium tabular-nums text-amber-900 dark:bg-amber-500/15 dark:text-amber-300">
									{formatNumber(kb.file_count)} {kb.file_count === 1 ? 'file' : 'files'}
								</span>
							</li>
						{/each}
					</ul>
				{/if}
			</section>

			<section
				aria-labelledby="rag-runs-list"
				class="rounded-2xl border border-gray-200 bg-white/70 dark:border-gray-800 dark:bg-[#10141b]"
			>
				<div class="border-b border-gray-200 px-5 py-4 dark:border-gray-800">
					<h3 id="rag-runs-list" class="text-sm font-semibold text-gray-950 dark:text-gray-100">
						Recent responses with retrieval or files
					</h3>
					<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">
						Counts of saved sources and attached files per response (document text omitted).
					</p>
				</div>
				{#if data.recent_retrieval_runs.length === 0}
					<p class="px-5 py-6 text-sm text-gray-600 dark:text-gray-300">
						No recent responses recorded sources or attached files.
					</p>
				{:else}
					<ul class="divide-y divide-gray-200 dark:divide-gray-800">
						{#each data.recent_retrieval_runs as run (`${run.chat_id}:${run.message_id}`)}
							<li class="flex items-center justify-between gap-3 px-5 py-3.5">
								<div class="min-w-0">
									<p class="truncate text-sm font-medium text-gray-900 dark:text-gray-100">
										{run.chat_title || 'Untitled conversation'}
									</p>
									<p class="truncate text-xs tabular-nums text-gray-500 dark:text-gray-400">
										{#if (run.source_count ?? 0) > 0}{formatNumber(run.source_count ?? 0)} sources{/if}
										{#if (run.source_count ?? 0) > 0 && (run.file_count ?? 0) > 0} · {/if}
										{#if (run.file_count ?? 0) > 0}{formatNumber(run.file_count ?? 0)} files{/if}
										· {formatObservatoryDate(run.created_at)}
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
