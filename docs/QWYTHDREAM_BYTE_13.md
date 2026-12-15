# QwythDream Byte 13 — v0.13.0

_Released 2026-12-14 · Codename "QwythDream Byte 13" · Design language: Ember & Midnight_

*Imagine. Reason. Execute.* 🔶

Byte 13 is the first Qwythos release that feels like its own creative
environment rather than a themed chat wrapper. It ships four headline
capabilities plus a visual refresh of the conversation surface.

## Highlights

### 1. Guest mode
Anyone can try the Wyvern straight from the sign-in page — no account
needed. A guest gets a fixed allowance of prompts (default 3, configurable
via `GUEST_PROMPT_LIMIT`) on the admin's OpenRouter key, with the full model
selector and streaming chat, and nothing is ever written to the database.
The prompt ledger is server-side and keyed by a hash of IP + user-agent, so
clearing browser storage does not reset it. Tools are disabled for guests,
and after the allowance is spent a "contact the keeper" popup points them to
the admin. Admins receive a fun heads-up toast whenever a guest enters or
sends a prompt. Disable any time with `ENABLE_GUEST=false`.

### 2. Seed 2.1 Turbo as the default model
New chats now open on `bytedance-seed/seed-2-1-turbo` — an absolute
cost-efficient workhorse — replacing Venice: Uncensored. Installations still
on the old default are upgraded once on startup; explicit model choices are
never overridden.

### 3. Image generation baseline
Image generation is on by default for signed-in users (and off for guests),
routed through a dedicated OpenRouter image engine that reuses the
already-configured OpenRouter key. Engine and model are selectable under
Admin → Images.

### 4. Ember & Midnight layered conversational architecture
The full modular theme subsystem (`src/lib/components/qwyth/`) separates every conversational surface into three explicit layers:
- **Layer 1 (`z-index: 30`):** Native selectable Markdown, KaTeX math, syntax-highlighted dark-abyss code blocks, citations, and interactive controls.
- **Layer 2 (`z-index: 1–20`):** Shared cached WebP landscape backdrops (`static/themes/qwyth/midnight-mountains.webp` and `ember-horizon.webp`, ~12 KB each), subtle celestial orbits/star particles, readability contrast veils, and scalable 4-corner SVG ornaments + mid-edge diamond anchors (`QwythSurface`, `QwythFrame`, `QwythBackdrop`, `QwythCorner`).
- **Layer 3 (`z-index: 0`):** The existing `QwythosStackBackground` cosmic field.

Applied across:
- **Assistant Response Canvas** (`ResponseMessage.svelte`): Illustrated midnight canvas, spiral `QwythInsignia`, Solar Gold headings, warm Response Orange prose (`#F59A36`, toggleable in General Settings), ornate golden-diamond `QwythFooterDivider`, and centered action toolbar.
- **User Prompt Bubbles** (`UserMessage.svelte`): Right-aligned lighter navy `QwythSurface` with minimal burnt-copper corner framing.
- **Prompt Composer** (`MessageInput.svelte`): Persistent command console with reactive focus/streaming/Imagen/Code-Exec illumination and fiery orange send button.
- **QwythDream Release Banner** (`QwythReleaseBanner.svelte`): Volcanic-horizon header with `v0.13 Update` badge and live `Imagen` + `Code Exec` capability indicators driven by real runtime state (`runtime.store.ts`).
- **Interactive Follow-Up Cards** (`FollowUps.svelte`, `QwythFollowUpCard.svelte`): Responsive 2-column desktop / 1-column mobile framed cards with contextual icons and right chevrons.
- **Performance Profiles & Artifact Isolation:** Adaptive `Auto` / `Lite` / `Standard` / `Cinematic` profiles wired to `renderGovernor.ts` in Settings → General, plus opaque-origin `SecurityError` hardening and strict CSS isolation in `Artifacts.svelte`.

### 5. Launch intro
A colourful once-per-version intro appears after sign-in (admins, users and
guests alike) and remembers its dismissal per version, so it only returns
with the next release.

## Design system reference (Ember & Midnight)

| Token | Hex | Purpose |
| --- | --- | --- |
| Abyss Black | `#080d1d` | Base shell |
| Midnight Navy | `#0d132a` | Layer-2 surfaces |
| Dream Blue | `#17254b` | Surface gradient |
| Ember Orange | `#ff6500` | Frames and active controls |
| Response Orange | `#f59a36` | Assistant accent text |
| Solar Gold | `#ffc16b` | Headings and emphasis |
| Muted Bronze | `#b58b65` | Secondary text |

The surface utility is `.qwyth-surface-2` (background, border and glow,
plus a `:focus-within` state), with `.qwyth-heading` / `.qwyth-muted` text
helpers. It is deliberately unlayered CSS so it wins over Tailwind's layered
color utilities.

## Upgrade notes

- Version is sourced from `package.json` (hatch dynamic version), so the
  backend, frontend `$config.version` and update checks all report `0.13.0`.
- Guest sessions minted before this release keep working; avatar requests
  authenticate via the httpOnly `guest_session` cookie.
- No database migrations are required.
