<script lang="ts">
	import { onDestroy, onMount } from 'svelte';
	import {
		formatObservatoryDate,
		formatTokenSummary,
		getObservatoryRunDetails,
		getObservatoryRuns,
		type ObservatoryEvent,
		type ObservatoryRun,
		type ObservatoryRunDetails
	} from '$lib/apis/observatory';
	import { WEBUI_NAME, mobile, showSidebar } from '$lib/stores';
	import MobileSidebarToggle from '$lib/components/layout/MobileSidebarToggle.svelte';
	import ArrowLeft from '$lib/components/icons/ArrowLeft.svelte';
	import Spinner from '$lib/components/common/Spinner.svelte';
	import ExecutionGraph from '$lib/components/observatory/ExecutionGraph.svelte';
	import NodeInspector from '$lib/components/observatory/NodeInspector.svelte';
	import ModelAnalytics from '$lib/components/observatory/ModelAnalytics.svelte';
	import MemoryObservatory from '$lib/components/observatory/MemoryObservatory.svelte';
	import RagInspector from '$lib/components/observatory/RagInspector.svelte';
	import ConsensusObservatory from '$lib/components/observatory/ConsensusObservatory.svelte';
	import SecurityObservatory from '$lib/components/observatory/SecurityObservatory.svelte';

	type ObservatoryTab = 'execution' | 'analytics' | 'memory' | 'rag' | 'consensus' | 'security';

	const tabs: Array<{ id: ObservatoryTab; label: string }> = [
		{ id: 'execution', label: 'Execution graph' },
		{ id: 'analytics', label: 'Model analytics' },
		{ id: 'memory', label: 'Memory' },
		{ id: 'rag', label: 'RAG inspector' },
		{ id: 'consensus', label: 'Consensus' },
		{ id: 'security', label: 'Security' }
	];

	let activeView: ObservatoryTab = 'execution';
	let runs: ObservatoryRun[] = [];
	let searchQuery = '';
	let activeRun: ObservatoryRun | null = null;
	let details: ObservatoryRunDetails | null = null;
	let selectedEvent: ObservatoryEvent | null = null;
	let loading = true;
	let loadingMore = false;
	let loadingDetails = false;
	let listError = '';
	let detailError = '';
	let hasMore = false;
	let detailsRequest = 0;
	let listRequest = 0;
	let destroyed = false;
	const pageSize = 50;

	const sameRun = (a: ObservatoryRun | null, b: ObservatoryRun) =>
		!!a && a.chat_id === b.chat_id && a.message_id === b.message_id;

	const selectRun = async (run: ObservatoryRun) => {
		const requestId = ++detailsRequest;
		activeRun = run;
		details = null;
		selectedEvent = null;
		detailError = '';
		loadingDetails = true;
		try {
			const next = await getObservatoryRunDetails(run.chat_id, run.message_id);
			if (destroyed || requestId !== detailsRequest) return;
			details = next;
			const preferred = next.events?.find((ev) => ev.type === 'model') ?? next.events?.[0] ?? null;
			selectedEvent = preferred;
		} catch (error) {
			if (destroyed || requestId !== detailsRequest) return;
			detailError = error instanceof Error ? error.message : 'Could not load this activity.';
		} finally {
			if (!destroyed && requestId === detailsRequest) loadingDetails = false;
		}
	};

	const inspectRunFromSubsystem = (run: ObservatoryRun) => {
		activeView = 'execution';
		if (!runs.some((item) => sameRun(item, run))) {
			runs = [run, ...runs];
		}
		void selectRun(run);
	};

	const loadRuns = async (more = false) => {
		const requestId = ++listRequest;
		if (more) loadingMore = true;
		else loading = true;
		listError = '';
		try {
			const page = await getObservatoryRuns(pageSize, more ? runs.length : 0);
			if (destroyed || requestId !== listRequest) return;
			runs = more ? [...runs, ...(page.runs ?? [])] : (page.runs ?? []);
			hasMore = Boolean(page.has_more);
			if (!more) {
				if (runs.length) await selectRun(runs.find((run) => sameRun(activeRun, run)) ?? runs[0]);
				else {
					activeRun = null;
					details = null;
					selectedEvent = null;
				}
			}
		} catch (error) {
			if (destroyed || requestId !== listRequest) return;
			listError = error instanceof Error ? error.message : 'Could not load recorded activity.';
		} finally {
			if (!destroyed && requestId === listRequest) {
				loading = false;
				loadingMore = false;
			}
		}
	};

	$: filteredRuns = (() => {
		const q = searchQuery.trim().toLowerCase();
		if (!q) return runs;
		return runs.filter(
			(run) =>
				(run.chat_title ?? '').toLowerCase().includes(q) ||
				(run.model_id ?? '').toLowerCase().includes(q)
		);
	})();

	const statusDotClass = (status?: string | null) => {
		if (status === 'completed') return 'dot-ok';
		if (status === 'error') return 'dot-err';
		if (status === 'not_completed') return 'dot-warn';
		return 'dot-neutral';
	};

	onMount(() => {
		void loadRuns();
	});

	onDestroy(() => {
		destroyed = true;
		++detailsRequest;
		++listRequest;
	});
</script>

<svelte:head><title>Model Observatory / {$WEBUI_NAME}</title></svelte:head>

<div
	class="flex h-screen max-h-[100dvh] w-full min-w-0 max-w-full flex-col transition-width duration-200 ease-in-out {$showSidebar
		? 'md:max-w-[calc(100%-var(--sidebar-width))]'
		: 'md:max-w-[calc(100%-42px)]'}"
>
	<nav class="ios-safe-top flex min-h-14 shrink-0 items-center gap-1 px-3 pt-2 pb-1 select-none">
		{#if $mobile}<MobileSidebarToggle />{/if}
		<span class="px-1 text-sm font-medium text-gray-900 dark:text-gray-100">Model Observatory</span>
	</nav>

	<main class="min-h-0 flex-1 overflow-y-auto px-4 pb-12 sm:px-8">
		<div class="mx-auto max-w-[90rem] pt-6 sm:pt-9">
			<div class="flex flex-wrap items-start justify-between gap-5">
				<div>
					<h1 class="text-2xl font-semibold tracking-tight text-gray-950 dark:text-gray-50 sm:text-3xl">
						Model Observatory
					</h1>
					<p class="mt-2 text-sm leading-6 text-gray-600 dark:text-gray-300">
						Inspect recorded execution graphs, model analytics, memory, retrieval, council consensus, and security posture.
					</p>
				</div>
				<a
					href="/"
					class="inline-flex min-h-10 items-center gap-2 rounded-xl border border-gray-200 px-3.5 text-sm font-medium text-gray-700 transition hover:bg-gray-50 dark:border-gray-800 dark:text-gray-200 dark:hover:bg-gray-850"
				>
					<ArrowLeft className="size-4" />
					<span>Back to chat</span>
				</a>
			</div>

			<nav
				class="mt-7 flex gap-5 overflow-x-auto border-b border-gray-200 dark:border-gray-800"
				aria-label="Observatory views"
			>
				{#each tabs as tab (tab.id)}
					<button
						type="button"
						aria-pressed={activeView === tab.id}
						class:tab-active={activeView === tab.id}
						class="observatory-tab"
						on:click={() => (activeView = tab.id)}
					>
						{tab.label}
					</button>
				{/each}
			</nav>

			{#if activeView === 'analytics'}
				<section aria-label="Model analytics" class="pt-6"><ModelAnalytics /></section>
			{:else if activeView === 'memory'}
				<section aria-label="Memory Observatory" class="pt-6">
					<MemoryObservatory onInspectRun={inspectRunFromSubsystem} />
				</section>
			{:else if activeView === 'rag'}
				<section aria-label="RAG Inspector" class="pt-6">
					<RagInspector onInspectRun={inspectRunFromSubsystem} />
				</section>
			{:else if activeView === 'consensus'}
				<section aria-label="Consensus Observatory" class="pt-6">
					<ConsensusObservatory onInspectRun={inspectRunFromSubsystem} />
				</section>
			{:else if activeView === 'security'}
				<section aria-label="Security Observatory" class="pt-6">
					<SecurityObservatory onInspectRun={inspectRunFromSubsystem} />
				</section>
			{:else}
				<section aria-label="Execution graph" class="pt-6">
					<p class="mb-5 text-sm leading-6 text-gray-600 dark:text-gray-300">
						This view reconstructs saved chat activity, including legacy web-search and retrieval status records. Stage grouping does not prove exact execution order or span parentage, and temporary chats are not shown.
					</p>
					<div class="observatory-layout">
						<aside class="runs-panel" aria-label="Recorded responses">
							<div class="panel-heading">
								<div>
									<h2>Responses</h2>
									<p>Select a conversation</p>
								</div>
								<button
									type="button"
									class="text-button"
									on:click={() => loadRuns()}
									disabled={loading}
									aria-label="Refresh responses"
								>
									Refresh
								</button>
							</div>

							{#if runs.length > 0}
								<div class="run-filter">
									<label for="observatory-run-filter" class="sr-only">Filter responses</label>
									<input
										id="observatory-run-filter"
										type="search"
										bind:value={searchQuery}
										placeholder="Filter by title or model…"
										class="filter-input"
									/>
								</div>
							{/if}

							{#if loading}
								<div class="panel-message" role="status">
									<Spinner className="size-4" /> Loading responses…
								</div>
							{:else if listError && !runs.length}
								<div class="panel-message" role="alert">
									<p>{listError}</p>
									<button type="button" class="text-button" on:click={() => loadRuns()}>
										Try again
									</button>
								</div>
							{:else if !runs.length}
								<div class="panel-message">
									<p>No recorded responses yet.</p>
									<p>Start a conversation to see available activity here.</p>
								</div>
							{:else if !filteredRuns.length}
								<div class="panel-message">
									<p>No responses match “{searchQuery}”.</p>
									<button type="button" class="text-button" on:click={() => (searchQuery = '')}>
										Clear filter
									</button>
								</div>
							{:else}
								<ul class="run-list">
									{#each filteredRuns as run (`${run.chat_id}:${run.message_id}`)}
										{@const tokenLabel = formatTokenSummary(run.usage)}
										<li>
											<button
												type="button"
												class="run-button"
												class:run-selected={sameRun(activeRun, run)}
												aria-pressed={sameRun(activeRun, run)}
												on:click={() => selectRun(run)}
											>
												<span class="run-title-row">
													<span class="status-dot {statusDotClass(run.status)}" aria-hidden="true"></span>
													<span class="run-title">{run.chat_title || 'Untitled conversation'}</span>
												</span>
												<span class="run-model">{run.model_id || 'Model not recorded'}</span>
												<span class="run-meta-row">
													<span class="run-time">{formatObservatoryDate(run.created_at)}</span>
													{#if tokenLabel}
														<span class="run-tokens tabular-nums">{tokenLabel}</span>
													{/if}
												</span>
											</button>
										</li>
									{/each}
								</ul>
								{#if listError}<p class="load-error" role="alert">{listError}</p>{/if}
								{#if hasMore}
									<button
										type="button"
										class="load-more"
										disabled={loadingMore}
										on:click={() => loadRuns(true)}
									>
										{loadingMore ? 'Loading…' : 'Load more'}
									</button>
								{/if}
							{/if}
						</aside>

						<div class="execution-area">
							{#if loadingDetails}
								<div class="graph-empty" role="status">
									<Spinner className="size-5" />
									<span>Loading recorded activity…</span>
								</div>
							{:else if detailError}
								<div class="graph-empty" role="alert">
									<p>{detailError}</p>
									{#if activeRun}
										<button
											type="button"
											class="text-button"
											on:click={() => activeRun && selectRun(activeRun)}
										>
											Try again
										</button>
									{/if}
								</div>
							{:else if details}
								<div class="graph-header">
									<div class="min-w-0">
										<h2>Recorded execution graph</h2>
										<p>
											{details.run.chat_title || 'Untitled conversation'} · {details.run.model_id ||
												'Model not recorded'}
										</p>
									</div>
									<a href={`/c/${encodeURIComponent(details.run.chat_id)}`} class="text-button">
										Open conversation <span aria-hidden="true">↗</span>
									</a>
								</div>
								{#if details.events?.length}
									<div class="detail-layout">
										<ExecutionGraph
											events={details.events}
											selectedEventId={selectedEvent?.id ?? null}
											onSelect={(event) => (selectedEvent = event)}
										/>
										<NodeInspector
											events={details.events}
											{selectedEvent}
											provenance={details.provenance}
											onSelect={(event) => (selectedEvent = event)}
										/>
									</div>
								{:else}
									<div class="graph-empty">No event details were saved for this response.</div>
								{/if}
							{:else}
								<div class="graph-empty">Select a response to see its recorded activity.</div>
							{/if}
						</div>
					</div>
				</section>
			{/if}
		</div>
	</main>
</div>

<style>
	button:focus-visible,
	a:focus-visible {
		outline: 2px solid #3b82f6;
		outline-offset: 3px;
	}
	.observatory-tab {
		padding: 0.75rem 0.1rem;
		border-bottom: 2px solid transparent;
		color: #6b7280;
		font-size: 0.875rem;
		font-weight: 500;
		white-space: nowrap;
	}
	.observatory-tab:hover,
	.observatory-tab.tab-active {
		color: #2563eb;
	}
	.observatory-tab.tab-active {
		border-color: #3b82f6;
	}
	:global(.dark) .observatory-tab {
		color: #a1a1aa;
	}
	:global(.dark) .observatory-tab:hover,
	:global(.dark) .observatory-tab.tab-active {
		color: #93c5fd;
	}

	.observatory-layout {
		display: grid;
		grid-template-columns: minmax(230px, 275px) minmax(0, 1fr);
		gap: 1rem;
		align-items: stretch;
	}
	.runs-panel,
	.execution-area {
		min-width: 0;
		border: 1px solid #e5e7eb;
		border-radius: 1rem;
		overflow: hidden;
		background: rgba(255, 255, 255, 0.65);
	}
	:global(.dark) .runs-panel,
	:global(.dark) .execution-area {
		background: #101216;
		border-color: #252b35;
	}
	.panel-heading,
	.graph-header {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 1rem;
		padding: 1.05rem 1.15rem 0.95rem;
		border-bottom: 1px solid #e5e7eb;
	}
	:global(.dark) .panel-heading,
	:global(.dark) .graph-header {
		border-color: #232934;
	}
	.panel-heading h2,
	.graph-header h2 {
		font-size: 0.9rem;
		font-weight: 650;
	}
	.panel-heading p,
	.graph-header p {
		margin-top: 0.25rem;
		color: #6b7280;
		font-size: 0.76rem;
		line-height: 1.25rem;
		overflow-wrap: anywhere;
	}
	:global(.dark) .panel-heading p,
	:global(.dark) .graph-header p {
		color: #a1a1aa;
	}

	.run-filter {
		padding: 0.6rem 0.65rem 0.35rem;
		border-bottom: 1px solid #f1f5f9;
	}
	:global(.dark) .run-filter {
		border-color: #1c222c;
	}
	.filter-input {
		width: 100%;
		border-radius: 0.6rem;
		border: 1px solid #e2e8f0;
		background: #ffffff;
		padding: 0.42rem 0.65rem;
		font-size: 0.78rem;
		color: #0f172a;
	}
	:global(.dark) .filter-input {
		border-color: #252d3a;
		background: #151a23;
		color: #f1f5f9;
	}
	.filter-input:focus-visible {
		outline: 2px solid #3b82f6;
		outline-offset: 1px;
	}

	.text-button {
		color: #2563eb;
		font-size: 0.78rem;
		font-weight: 600;
		white-space: nowrap;
	}
	:global(.dark) .text-button {
		color: #93c5fd;
	}
	.text-button:hover {
		text-decoration: underline;
	}
	.text-button:disabled {
		opacity: 0.55;
		cursor: default;
	}

	.run-list {
		max-height: 35rem;
		overflow-y: auto;
		padding: 0.5rem;
	}
	.run-button {
		width: 100%;
		display: flex;
		flex-direction: column;
		gap: 0.2rem;
		text-align: left;
		padding: 0.72rem 0.75rem;
		border: 1px solid transparent;
		border-radius: 0.7rem;
	}
	.run-button:hover {
		background: #f3f4f6;
	}
	.run-button.run-selected {
		border-color: #bfdbfe;
		background: #eff6ff;
	}
	:global(.dark) .run-button:hover {
		background: #1a1f28;
	}
	:global(.dark) .run-button.run-selected {
		border-color: #365b83;
		background: #162231;
	}
	.run-title-row {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		max-width: 100%;
	}
	.status-dot {
		flex-shrink: 0;
		width: 0.45rem;
		height: 0.45rem;
		border-radius: 999px;
	}
	.dot-ok {
		background: #10b981;
	}
	.dot-err {
		background: #ef4444;
	}
	.dot-warn {
		background: #f59e0b;
	}
	.dot-neutral {
		background: #94a3b8;
	}
	.run-title {
		font-size: 0.83rem;
		font-weight: 600;
		overflow: hidden;
		white-space: nowrap;
		text-overflow: ellipsis;
		max-width: 100%;
	}
	.run-model {
		color: #6b7280;
		font-size: 0.73rem;
		overflow: hidden;
		white-space: nowrap;
		text-overflow: ellipsis;
		max-width: 100%;
	}
	.run-meta-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.4rem;
		width: 100%;
	}
	.run-time,
	.run-tokens {
		color: #6b7280;
		font-size: 0.7rem;
		overflow: hidden;
		white-space: nowrap;
		text-overflow: ellipsis;
	}
	.run-tokens {
		flex-shrink: 0;
		color: #475569;
	}
	:global(.dark) .run-model,
	:global(.dark) .run-time {
		color: #9ca3af;
	}
	:global(.dark) .run-tokens {
		color: #94a3b8;
	}

	.panel-message {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 0.55rem;
		padding: 1.2rem;
		font-size: 0.82rem;
		color: #6b7280;
		line-height: 1.4rem;
	}
	:global(.dark) .panel-message {
		color: #a1a1aa;
	}
	.load-more {
		width: 100%;
		padding: 0.8rem;
		border-top: 1px solid #e5e7eb;
		color: #2563eb;
		font-size: 0.8rem;
	}
	:global(.dark) .load-more {
		border-color: #232934;
		color: #93c5fd;
	}
	.load-error {
		margin: 0.7rem;
		font-size: 0.8rem;
		color: #dc2626;
	}

	.execution-area {
		min-height: 30rem;
		display: flex;
		flex-direction: column;
	}
	.detail-layout {
		flex: 1;
		display: grid;
		grid-template-columns: minmax(0, 1fr) minmax(250px, 310px);
	}
	.graph-empty {
		min-height: 22rem;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 0.7rem;
		padding: 2rem;
		text-align: center;
		color: #6b7280;
		font-size: 0.85rem;
	}
	:global(.dark) .graph-empty {
		color: #a1a1aa;
	}

	@media (max-width: 960px) {
		.observatory-layout {
			grid-template-columns: 1fr;
		}
		.run-list {
			max-height: 15rem;
		}
		.detail-layout {
			grid-template-columns: 1fr;
		}
	}
	@media (max-width: 640px) {
		.graph-header {
			flex-direction: column;
		}
	}
</style>
