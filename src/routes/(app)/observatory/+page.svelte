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
	import ArrowPath from '$lib/components/icons/ArrowPath.svelte';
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
		{ id: 'execution', label: 'Execution Graph' },
		{ id: 'analytics', label: 'Model Analytics' },
		{ id: 'memory', label: 'Memory Observatory' },
		{ id: 'rag', label: 'RAG Inspector' },
		{ id: 'consensus', label: 'Consensus Observatory' },
		{ id: 'security', label: 'Security Observatory' }
	];

	let activeView: ObservatoryTab = 'execution';
	let runs: ObservatoryRun[] = [];
	let searchQuery = '';
	let activeRun: ObservatoryRun | null = null;
	let details: ObservatoryRunDetails | null = null;
	let selectedEvent: ObservatoryEvent | null = null;
	let zoom = 1;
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

	const adjustZoom = (delta: number) => {
		zoom = Math.min(1.3, Math.max(0.7, Math.round((zoom + delta) * 10) / 10));
	};

	const resetZoom = () => {
		zoom = 1;
	};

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
	<nav class="ios-safe-top flex min-h-14 shrink-0 items-center justify-between gap-2 px-4 pt-[calc(var(--safe-top)+0.5rem)] pb-1 select-none">
		<div class="flex items-center gap-1.5">
			{#if $mobile}<MobileSidebarToggle />{/if}
			<span class="px-1 text-sm font-medium text-gray-900 dark:text-gray-100">Model Observatory</span>
		</div>
		<a
			href="/"
			class="inline-flex min-h-9 items-center gap-1.5 rounded-xl border border-gray-200 px-3 text-xs font-medium text-gray-700 transition hover:bg-gray-50 dark:border-[#252c3d] dark:bg-[#121622] dark:text-gray-200 dark:hover:bg-[#191f2f]"
		>
			<ArrowLeft className="size-3.5" />
			<span>Back to chat</span>
		</a>
	</nav>

	<main class="min-h-0 flex-1 overflow-y-auto px-4 pb-10 sm:px-6">
		<div class="mx-auto max-w-[94rem] pt-3 sm:pt-5">
			<header class="flex flex-wrap items-center justify-between gap-4">
				<div class="flex items-center gap-3.5">
					<div
						class="flex size-10 shrink-0 items-center justify-center rounded-xl border border-indigo-200 bg-indigo-50 text-indigo-600 dark:border-indigo-500/30 dark:bg-indigo-500/15 dark:text-indigo-400"
						aria-hidden="true"
					>
						<svg viewBox="0 0 24 24" class="size-5" fill="none" stroke="currentColor" stroke-width="1.8">
							<path d="M12 3L3 8l9 5 9-5-9-5z" stroke-linejoin="round" />
							<path d="M3 12.5l9 5 9-5" stroke-linecap="round" stroke-linejoin="round" />
							<path d="M3 17l9 5 9-5" stroke-linecap="round" stroke-linejoin="round" />
						</svg>
					</div>
					<div>
						<h1 class="text-xl font-semibold tracking-tight text-gray-950 dark:text-gray-50 sm:text-2xl">
							Model Observatory
						</h1>
						<p class="mt-0.5 text-xs leading-5 text-gray-600 dark:text-gray-400 sm:text-sm">
							Observe, inspect and understand your chat executions.
						</p>
					</div>
				</div>
			</header>

			<nav class="tab-bar mt-5" aria-label="Observatory views">
				{#each tabs as tab (tab.id)}
					<button
						type="button"
						aria-pressed={activeView === tab.id}
						class:tab-active={activeView === tab.id}
						class="seg-tab"
						on:click={() => (activeView = tab.id)}
					>
						{#if tab.id === 'execution'}
							<svg viewBox="0 0 20 20" class="tab-icon icon-indigo" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
								<circle cx="10" cy="4.5" r="2" />
								<circle cx="5" cy="14.5" r="2" />
								<circle cx="15" cy="14.5" r="2" />
								<path d="M10 6.5v3M10 9.5L5.8 12.7M10 9.5l4.2 3.2" stroke-linecap="round" />
							</svg>
						{:else if tab.id === 'analytics'}
							<svg viewBox="0 0 20 20" class="tab-icon icon-emerald" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
								<path d="M4.5 15.5V10M8.2 15.5V6.5M11.8 15.5V9M15.5 15.5V4.5" stroke-linecap="round" />
							</svg>
						{:else if tab.id === 'memory'}
							<svg viewBox="0 0 20 20" class="tab-icon icon-violet" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
								<rect x="3.5" y="4.5" width="13" height="11" rx="2" />
								<path d="M3.5 10h13M8 4.5v11M12 4.5v11" />
							</svg>
						{:else if tab.id === 'rag'}
							<svg viewBox="0 0 20 20" class="tab-icon icon-amber" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
								<circle cx="9" cy="9" r="5" />
								<path d="M13 13l3.5 3.5" stroke-linecap="round" />
							</svg>
						{:else if tab.id === 'consensus'}
							<svg viewBox="0 0 20 20" class="tab-icon icon-cyan" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
								<circle cx="10" cy="10" r="2.2" />
								<circle cx="10" cy="3.8" r="1.5" />
								<circle cx="4.5" cy="14.2" r="1.5" />
								<circle cx="15.5" cy="14.2" r="1.5" />
								<path d="M10 5.5v2.3M8.2 11.4l-2.4 1.8M11.8 11.4l2.4 1.8" />
							</svg>
						{:else}
							<svg viewBox="0 0 20 20" class="tab-icon icon-rose" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
								<path d="M10 3.2l5.5 2.2v4.4c0 3.5-2.3 6-5.5 7-3.2-1-5.5-3.5-5.5-7V5.4L10 3.2z" stroke-linejoin="round" />
								<path d="M7.6 10l1.6 1.6 3.3-3.3" stroke-linecap="round" stroke-linejoin="round" />
							</svg>
						{/if}
						<span>{tab.label}</span>
					</button>
				{/each}
			</nav>

			{#if activeView === 'analytics'}
				<section aria-label="Model analytics" class="pt-5"><ModelAnalytics /></section>
			{:else if activeView === 'memory'}
				<section aria-label="Memory Observatory" class="pt-5">
					<MemoryObservatory onInspectRun={inspectRunFromSubsystem} />
				</section>
			{:else if activeView === 'rag'}
				<section aria-label="RAG Inspector" class="pt-5">
					<RagInspector onInspectRun={inspectRunFromSubsystem} />
				</section>
			{:else if activeView === 'consensus'}
				<section aria-label="Consensus Observatory" class="pt-5">
					<ConsensusObservatory onInspectRun={inspectRunFromSubsystem} />
				</section>
			{:else if activeView === 'security'}
				<section aria-label="Security Observatory" class="pt-5">
					<SecurityObservatory onInspectRun={inspectRunFromSubsystem} />
				</section>
			{:else}
				<section aria-label="Execution graph" class="pt-5">
					<div class="workspace-grid">
						<aside class="runs-panel" aria-label="Recorded responses">
							<div class="panel-heading">
								<div>
									<h2>Conversation executions</h2>
									<p>Your recent conversation runs</p>
								</div>
								<button
									type="button"
									class="icon-btn"
									on:click={() => loadRuns()}
									disabled={loading}
									aria-label="Refresh responses"
									title="Refresh"
								>
									<ArrowPath className="size-3.5" />
								</button>
							</div>

							<div class="run-filter">
								<label for="observatory-run-filter" class="sr-only">Search conversations</label>
								<div class="search-wrap">
									<svg viewBox="0 0 20 20" class="search-icon" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
										<circle cx="9" cy="9" r="5" />
										<path d="M13 13l3.2 3.2" stroke-linecap="round" />
									</svg>
									<input
										id="observatory-run-filter"
										type="search"
										bind:value={searchQuery}
										placeholder="Search conversations…"
										class="filter-input"
									/>
								</div>
							</div>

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
									<p>No conversations match “{searchQuery}”.</p>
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
												<div class="run-lead" aria-hidden="true">
													<svg viewBox="0 0 20 20" class="size-4" fill="none" stroke="currentColor" stroke-width="1.5">
														<path d="M4.5 5.5h11a1.5 1.5 0 011.5 1.5v6a1.5 1.5 0 01-1.5 1.5H9l-3.2 2.2V14.5H4.5A1.5 1.5 0 013 13V7a1.5 1.5 0 011.5-1.5z" stroke-linejoin="round" />
													</svg>
												</div>
												<div class="run-copy">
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
												</div>
												<svg viewBox="0 0 16 16" class="run-chevron" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
													<path d="M6 3.5L10.5 8 6 12.5" stroke-linecap="round" stroke-linejoin="round" />
												</svg>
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

						<div class="graph-panel">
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
									<div class="flex min-w-0 items-center gap-2.5">
										<svg viewBox="0 0 20 20" class="size-4 shrink-0 text-gray-500 dark:text-gray-400" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
											<path d="M4.5 5.5h11a1.5 1.5 0 011.5 1.5v6a1.5 1.5 0 01-1.5 1.5H9l-3.2 2.2V14.5H4.5A1.5 1.5 0 013 13V7a1.5 1.5 0 011.5-1.5z" stroke-linejoin="round" />
										</svg>
										<div class="min-w-0">
											<h2 class="truncate">{details.run.chat_title || 'Recorded execution graph'}</h2>
											<p class="truncate">
												Execution graph · {details.run.model_id || 'Model not recorded'}
											</p>
										</div>
									</div>

									<div class="graph-controls">
										<button
											type="button"
											class="ctrl-btn"
											aria-label="Reset graph zoom"
											title="Fit to 100%"
											on:click={resetZoom}
										>
											<svg viewBox="0 0 16 16" class="size-3.5" fill="none" stroke="currentColor" stroke-width="1.5">
												<path d="M2.5 5.5v-3h3M10.5 2.5h3v3M13.5 10.5v3h-3M5.5 13.5h-3v-3" stroke-linecap="round" stroke-linejoin="round" />
											</svg>
										</button>
										<div class="zoom-group" role="group" aria-label="Graph zoom">
											<button type="button" class="zoom-btn" aria-label="Zoom out" on:click={() => adjustZoom(-0.1)}>−</button>
											<span class="zoom-readout tabular-nums">{Math.round(zoom * 100)}%</span>
											<button type="button" class="zoom-btn" aria-label="Zoom in" on:click={() => adjustZoom(0.1)}>+</button>
										</div>
										<a
											href={`/c/${encodeURIComponent(details.run.chat_id)}`}
											class="open-chat-link"
											title="Open conversation"
										>
											<span>Open</span>
											<span aria-hidden="true">↗</span>
										</a>
									</div>
								</div>

								{#if details.events?.length}
									<ExecutionGraph
										events={details.events}
										selectedEventId={selectedEvent?.id ?? null}
										{zoom}
										onSelect={(event) => (selectedEvent = event)}
									/>
								{:else}
									<div class="graph-empty">No event details were saved for this response.</div>
								{/if}
							{:else}
								<div class="graph-empty">
									<div class="empty-icon" aria-hidden="true">
										<svg viewBox="0 0 24 24" class="size-6" fill="none" stroke="currentColor" stroke-width="1.6">
											<circle cx="12" cy="5" r="2.2" />
											<circle cx="6" cy="17" r="2.2" />
											<circle cx="18" cy="17" r="2.2" />
											<path d="M12 7.2V11m0 0L7.3 15.2M12 11l4.7 4.2" stroke-linecap="round" />
										</svg>
									</div>
									<p class="empty-title">No recorded runs yet</p>
									<p class="empty-sub">Run a chat to see its execution graph, including model, tools and retrieval steps.</p>
									<a href="/" class="empty-cta">Go to Chat <span aria-hidden="true">↗</span></a>
								</div>
							{/if}
						</div>

						<NodeInspector
							events={details?.events ?? []}
							{selectedEvent}
							provenance={details?.provenance}
							onSelect={(event) => (selectedEvent = event)}
						/>
					</div>
				</section>
			{/if}
		</div>
	</main>
</div>

<style>
	button:focus-visible,
	a:focus-visible {
		outline: 2px solid #6366f1;
		outline-offset: 2px;
	}

	/* Iconized segmented 6-tab bar matching mockup */
	.tab-bar {
		display: flex;
		align-items: stretch;
		overflow-x: auto;
		border: 1px solid #e2e8f0;
		border-radius: 0.85rem;
		background: #f8fafc;
		padding: 0.22rem;
		gap: 0.2rem;
	}
	:global(.dark) .tab-bar {
		border-color: #23293a;
		background: #0d1018;
	}
	.seg-tab {
		flex: 1 0 auto;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		gap: 0.5rem;
		padding: 0.55rem 0.9rem;
		border-radius: 0.65rem;
		border: 1px solid transparent;
		font-size: 0.8rem;
		font-weight: 500;
		color: #475569;
		white-space: nowrap;
		transition:
			background 0.14s ease,
			border-color 0.14s ease,
			color 0.14s ease;
	}
	:global(.dark) .seg-tab {
		color: #9ca3af;
	}
	.seg-tab:hover {
		color: #0f172a;
		background: rgba(99, 102, 241, 0.06);
	}
	:global(.dark) .seg-tab:hover {
		color: #e5e7eb;
		background: rgba(99, 102, 241, 0.1);
	}
	.seg-tab.tab-active {
		background: #ffffff;
		border-color: #c7d2fe;
		color: #312e81;
		box-shadow: 0 1px 4px rgba(15, 23, 42, 0.06);
	}
	:global(.dark) .seg-tab.tab-active {
		background: linear-gradient(180deg, rgba(67, 79, 148, 0.42), rgba(39, 46, 86, 0.55));
		border-color: rgba(129, 140, 248, 0.45);
		color: #f8fafc;
		box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
	}
	.tab-icon {
		width: 1rem;
		height: 1rem;
		flex-shrink: 0;
	}
	.icon-indigo { color: #6366f1; }
	.icon-emerald { color: #10b981; }
	.icon-violet { color: #8b5cf6; }
	.icon-amber { color: #f59e0b; }
	.icon-cyan { color: #06b6d4; }
	.icon-rose { color: #f43f5e; }
	:global(.dark) .icon-indigo { color: #818cf8; }
	:global(.dark) .icon-emerald { color: #34d399; }
	:global(.dark) .icon-violet { color: #a78bfa; }
	:global(.dark) .icon-amber { color: #fbbf24; }
	:global(.dark) .icon-cyan { color: #22d3ee; }
	:global(.dark) .icon-rose { color: #fb7185; }

	/* Three distinct glass cards: Runs | Execution Graph | Node Inspector */
	.workspace-grid {
		display: grid;
		grid-template-columns: minmax(235px, 275px) minmax(0, 1fr) minmax(245px, 295px);
		gap: 0.9rem;
		align-items: stretch;
	}

	.runs-panel,
	.graph-panel {
		min-width: 0;
		display: flex;
		flex-direction: column;
		border: 1px solid #e5e7eb;
		border-radius: 1rem;
		overflow: hidden;
		background: rgba(255, 255, 255, 0.72);
	}
	:global(.dark) .runs-panel,
	:global(.dark) .graph-panel {
		background: #10131c;
		border-color: #23293a;
	}

	.panel-heading,
	.graph-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.75rem;
		padding: 0.9rem 1.05rem;
		border-bottom: 1px solid #e5e7eb;
	}
	:global(.dark) .panel-heading,
	:global(.dark) .graph-header {
		border-color: #1f2534;
	}
	.panel-heading h2,
	.graph-header h2 {
		font-size: 0.88rem;
		font-weight: 650;
		color: #0f172a;
	}
	:global(.dark) .panel-heading h2,
	:global(.dark) .graph-header h2 {
		color: #f1f5f9;
	}
	.panel-heading p,
	.graph-header p {
		margin-top: 0.14rem;
		color: #64748b;
		font-size: 0.73rem;
		line-height: 1.15rem;
	}
	:global(.dark) .panel-heading p,
	:global(.dark) .graph-header p {
		color: #8b95a8;
	}

	.icon-btn {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		width: 1.85rem;
		height: 1.85rem;
		border-radius: 0.5rem;
		border: 1px solid #e2e8f0;
		color: #475569;
		background: #ffffff;
	}
	:global(.dark) .icon-btn {
		border-color: #262d3f;
		background: #161b27;
		color: #cbd5e1;
	}
	.icon-btn:hover:not(:disabled) {
		background: #f1f5f9;
	}
	:global(.dark) .icon-btn:hover:not(:disabled) {
		background: #202738;
	}
	.icon-btn:disabled {
		opacity: 0.5;
	}

	.graph-controls {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		flex-shrink: 0;
	}
	.ctrl-btn,
	.open-chat-link {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		gap: 0.25rem;
		height: 1.85rem;
		padding: 0 0.55rem;
		border-radius: 0.5rem;
		border: 1px solid #e2e8f0;
		background: #ffffff;
		font-size: 0.73rem;
		font-weight: 550;
		color: #334155;
		white-space: nowrap;
	}
	:global(.dark) .ctrl-btn,
	:global(.dark) .open-chat-link {
		border-color: #262d3f;
		background: #151925;
		color: #cbd5e1;
	}
	.ctrl-btn:hover,
	.open-chat-link:hover {
		background: #f1f5f9;
		color: #0f172a;
	}
	:global(.dark) .ctrl-btn:hover,
	:global(.dark) .open-chat-link:hover {
		background: #1f2638;
		color: #ffffff;
	}

	.zoom-group {
		display: inline-flex;
		align-items: center;
		height: 1.85rem;
		border-radius: 0.5rem;
		border: 1px solid #e2e8f0;
		background: #ffffff;
		overflow: hidden;
	}
	:global(.dark) .zoom-group {
		border-color: #262d3f;
		background: #151925;
	}
	.zoom-btn {
		padding: 0 0.45rem;
		height: 100%;
		font-size: 0.85rem;
		color: #475569;
	}
	:global(.dark) .zoom-btn {
		color: #cbd5e1;
	}
	.zoom-btn:hover {
		background: #f1f5f9;
	}
	:global(.dark) .zoom-btn:hover {
		background: #202738;
	}
	.zoom-readout {
		padding: 0 0.35rem;
		font-size: 0.72rem;
		font-weight: 500;
		color: #334155;
	}
	:global(.dark) .zoom-readout {
		color: #cbd5e1;
	}

	.run-filter {
		padding: 0.65rem 0.7rem 0.4rem;
	}
	.search-wrap {
		position: relative;
		display: flex;
		align-items: center;
	}
	.search-icon {
		position: absolute;
		left: 0.6rem;
		width: 0.9rem;
		height: 0.9rem;
		color: #94a3b8;
		pointer-events: none;
	}
	.filter-input {
		width: 100%;
		border-radius: 0.6rem;
		border: 1px solid #e2e8f0;
		background: #ffffff;
		padding: 0.44rem 0.65rem 0.44rem 1.95rem;
		font-size: 0.78rem;
		color: #0f172a;
	}
	:global(.dark) .filter-input {
		border-color: #252c3d;
		background: #151925;
		color: #f1f5f9;
	}

	.text-button {
		color: #4f46e5;
		font-size: 0.78rem;
		font-weight: 600;
		white-space: nowrap;
	}
	:global(.dark) .text-button {
		color: #818cf8;
	}
	.text-button:hover {
		text-decoration: underline;
	}

	.run-list {
		max-height: 36rem;
		overflow-y: auto;
		padding: 0.35rem 0.55rem 0.65rem;
		display: flex;
		flex-direction: column;
		gap: 0.3rem;
	}
	.run-button {
		width: 100%;
		display: flex;
		align-items: center;
		gap: 0.65rem;
		text-align: left;
		padding: 0.68rem 0.7rem;
		border: 1px solid transparent;
		border-radius: 0.75rem;
		transition: background 0.12s ease, border-color 0.12s ease;
	}
	.run-button:hover {
		background: #f1f5f9;
	}
	.run-button.run-selected {
		border-color: #c7d2fe;
		background: #eef2ff;
	}
	:global(.dark) .run-button:hover {
		background: #171c29;
	}
	:global(.dark) .run-button.run-selected {
		border-color: rgba(129, 140, 248, 0.45);
		background: rgba(67, 79, 148, 0.26);
	}
	.run-lead {
		flex-shrink: 0;
		color: #64748b;
	}
	:global(.dark) .run-lead {
		color: #8b95a8;
	}
	.run-button.run-selected .run-lead {
		color: #4f46e5;
	}
	:global(.dark) .run-button.run-selected .run-lead {
		color: #a5b4fc;
	}
	.run-copy {
		min-width: 0;
		flex: 1;
		display: flex;
		flex-direction: column;
		gap: 0.14rem;
	}
	.run-chevron {
		flex-shrink: 0;
		width: 0.85rem;
		height: 0.85rem;
		color: #94a3b8;
	}
	.run-title-row {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		max-width: 100%;
	}
	.status-dot {
		flex-shrink: 0;
		width: 0.42rem;
		height: 0.42rem;
		border-radius: 999px;
	}
	.dot-ok { background: #10b981; }
	.dot-err { background: #ef4444; }
	.dot-warn { background: #f59e0b; }
	.dot-neutral { background: #94a3b8; }

	.run-title {
		font-size: 0.8rem;
		font-weight: 600;
		overflow: hidden;
		white-space: nowrap;
		text-overflow: ellipsis;
		color: #0f172a;
	}
	:global(.dark) .run-title {
		color: #f1f5f9;
	}
	.run-model {
		color: #64748b;
		font-size: 0.71rem;
		overflow: hidden;
		white-space: nowrap;
		text-overflow: ellipsis;
	}
	.run-meta-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.4rem;
	}
	.run-time,
	.run-tokens {
		color: #64748b;
		font-size: 0.68rem;
		overflow: hidden;
		white-space: nowrap;
		text-overflow: ellipsis;
	}
	.run-tokens {
		flex-shrink: 0;
	}
	:global(.dark) .run-model,
	:global(.dark) .run-time,
	:global(.dark) .run-tokens {
		color: #8b95a8;
	}

	.panel-message {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 0.55rem;
		padding: 1.15rem;
		font-size: 0.8rem;
		color: #64748b;
		line-height: 1.35rem;
	}
	:global(.dark) .panel-message {
		color: #9ca3af;
	}
	.load-more {
		width: 100%;
		padding: 0.75rem;
		border-top: 1px solid #e5e7eb;
		color: #4f46e5;
		font-size: 0.78rem;
		font-weight: 600;
	}
	:global(.dark) .load-more {
		border-color: #1f2534;
		color: #818cf8;
	}
	.load-error {
		margin: 0.65rem;
		font-size: 0.78rem;
		color: #dc2626;
	}

	.graph-panel {
		min-height: 31rem;
	}
	.graph-empty {
		flex: 1;
		min-height: 22rem;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 0.55rem;
		padding: 2rem;
		text-align: center;
		color: #64748b;
		font-size: 0.83rem;
	}
	:global(.dark) .graph-empty {
		color: #94a3b8;
	}
	.empty-icon {
		display: flex;
		align-items: center;
		justify-content: center;
		width: 2.75rem;
		height: 2.75rem;
		border-radius: 0.85rem;
		border: 1px solid #e2e8f0;
		color: #6366f1;
		margin-bottom: 0.25rem;
	}
	:global(.dark) .empty-icon {
		border-color: #252d42;
		background: rgba(99, 102, 241, 0.12);
		color: #818cf8;
	}
	.empty-title {
		font-size: 0.92rem;
		font-weight: 650;
		color: #0f172a;
	}
	:global(.dark) .empty-title {
		color: #f1f5f9;
	}
	.empty-sub {
		max-width: 24rem;
		font-size: 0.78rem;
		line-height: 1.25rem;
	}
	.empty-cta {
		margin-top: 0.4rem;
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		padding: 0.45rem 0.9rem;
		border-radius: 0.65rem;
		border: 1px solid #d1d5db;
		background: #ffffff;
		font-size: 0.78rem;
		font-weight: 600;
		color: #111827;
	}
	:global(.dark) .empty-cta {
		border-color: #2b3348;
		background: #171c28;
		color: #f3f4f6;
	}

	@media (max-width: 1080px) {
		.workspace-grid {
			grid-template-columns: minmax(220px, 260px) minmax(0, 1fr);
		}
		.workspace-grid > :global(:last-child) {
			grid-column: 1 / -1;
		}
	}
	@media (max-width: 820px) {
		.workspace-grid {
			grid-template-columns: 1fr;
		}
		.run-list {
			max-height: 15rem;
		}
		.graph-header {
			flex-direction: column;
			align-items: flex-start;
		}
	}
</style>
