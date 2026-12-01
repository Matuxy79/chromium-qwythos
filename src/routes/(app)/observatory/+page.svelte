<script lang="ts">
	import { onDestroy, onMount } from 'svelte';
	import { WEBUI_API_BASE_URL } from '$lib/constants';
	import { WEBUI_NAME, mobile, showSidebar } from '$lib/stores';
	import MobileSidebarToggle from '$lib/components/layout/MobileSidebarToggle.svelte';
	import ArrowLeft from '$lib/components/icons/ArrowLeft.svelte';
	import Spinner from '$lib/components/common/Spinner.svelte';
	import ModelAnalytics from '$lib/components/observatory/ModelAnalytics.svelte';

	type Run = {
		chat_id: string;
		message_id: string;
		chat_title?: string | null;
		model_id?: string | null;
		created_at?: number | string | null;
		status?: string | null;
		usage?: Record<string, unknown> | null;
	};
	type RecordedEvent = {
		id: string;
		type: string;
		label: string;
		description?: string | null;
		status?: string | null;
		timestamp?: number | string | null;
		metadata?: Record<string, unknown> | null;
	};
	type RunPage = { runs: Run[]; has_more: boolean; offset: number; limit: number };
	type RunDetails = { run: Run; events: RecordedEvent[]; provenance?: { note?: string; limitations?: string } };

	let activeView: 'execution' | 'analytics' = 'execution';
	let runs: Run[] = [];
	let activeRun: Run | null = null;
	let details: RunDetails | null = null;
	let selectedEvent: RecordedEvent | null = null;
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

	async function request<T>(path: string): Promise<T> {
		const response = await fetch(`${WEBUI_API_BASE_URL}/observatory${path}`, {
			headers: { authorization: `Bearer ${localStorage.token ?? ''}` }
		});
		if (!response.ok) {
			if (response.status === 401 || response.status === 403) throw new Error('You do not have access to this activity.');
			if (response.status === 404) throw new Error('This activity could not be found.');
			throw new Error('Could not load recorded activity. Please try again.');
		}
		return await response.json();
	}

	const sameRun = (a: Run | null, b: Run) =>
		!!a && a.chat_id === b.chat_id && a.message_id === b.message_id;

	const selectRun = async (run: Run) => {
		const requestId = ++detailsRequest;
		activeRun = run;
		details = null;
		selectedEvent = null;
		detailError = '';
		loadingDetails = true;
		try {
			const next = await request<RunDetails>(
				`/runs/${encodeURIComponent(run.chat_id)}/${encodeURIComponent(run.message_id)}`
			);
			if (destroyed || requestId !== detailsRequest) return;
			details = next;
			selectedEvent = next.events?.[0] ?? null;
		} catch (error) {
			if (destroyed || requestId !== detailsRequest) return;
			detailError = error instanceof Error ? error.message : 'Could not load this activity.';
		} finally {
			if (!destroyed && requestId === detailsRequest) loadingDetails = false;
		}
	};

	const loadRuns = async (more = false) => {
		const requestId = ++listRequest;
		if (more) loadingMore = true;
		else loading = true;
		listError = '';
		try {
			const page = await request<RunPage>(`/runs?limit=${pageSize}&offset=${more ? runs.length : 0}`);
			if (destroyed || requestId !== listRequest) return;
			runs = more ? [...runs, ...(page.runs ?? [])] : (page.runs ?? []);
			hasMore = Boolean(page.has_more);
			if (!more) {
				if (runs.length) await selectRun(runs.find((run) => sameRun(activeRun, run)) ?? runs[0]);
				else { activeRun = null; details = null; selectedEvent = null; }
			}
		} catch (error) {
			if (destroyed || requestId !== listRequest) return;
			listError = error instanceof Error ? error.message : 'Could not load recorded activity.';
		} finally {
			if (!destroyed && requestId === listRequest) { loading = false; loadingMore = false; }
		}
	};

	const formatDate = (value?: number | string | null): string => {
		if (value === null || value === undefined || value === '') return 'Time not recorded';
		const numeric = typeof value === 'number' ? value : Number(value);
		const date = new Date(Number.isFinite(numeric) ? (numeric < 1e12 ? numeric * 1000 : numeric) : value);
		return Number.isNaN(date.getTime()) ? 'Time not recorded' : date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
	};
	const formatLabel = (value: string) => value.replace(/[_-]+/g, ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());
	const formatStatus = (value: string) =>
		value === 'not_completed' ? 'Incomplete when saved' : value === 'running' || value === 'in_progress' ? 'In progress when last saved' : formatLabel(value);
	const metadataEntries = (event: RecordedEvent): [string, unknown][] =>
		Object.entries(event.metadata ?? {}).filter(([, value]) => value !== null && value !== undefined && value !== '');
	const formatValue = (value: unknown): string => {
		if (typeof value === 'object') return JSON.stringify(value, null, 2);
		return String(value);
	};
	const eventTone = (type: string) => {
		switch (type) {
			case 'input': return 'input';
			case 'model': return 'model';
			case 'web_search': return 'search';
			case 'retrieval': return 'retrieval';
			case 'tool': return 'tool';
			case 'response': return 'response';
			default: return 'other';
		}
	};

	onMount(() => { void loadRuns(); });
	onDestroy(() => { destroyed = true; ++detailsRequest; ++listRequest; });
</script>

<svelte:head><title>Model Observatory / {$WEBUI_NAME}</title></svelte:head>

<div class="flex h-screen max-h-[100dvh] w-full min-w-0 max-w-full flex-col transition-width duration-200 ease-in-out {$showSidebar ? 'md:max-w-[calc(100%-var(--sidebar-width))]' : 'md:max-w-[calc(100%-42px)]'}">
	<nav class="ios-safe-top flex min-h-14 shrink-0 items-center gap-1 px-3 pt-2 pb-1 select-none">
		{#if $mobile}<MobileSidebarToggle />{/if}
		<span class="px-1 text-sm font-medium text-gray-900 dark:text-gray-100">Model Observatory</span>
	</nav>

	<main class="min-h-0 flex-1 overflow-y-auto px-4 pb-12 sm:px-8">
		<div class="mx-auto max-w-[90rem] pt-6 sm:pt-9">
			<div class="flex flex-wrap items-start justify-between gap-5">
				<div>
					<h1 class="text-2xl font-semibold tracking-tight text-gray-950 dark:text-gray-50 sm:text-3xl">Model Observatory</h1>
					<p class="mt-2 text-sm leading-6 text-gray-600 dark:text-gray-300">Explore the activity recorded for your conversations.</p>
				</div>
				<a href="/" class="inline-flex min-h-10 items-center gap-2 rounded-xl border border-gray-200 px-3.5 text-sm font-medium text-gray-700 transition hover:bg-gray-50 dark:border-gray-800 dark:text-gray-200 dark:hover:bg-gray-850"><ArrowLeft className="size-4" /><span>Back to chat</span></a>
			</div>

			<nav class="mt-7 flex gap-6 overflow-x-auto border-b border-gray-200 dark:border-gray-800" aria-label="Observatory views">
				<button type="button" aria-pressed={activeView === 'execution'} class:tab-active={activeView === 'execution'} class="observatory-tab" on:click={() => activeView = 'execution'}>Execution graph</button>
				<button type="button" aria-pressed={activeView === 'analytics'} class:tab-active={activeView === 'analytics'} class="observatory-tab" on:click={() => activeView = 'analytics'}>Model analytics</button>
			</nav>

			{#if activeView === 'analytics'}
				<section aria-label="Model analytics" class="pt-6"><ModelAnalytics /></section>
			{:else}
				<section aria-label="Execution graph" class="pt-6">
					<p class="mb-5 text-sm leading-6 text-gray-600 dark:text-gray-300">This view summarizes saved chat activity. Display order does not establish execution order or parentage. Temporary chats and messages without saved records are not shown; complete traces and timings may not have been recorded.</p>
					<div class="observatory-layout">
						<aside class="runs-panel" aria-label="Recorded responses">
							<div class="panel-heading"><div><h2>Responses</h2><p>Select a conversation</p></div><button type="button" class="text-button" on:click={() => loadRuns()} disabled={loading} aria-label="Refresh responses">Refresh</button></div>
							{#if loading}
								<div class="panel-message" role="status"><Spinner className="size-4" /> Loading responses…</div>
							{:else if listError && !runs.length}
								<div class="panel-message" role="alert"><p>{listError}</p><button type="button" class="text-button" on:click={() => loadRuns()}>Try again</button></div>
							{:else if !runs.length}
								<div class="panel-message"><p>No recorded responses yet.</p><p>Start a conversation to see available activity here.</p></div>
							{:else}
								<ul class="run-list">
									{#each runs as run (`${run.chat_id}:${run.message_id}`)}
										<li><button type="button" class="run-button" class:run-selected={sameRun(activeRun, run)} aria-pressed={sameRun(activeRun, run)} on:click={() => selectRun(run)}><span class="run-title">{run.chat_title || 'Untitled conversation'}</span><span class="run-model">{run.model_id || 'Model not recorded'}</span><span class="run-time">{formatDate(run.created_at)}</span></button></li>
									{/each}
								</ul>
								{#if listError}<p class="load-error" role="alert">{listError}</p>{/if}
								{#if hasMore}<button type="button" class="load-more" disabled={loadingMore} on:click={() => loadRuns(true)}>{loadingMore ? 'Loading…' : 'Load more'}</button>{/if}
							{/if}
						</aside>
						<div class="execution-area">
							{#if loadingDetails}
								<div class="graph-empty" role="status"><Spinner className="size-5" /><span>Loading recorded activity…</span></div>
							{:else if detailError}
								<div class="graph-empty" role="alert"><p>{detailError}</p>{#if activeRun}<button type="button" class="text-button" on:click={() => activeRun && selectRun(activeRun)}>Try again</button>{/if}</div>
							{:else if details}
								<div class="graph-header"><div><h2>Recorded activity</h2><p>{details.run.chat_title || 'Untitled conversation'} · {details.run.model_id || 'Model not recorded'}</p></div><a href={`/c/${encodeURIComponent(details.run.chat_id)}`} class="text-button">Open conversation <span aria-hidden="true">↗</span></a></div>
								{#if details.events?.length}
									<div class="detail-layout">
										<div class="graph-canvas" aria-label="Recorded events"><ul class="event-list">{#each details.events as event (event.id)}<li><button type="button" class="event-node event-{eventTone(event.type)}" class:event-selected={selectedEvent?.id === event.id} aria-pressed={selectedEvent?.id === event.id} on:click={() => selectedEvent = event}><span class="event-kind"><span class="event-dot"></span>{formatLabel(event.type || 'event')}</span><strong>{event.label}</strong>{#if event.status}<span class="event-status">{formatStatus(event.status)}</span>{/if}</button></li>{/each}</ul></div>
										<aside class="inspector" aria-label="Event details"><h3>Inspect event</h3>{#if selectedEvent}<div class="inspector-content"><div class="inspector-label">{formatLabel(selectedEvent.type || 'event')}</div><h4>{selectedEvent.label}</h4>{#if selectedEvent.description}<p class="inspector-description">{selectedEvent.description}</p>{/if}<dl><div><dt>Status</dt><dd>{selectedEvent.status ? formatStatus(selectedEvent.status) : 'Not recorded'}</dd></div><div><dt>{selectedEvent.type === 'response' ? 'Message created' : 'Recorded time'}</dt><dd>{formatDate(selectedEvent.timestamp)}</dd></div>{#each metadataEntries(selectedEvent) as [key, value] (key)}<div><dt>{formatLabel(key)}</dt><dd><pre>{formatValue(value)}</pre></dd></div>{/each}</dl></div>{:else}<p class="inspector-description">Select a recorded event to inspect it.</p>{/if}</aside>
									</div>
								{:else}<div class="graph-empty">No event details were saved for this response.</div>{/if}
							{:else}
								<div class="graph-empty">Select a response to see its recorded activity.</div>
							{/if}
						</div>
					</div>
					<p class="mt-6 text-xs leading-5 text-gray-500 dark:text-gray-400">Memory, RAG, consensus and security views are planned. Full trace collection requires additional instrumentation.</p>
				</section>
			{/if}
		</div>
	</main>
</div>

<style>
	button:focus-visible, a:focus-visible { outline:2px solid #3b82f6; outline-offset:3px; }
	.observatory-tab { padding: 0.75rem 0.1rem; border-bottom: 2px solid transparent; color: #6b7280; font-size: 0.875rem; font-weight: 500; white-space: nowrap; }
	.observatory-tab:hover, .observatory-tab.tab-active { color: #2563eb; }
	.observatory-tab.tab-active { border-color: #3b82f6; }
	:global(.dark) .observatory-tab { color: #a1a1aa; }
	:global(.dark) .observatory-tab:hover, :global(.dark) .observatory-tab.tab-active { color: #93c5fd; }
	.observatory-layout { display: grid; grid-template-columns: minmax(220px, 265px) minmax(0, 1fr); gap: 1rem; align-items: stretch; }
	.runs-panel, .execution-area { min-width: 0; border: 1px solid #e5e7eb; border-radius: 1rem; overflow: hidden; background: rgba(255,255,255,.65); }
	:global(.dark) .runs-panel, :global(.dark) .execution-area { background: #101216; border-color: #2b3039; }
	.panel-heading, .graph-header { display:flex; align-items:flex-start; justify-content:space-between; gap: 1rem; padding:1.2rem 1.2rem 1rem; border-bottom:1px solid #e5e7eb; }
	:global(.dark) .panel-heading, :global(.dark) .graph-header { border-color:#2b3039; }
	.panel-heading h2, .graph-header h2 { font-size:.9rem; font-weight:650; }
	.panel-heading p, .graph-header p { margin-top:.3rem; color:#6b7280; font-size:.76rem; line-height:1.3rem; overflow-wrap:anywhere; }
	:global(.dark) .panel-heading p, :global(.dark) .graph-header p { color:#a1a1aa; }
	.text-button { color:#2563eb; font-size:.78rem; font-weight:600; white-space:nowrap; }
	:global(.dark) .text-button { color:#93c5fd; }
	.text-button:hover { text-decoration:underline; }
	.text-button:disabled { opacity:.55; cursor:default; }
	.run-list { max-height:35rem; overflow-y:auto; padding:.5rem; }
	.run-button { width:100%; display:flex; flex-direction:column; gap:.2rem; text-align:left; padding:.8rem; border:1px solid transparent; border-radius:.7rem; }
	.run-button:hover { background:#f3f4f6; }
	.run-button.run-selected { border-color:#bfdbfe; background:#eff6ff; }
	:global(.dark) .run-button:hover { background:#1c2028; }
	:global(.dark) .run-button.run-selected { border-color:#365b83; background:#172331; }
	.run-title { font-size:.84rem; font-weight:600; overflow:hidden; white-space:nowrap; text-overflow:ellipsis; max-width:100%; }
	.run-model, .run-time { color:#6b7280; font-size:.74rem; overflow:hidden; white-space:nowrap; text-overflow:ellipsis; max-width:100%; }
	:global(.dark) .run-model, :global(.dark) .run-time { color:#a1a1aa; }
	.panel-message { display:flex; flex-direction:column; align-items:flex-start; gap:.55rem; padding:1.2rem; font-size:.82rem; color:#6b7280; line-height:1.4rem; }
	:global(.dark) .panel-message { color:#a1a1aa; }
	.load-more { width:100%; padding:.8rem; border-top:1px solid #e5e7eb; color:#2563eb; font-size:.8rem; }
	:global(.dark) .load-more { border-color:#2b3039; color:#93c5fd; }
	.load-error { margin:.7rem; font-size:.8rem; color:#dc2626; }
	.execution-area { min-height:30rem; }
	.detail-layout { display:grid; grid-template-columns:minmax(0,1fr) minmax(220px, 290px); }
	.graph-canvas { min-height:29rem; padding:1.75rem; background-color:#f8fafc; background-image:radial-gradient(#d5dbe5 0.8px, transparent 0.8px); background-size:16px 16px; }
	:global(.dark) .graph-canvas { background-color:#0c1014; background-image:radial-gradient(#2a313a .8px,transparent .8px); }
	.event-list { display:grid; grid-template-columns:repeat(auto-fit, minmax(min(100%, 12rem), 1fr)); gap:.9rem; align-content:start; }
	.event-list li { min-width:0; }
	.event-node { --event-color:#52697f; display:flex; flex-direction:column; align-items:flex-start; gap:.3rem; width:100%; text-align:left; border:1px solid color-mix(in srgb, var(--event-color) 65%, transparent); border-radius:.65rem; padding:.75rem .85rem; background:#fff; box-shadow:0 2px 5px #00000008; }
	:global(.dark) .event-node { background:#161c23; }
	.event-node:hover, .event-node.event-selected { outline:2px solid var(--event-color); outline-offset:2px; }
	.event-model, .event-response { --event-color:#047857; } .event-search, .event-tool { --event-color:#8b5b00; } .event-retrieval { --event-color:#6942a1; }
	:global(.dark) .event-node { --event-color:#9fb5cc; }
	:global(.dark) .event-model, :global(.dark) .event-response { --event-color:#34d399; }
	:global(.dark) .event-search, :global(.dark) .event-tool { --event-color:#fbbf24; }
	:global(.dark) .event-retrieval { --event-color:#c4a5ff; }
	.event-kind { display:flex; align-items:center; gap:.4rem; color:var(--event-color); font-size:.67rem; font-weight:700; text-transform:uppercase; letter-spacing:.045em; }
	.event-dot { width:.42rem; height:.42rem; border-radius:100%; background:var(--event-color); }
	.event-node strong { font-size:.83rem; font-weight:600; overflow-wrap:anywhere; }
	.event-status { color:#6b7280; font-size:.73rem; }
	:global(.dark) .event-status { color:#a1a1aa; }
	.inspector { border-left:1px solid #e5e7eb; padding:1.2rem; }
	:global(.dark) .inspector { border-color:#2b3039; }
	.inspector h3 { font-size:.85rem; font-weight:650; }
	.inspector-content { margin-top:1.2rem; }
	.inspector-label { color:#6b7280; font-size:.7rem; font-weight:700; text-transform:uppercase; letter-spacing:.04em; }
	:global(.dark) .inspector-label { color:#a1a1aa; }
	.inspector h4 { margin-top:.45rem; font-size:.95rem; font-weight:650; overflow-wrap:anywhere; }
	.inspector-description { margin-top:.6rem; font-size:.8rem; line-height:1.45rem; color:#6b7280; overflow-wrap:anywhere; }
	:global(.dark) .inspector-description { color:#a1a1aa; }
	.inspector dl { margin-top:1.2rem; border-top:1px solid #e5e7eb; }
	:global(.dark) .inspector dl { border-color:#2b3039; }
	.inspector dl div { padding:.75rem 0; border-bottom:1px solid #e5e7eb; }
	:global(.dark) .inspector dl div { border-color:#2b3039; }
	.inspector dt { color:#6b7280; font-size:.74rem; } .inspector dd { margin-top:.3rem; font-size:.8rem; overflow-wrap:anywhere; } .inspector pre { white-space:pre-wrap; font:inherit; }
	:global(.dark) .inspector dt { color:#a1a1aa; }
	.graph-empty { min-height:22rem; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:.7rem; padding:2rem; text-align:center; color:#6b7280; font-size:.85rem; }
	:global(.dark) .graph-empty { color:#a1a1aa; }
	@media (max-width: 960px) { .observatory-layout { grid-template-columns:1fr; } .run-list { max-height:15rem; } .detail-layout { grid-template-columns:1fr; } .inspector { border-left:0; border-top:1px solid #e5e7eb; } }
	@media (max-width: 640px) { .graph-header { flex-direction:column; } .graph-canvas { padding:1.25rem; min-height:20rem; } }
</style>
