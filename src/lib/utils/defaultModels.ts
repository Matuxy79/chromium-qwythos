export const DEFAULT_SEED_MODEL_ID = 'bytedance-seed/seed-2-1-turbo';

export interface SelectableModel {
	id: string;
	name?: string;
	info?: {
		meta?: {
			hidden?: boolean;
		};
	};
}

export function parseModelIdList(raw: string | null | undefined): string[] {
	if (!raw || typeof raw !== 'string') return [];
	return raw
		.split(',')
		.map((id) => id.trim())
		.filter((id) => id.length > 0);
}

function normalizeModelSlug(value: string): string {
	return value
		.trim()
		.toLowerCase()
		.replace(/:[^:/]+$/, '')
		.replace(/[._\s]+/g, '-');
}

function stripConnectionPrefix(id: string): string {
	const slashIdx = id.indexOf('/');
	if (slashIdx > 0) {
		const providerSegment = id.slice(0, slashIdx);
		const dotIdx = providerSegment.indexOf('.');
		if (dotIdx > 0) {
			return id.slice(dotIdx + 1);
		}
	}
	return id;
}

/**
 * Resolve a single configured model ID against available non-hidden models.
 * Handles exact IDs, case differences, connection prefixes (e.g. `openrouter.`),
 * dot-vs-hyphen variants (`seed-2.1-turbo` vs `seed-2-1-turbo`), `:free` tags,
 * and Seed 2.1 Turbo display-name matching.
 */
export function resolveModelId(target: string, models: SelectableModel[]): string | null {
	const trimmed = (target || '').trim();
	if (!trimmed || !Array.isArray(models) || models.length === 0) return null;

	const visible = models.filter((m) => m?.id && !(m?.info?.meta?.hidden ?? false));
	if (visible.length === 0) return null;

	// 1. Exact ID match
	const exact = visible.find((m) => m.id === trimmed);
	if (exact) return exact.id;

	// 2. Case-insensitive ID match
	const lowerTarget = trimmed.toLowerCase();
	const ci = visible.find((m) => m.id.toLowerCase() === lowerTarget);
	if (ci) return ci.id;

	// 3. Normalized slug match (handles connection prefix, dot vs hyphen, :free suffix)
	const normalizedTarget = normalizeModelSlug(stripConnectionPrefix(trimmed));
	const slugMatch = visible.find(
		(m) => normalizeModelSlug(stripConnectionPrefix(m.id)) === normalizedTarget
	);
	if (slugMatch) return slugMatch.id;

	// 4. Suffix match when a connection prefix wraps the target
	const suffixMatch = visible.find((m) => {
		const normId = normalizeModelSlug(m.id);
		return normId.endsWith(`/${normalizedTarget}`) || normId.endsWith(`-${normalizedTarget}`);
	});
	if (suffixMatch) return suffixMatch.id;

	// 5. Display-name fallback for ByteDance Seed 2.1 Turbo
	if (normalizedTarget.includes('seed-2-1-turbo')) {
		const nameMatch = visible.find((m) =>
			/seed[\s.\-_]*2[\s.\-_]*1[\s.\-_]*turbo/i.test(`${m.id} ${m.name ?? ''}`)
		);
		if (nameMatch) return nameMatch.id;
	}

	return null;
}

/**
 * Resolve an ordered list of configured model IDs to unique available model IDs.
 */
export function resolveModelIds(targets: string[], models: SelectableModel[]): string[] {
	if (!Array.isArray(targets) || targets.length === 0) return [];
	const resolved: string[] = [];
	const seen = new Set<string>();
	for (const target of targets) {
		const match = resolveModelId(target, models);
		if (match && !seen.has(match)) {
			seen.add(match);
			resolved.push(match);
		}
	}
	return resolved;
}
