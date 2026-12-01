<script lang="ts">
	import { onDestroy, onMount } from 'svelte';
	import {
		formatNumber,
		formatObservatoryDate,
		formatObservatoryStatus,
		getObservatoryConsensus,
		type ObservatoryConsensusResponse,
		type ObservatoryRun
	} from '$lib/apis/observatory';
	import { models } from '$lib/stores';
	import ArrowPath from '$lib/components/icons/ArrowPath.svelte';
	import Spinner from '$lib/components/common/Spinner.svelte';

	export let onInspectRun: (run: ObservatoryRun) => void = () => {};

	let data: ObservatoryConsensusResponse | null = null;
	let loading = true;
	let error = '';
	let requestId = 0;
	let destroyed = false;

	const modelName = (id: string) => ($models ?? []).find((model) => model.id === id)?.name ?? id;

	const load = async () => {
		const id = ++requestId;
		loading = true;
		error = '';
		try {
			const res = await getObservatoryConsensus();
			if (destroyed || id !== requestId) return;
			data = res;
		} catch (err) {
			if (destroyed || id !== requestId) return;
			data = null;
			error = err instanceof Error ? err.message : 'Could not load consensus observations.';
		} finally {
			if (!destroyed && id === requestId) loading = false;
		}
	};

	$: constellation = (() => {
		const roster = data?.roster ?? [];
		const cx = 180;
		const cy = 112;
		const radius = 78;
		const members = roster.filter((m) => !m.is_chairman);
		const chairman = roster.find((m) => m.is_chairman) ?? null;
		const nodes = members.map((item, idx) => {
			const angle = (Math.PI * 2 * idx) / Math.max(1, members.length) - Math.PI / 2;
			return {
				...item,
				x: cx + Math.cos(angle) * radius,
				y: cy + Math.sin(angle) * radius
			};
		});
		return { cx, cy, chairman, nodes };
	})();

	onMount(() => {
		void load();
	});

	onDestroy(() => {
		destroyed = true;
		requestId += 1;
	});
</script>

<section aria-labelledby="consensus-observatory-title" class="space-y-6">
	<div class="flex flex-wrap items-start justify-between gap-4">
		<div>
			<h2 id="consensus-observatory-title" class="text-lg font-semibold text-gray-950 dark:text-gray-50">
				Consensus Observatory
			</h2>
			<p class="mt-1 max-w-2xl text-sm leading-6 text-gray-600 dark:text-gray-300">
				LLM Council multi-model roster configuration and recorded deliberation activity.
			</p>
		</div>
		<button
			type="button"
			class="flex size-10 items-center justify-center rounded-xl border border-gray-200 text-gray-600 transition hover:bg-gray-100 focus-visible:outline-2 focus-visible:outline-blue-500 disabled:opacity-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
			on:click={load}
			disabled={loading}
			aria-label="Refresh consensus observations"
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
			<span>Loading consensus observations…</span>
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
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Council status</p>
				<p class="mt-2 text-lg font-semibold text-gray-950 dark:text-gray-50">
					{data.council_enabled && data.council_configured ? 'Active' : data.council_enabled ? 'Unconfigured' : 'Disabled'}
				</p>
				<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">
					{formatNumber(data.roster.length)} {data.roster.length === 1 ? 'model' : 'models'} in roster
				</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Chairman model</p>
				<p class="mt-2 truncate text-base font-semibold text-gray-950 dark:text-gray-50" title={data.chairman_model ?? ''}>
					{data.chairman_model ? modelName(data.chairman_model) : 'Not set'}
				</p>
				<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">Stage-3 synthesizer</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Recorded council runs</p>
				<p class="mt-2 text-2xl font-semibold tabular-nums text-gray-950 dark:text-gray-50">
					{formatNumber(data.totals.council_runs)}
				</p>
				<p class="mt-1 text-xs tabular-nums text-gray-600 dark:text-gray-400">
					{formatNumber(data.totals.completed_runs)} completed · {formatNumber(data.totals.error_runs)} errors
				</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Council tokens</p>
				<p class="mt-2 text-2xl font-semibold tabular-nums text-gray-950 dark:text-gray-50">
					{formatNumber(data.totals.total_tokens)}
				</p>
				<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">
					From last {formatNumber(data.totals.inspected_runs)} saved responses
				</p>
			</div>
		</div>

		<div class="grid grid-cols-1 gap-4 lg:grid-cols-5">
			<section
				aria-labelledby="consensus-topology-title"
				class="rounded-2xl border border-gray-200 bg-white/70 p-5 lg:col-span-2 dark:border-gray-800 dark:bg-[#10141b]"
			>
				<h3 id="consensus-topology-title" class="text-sm font-semibold text-gray-950 dark:text-gray-100">
					Council topology
				</h3>
				<p class="mt-0.5 text-xs text-gray-600 dark:text-gray-400">
					Stage 1 answers → Stage 2 peer ranking → Stage 3 chairman synthesis.
				</p>

				{#if data.roster.length === 0}
					<p class="mt-6 rounded-xl border border-dashed border-gray-200 px-4 py-8 text-center text-sm text-gray-600 dark:border-gray-800 dark:text-gray-400">
						Configure at least two models under <code class="text-xs">council.models</code> to activate LLM Council.
					</p>
				{:else}
					<div class="mt-4 flex justify-center rounded-xl border border-gray-100 bg-gray-50/70 p-2 dark:border-gray-800/80 dark:bg-[#0b0e13]">
						<svg
							viewBox="0 0 360 224"
							class="h-52 w-full max-w-[360px]"
							role="img"
							aria-label="LLM Council topology connecting chairman and member models"
						>
							{#each constellation.nodes as member (member.model_id)}
								<line
									x1={constellation.cx}
									y1={constellation.cy}
									x2={member.x}
									y2={member.y}
									class="stroke-cyan-600/50 dark:stroke-cyan-400/50"
									stroke-width="2"
								/>
							{/each}
							{#each constellation.nodes as member (member.model_id)}
								<g>
									<circle
										cx={member.x}
										cy={member.y}
										r="15"
										class="fill-white stroke-cyan-600 dark:fill-[#141921] dark:stroke-cyan-400"
										stroke-width="2"
									/>
									<title>{modelName(member.model_id)}</title>
								</g>
							{/each}
							{#if constellation.chairman}
								<g>
									<circle
										cx={constellation.cx}
										cy={constellation.cy}
										r="22"
										class="fill-cyan-600/20 stroke-cyan-500 dark:fill-cyan-400/20 dark:stroke-cyan-300"
										stroke-width="2.5"
									/>
									<text
										x={constellation.cx}
										y={constellation.cy + 4}
										text-anchor="middle"
										class="fill-cyan-900 text-[10px] font-bold dark:fill-cyan-200"
									>
										CHAIR
									</text>
									<title>Chairman: {modelName(constellation.chairman.model_id)}</title>
								</g>
							{/if}
						</svg>
					</div>

					<ul class="mt-4 space-y-1.5">
						{#each data.roster as item (item.model_id)}
							<li class="flex items-center justify-between gap-2 rounded-lg border border-gray-100 px-3 py-2 text-xs dark:border-gray-800/80">
								<span class="truncate font-medium text-gray-900 dark:text-gray-100">
									{modelName(item.model_id)}
								</span>
								<span
									class="shrink-0 rounded-full px-2 py-0.5 text-[11px] font-medium {item.is_chairman
										? 'bg-cyan-100 text-cyan-900 dark:bg-cyan-500/20 dark:text-cyan-300'
										: 'bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-400'}"
								>
									{item.is_chairman ? 'Chairman' : 'Member'}
								</span>
							</li>
						{/each}
					</ul>
				{/if}
			</section>

			<section
				aria-labelledby="consensus-runs-title"
				class="rounded-2xl border border-gray-200 bg-white/70 lg:col-span-3 dark:border-gray-800 dark:bg-[#10141b]"
			>
				<div class="border-b border-gray-200 px-5 py-4 dark:border-gray-800">
					<h3 id="consensus-runs-title" class="text-sm font-semibold text-gray-950 dark:text-gray-100">
						Recent LLM Council runs
					</h3>
					<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">
						Conversations using the <code class="text-[11px]">llm-council</code> model or <code class="text-[11px]">run_llm_council</code> tool.
					</p>
				</div>
				{#if data.recent_runs.length === 0}
					<p class="px-5 py-6 text-sm text-gray-600 dark:text-gray-300">
						No LLM Council runs recorded in your recent conversations.
					</p>
				{:else}
					<ul class="divide-y divide-gray-200 dark:divide-gray-800">
						{#each data.recent_runs as run (`${run.chat_id}:${run.message_id}`)}
							<li class="flex items-center justify-between gap-3 px-5 py-3.5">
								<div class="min-w-0">
									<div class="flex items-center gap-2">
										<p class="truncate text-sm font-medium text-gray-900 dark:text-gray-100">
											{run.chat_title || 'Untitled conversation'}
										</p>
										<span class="shrink-0 rounded-full bg-cyan-50 px-2 py-0.5 text-[11px] font-medium text-cyan-800 dark:bg-cyan-500/15 dark:text-cyan-300">
											{run.via === 'tool' ? 'Tool' : 'Model'}
										</span>
									</div>
									<p class="truncate text-xs text-gray-500 dark:text-gray-400">
										{formatObservatoryStatus(run.status)} · {formatObservatoryDate(run.created_at)}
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
