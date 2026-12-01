<script lang="ts">
	import { onDestroy, onMount } from 'svelte';
	import {
		formatNumber,
		formatObservatoryDate,
		formatObservatoryLabel,
		getObservatorySecurity,
		type ObservatoryRun,
		type ObservatorySecurityResponse
	} from '$lib/apis/observatory';
	import ArrowPath from '$lib/components/icons/ArrowPath.svelte';
	import Spinner from '$lib/components/common/Spinner.svelte';

	export let onInspectRun: (run: ObservatoryRun) => void = () => {};

	let data: ObservatorySecurityResponse | null = null;
	let loading = true;
	let error = '';
	let requestId = 0;
	let destroyed = false;

	const load = async () => {
		const id = ++requestId;
		loading = true;
		error = '';
		try {
			const res = await getObservatorySecurity();
			if (destroyed || id !== requestId) return;
			data = res;
		} catch (err) {
			if (destroyed || id !== requestId) return;
			data = null;
			error = err instanceof Error ? err.message : 'Could not load security observations.';
		} finally {
			if (!destroyed && id === requestId) loading = false;
		}
	};

	$: errorRate =
		data && data.activity.inspected_runs > 0
			? ((data.activity.error_runs / data.activity.inspected_runs) * 100).toFixed(1)
			: '0.0';

	$: permissionGroups = data
		? [
				{ title: 'Feature & tool access', entries: Object.entries(data.permissions.features) },
				{ title: 'Workspace permissions', entries: Object.entries(data.permissions.workspace) },
				{ title: 'Chat capabilities', entries: Object.entries(data.permissions.chat) }
			]
		: [];

	onMount(() => {
		void load();
	});

	onDestroy(() => {
		destroyed = true;
		requestId += 1;
	});
</script>

<section aria-labelledby="security-observatory-title" class="space-y-6">
	<div class="flex flex-wrap items-start justify-between gap-4">
		<div>
			<h2 id="security-observatory-title" class="text-lg font-semibold text-gray-950 dark:text-gray-50">
				Security Observatory
			</h2>
			<p class="mt-1 max-w-2xl text-sm leading-6 text-gray-600 dark:text-gray-300">
				Your effective tool and workspace permissions, telemetry posture, and recorded response failures.
			</p>
		</div>
		<button
			type="button"
			class="flex size-10 items-center justify-center rounded-xl border border-gray-200 text-gray-600 transition hover:bg-gray-100 focus-visible:outline-2 focus-visible:outline-blue-500 disabled:opacity-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
			on:click={load}
			disabled={loading}
			aria-label="Refresh security observations"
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
			<span>Loading security observations…</span>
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
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Account role</p>
				<p class="mt-2 text-lg font-semibold capitalize text-gray-950 dark:text-gray-50">
					{data.role}
				</p>
				<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">
					{data.role === 'admin' ? 'Administrative overrides apply' : 'Group & default policy applied'}
				</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Audit log level</p>
				<p class="mt-2 text-lg font-semibold text-gray-950 dark:text-gray-50">
					{data.telemetry.audit_log_level}
				</p>
				<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">
					OTEL {data.telemetry.otel_traces_enabled ? 'traces on' : 'traces off'} · Langfuse {data.telemetry.langfuse_configured ? 'configured' : 'not set'}
				</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Recorded errors</p>
				<p class="mt-2 text-2xl font-semibold tabular-nums text-gray-950 dark:text-gray-50">
					{formatNumber(data.activity.error_runs)}
				</p>
				<p class="mt-1 text-xs tabular-nums text-gray-600 dark:text-gray-400">
					{errorRate}% across {formatNumber(data.activity.inspected_runs)} runs · {formatNumber(data.activity.incomplete_runs)} incomplete
				</p>
			</div>
			<div class="rounded-2xl border border-gray-200 bg-gray-50/60 px-5 py-4 dark:border-gray-800 dark:bg-[#10141b]">
				<p class="text-xs font-medium text-gray-600 dark:text-gray-400">Tool invocations</p>
				<p class="mt-2 text-2xl font-semibold tabular-nums text-gray-950 dark:text-gray-50">
					{formatNumber(data.activity.tool_calls_recorded)}
				</p>
				<p class="mt-1 text-xs tabular-nums text-gray-600 dark:text-gray-400">
					{formatNumber(data.activity.distinct_tools.length)} distinct tools in recent runs
				</p>
			</div>
		</div>

		<section
			aria-labelledby="security-permissions-title"
			class="rounded-2xl border border-gray-200 bg-white/70 p-5 dark:border-gray-800 dark:bg-[#10141b]"
		>
			<div class="flex flex-wrap items-center justify-between gap-2">
				<div>
					<h3 id="security-permissions-title" class="text-sm font-semibold text-gray-950 dark:text-gray-100">
						Effective tool &amp; workspace permissions
					</h3>
					<p class="mt-0.5 text-xs text-gray-600 dark:text-gray-400">
						Current capability flags resolved for your signed-in account.
					</p>
				</div>
				<div class="flex flex-wrap gap-2 text-[11px]">
					<span class="rounded-full border border-gray-200 px-2.5 py-0.5 text-gray-600 dark:border-gray-700 dark:text-gray-300">
						OTEL traces: <strong>{data.telemetry.otel_traces_enabled ? 'On' : 'Off'}</strong>
					</span>
					<span class="rounded-full border border-gray-200 px-2.5 py-0.5 text-gray-600 dark:border-gray-700 dark:text-gray-300">
						OTEL metrics: <strong>{data.telemetry.otel_metrics_enabled ? 'On' : 'Off'}</strong>
					</span>
					<span class="rounded-full border border-gray-200 px-2.5 py-0.5 text-gray-600 dark:border-gray-700 dark:text-gray-300">
						Langfuse: <strong>{data.telemetry.langfuse_configured ? 'Configured' : 'Off'}</strong>
					</span>
				</div>
			</div>

			<div class="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
				{#each permissionGroups as group (group.title)}
					<div class="rounded-xl border border-gray-100 bg-gray-50/70 p-4 dark:border-gray-800/80 dark:bg-[#0b0e13]">
						<h4 class="text-xs font-semibold uppercase tracking-wide text-gray-500 dark:text-gray-400">
							{group.title}
						</h4>
						<ul class="mt-3 space-y-2">
							{#each group.entries as [key, allowed] (key)}
								<li class="flex items-center justify-between gap-2 text-xs">
									<span class="text-gray-800 dark:text-gray-200">{formatObservatoryLabel(key)}</span>
									<span
										class="rounded-full px-2 py-0.5 text-[11px] font-medium {allowed
											? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-500/15 dark:text-emerald-300'
											: 'bg-gray-200/80 text-gray-600 dark:bg-gray-800 dark:text-gray-400'}"
									>
										{allowed ? 'Allowed' : 'Restricted'}
									</span>
								</li>
							{/each}
						</ul>
					</div>
				{/each}
			</div>
		</section>

		<div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
			<section
				aria-labelledby="security-errors-title"
				class="rounded-2xl border border-gray-200 bg-white/70 dark:border-gray-800 dark:bg-[#10141b]"
			>
				<div class="border-b border-gray-200 px-5 py-4 dark:border-gray-800">
					<h3 id="security-errors-title" class="text-sm font-semibold text-gray-950 dark:text-gray-100">
						Recent response errors
					</h3>
					<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">
						Saved assistant responses flagged with an error status (raw error messages omitted).
					</p>
				</div>
				{#if data.recent_errors.length === 0}
					<p class="px-5 py-6 text-sm text-gray-600 dark:text-gray-300">
						No errors recorded across your recent responses.
					</p>
				{:else}
					<ul class="divide-y divide-gray-200 dark:divide-gray-800">
						{#each data.recent_errors as run (`${run.chat_id}:${run.message_id}`)}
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

			<section
				aria-labelledby="security-tools-title"
				class="rounded-2xl border border-gray-200 bg-white/70 dark:border-gray-800 dark:bg-[#10141b]"
			>
				<div class="border-b border-gray-200 px-5 py-4 dark:border-gray-800">
					<h3 id="security-tools-title" class="text-sm font-semibold text-gray-950 dark:text-gray-100">
						Recorded tool calls
					</h3>
					<p class="mt-1 text-xs text-gray-600 dark:text-gray-400">
						Tool names seen in your last {formatNumber(data.activity.inspected_runs)} assistant responses.
					</p>
				</div>
				{#if data.activity.distinct_tools.length === 0}
					<p class="px-5 py-6 text-sm text-gray-600 dark:text-gray-300">
						No tool calls recorded in your recent responses.
					</p>
				{:else}
					<ul class="divide-y divide-gray-200 dark:divide-gray-800">
						{#each data.activity.distinct_tools as tool (tool.name)}
							<li class="flex items-center justify-between gap-4 px-5 py-3.5 text-sm">
								<span class="min-w-0 break-all font-medium text-gray-900 dark:text-gray-100">
									{tool.name}
								</span>
								<span class="shrink-0 rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-medium tabular-nums text-rose-800 dark:bg-rose-500/15 dark:text-rose-300">
									{formatNumber(tool.count)} {tool.count === 1 ? 'call' : 'calls'}
								</span>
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
