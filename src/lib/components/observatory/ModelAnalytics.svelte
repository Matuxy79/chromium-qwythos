<script lang="ts">
	import { onDestroy, onMount } from 'svelte';
	import { getUserUsage, type UserUsageResponse } from '$lib/apis/users';
	import { models } from '$lib/stores';
	import ArrowPath from '$lib/components/icons/ArrowPath.svelte';
	import Spinner from '$lib/components/common/Spinner.svelte';

	let usage: UserUsageResponse | null = null;
	let periodDays = 30;
	let loading = true;
	let error = false;
	let requestId = 0;
	let disposed = false;

	const formatNumber = (value: number) => new Intl.NumberFormat().format(value);

	const loadUsage = async () => {
		const id = ++requestId;
		loading = true;
		error = false;
		try {
			const result = await getUserUsage(localStorage.token, { days: periodDays });
			if (disposed || id !== requestId) return;
			if (!result) throw new Error('Usage data is unavailable');
			usage = result;
		} catch {
			if (disposed || id !== requestId) return;
			usage = null;
			error = true;
		} finally {
			if (!disposed && id === requestId) loading = false;
		}
	};

	const selectPeriod = (event: Event) => {
		periodDays = Number((event.currentTarget as HTMLSelectElement).value);
		void loadUsage();
	};

	const modelName = (id: string) => ($models ?? []).find((model) => model.id === id)?.name ?? id;

	$: periodTokens = (usage?.heatmap ?? []).reduce((total, day) => total + (day.tokens ?? 0), 0);
	$: topModels = (usage?.top_models ?? []).slice(0, 5);
	$: topTools = usage?.top_tools ?? [];

	onMount(() => {
		void loadUsage();
	});

	onDestroy(() => {
		disposed = true;
		requestId += 1;
	});
</script>

<section aria-labelledby="model-analytics-title" class="space-y-6">
	<div class="flex flex-wrap items-start justify-between gap-4">
		<div>
			<h2 id="model-analytics-title" class="text-lg font-semibold text-gray-950 dark:text-gray-50">Model analytics</h2>
			<p class="mt-1 max-w-2xl text-sm leading-6 text-gray-600 dark:text-gray-300">
				Your recorded model activity and token usage across conversations.
			</p>
		</div>
		<div class="flex items-center gap-2">
			<label for="observatory-analytics-period" class="sr-only">Activity period</label>
			<select
				id="observatory-analytics-period"
				value={periodDays}
				on:change={selectPeriod}
				class="min-h-10 rounded-xl border border-gray-200 bg-white px-3 text-sm text-gray-800 outline-none focus-visible:ring-2 focus-visible:ring-blue-500 dark:border-gray-700 dark:bg-gray-900 dark:text-gray-100"
			>
				<option value={7}>Last 7 days</option>
				<option value={30}>Last 30 days</option>
				<option value={90}>Last 90 days</option>
				<option value={365}>Last year</option>
			</select>
			<button
				type="button"
				class="flex size-10 items-center justify-center rounded-xl border border-gray-200 text-gray-600 transition hover:bg-gray-100 focus-visible:outline-2 focus-visible:outline-blue-500 disabled:opacity-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
				on:click={loadUsage}
				disabled={loading}
				aria-label="Refresh model analytics"
				title="Refresh"
			>
				<ArrowPath className="size-4" />
			</button>
		</div>
	</div>

	{#if loading}
		<div class="flex min-h-48 items-center justify-center gap-3 rounded-2xl border border-gray-200 text-sm text-gray-600 dark:border-gray-800 dark:text-gray-300" role="status">
			<Spinner className="size-4" />
			<span>Loading your recorded activity…</span>
		</div>
	{:else if error}
		<div class="rounded-2xl border border-red-200 bg-red-50 p-5 text-sm text-red-900 dark:border-red-900/60 dark:bg-red-950/20 dark:text-red-200" role="alert">
			<p class="font-medium">Couldn’t load your model activity.</p>
			<p class="mt-1">Check your connection and try again.</p>
			<button type="button" class="mt-3 font-medium underline underline-offset-4" on:click={loadUsage}>Try again</button>
		</div>
	{:else if usage}
		<div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-gray-850/25">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-300">Assistant messages</p>
				<p class="mt-2 text-2xl font-semibold tabular-nums text-gray-950 dark:text-gray-50">{formatNumber(usage.totals.assistant_messages)}</p>
				<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">In the selected period</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-gray-850/25">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-300">Recorded tokens</p>
				<p class="mt-2 text-2xl font-semibold tabular-nums text-gray-950 dark:text-gray-50">{formatNumber(periodTokens)}</p>
				<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">In the selected period</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-gray-850/25">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-300">Active days</p>
				<p class="mt-2 text-2xl font-semibold tabular-nums text-gray-950 dark:text-gray-50">{formatNumber(usage.totals.active_days)}</p>
				<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">In the selected period</p>
			</div>
		</div>

		<div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
			<section aria-labelledby="analytics-models" class="min-w-0 rounded-2xl border border-gray-200 dark:border-gray-800">
				<div class="border-b border-gray-200 px-5 py-4 dark:border-gray-800">
					<h3 id="analytics-models" class="text-sm font-semibold text-gray-950 dark:text-gray-100">Most used models</h3>
					<p class="mt-1 text-xs leading-5 text-gray-600 dark:text-gray-400">Up to five models, ranked by recorded assistant messages.</p>
				</div>
				{#if topModels.length === 0}
					<p class="px-5 py-6 text-sm text-gray-600 dark:text-gray-300">No model activity was recorded for this period.</p>
				{:else}
					<ul class="divide-y divide-gray-200 dark:divide-gray-800">
						{#each topModels as model (model.model_id)}
							<li class="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-5 py-3.5">
								<span class="min-w-0 break-all text-sm font-medium text-gray-900 dark:text-gray-100">{modelName(model.model_id)}</span>
								<span class="text-xs tabular-nums text-gray-600 dark:text-gray-300">{formatNumber(model.messages)} {model.messages === 1 ? 'message' : 'messages'}</span>
							</li>
						{/each}
					</ul>
				{/if}
			</section>

			<section aria-labelledby="analytics-tools" class="min-w-0 rounded-2xl border border-gray-200 dark:border-gray-800">
				<div class="border-b border-gray-200 px-5 py-4 dark:border-gray-800">
					<h3 id="analytics-tools" class="text-sm font-semibold text-gray-950 dark:text-gray-100">Recorded tool activity</h3>
					<p class="mt-1 text-xs leading-5 text-gray-600 dark:text-gray-400">Tool names captured in saved message data.</p>
				</div>
				{#if topTools.length === 0}
					<p class="px-5 py-6 text-sm text-gray-600 dark:text-gray-300">No tool activity was recorded for this period.</p>
				{:else}
					<ul class="divide-y divide-gray-200 dark:divide-gray-800">
						{#each topTools as tool (tool.name)}
							<li class="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-5 py-3.5">
								<span class="min-w-0 break-all text-sm font-medium text-gray-900 dark:text-gray-100">{tool.name}</span>
								<span class="text-xs tabular-nums text-gray-600 dark:text-gray-300">{formatNumber(tool.count)} recorded</span>
							</li>
						{/each}
					</ul>
				{/if}
			</section>
		</div>

		<p class="text-xs leading-5 text-gray-600 dark:text-gray-400">
			Counts reflect saved activity for your account. Some providers don’t report token usage, and not every tool or web search is captured in saved message data.
		</p>
	{/if}
</section>
