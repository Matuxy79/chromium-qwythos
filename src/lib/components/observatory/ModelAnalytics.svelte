<script lang="ts">
	import { onDestroy, onMount } from 'svelte';
	import { getUserUsage, type UserUsageResponse } from '$lib/apis/users';
	import { models } from '$lib/stores';
	import ArrowPath from '$lib/components/icons/ArrowPath.svelte';
	import Spinner from '$lib/components/common/Spinner.svelte';

	let usage: UserUsageResponse | null = null;
	let periodDays = 30;
	let chartMetric: 'tokens' | 'messages' = 'tokens';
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
	$: periodMessages = (usage?.heatmap ?? []).reduce((total, day) => total + (day.messages ?? 0), 0);
	$: topModels = (usage?.top_models ?? []).slice(0, 6);
	$: maxModelMessages = Math.max(1, ...topModels.map((m) => m.messages ?? 0));
	$: topTools = usage?.top_tools ?? [];
	$: maxToolCount = Math.max(1, ...topTools.map((t) => t.count ?? 0));
	$: chartSeries = (() => {
		const raw = usage?.heatmap ?? [];
		// For 90/365d periods, display weekly buckets if available so bars stay legible.
		const source = periodDays > 45 && (usage?.weekly_heatmap?.length ?? 0) > 0 ? usage!.weekly_heatmap : raw;
		const slice = source.slice(-30);
		const values = slice.map((entry) => (chartMetric === 'tokens' ? (entry.tokens ?? 0) : (entry.messages ?? 0)));
		const maxVal = Math.max(1, ...values);
		return slice.map((entry, idx) => ({
			key: entry.date || `bucket-${idx}`,
			date: entry.date ?? '',
			value: values[idx],
			pct: values[idx] > 0 ? Math.max(6, Math.round((values[idx] / maxVal) * 100)) : 2
		}));
	})();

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
			<h2 id="model-analytics-title" class="text-lg font-semibold text-gray-950 dark:text-gray-50">
				Model analytics
			</h2>
			<p class="mt-1 max-w-2xl text-sm leading-6 text-gray-600 dark:text-gray-300">
				Your recorded model activity, token distribution, and tool usage across conversations.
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
		<div
			class="flex min-h-48 items-center justify-center gap-3 rounded-2xl border border-gray-200 text-sm text-gray-600 dark:border-gray-800 dark:text-gray-300"
			role="status"
		>
			<Spinner className="size-4" />
			<span>Loading your recorded activity…</span>
		</div>
	{:else if error}
		<div
			class="rounded-2xl border border-red-200 bg-red-50 p-5 text-sm text-red-900 dark:border-red-900/60 dark:bg-red-950/20 dark:text-red-200"
			role="alert"
		>
			<p class="font-medium">Couldn’t load your model activity.</p>
			<p class="mt-1">Check your connection and try again.</p>
			<button type="button" class="mt-3 font-medium underline underline-offset-4" on:click={loadUsage}>
				Try again
			</button>
		</div>
	{:else if usage}
		<div class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Assistant messages</p>
				<p class="mt-2 text-2xl font-semibold tabular-nums text-gray-950 dark:text-gray-50">
					{formatNumber(usage.totals?.assistant_messages ?? 0)}
				</p>
				<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">
					{formatNumber(usage.totals?.models_used ?? topModels.length)} {(usage.totals?.models_used ?? topModels.length) === 1 ? 'model' : 'models'} recorded
				</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Recorded tokens</p>
				<p class="mt-2 text-2xl font-semibold tabular-nums text-gray-950 dark:text-gray-50">
					{formatNumber(periodTokens)}
				</p>
				<p class="mt-1 text-xs tabular-nums text-gray-600 dark:text-gray-400">
					{formatNumber(usage.totals?.input_tokens ?? 0)} in · {formatNumber(usage.totals?.output_tokens ?? 0)} out (lifetime)
				</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Active days</p>
				<p class="mt-2 text-2xl font-semibold tabular-nums text-gray-950 dark:text-gray-50">
					{formatNumber(usage.totals?.active_days ?? 0)}
				</p>
				<p class="mt-1 text-xs tabular-nums text-gray-600 dark:text-gray-400">
					Streak: {formatNumber(usage.totals?.current_streak ?? 0)}d (best {formatNumber(usage.totals?.longest_streak ?? 0)}d)
				</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Avg tokens / chat</p>
				<p class="mt-2 text-2xl font-semibold tabular-nums text-gray-950 dark:text-gray-50">
					{formatNumber(Math.round(usage.insights?.average_tokens_per_chat ?? 0))}
				</p>
				<p class="mt-1 text-xs tabular-nums text-gray-600 dark:text-gray-400">
					Peak day: {formatNumber(usage.totals?.peak_daily_tokens ?? periodTokens)} tokens
				</p>
			</div>
		</div>

		<section
			aria-labelledby="analytics-activity-chart"
			class="rounded-2xl border border-gray-200 bg-white/70 p-5 dark:border-gray-800 dark:bg-[#10141b]"
		>
			<div class="flex flex-wrap items-center justify-between gap-3">
				<div>
					<h3 id="analytics-activity-chart" class="text-sm font-semibold text-gray-950 dark:text-gray-100">
						Activity over time
					</h3>
					<p class="mt-0.5 text-xs text-gray-600 dark:text-gray-400">
						{periodDays > 45 ? 'Weekly' : 'Daily'} recorded {chartMetric} ({chartMetric === 'tokens' ? formatNumber(periodTokens) : formatNumber(periodMessages)} total in period)
					</p>
				</div>
				<div class="inline-flex rounded-xl border border-gray-200 p-0.5 text-xs dark:border-gray-800">
					<button
						type="button"
						class="rounded-lg px-3 py-1.5 font-medium transition {chartMetric === 'tokens'
							? 'bg-emerald-600 text-white dark:bg-emerald-500 dark:text-gray-950'
							: 'text-gray-600 hover:text-gray-900 dark:text-gray-300 dark:hover:text-white'}"
						aria-pressed={chartMetric === 'tokens'}
						on:click={() => (chartMetric = 'tokens')}
					>
						Tokens
					</button>
					<button
						type="button"
						class="rounded-lg px-3 py-1.5 font-medium transition {chartMetric === 'messages'
							? 'bg-emerald-600 text-white dark:bg-emerald-500 dark:text-gray-950'
							: 'text-gray-600 hover:text-gray-900 dark:text-gray-300 dark:hover:text-white'}"
						aria-pressed={chartMetric === 'messages'}
						on:click={() => (chartMetric = 'messages')}
					>
						Messages
					</button>
				</div>
			</div>

			{#if chartSeries.length === 0 || chartSeries.every((point) => point.value === 0)}
				<p class="mt-6 py-8 text-center text-sm text-gray-500 dark:text-gray-400">
					No recorded {chartMetric} in this time window.
				</p>
			{:else}
				<div
					class="mt-5 flex h-40 items-end gap-1.5 rounded-xl border border-gray-100 bg-gray-50/70 px-3 pt-4 pb-2 dark:border-gray-800/80 dark:bg-[#0b0e13]"
					role="img"
					aria-label="Bar chart of recorded {chartMetric} over time"
				>
					{#each chartSeries as bar (bar.key)}
						<div class="group relative flex h-full min-w-0 flex-1 flex-col items-center justify-end">
							<div
								class="w-full max-w-8 rounded-t-md transition-all {bar.value > 0
									? 'bg-emerald-600/85 group-hover:bg-emerald-500 dark:bg-emerald-400/85 dark:group-hover:bg-emerald-300'
									: 'bg-gray-200 dark:bg-gray-800'}"
								style="height: {bar.pct}%;"
								title="{bar.date}: {formatNumber(bar.value)} {chartMetric}"
							></div>
						</div>
					{/each}
				</div>
				<div class="mt-2 flex justify-between text-[11px] tabular-nums text-gray-500 dark:text-gray-400">
					<span>{chartSeries[0]?.date ?? ''}</span>
					<span>{chartSeries[chartSeries.length - 1]?.date ?? ''}</span>
				</div>
			{/if}
		</section>

		<div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
			<section
				aria-labelledby="analytics-models"
				class="min-w-0 rounded-2xl border border-gray-200 bg-white/70 dark:border-gray-800 dark:bg-[#10141b]"
			>
				<div class="border-b border-gray-200 px-5 py-4 dark:border-gray-800">
					<h3 id="analytics-models" class="text-sm font-semibold text-gray-950 dark:text-gray-100">
						Most used models
					</h3>
					<p class="mt-1 text-xs leading-5 text-gray-600 dark:text-gray-400">
						Ranked by recorded assistant messages with token totals when reported.
					</p>
				</div>
				{#if topModels.length === 0}
					<p class="px-5 py-6 text-sm text-gray-600 dark:text-gray-300">
						No model activity was recorded for this period.
					</p>
				{:else}
					<ul class="divide-y divide-gray-200 dark:divide-gray-800">
						{#each topModels as model (model.model_id)}
							<li class="space-y-2 px-5 py-3.5">
								<div class="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
									<span class="min-w-0 break-all text-sm font-medium text-gray-900 dark:text-gray-100">
										{modelName(model.model_id)}
									</span>
									<span class="text-xs tabular-nums text-gray-600 dark:text-gray-300">
										{formatNumber(model.messages)} {model.messages === 1 ? 'message' : 'messages'}
									</span>
								</div>
								<div class="h-1.5 w-full overflow-hidden rounded-full bg-gray-100 dark:bg-gray-800">
									<div
										class="h-full rounded-full bg-emerald-600 dark:bg-emerald-400"
										style="width: {Math.max(4, Math.round((model.messages / maxModelMessages) * 100))}%;"
									></div>
								</div>
								{#if (model.total_tokens ?? 0) > 0 || (model.input_tokens ?? 0) > 0 || (model.output_tokens ?? 0) > 0}
									<p class="text-[11px] tabular-nums text-gray-500 dark:text-gray-400">
										{formatNumber(model.input_tokens ?? 0)} in · {formatNumber(model.output_tokens ?? 0)} out · {formatNumber(model.total_tokens ?? 0)} total tokens
									</p>
								{/if}
							</li>
						{/each}
					</ul>
				{/if}
			</section>

			<section
				aria-labelledby="analytics-tools"
				class="min-w-0 rounded-2xl border border-gray-200 bg-white/70 dark:border-gray-800 dark:bg-[#10141b]"
			>
				<div class="border-b border-gray-200 px-5 py-4 dark:border-gray-800">
					<h3 id="analytics-tools" class="text-sm font-semibold text-gray-950 dark:text-gray-100">
						Recorded tool activity
					</h3>
					<p class="mt-1 text-xs leading-5 text-gray-600 dark:text-gray-400">
						Tool names captured in saved message data.
					</p>
				</div>
				{#if topTools.length === 0}
					<p class="px-5 py-6 text-sm text-gray-600 dark:text-gray-300">
						No tool activity was recorded for this period.
					</p>
				{:else}
					<ul class="divide-y divide-gray-200 dark:divide-gray-800">
						{#each topTools as tool (tool.name)}
							<li class="space-y-2 px-5 py-3.5">
								<div class="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
									<span class="min-w-0 break-all text-sm font-medium text-gray-900 dark:text-gray-100">
										{tool.name}
									</span>
									<span class="text-xs tabular-nums text-gray-600 dark:text-gray-300">
										{formatNumber(tool.count)} recorded
									</span>
								</div>
								<div class="h-1.5 w-full overflow-hidden rounded-full bg-gray-100 dark:bg-gray-800">
									<div
										class="h-full rounded-full bg-amber-500 dark:bg-amber-400"
										style="width: {Math.max(4, Math.round((tool.count / maxToolCount) * 100))}%;"
									></div>
								</div>
							</li>
						{/each}
					</ul>
				{/if}
			</section>
		</div>

		<p class="text-xs leading-5 text-gray-600 dark:text-gray-400">
			Counts reflect saved activity for your account. Some providers do not report token usage or costs, and not every tool or web search is captured in saved message data.
		</p>
	{/if}
</section>
