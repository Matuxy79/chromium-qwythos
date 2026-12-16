# Agent activity log

## 2026-12-16 (follow-up) — Guest Pass: 4-hour refill, banner + popup countdown (Claude Code)

- **Ask:** a plan drafted with Cline — the 3-message guest limit should reset
  after 4 hours, with a "Guest Pass" banner and a countdown in the limit popup
  (user picked "Both").
- **Ledger semantics changed (deliberately, vs. the plan's rolling
  `RateLimiter.reset_at`).** `GuestPromptLimiter` is now a fixed *pass*: it opens
  with a fingerprint's first prompt and the whole allowance comes back at once
  when it lapses, so "resets in" is one honest number. Rolling buckets returned
  one slot at a time and had no single reset moment. Storage: Redis key
  `{REDIS_KEY_PREFIX}:guest-pass:<fp>` (`SET NX EX` then `INCR`, TTL repaired if
  missing) with an in-process dict fallback, also used when a Redis call
  throws. The old `ratelimit:guest-prompt:*` buckets are ignored, so every guest
  got a fresh pass on deploy. `GUEST_WINDOW_SECONDS` default 24h → **4h**; a
  `GUEST_WINDOW_SECONDS` env var on Railway still wins.
- **API.** `limiter.status(fp)` → `{used, limit, remaining, window_seconds,
  reset_at, reset_in}` (`reset_in` = seconds, `None` until the first prompt) is
  spread into `/guest/session` (200 and 402 detail), `/guest/status`
  (`no-store`) and main.py's 402 `guest_limit`. `/guest/config` adds
  `window_seconds`; public `/api/config` adds `guest_window_seconds` (the env
  constant). The admin `guest:activity` prompt event carries `reset_in`.
- **Trap:** the persisted `guest.window_seconds` / `guest.prompt_limit` config
  rows are *not* what the ledger enforces (it reads the env constants);
  `/api/config`'s `guest_prompt_limit` still reads the stored row.
- **Frontend.** `stores/guest.ts`: `guestResetAt` is a *local* deadline built
  from `reset_in` (immune to a skewed device clock); `applyGuestPass` adopts any
  server payload and mirrors localStorage (`guest_reset_at`,
  `guest_window_seconds`; `guest_blocked` follows used ≥ limit);
  `restoreGuestPass` refills locally on boot if the timer ran out while closed;
  `recordGuestSend` starts the timer on the first send; `syncGuestStatus`
  (forced on boot / after each send / in the send gate when the timer is due;
  unforced retries back off 10 s → 5 min); `guestNow` ticks every 15 s and on
  `visibilitychange`. `GuestPassBanner` (qwyth/branding) replaces the release
  banner for guests, even with the banner setting off, and folds with the
  keyboard like it. Idle: pips + "N of M left" + "Resets in 2h 41m". Spent:
  `error` surface + "Fresh pass in …" + mailto. `GuestLimitModal` counts down
  and closes itself when the pass refills. The sign-in page shows "3 messages
  every 4 hours" and the refill time on a 402. `generateOpenAIChatCompletion`
  now keeps the 402 payload fields (it used to drop all but `detail`).
- **History:** the user committed and pushed my in-progress tree as `ce7ec40`
  (on top of `3c4a0cd`, the guest "Model not found" fix — both now on
  `origin/main`). A follow-up commit adds `src/lib/stores/guest.test.ts`,
  guest fields on the `Config` type, the banner's `QwythSurfaceState` typing,
  and these docs.
- **Verified by:** `python test/test_guest.py -v` 27/27 (18 new: pass
  behaviour on both ledgers via a FakeRedis + clock, TTL repair, Redis-failure
  fallback). Note that `python -m unittest test.test_guest` collides with the
  stdlib `test` package. Also `npx vitest run` (10 new store tests);
  `svelte-check` (no new non-`$i18n` errors in touched files); `npx vite build`.
- **Live (after the `ce7ec40` deploy):** the probe's guest prompt streamed to
  `done` (no "Model not found" — `3c4a0cd` works in production);
  `/guest/status` went `used 0, reset_in null` → `used 1, reset_in 14375`;
  `/guest/config` and `/api/config` report 14400 s (no Railway override).
  Headless-Chrome screenshots of the banner (phone/desktop, running/spent;
  "spent" via an intercepted `/guest/status`, no prompts sent) and the popup
  looked right, except that the desktop subtitle still said "the timer starts
  with your first message" while the timer was running. Once a pass is open it
  now reads "3 messages every 4 hours · all 3 back at 1:52 PM" (local clock).
- **Production ledger is in-memory:** the `2d53379` redeploy reset the probe
  fingerprint's pass to 0, i.e. no `REDIS_URL` on Railway. Every deploy or
  restart refills every guest pass; set `REDIS_URL` to keep passes across
  deploys (it also moves websockets onto Redis).
- **Repo hygiene:** `2d53379` (the user's commit of the working tree) picked up
  `.claude-guest-probe.mjs`, a probe copy that sat in the repo root for the
  ~30 s of a live run; removed. Keep scratch files out of the repo — this
  working tree gets committed and pushed as-is.
- **Not verified:** against a real Redis (FakeRedis only); the banner on
  physical phones/tablets.

## 2026-12-16 — Guest prompts "stuck streaming"; iPad status-bar clearance (Claude Code)

- **Guest prompts never answered (root cause, reproduced live).** A Node probe
  (guest session → socket `user-join` → `/api/chat/completions`) against
  production got `chat:message:error {"Model not found"}` within ms of the task
  starting. Follow-up 4's fix set `request.state.bypass_filter = True` in
  main.py's guest branch, but `utils/chat.py::generate_chat_completion` resets
  `request.state.bypass_filter` from its own `bypass_filter=False` argument
  before `routers/openai.py` reads it — so `check_model_access` ran for a
  DB-less guest and always rejected. Fix: `utils/chat.py` forces
  `bypass_filter` when `request.state.guest is True` (set only by
  `get_guest_user` / main.py's guest branch; guests are already limited to
  OpenRouter models before this point).
- **Why the UI showed "streaming" instead of the error.** Two compounding
  frontend bugs: (1) `initNewChat` switches temporary chat off for any
  non-admin without `permissions.chat.temporary` — the synthetic guest user has
  none, so guests ran as *saved* chats (`/c/<uuid>`); (2) a new saved chat only
  learns its id from the HTTP response, and the instant error event arrived
  before that, failed `event.chat_id === $chatId`, and was dropped. Fixes:
  guests are forced to temporary chat in `initNewChat`, the navbar hides the
  temporary/save toggle for guests, and `chatEventHandler` accepts events for
  our own pending message while `$chatId` is still unset (helps admins whose
  task fails instantly too).
- **iPad (committed by the user as fb2ef3a):** `--safe-top`/`--safe-bottom` in
  `app.css`; edge chrome adds them at every width; iPhone 3.75rem floor limited
  to < 768px; 24px floor for iPad home-screen apps; touch rules and the
  `(app)` keyboard handling key off `(pointer: coarse)` at any width. See
  REPO_MAP "Safe areas".
- **Verified by:** live probe reproducing the guest failure; `py_compile`;
  Svelte compile of changed components; `npx vitest run` 29/29.
- **Not verified:** the guest fix live (needs a deploy; rerun the probe —
  `node probe.mjs <base> saved|temp`, ~one guest prompt each); no backend unit
  test (no FastAPI env locally); iPad layout on a physical device.

## 2026-12-14 (follow-up) — tablet folder-page clipping, keyboard chrome, touch 60fps (Claude Code)

- **Folder page / empty chat cut off at the top** (user's Android tablet shot; the
  iPhone shot had it too — no folder title above the composer): the pane in
  `Chat.svelte` was `display:flex; align-items:center; overflow-y:auto`. Taller
  content was centred, so half the overflow went above the scroll origin. Headless
  Chrome at 937×540: old layout put the folder title 90px *above* the pane at
  scrollTop 0; new layout (`flex-col` + Placeholder `m-auto`) puts it 96px below,
  and short content centres identically to before (64px gaps both). Placeholder
  padding is `py-8` on phones (`sm:py-24` + translate above).
- **Keyboard:** `(app)` layout sets `html[data-keyboard=open]`; `app.css` hides the
  release banner slot then (coarse pointer, ≤1023px).
- **Touch smoothness:** sweep line now animates `transform` on a pseudo-element
  (was `background-position` → main-thread repaint each frame); on
  `(pointer: coarse)` the streaming/reasoning pulses (border-color + box-shadow,
  full-message repaint per frame) are static; the constellation's no-blur /
  still-behind-conversation rules apply to `(pointer: coarse)` too (tablet was
  937px wide, outside the old ≤800px query); governor stops its rAF loop at
  `static`. Composer's mount focus uses `preventScroll` (the user's iPhone
  folder page opened a few px down with the title under the banner). Removed redundant `includeAssets` (duplicate precache URLs).
- **Verified by:** Svelte compile of every changed component; `npx vitest run`
  29/29; headless-Chrome layout measurement above; `npx vite build`.
- **Not verified:** frame rates on real devices. Nothing here guarantees 60fps on
  every phone — the governor still drops to Lite/static when a device can't keep up.

## 2026-12-14 — Byte 13 mobile pass: standby flicker, keyboard pan, SW bloat (Claude Code)

- **Standby flicker (root causes, from code):** (1) `renderGovernor.ts` recorded
  the first frame after a wake — which carries the whole sleep as one `dt` — and
  janky resume frames, so it demoted the tier on wake; each tier change flipped
  `data-qwyth-profile` and restyled every surface's glow/artwork. `longTaskCount`
  also never decayed, so any 3 long tasks in a session forced `static`. Now:
  gap frames (≥250 ms) reset the window, a 3 s grace follows resume/bfcache,
  long tasks are windowed, and Auto maps `full` to Standard (Cinematic opt-in).
  (2) The socket `connect` that fires on wake refetches the chat list, folders
  and folder page; the first fetch often fails while iOS networking wakes, and
  each of those set its list to empty → blank-then-redraw. They now keep what is
  shown on a failed refresh (initial load still seeds `[]`). `initFolders` also
  builds the tree off-screen instead of resetting it across an `await`.
- **Keyboard pan:** iOS pans the page on composer focus and the pan outlived the
  shell shrinking to `visualViewport.height`, stranding the navbar/banner under
  the status bar (user screenshot). `(app)/+layout.svelte` now `scrollTo(0,0)`s
  (rAF-throttled, skipped while pinch-zoomed) and listens to viewport `scroll`.
  `app.css`: `overscroll-behavior: none` on html/body and
  `touch-action: manipulation` on controls, mobile media query only.
- **Bloat:** PWA precache was `**/*.{js,css,html,ico,png,svg,woff2}` →
  4,819 files / ~51 MB precached (`sw.js` 303 KB). Now 10 files / 1.7 MB
  (`sw.js` 3 KB): icons + manifest only; navigations NetworkFirst (3 s);
  `/_app/immutable/` CacheFirst on use. The old `^\/static`/`^\/api\/config`
  RegExp routes never matched (Workbox tests the full URL) — rewritten as
  pathname matchers, config cache dropped.
- **UI:** release banner is one row on phones (subtitle/pill from `sm` up);
  surfaces ≤640px drop orbits/particles/side diamonds, 16px corners; stack
  background drops SVG blur filters on phones and is still behind conversations;
  `ReleaseIntro` scrolls, honours safe areas, and no longer wraps the title.
- **Reviewed the in-app model's mobile advice** (user asked whether it was
  right): viewport-fit/safe-area and visualViewport were already in place; the
  status-bar overlap was the keyboard pan, not missing `env()`. "`dvh` shrinks
  with the keyboard" is wrong on iOS. "Imagen/Code Exec tabs → bottom nav" misread
  status chips as tabs. The Done/chevron bar is Safari's form accessory bar (not
  controllable from a page). `enterkeyhint="send"` would mislabel Return, which
  deliberately inserts a newline on touch devices.
- **Verified by:** `npx vitest run` (29/29), new `renderGovernor.test.ts` and
  `stores/chatList.test.ts`; `npx vite build` (exit 0, 12 min); built `sw.js`
  inspected: 15 manifest entries, 10 unique URLs, no revision conflicts.
- **Loose ends:** not tested on a physical iPhone (Chromium can't reproduce iOS
  keyboard panning or standby). Existing installs drop the old precache when
  the new service worker activates (next visit after deploy).

## 2026-12-14 — QwythDream-Byte13 full P1/P2 visual subsystem + Seed 2.1 Turbo default parity

- **QwythDream-Byte13 modular UI (`src/lib/components/qwyth/`):** Built the full three-layer conversational surface architecture on top of the P0 tokens:
  - `theme/tokens.css`, `theme/ember-midnight.css`, `theme/theme.store.ts`, `theme/QwythThemeProvider.svelte`: Ember & Midnight tokens, layer-stacking engine (`z: 0` global stack background → `z: 1` illustrated backdrop → `z: 10` readability contrast veil → `z: 20` scalable SVG frame/corners → `z: 30` native interactive content), runtime state animations (`idle`, `focused`, `reasoning`, `streaming`, `imagen`, `executing`, `completed`, `error`, `cancelled`), and `Auto`/`Lite`/`Standard`/`Cinematic` visual profiles integrated with `renderGovernor.ts` (configurable in Settings → General, alongside Release Banner and Warm Response Typography toggles).
  - `surfaces/QwythSurface.svelte`, `QwythFrame.svelte`, `QwythBackdrop.svelte`, `QwythCorner.svelte`: reusable 3-layer primitive with 4 independently anchored SVG corner flourishes (never distorted on tall messages), mid-height diamond side anchors, and shared cached WebP backdrop art (`static/themes/qwyth/midnight-mountains.webp` 12.6 KB, `ember-horizon.webp` 12.2 KB).
  - `branding/QwythReleaseBanner.svelte`, `QwythInsignia.svelte`, `CapabilityIndicator.svelte`: persistent volcanic-horizon v0.13 header banner with live `Imagen` & `Code Exec` indicators driven by real runtime state (`runtime/runtime.store.ts`, `StreamingIndicator.svelte`).
  - `conversation/QwythFooterDivider.svelte`, `QwythFollowUpCard.svelte`: ornate golden-diamond footer divider in `ResponseMessage.svelte` (centered action toolbar, spiral insignia, warm Response Orange prose with dark-abyss code blocks and luminous KaTeX) and 2-column desktop / 1-column mobile interactive follow-up cards in `FollowUps.svelte`.
  - Integrated `QwythSurface` into `ResponseMessage.svelte`, `UserMessage.svelte`, `MessageInput.svelte` (focus/streaming/Imagen/Code-Exec reactive illumination, `"Send a Message to Qwythos v0.13..."` default placeholder), and `Chat.svelte`.
  - Fixed `ReleaseIntro.svelte` build bug (`fade` imported from `svelte/transition` instead of `svelte`, plus Escape-key dismissal and storage `try/catch` in `+layout.svelte`).
  - Hardened `Artifacts.svelte` (`iframeLoadHandler` guards opaque-origin `contentWindow` access so sandboxed iframes no longer throw `SecurityError`; `#artifacts-container` carries `isolate` + `data-qwyth-isolated="true"` and `color-scheme: normal` on the iframe).
- **Seed 2.1 Turbo default + Seedream baseline parity (all chats, admin, guests, folders):**
  - `backend/qwythos/config.py`: extended `sync_baseline_defaults()` to also upgrade untouched `images.edit.*` defaults (`enable: True`, `engine: openrouter`, `model: bytedance-seed/seedream-5-5`, honoring `ENABLE_IMAGE_EDIT` / `IMAGE_EDIT_ENGINE` / `IMAGE_EDIT_MODEL` and placeholder `https://api.openai.com/v1` with empty key). Added one-time `ui.seed_2_1_turbo_default_applied` migration that upgrades all legacy Venice Uncensored IDs (`venice-uncensored`, `cognitivecomputations/dolphin-mistral-24b-venice-edition`, `:free`, prefixed forms, and empty defaults) across `ui.default_models`, `ui.default_pinned_models`, per-user `user.settings.ui.models`/`pinnedModels`, and per-folder `folder.data.model_ids` to `bytedance-seed/seed-2-1-turbo` while preserving non-Venice custom selections and later admin overrides.
  - `backend/qwythos/main.py`: `/api/config` now includes `default_models` and `default_pinned_models` when `user is None and config.get('guest.enable', ENABLE_GUEST)` so guests also default to Seed 2.1 Turbo while remaining completely tool-free.
  - `src/lib/utils/defaultModels.ts` (+ `Chat.svelte`, `PinnedModelList.svelte`): resilient model-ID resolution matching exact, case-insensitive, connection-prefixed, dot-vs-hyphen (`seed-2.1-turbo` vs `seed-2-1-turbo`), `:free`-tagged, and display-name variants; stopped `sessionStorage.selectedModels` from historical chats from hijacking New Chat away from the configured default; guarded guest `updateUserSettings` call in `PinnedModelList.svelte`.
- **Verified by:** `py_compile` on modified backend modules; 104/104 Python unit tests across 14 suites (`test_baseline_defaults` + all image/guest/web-search/vision/openrouter suites; `test_observatory.py` skipped only because `fastapi` is absent in system Python 3.13); 21/21 Vitest tests (`defaultModels.test.ts`, `qwyth.test.ts`, `chatFeatures.test.ts`); full production `npx vite build` (`Wrote site to "build"`, zero CSS or QwythDream warnings/errors); `git diff --check`.
- **Loose ends:** Run `npm run build` and restart/redeploy the backend so the DB executes the one-time `ui.seed_2_1_turbo_default_applied` startup migration against live users and folders (e.g., `Archive-chatter-worker-tracker`) and serves the updated `build/`.

## 2026-12-14 — v0.13.0 "QwythDream Byte 13": Ember & Midnight chat UI + launch intro + docs

- **Release.** `package.json` bumped `0.12.2 → 0.13.0` (hatch reads the version dynamically from package.json, so backend `PACKAGE_DATA['version']`, frontend `$config.version` and update checks all follow). `CHANGELOG.md` gained the `0.13.0 — QwythDream Byte 13` section; new `docs/QWYTHDREAM_BYTE_13.md` release notes cover guest mode, the Seed 2.1 Turbo default (landed by a parallel agent), the image-generation baseline, the Ember & Midnight surfaces and the intro.
- **Design tokens (P0).** `src/app.css` `:root` now defines the Ember & Midnight palette (`--qwyth-abyss/-midnight/-dream/-ember/-ember-hot/-response/-heading/-copper/-muted/-placeholder`) plus utilities: `.qwyth-surface-2` (Layer-2 midnight gradient + ember border/glow with a `:focus-within` state; light-theme tinted variant), `.qwyth-heading`, `.qwyth-muted`, and a silver-blue placeholder rule. The utilities are intentionally unlayered so they beat Tailwind's layered color utilities.
- **Chat surfaces (P0).** `MessageInput.svelte`: the composer shell (`#message-input-container`) carries `qwyth-surface-2` (navy surface, ember frame that brightens on focus; the temporary-chat dashed variant is preserved) and the send button's active state is now `bg-orange-600 hover:bg-orange-500` with an ember glow (voice button left neutral — the send is the bright element). `UserMessage.svelte`: both the chat-bubble prompt surface and the inline edit block use `qwyth-surface-2`. `ResponseMessage.svelte`: the model-name heading is solar gold via `qwyth-heading` (body text untouched for readability, per the spec's own guidance). These edits sit on top of the parallel agent's uncommitted image-baseline changes in the same files — nothing of theirs was reverted.
- **Launch intro.** New `src/lib/components/common/ReleaseIntro.svelte`: a midnight card with the Q emblem, the "QwythDream · Byte 13 · v0.13.0" pill, the "Imagine. Reason. Execute." tagline, four feature cards (guest mode, Seed 2.1 Turbo default, image generation, Ember & Midnight) and Start/Skip buttons. Root `+layout.svelte` shows it inside `user.subscribe` once `$user` is truthy when `localStorage['qwythos.intro.dismissed'] !== $config.version`, and dismissal stores the version — admins, users and guests all see it exactly once per release.
- **Not in this pass (queued P1/P2 from the design spec).** Session banner with capability chips, ornamental SVG frames and illustrated card backdrops (needs generated artwork assets plus a render-governor perf check), follow-up prompt cards, streaming/execution-bound illumination, Lite/Standard/Cinematic profiles, and extracting the QwythSurface primitive.
- **Validation.** No `node_modules` in this workspace, so no svelte compile/build was run; edits were class-level and read back after writing. Version single-source verified against `pyproject.toml` (`dynamic = ["version"]`, hatch pattern on package.json).

## 2026-12-14 — Seed 2.1 Turbo default and image baseline upgrade

- Switched new-chat and pinned-model defaults to OpenRouter's `bytedance-seed/seed-2-1-turbo`. A one-time startup upgrade replaces the previous exact Venice defaults while keeping custom model settings and later admin choices; explicit environment variables remain authoritative.
- The same upgrade enables the already implemented OpenRouter/Seedream image baseline only for the old unconfigured image settings, preserving other providers and credentials; it leaves guests tool-free and existing per-user choices intact. Explicit image creation remains a separate action so enabling availability does not generate an image for every message. Image batches are limited to four, and OpenRouter credit/access errors are surfaced clearly.
- OpenRouter's catalog now retains modality declarations and models report native image output when declared, without overriding saved capabilities. Creation and editing continue using `/images`, matching OpenRouter's current API and the previously chosen Seedream model; the pasted proposal's `/images/generations` endpoint and unpinned discovery default were not adopted.

## 2026-12-14 — OpenRouter image server tool

- Authorized native image-generation tools on OpenRouter chats are swapped for `openrouter:image_generation`, configured with the selected OpenRouter image model. The local edit tool remains available; explicit creation and reference edits continue using OpenRouter's dedicated Images API, including for models that cannot call tools.
- Added streamed Responses API image-item persistence and deduplication, non-streamed image-result forwarding, and data-URL handling beyond PNG. URL-only Responses results are fetched with SSRF protections and copied into local storage. Verified OpenRouter server-tool, image-routing and existing web-search tests, Python compilation and `git diff --check`; no paid live request was made. OpenRouter server tools are beta.

## 2026-12-14 — Seedream image routing and composer controls

- Added an OpenRouter Images API adapter for image creation and reference edits, using the server's OpenRouter key and storing generated files in Qwythos. New-install defaults use Seedream 5.5; existing persisted administrator settings still win. Creation/edit availability is exposed in the authenticated config, and the admin image settings offer OpenRouter as an engine.
- Made web search, image creation, and code interpreter controls visible when available. Explicit image mode routes directly for any chat model; native tool-capable models can use the image tools in ordinary chat, and clear image requests on non-tool models use the direct route. Editing uses the attached image or a single unambiguous earlier image and asks for a source otherwise.
- Fixed the default SSE line reader rejecting image events larger than 128 KiB. Verified the provider adapter, creation/edit chat routing, intent matching, large SSE events, existing tool-mode and chat-feature tests; compiled the changed Svelte components and Python modules. The full svelte-check did not finish. No paid live provider call was made; deployed installs may need admin image settings changed from their saved values. Code interpreter for non-native-tool models remains a separate existing limitation.

## 2026-12-14 — Default backend chat web search on

- Chat requests with a session now default the backend `web_search` feature to on when the request omits it. Explicit on/off values, guest restrictions, explicit tool lists, server configuration, and user permissions remain authoritative; API requests without a chat session retain their existing behavior.
- Verified `python test/test_chat_feature_defaults.py` (3 tests), `python test/test_tool_auto_mode.py` (7 tests), and `git diff --check`. The existing composer already sends an explicit search flag, so this default does not by itself diagnose a search provider failure or a stale running build.

## 2026-12-14 (follow-up 5) — Guest avatar: colourful "Wyvern sigil" badge

- Guests have no real profile image, so the sidebar user button and the user-menu header were fetching `/users/guest/profile/image` and showing the placeholder `user.png`. New `src/lib/components/common/GuestAvatar.svelte` renders a brand badge instead: a slowly rotating conic gradient ring (ember → rose → violet → cyan) with a soft outer glow, a dark glassy core with a top-left highlight, a sweeping light sheen, and a bold white "G" that scales with the container (`cqw` units, px fallback). Hover gives a slight scale/saturation pop; animations pause under `prefers-reduced-motion`. `Sidebar.svelte` (collapsed rail + expanded footer) and `Sidebar/UserMenu.svelte` (dropdown header) render it when `$user?.role === 'guest'`; real users keep the normal `<img>`.

## 2026-12-14 (follow-up 4) — Guest chat "Model not found" + broken avatars

- **"Model not found" (root cause).** `access_control.check_model_access` raises `HTTPException(403, 'Model not found')` for any non-admin without DB grants — and `routers/openai.py::generate_chat_completion` calls it again *after* main.py's guest branch, so every guest chat died there (guests have no `AccessGrants` rows; with `model_info=None` it rejects all non-admins outright). The curated models in the guest selector are the admin's **base-model overrides** (workspace rows with `base_model_id is None` that share the base model's id and inherit its `urlIdx`), which correctly pass the guest eligibility filter but still trip that second access check. Fix: main.py's guest branch sets `request.state.bypass_filter = True` (server-side state only — never client-settable); the openai router already honors it, and guests remain restricted by the stricter OpenRouter-only eligibility gate that ran earlier.
- **Broken avatars (root cause).** Model/user avatar `<img>` requests are plain browser requests with **no custom headers**, so the localStorage guest token (sent only as `X-Guest-Session` on fetches) never reached `/models/model/profile/image` or `/users/{id}/profile/image` → 401 → broken image. Normal users work because they carry an httpOnly `token` cookie. Fixes: (1) `POST /api/v1/guest/session` now also sets an httpOnly `guest_session` cookie (same token; `extract_guest_token` already falls back to header→cookie, and fingerprint binding still applies); (2) new `POST /api/v1/guest/signout` deletes the cookie — called from `UserMenu` on guest sign-out (and fire-and-forget on normal sign-out); (3) both image endpoints accept `get_guest_or_verified_user`; (4) `/users/{id}/profile/image` serves the default avatar for synthetic guest ids (`guest`, `guest:*`) instead of 400 USER_NOT_FOUND.

## 2026-12-14 (follow-up 3) — Root causes: guest infinite loading + guest sign-out loop

- **Infinite main spinner (root cause).** `(app)/+layout.svelte`'s guest boot branch `return`ed right after `setModels()`, but `loaded = true` — the flag that gates the router slot (`{#if loaded}`) — is only set at the very end of the normal boot flow. Guests never reached it → eternal boot spinner. Fix: the guest branch now also seeds an empty chat list, resets `selectedTerminalId`, awaits `tick()`, and sets `loaded = true` before returning.
- **Sidebar "Chats → Loading…" (root cause).** `Sidebar.initChatList()` calls `refreshChatList(localStorage.token)`; for guests the chat API 401s and the rejection left the `chats` store at `null`, which is exactly what renders the "Loading…" fallback. Fixes: (1) new `initializeEmptyChatList()` in `stores/chatList.ts`, called from the Sidebar guest guard (skips chats/tags/folders/notes fetches entirely) and from the `(app)` guest boot branch; (2) `refreshChatList` now catches fetch failures, seeds `[]`, and returns `{accepted: false}` so no caller is left hanging — guests, expired sessions, or outages can never produce an infinite sidebar spinner again.
- **Guest sign-out loop (root cause).** `UserMenu`'s Sign Out called `userSignOut()` (which can reject without credentials, aborting the cleanup) and never cleared `guest_session` — so after landing on `/auth`, the root layout's boot found the guest envelope in localStorage, re-created `$user`, and the auth page's `if ($user) goto(...)` bounced the visitor straight back into the app. Fix: guest-aware Sign Out — clears `guest_session/guest_limit/guest_used/guest_blocked`, resets guest stores, nulls `$user`, clears sessionStorage, navigates to `/auth` without a pointless server call; the normal path now also `.catch`es `userSignOut` and strips any stale guest keys so they can never shadow a real sign-in.

## 2026-12-14 (follow-up 2) — Guests bypass the pending overlay + admin guest-activity toast

- **Root cause of the "Account Activation Pending" screen for guests.** `(app)/+layout.svelte`'s *template* guard (`{#if !['user', 'admin'].includes($user?.role)}` → `<AccountPending />`) still excluded `guest` even though the `onMount` guard had been fixed. Guests now render the real chat UI; the upstream pending overlay remains only for genuinely `pending` accounts.
- **Fun admin notification.** `socket/main.py` gains `emit_guest_activity(data)`: resolves admin ids via `Users.get_users(filter={'roles': ['admin']})` and emits `guest:activity` to their `user:{id}` rooms. Emitted on guest session mint (`routers/guest.py`, action `session`) and on each guest prompt dispatch (`main.py`, action `prompt` with model + used/limit/remaining). Never includes guest prompt content. Failures are swallowed so an offline admin never blocks a guest.
- **Admin UI.** New `src/lib/components/common/GuestActivityToast.svelte` (Wyvern-styled: "A wild guest appears!" / "Guest prompt N/3"). Root `+layout.svelte` registers a `guest:activity` socket listener and shows the toast via `toast.custom(..., {unstyled: true})`, admin-role-gated client-side as well as server-side.

## 2026-12-14 (follow-up) — Guest mode visible by default + click-flow/socket fixes

- **Why the button was missing.** `ENABLE_GUEST` defaulted to `False` and `seed_defaults` had already persisted `guest.enable=false` in the DB, so flipping the module default alone would not have re-enabled it. Fixes in `config.py`: default is now `True`; new `sync_guest_config()` runs in `seed_registered_defaults()` — an explicit `ENABLE_GUEST` env var always wins (upserted each boot, Railway-friendly), otherwise a **one-time repair** (marker key `guest.default_applied`) lifts the stale `false`; after that the DB value is authoritative so an admin toggle persists. `/api/config` falls back to `ENABLE_GUEST` when the key is missing; `routers/guest.py` `_guest_enabled()` now reads `Config.get('guest.enable', ENABLE_GUEST)` so the router and the config endpoint agree.
- **Click-flow fix (auth page).** SvelteKit does not re-run the root layout `onMount` on client-side navigation, so storing only localStorage left `$user` null and `(app)/+layout.svelte` bounced the guest back to `/auth`. `guestSignInHandler` now mirrors `setSessionUser()`: sets the guest stores + a synthetic `$user` (role `guest`), forces temporary chat, and emits `user-join` with `{auth:{guest_token}}` on the already-connected socket before `goto('/')`.
- **Streaming fix (socket).** `get_event_emitter` targets room `user:{user_id}`; the guest socket only joined `guest:<sid>`, so guests would never have received stream events. `_join_guest_socket` now also joins `user:guest:<sid>` — exclusive per session because the id embeds a random sid; channel rooms are still never joined.

## 2026-12-14 — Guest mode: stateless chat on the admin's OpenRouter key (3 prompts)

- **Sign-in entry.** `src/routes/auth/+page.svelte` renders a "Continue as guest" button under the main form when `config.features.enable_guest` is true. It calls `POST /api/v1/guest/session`, stores `guest_session`/`guest_limit`/`guest_used` in localStorage, and navigates home. No JWT is stored.
- **Stateless identity.** `backend/qwythos/utils/guest.py` signs an HMAC‑SHA256 envelope `{sid, fpr, iat}`; the fingerprint is `sha256(ip|user-agent)[:32]` and raw IPs are never stored. `decode_guest_session` verifies signature + expiry; `resolve_guest_session` re-binds the token to the caller's current fingerprint (replay → rejected).
- **Server-side allowance.** `GuestPromptLimiter` wraps the existing `RateLimiter`; the ledger key is `guest-prompt:<fingerprint>`, window `GUEST_WINDOW_SECONDS` (24h), limit `GUEST_PROMPT_LIMIT` (3). `filter_models_for_guest` + `get_openrouter_connection_index` restrict guests to models served by the OpenRouter connection (custom `base_model_id` copies and non-OpenRouter models excluded; optional `GUEST_MODELS_ALLOWLIST` narrows further).
- **Auth surface.** `utils/auth.py` gains `get_guest_user` and `get_guest_or_verified_user` (a presented token must be valid; absence of a token may resolve to a guest). `get_verified_user` is untouched, so guest role never reaches ordinary endpoints.
- **Endpoints.** New `routers/guest.py` (`/api/v1/guest`): `POST /session` (rate‑limited mint, returns `token, limit, remaining`; side-effect-free exhaustion check), `GET /status`, `GET /config`. `/api/models` accepts `X-Guest-Session` and filters to OpenRouter models via `filter_models_for_guest`. `/api/chat/completions` takes `get_guest_or_verified_user`, gates on the side-effect-free `used >= limit` (→ `402 {code: guest_limit}`) *before any key use*, validates the requested model is OpenRouter‑served (→ `403`), forces `features={}`, `tool_ids=None`, `tool_servers`/`filter_ids` dropped, registers the prompt at dispatch, and skips all chat persistence + events (`metadata.get('chat_id') and user and not is_guest_user(user)`).
- **Tools off.** `utils/middleware.py` `use_builtin_tools` short-circuits `False` for `role == 'guest'`; `utils/tools.py` `get_builtin_tools` returns `{}` for guests. Streaming is unchanged (SSE via the existing completion path).
- **Socket parity.** `socket/main.py` `connect`/`user-join` accept `{auth:{guest_token}}`, verify via `verify_guest_session_token`, register in a `guest:<sid>` room only (never `user:`/`channel:` rooms), no channel joins.
- **Frontend.** `src/lib/apis/guest/index.ts` (`createGuestSession`, `getGuestStatus`); `getModels` and `chatCompletion`/`generateOpenAIChatCompletion` send `X-Guest-Session` when no JWT; root `+layout.svelte` synthesizes a guest `$user` (role `guest`, temporary chat on, skips user-settings/banners/tools) and joins the socket with the guest token; `(app)/+layout.svelte` loads models then returns early for guests. `Chat.svelte` blocks sends past the allowance, mirrors `guest_used` locally, and shows `GuestLimitModal.svelte` (mailto `matuxynhoj@gmail.com`) on the local limit or a server 402.
- **Config.** `config.py`: `ENABLE_GUEST` (default off), `GUEST_PROMPT_LIMIT`, `GUEST_WINDOW_SECONDS`, `GUEST_TOKEN_LIFETIME_SECONDS`, `GUEST_CONTACT_EMAIL`, `GUEST_MODELS_ALLOWLIST`, `GUEST_SESSION_SECRET` (falls back to `WEBUI_SECRET_KEY`); persisted under `guest.*`; public `/api/config` exposes `enable_guest`, `guest_prompt_limit`, `guest_contact_email`.
- **Tests.** `test/test_guest.py` (9 tests: fingerprint stability/uniqueness/no-raw-IP, sign/verify round-trip, tamper/garbage rejection, expiry path, OpenRouter-only model filter). Existing `test_openrouter_credentials.py`, `test_tool_auto_mode.py`, `test_vision_capability.py` still pass (51 tests).

## 2026-12-02 — Hosted perception: a vision model describes images for text-only models


- New `backend/qwythos/utils/perception.py`. When an image reaches a model that cannot read images, `describe_images` replaces each image part with a text block holding `<ocr>` (the text in the image, verbatim) and `<visual_summary>`, marked as machine-generated. A hosted vision model (`PERCEPTION_MODEL`, default `qwen/qwen3-vl-30b-a3b-instruct`) produces both in one call through the app's OpenRouter connection. OCR is done by that model, so no local OCR engine is installed.
- Descriptions are cached on disk in `DATA_DIR/perception`, keyed by image sha256, pipeline version and model, so one image costs one call in any chat. Failed calls and replies without the expected tags are not cached.
- At most `PERCEPTION_MAX_CALLS_PER_REQUEST` (4) new images per request go to the model; the rest get a short omission note. Calls run concurrently, each with `PERCEPTION_TIMEOUT_SECONDS`.
- `utils/chat.py`: the text-only guard and the refusal retry now call `describe_images`. Both are async now. With perception disabled, the behaviour is the earlier placeholder.
- Settings in `env.py` (`PERCEPTION_*`), documented in `.env.example`. `REPO_MAP.md` lists the module.
- Verified by: `test/test_vision_capability.py` (31 tests, including the new helpers), `test/test_tool_auto_mode.py` (7) and `test/test_openrouter_credentials.py` (13), all passing. A scratch smoke test with a fake HTTP session covered dedupe, cache reuse across requests, the budget, provider failure, a non-OpenRouter connection, disabled mode, the text-only path and the refusal retry. Ruff is clean on the new module, and `chat.py` and `env.py` add no findings against HEAD.
- Loose ends:
  - Not run against the live OpenRouter API (no key in this session). The model id, OCR quality and cost per image are unverified.
  - Descriptions are made at send time, so the first send with a new image waits for the call. Attach-time precomputation needs a frontend change and is not done.
  - No UI badge says which images were described. The model is told through the tags.
  - The bridge model's own moderation applies. A refused image falls back to the omission note.
  - Cached OCR text sits on the server disk under `DATA_DIR/perception`.
  - Concurrent requests for the same new image can each make a call. There is no negative cache.
  - This work was ported from a second checkout (OneDrive, base `658e027`) into this one, which is `main` at `511b5a3`. The OneDrive checkout was deleted after the port was verified. Nothing is committed yet.

## 2026-12-02 — Image refusal fallback: retry without images, remember for 6 h

- A provider refusal of image input ("No endpoints found that support image input") is now recognised on the OpenAI-compatible send path. `_send_openai_chat` in `backend/qwythos/utils/chat.py` retries once with the image parts replaced by notes, and marks the model as text-only for `IMAGE_REFUSAL_TTL_SECONDS` (6 h) in `backend/qwythos/utils/models.py`. While marked, the dispatch guard drops images before the first call.
- A refusal on a request that carries no images is returned unchanged; there is no retry.
- Verified by: `python test/test_vision_capability.py` (23 tests, including refusal detection and TTL expiry), `python test/test_tool_auto_mode.py` (7) and `python test/test_openrouter_credentials.py` (13), all passing; a scratch smoke test that drives `generate_chat_completion` against a fake provider which refuses images (retry, memory, no retry without images, expiry); ruff shows no new findings against HEAD.
- Loose ends:
  - The memory lives in one process. With several workers each learns separately, and a restart forgets it.
  - The user is not told that images were left out of a retried turn; only the model is told, through the note. A visible badge belongs to the perception and rehydration work.
  - Only error responses are handled. A refusal that arrives inside an SSE stream after a 200 is not.

## 2026-12-02 — Vision gate: text-only models no longer receive image parts

- Symptom: an image attached to a chat with Venice: Uncensored went to OpenRouter, which refused the whole request with "No endpoints found that support image input". OpenRouter lists this model as `cognitivecomputations/dolphin-mistral-24b-venice-edition` with input modalities `["text"]` (live catalog, checked 2026-12-02). The `venice-uncensored` seed with `vision: False` never matched that ID, and nothing read `architecture.input_modalities`.
- `backend/qwythos/utils/models.py`: new `get_declared_input_modalities`, `model_supports_vision` and `apply_input_modality_capabilities`. `get_all_models` now sets `info.meta.capabilities.vision` to false when the provider declares no `image` input; custom models inherit their base model's declaration. A saved or default `vision: true` cannot override a text-only declaration; an explicit `vision: false` is kept.
- `backend/qwythos/utils/chat.py` (`generate_chat_completion`, before dispatch): for a model with vision off, image parts are removed from `messages` and each affected message gets a short text note in their place (`strip_image_parts` in `backend/qwythos/utils/misc.py`). The main chat route reaches this function through `process_chat_payload`, which covers saved chats, API, channels and automations. Tasks, council and tool follow-ups import it directly.
- `backend/qwythos/config.py`: the seed also has an entry under the OpenRouter ID carrying only `vision: False`, as a fallback for models listed without modality data. The rest of the seed stays keyed to `venice-uncensored`.
- Frontend unchanged: `MessageInput` already refuses image attachments when no selected model has vision, and `Chat.svelte` already warns when a chat's history holds images for a non-vision model. Both read the flag the backend now sets.
- Verified by: `python test/test_vision_capability.py` (19 tests), `python test/test_tool_auto_mode.py` (7) and `python test/test_openrouter_credentials.py` (13), all passing; `py_compile` on the changed files.
- Loose ends:
  - A text-only declaration from OpenRouter now blocks images for that model, and an admin cannot re-enable vision for it. A saved `true` cannot be told apart from the editor's default, so a wrong listing needs an explicit per-model override.
  - The model editor's Vision toggle can still show on for such a model; the backend ignores it.
  - Direct (client-side) connections are not covered. The guard inspects `messages` only, not Responses-API `input`/`output` items.
  - Not run against the live OpenRouter API with a key, or in a running app.
  - The seed's 33K context window still differs from OpenRouter's listed 128K.

## 2026-11-30 - Model Observatory: finished and verified the six-view UI (Claude Code)
- Picked up after Codex hit its usage limit. Backend (`/runs`, `/memory`, `/rag`, `/consensus`, `/security`) and the six tabs were already committed (`c5c8d1d`); the page, graph and inspector had an unfinished, unverified restyle to match the PDF mockup (`dev/The_Observatory__*.pdf`). Kept that restyle.
- Fixed a provenance regression in it: the restyle dropped the page-level caveat while the graph still draws an arrow from every node of one stage to every node of the next. Stages come from event *type*, not recorded parentage (with native tool calling a search happens inside the model turn). `ExecutionGraph.svelte` now shows, directly under the "Reconstructed from saved records" pill: arrows join stages and show grouping, not recorded execution order or parentage, and temporary chats are not included. It sits above the graph on purpose — below it, it was clipped at 1280×720.
- Correction to the entry below: the memory, RAG, consensus and security views are no longer future work; they read real stored data (memories, knowledge bases, council config, permissions, saved responses). What is still not recorded anywhere: per-turn memory injection, retrieval similarity scores, council agreement, prompt-injection alerts, span timings.
- Verified by: `python test/test_observatory.py` (12 tests pass); production `vite build` into a scratch dir succeeded; Cypress (Electron, mocked API, built bundle) 4/4 — all six tabs, 7 graph nodes with three parallel nodes side by side and no sideways scroll at 1440/1280/1024 px (measured, not eyeballed), caveat visible, 390 px phone layout without page overflow, 503 and empty states; looked at the screenshots of all six views. `svelte-check` scoped to the Observatory files: no errors there (199 pre-existing errors elsewhere, e.g. `apis/chats`).
- Not verified: the real backend serving the new UI end to end (the browser test used mocked responses; the API itself is covered by the unit tests and Codex's earlier smoke test), the live Railway deploy, light theme, and real chats with long event lists. The page/graph/inspector changes are uncommitted in the working tree.
- Gotcha: Cypress's Electron window is 1280×720, so a larger `cy.viewport` produces cropped screenshots that look like layout overflow. Check with measured `scrollWidth` before "fixing".

## 2026-11-30 - Q icon matches the new mark in the UI (Claude Code)
- The new Q is already installed (`static/static/*`, from `dev/logo/out-clean`) and the live Railway app serves it: `favicon.png`, `favicon.ico`, `splash.png` and `web-app-manifest-192x192.png` match the repo byte for byte (checked by md5 over HTTP), and its service worker precaches them with the new hash revisions. The remaining mismatch was how the UI drew it.
- Changed six class strings, no logic: `rounded-full`/`rounded-2xl` clipped the Q's tail curl on the sidebar header (2 places in `layout/Sidebar.svelte`), `OnBoarding.svelte`, `NotificationToast.svelte` and `app/AppSidebar.svelte` (2 places); `dark:invert` on the `AppSidebar` splash recoloured the Q. All now `object-contain`.
- Not changed: model avatars (`ProfileImage`, `ChatPlaceholder`, `Placeholder`) still circle-crop the default Q, since they also show uploaded photos; `html.her #logo-her` still inverts; `favicon.svg` is a raster wrapped in SVG. Added a "Brand assets" section to `REPO_MAP.md`.
- Verified by: `git diff` shows exactly the six lines; rendered the installed icon with and without a circle crop on dark and light; curl against the live site; compiled the four components with the Svelte compiler (all OK). Not run: the full frontend build, `svelte-check`, or a browser. Nothing was committed, pushed or deployed, so the live app does not have the six class changes.

## 2026-11-30 - Model Observatory
- Added the Model Observatory account-menu link above Workspace and an authenticated Observatory page with recorded-response selection, event inspection, and per-user model analytics.
- Added bounded per-user saved-observation API endpoints; responses omit prompts, search queries, tool arguments, results and source URLs. Saved events are a partial reconstruction, not live spans or verified causal edges. Memory, RAG, consensus and security views remain future work.
- Verified five SQLite privacy and malformed-data tests; started the backend with a fresh temporary database and checked health, unauthenticated 401, cross-user 404 and non-leaking owner responses. Headless Electron browser checks covered menu placement, event selection, analytics, retry, empty state and mobile. Production Railway was not modified.

## 2026-11-30 - Chat text visibility and shared background
- Constrained the chat navigation gradient to its header. Its absolute positioning previously let the dark fade cover the full conversation, obscuring the model name, answer, and controls.
- Kept the existing Qwythos background visible across new and active chats, softened behind messages and disabled for embedded chats or custom backgrounds. Improved dark-mode response, search status, source, control, and follow-up contrast.
- Verified a mocked conversation in headless Electron at desktop and mobile sizes, dark and light themes, plus input focus and new-chat navigation. The real Railway app and live data were not exercised.

## 2026-11-30 — Documented cross-model failures for live web search, in-app visuals, and image generation
- No app code changed. Added `agents/KNOWN_FAILURES.md` (and indexed it in `agents/README.md` and `agents/REPO_MAP.md`) recording the current **all-model failures** across three capabilities, anchored by the observed Railway chat `"Epl Table"` (`Venice: Uncensored`, prompt `"Epl table today nov 29"` returning 3 sources with generic referral text instead of live standings) and a full backend/frontend source audit @ `37d822e`:
  1. **Live web search:** `AIOHTTP_CLIENT_ALLOW_REDIRECTS=False` (`env.py:664`) blocks 3xx redirects; `USER_AGENT=''` (`env.py:669`) leaves `SafeWebBaseLoader` on default `python-requests` UA (403/bot walls); default `WEB_LOADER_ENGINE=''` (`SafeWebBaseLoader`) has no JS execution for live-data sites (`premierleague.com`, `livescore.com`); default `duckduckgo` (`ddgs`) returns SEO meta descriptions and silently drops results on `RatelimitException`; Tool Auto Mode sends raw prompts without query rewriting; native `search_web`/`fetch_url` hit the same broken search/loader defaults; orphaned `tools/web_search.py` remains unwired.
  2. **In-web-app visuals:** zero system-prompt/tool guidance tells models about HTML/SVG Artifacts, `mermaid`, or `vega`/`vega-lite`; non-native models (e.g. Venice) have Code Interpreter ON by default yet fall through `middleware.py:2588-2618` + `2664-2673` (receiving `CODE_INTERPRETER_PYODIDE_PROMPT` without `execute_code`); Pyodide only captures `matplotlib` via `plt.show()` and `execute_code` never emits `chat:message:files`; `Artifacts.svelte:41-70` calls `iframeElement.contentWindow.addEventListener` on an opaque-origin sandboxed iframe (`SecurityError`), `Chat.svelte:1745-1779` double-wraps full HTML docs and drops SVGs whenever HTML/CSS/JS coexists, `getCodeBlockContents` ignores JSX/TSX/React/Canvas, `ContentRenderer.svelte:149-161` never auto-opens Artifacts on mobile or unsaved chats, and `HTMLToken.svelte` escapes inline `<svg>`/`<canvas>`.
  3. **Image generation & editing:** `ENABLE_IMAGE_GENERATION`/`ENABLE_IMAGE_EDIT` default `False` with empty model IDs; UI toggle defaults off and stays hidden; non-native models fall through `middleware.py:2577-2587` + `2664-2673` (skipping both `chat_image_generation_handler` and `generate_image`); `routers/images.py` has no `openrouter` engine (`openai` posts to `/images/generations` with `dall-e-2` and `/images/edits` with empty model); `modalities` is never sent for OpenRouter image-output chat models (`get_image_urls` also ignores non-PNG data URLs); temporary/inline `data:` images are skipped by `add_file_context`.
- Verified by: direct source inspection of all referenced backend and frontend modules (`git status` / `git diff --check`).
- Loose ends: live Railway admin DB overrides and live deployment status of commits `f077d13` and `37d822e` were not inspected directly.

## 2026-11-30 - Railway startup and telemetry repair
- Removed unconditional registration of the new WebSearchTool from the app lifespan; it referenced an undefined cache function and duplicates the existing built-in search integration.
- Replaced imports from an uninstalled Langfuse SDK with the existing OTLP HTTP exporter, authenticated with Langfuse keys and configured through LANGFUSE_BASE_URL or LANGFUSE_HOST.
- Railway CLI was unauthenticated and Docker unavailable; the health-check logs do not contain a traceback, so live startup and export require verification after deployment.

## 2026-11-30 ? Web search across models
- Made web search available across model capability settings while keeping the server flag, user permission, confirmation, and user opt-out gates.
- Models without an available native web tool receive up to three loaded pages as cited context, falling back to snippets if loading fails or the loader is disabled. Native tools are prompted to search current questions and read relevant pages.
- Verification: Python source tests cover page content, fallback, bounded output and loader bypass; existing tool auto mode tests pass. Svelte components compile. Live Railway behavior and physical devices were not tested.

## 2026-11-30 ? Complete main merge
- Resolved Chat.svelte using the newer local version from be0cfe6 while retaining the other staged incoming changes.
- Verified: no unmerged index entries, git diff --cached --check, and 12 chatFeatures utility tests passed. The selected Chat.svelte uses its local inline feature-default logic.

## 2026-11-30 — Auto-tools diagnosis, repo map refresh, clean logo cutouts (Claude Code)
- No app code changed. Added `agents/PLAN_auto_tools.md`: why web search / image generation are not automatic (tests: Railway chat "White Background Revision", model GPT-6.1 Terra). Four causes: image tools are gated on a client toggle that has no default; `ENABLE_IMAGE_GENERATION` / `ENABLE_IMAGE_EDIT` default false and are set nowhere; the `openai` image engine calls `/images/generations` + `dall-e-2` while OpenRouter's image route is `/api/v1/images`; attached chat images are `data:` URLs that `add_file_context` skips, so the model can see an image but has no URL for `edit_image`.
- Refreshed `agents/REPO_MAP.md`: removed deleted `rust-backend/`, `bench/`, license-notice files; corrected the LLM Council entry (no `routers/council.py`, no `src/lib/apis/council`); added a "Chat tool pipeline" section.
- Logos: cleaner background-removed masters (true alpha, no white halo, no pinholes) written to `dev/logo/clean/` (`logo-transparent.png`, `logo-shadow.png`, `logo1-transparent.png`), outside the repo. At the time, the icons in `static/static/` and `backend/qwythos/static/` came from another agent's earlier cutouts (pale fringing, a few pinholes) and were not replaced because that agent had an unfinished merge; that agent has since installed a rebuilt set from `dev/logo/out-clean` (see the Q-icon entry above).
- Verified by: reading the code paths above (no app run); composited the cutouts over dark/white/brown/magenta at 4x; a web check that OpenRouter's image API is `POST /api/v1/images` (an `/images/generations` alias was not ruled out).
- Loose ends: live Railway image settings unknown; the in-flight default-on web-search change must be committed and deployed before it can be tested; `(app)/council` page has no API behind it.

## 2026-11-21 — Railway frontend install investigation
- The iPhone status-bar fix is already present in commit `6da01ee`, but the pictured Railway build failed before deployment. Its `npm ci` failure log is clipped; the onnxruntime-node Linux installer independently reproduces the visible HTTP stack when fetching its CUDA archive, which returned 404.
- Scoped `ONNXRUNTIME_NODE_INSTALL_CUDA=skip` to the frontend Docker build's `npm ci`; the browser build does not need Node's CUDA provider. The same installer exits successfully with this setting.
- Verified by: checking the installer and archive response, and `git diff --check`. Docker daemon and Railway authentication were unavailable, so a full container build and deployment remain unverified. Confirm the complete Railway error and test the resulting build on the iPhone.

## 2026-11-21 — Web Search + Code Interpreter switched on by default (code level)

- Added `DEFAULT_ENABLED_CHAT_FEATURES` to `src/lib/constants.ts`: Web Search and
  Code Interpreter now start **on** in the composer instead of inheriting an
  untouched (or legacy `null`) per-user preference or a model's
  `defaultFeatureIds` list, which left both switches off on open.
- New `src/lib/utils/chatFeatures.ts` (+ `chatFeatures.test.ts`): pure
  `isChatFeatureAvailable()` / `resolveChatFeatureDefault(s)` decide the state a
  chat opens in. Availability always wins first — model capability (missing keys
  count as supported, matching how `MessageInput` decides to render the switch),
  the server's `features.enable_web_search` / `enable_code_interpreter` flags,
  the user's permission, and terminal-vs-code-interpreter exclusivity — then the
  code default, with an explicit "Never" in Settings → Interface honoured as an
  opt-out.
- `src/lib/components/chat/Chat.svelte`: `applyFeatureDefaults()` feeds those
  resolvers from the stores and runs on model arrival / model switch (reactive
  key over the selected model ids), inside `setDefaults()`, in `initNewChat()`,
  `resetInput()` (model change) and on chat switch (`navigateHandler`). The old
  seeding from `model.info.meta.defaultFeatureIds` and from the raw per-user
  preference is gone for these two features.
- Draft restore (`sessionStorage` `chat-input*`) no longer overwrites the two
  switches, so reopening a chat with a saved draft keeps the default. A manual
  toggle-off still sticks for the rest of the session: nothing re-applies the
  default until the model set or chat changes.
- `src/lib/components/chat/MessageInput.svelte`: Escape now only clears tools /
  filters / image generation, not the two feature switches.
- `src/lib/components/chat/Navbar.svelte`: added the missing `isApp` store
  import — `$isApp` was referenced without importing it, which failed
  `vite build` outright (unrelated pre-existing break, fixed to unblock the
  build).
- Verified by: `vitest run src/lib/utils/chatFeatures.test.ts` (12 tests: default
  on, legacy `null`/`undefined`/`always` preferences read as on, explicit "Never"
  opts out, missing capability keys count as supported, per-model/config/permission
  gates, terminal exclusivity, no-model and mixed-model cases); `svelte-check`
  reporting nothing for the touched files; a full production build
  (`node_modules/.bin/vite build`) writing a fresh `build/`.
- Loose ends: needs a live run of the app (backend + rebuilt frontend) to confirm
  the switches render on for an OpenRouter model such as `venice-uncensored`;
  not exercised here because no backend/data dir was available in this checkout.

## 2026-11-21 — Mobile iOS viewport zoom, locked scroll, and unclickable header/sidebar fix
- Resolved the three core mobile viewport and interaction issues:
  1. Cleaned viewport meta tag to standard `<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />` (removed invalid `interactive-widget=resizes-content` token that broke WebKit layout viewport parsing).
  2. Enforced `font-size: 16px !important` across all inputs, textareas, and TipTap/ProseMirror elements on mobile screens to prevent iOS Safari auto-zoom on focus. Added `overflow-x: clip` to the app shell.
  3. Added `hidden md:flex` to the 42px desktop collapsed sidebar rail to prevent pre-hydration horizontal overflow on mobile viewports.
  4. Fixed flex scroll trap: eliminated competing `overflow-auto` on `#chat-pane` and layout wrapper, leaving `#messages-container` as the single vertical scroll container with `-webkit-overflow-scrolling: touch; overscroll-behavior-y: contain; min-height: 0; flex: 1 1 0%`. Changed inner messages wrapper from `h-full` to `min-h-full` so message feeds expand and scroll naturally without clipping behind composer.
  5. Fixed top header and sidebar toggle: removed `-webkit-app-region: drag` from mobile web navbar/sidebar, added `pt-[env(safe-area-inset-top,0.375rem)]` notch clearance and bottom composer `pb-[max(0.5rem,env(safe-area-inset-bottom,0px))]` home bar clearance, removed `-mb-12` overlap on mobile, and made `MobileSidebarToggle` rendered with `md:hidden` so it's always tappable.
- Verified by: vitest test suite passing (2 tests), backend test suite passing (`test_tool_auto_mode.py` 7 tests, `test_openrouter_credentials.py` 13 tests).
- Loose ends: verify on physical iOS device in both portrait and landscape orientation.

Newest entries first. Format:

```
## YYYY-MM-DD — <agent/session label>
- What changed / what was learned
- Verified by: <command or check>
- Loose ends: <anything left uncertain or broken>
```

## 2026-11-21 — Web Search and Code Interpreter on by default
- Symptom: a new chat with Venice: Uncensored opened with both Integrations switches off. The 2026-11-12 `defaultFeatureIds` seed in `DEFAULT_MODEL_METADATA` does not reach existing installs: `Config.get('models.default_metadata')` returns the stored DB value, and `seed_defaults` never overwrites a key that already exists. Venice's `code_interpreter` seed was also `False`, and its `defaultFeatureIds` omitted it.
- Changed: `Chat.svelte` `setDefaults` now turns web search and code interpreter on in code. The admin `defaultFeatureIds` list still wins when present; otherwise each feature is on unless the user chose "Never". `Settings/Interface.svelte` toggles are now Always/Never (the old "Default" state, which was off, is gone; unset or old `null` now reads as Always). `backend/qwythos/config.py` seed sets Venice `code_interpreter: True` and `defaultFeatureIds: ['web_search', 'code_interpreter']`. Added `codeInterpreter` to the `Settings` type in `src/lib/stores/index.ts`. `test/test_tool_auto_mode.py` also asserts `code_interpreter` in the Venice defaults.
- Verified by: `python test/test_tool_auto_mode.py` (7 tests OK); `py_compile backend/qwythos/config.py`; `svelte-check --output machine`, with no new diagnostics in the changed line ranges (the repo already reports about 8,287 pre-existing svelte-check errors). Not run in a browser.
- Loose ends: a stored DB model with `code_interpreter` false keeps that toggle hidden, because stored config wins over the seed. An admin-saved `defaultFeatureIds` list still overrides the default per model. Anyone who had picked "Default" for either setting now gets "Always"; "Never" is the only off state.

## 2026-11-12 — PDF upload fails with "No embedding model is loaded" (error text fixed)
- Symptom: a 36.6 MB PDF attached in chat with Venice Uncensored fails with "No embedding model is loaded. Set RAG_EMBEDDING_MODEL to a valid SentenceTransformer model name...".
- Root cause: `get_ef()` in `backend/qwythos/routers/retrieval.py` always returns `None` in this build (local in-process embedding is disabled). With `RAG_EMBEDDING_ENGINE` unset, `get_embedding_function()` hits its `embedding_function is None` branch for every file that is embedded. The message told users to set `RAG_EMBEDDING_MODEL` to a SentenceTransformer name, which cannot fix it.
- Changed: error text in `backend/qwythos/retrieval/utils.py` (`get_embedding_function`). It now says local models are disabled and points to `RAG_EMBEDDING_ENGINE` (ollama, openai, azure_openai). No behavior change beyond the message.
- Not the cause: the image vision gate (`src/lib/components/chat/MessageInput.svelte` ~L899-903) runs only for `image/*` MIME types. A PDF takes the other branch.
- Verified by: `ast.parse` on `retrieval/utils.py`; grep shows the message string appears once in the repo.
- Loose ends: this install has no external embedding engine configured. The real fix is config: set `RAG_EMBEDDING_ENGINE` plus a model it serves, or set `BYPASS_EMBEDDING_AND_RETRIEVAL=True`, which injects full text into the prompt and will overflow Venice's context for a PDF this size. If the PDF is scanned, extraction returns no text and OCR is needed. Not tested end to end in the running app.

## 2026-11-12 — OpenRouter embedder picker in Admin → Settings → Documents (RAG embedding)
- Context: the "No embedding model is loaded" toast on PDF upload happens because this build disables local SentenceTransformer embeddings (`get_ef` in `routers/retrieval.py:138` always returns None; API-only), so RAG needs `rag.embedding_engine` set to an API engine. Engine `openai` with blank URL/key already inherits the OpenRouter base URL + key (`resolved_rag_openai_credentials` → `get_resolved_openai_compatible`) and POSTs `{input, model}` to `{url}/embeddings`, which matches OpenRouter's `/api/v1/embeddings`.
- Backend: new `GET /openai/openrouter/embedding-models?q=` in `routers/openai.py` (`get_openrouter_embedding_models`) proxying OpenRouter's public `{base}/embeddings/models` catalog (40 embedding models live-verified), slimmed + separator-insensitive `q` filter, same 400/502 guards as the chat catalog endpoint.
- Frontend: `getOpenRouterEmbeddingModels(token, q)` in `src/lib/apis/openai/index.ts`. `admin/Settings/Documents.svelte` Embedding section now shows an OpenRouter embedding-model dropdown (name, id, free/$-per-M label) when engine is `openai` and the target is OpenRouter (inheriting key or openrouter.ai URL); the free-text input stays for custom ids. Engine switch to `openai` now defaults the model to `openai/text-embedding-3-small` when inheriting OpenRouter. Selection persists via the existing `POST /api/v1/retrieval/embedding/update` → Config DB key `rag.embedding_model` (same persistent storage as other model/connection settings; survives Railway redeploys via the `/app/backend/data` volume). Embedder is intentionally global, not per-account — embeddings are computed server-side into the shared vector DB.
- Verified by: `py_compile`; AST-extraction tests for both new endpoints (routes, filters, 400/502) all pass; `test_tool_auto_mode.py` (7) and `test_openrouter_credentials.py` (13) pass; `npx vite build` succeeds; svelte-check shows no new error classes (repo has ~8k pre-existing).
- Loose ends: not deployed yet (Railway rebuild needed). Quick env-only alternative: `RAG_EMBEDDING_ENGINE=openai` + `RAG_EMBEDDING_MODEL=nvidia/nemotron-3.5-embed-8b:free` (free, 32K ctx) — free OpenRouter embedding options verified live: nvidia/nemotron-3.5-embed-8b:free, nvidia/nemotron-3-embed-1b:free, nvidia/llama-nemotron-embed-vl-1b-v2:free, liquid/lfm-2.5-embedding-350m:free; cheap: sentence-transformers/all-minilm-l6-v2 $0.005/M, qwen/qwen3-embedding-8b $0.01/M (40K ctx), openai/text-embedding-3-small $0.02/M. Remember to reindex knowledge after switching.

---

## 2026-11-12 — In-app OpenRouter model browser replaces external qwythos.com/models link
- `qwythos.com` is a parked Spaceship domain (not the app), so the Workspace → Models "Made by Qwythos Community" link (`https://qwythos.com/models`) died with ERR_EMPTY_RESPONSE. Reworked that section into an in-app, searchable OpenRouter catalog view.
- Backend: new `GET /openai/openrouter/models?q=...` in `backend/qwythos/routers/openai.py` (`get_openrouter_model_catalog`). Resolves credentials via `get_resolved_openai_compatible()`, proxies `{base}/models`, filters `q` over id/name/description, returns slim sorted entries (id, name, truncated description, context_length, pricing, supported_parameters, top_provider, owned_by). 400 when OpenRouter isn't configured / no key, 502 when upstream fails.
- Frontend: `getOpenRouterCatalog(token, q)` in `src/lib/apis/openai/index.ts`; new `src/lib/components/workspace/Models/OpenRouterDiscover.svelte` — search box synced to the `?q=` URL param (so `/workspace/models?q=venice` is shareable), debounced fetch, result count, per-model context + $/M pricing, click a row to open `/?model=<id>`. Wired into `src/lib/components/workspace/Models.svelte` in place of the old `CommunityDiscover` external link (import swapped; Prompts/Tools/Functions still link out to qwythos.com).
- Also repointed the two `qwythos.com/models?q=<model>` entry points that the model-selector "Community Reviews" menu and the rate-comment "Leave a public review" link used: `ModelItemMenu.svelte` now does `goto('/workspace/models?q=<id>')` instead of `window.open('https://qwythos.com/...')`, and `RateComment.svelte` links in-app to the same path. The `q` filter in the endpoint is separator-insensitive (`re.sub(r'[^a-z0-9]+', ' ', ...)`) so `venice-uncensored` matches the catalog name "Venice Uncensored".
- Verified by: `py_compile` on routers/openai.py; AST-extraction test of the endpoint (route registration, q filtering incl. separator-insensitive match, slimming/sorting, 400/400/502 paths — all pass, scratchpad script); `test_tool_auto_mode.py` (7) and `test_openrouter_credentials.py` (13) pass; `npx vite build` succeeds twice (component compiles and bundles); svelte-check shows no new error classes in touched files (repo has 8297 pre-existing errors).
- Loose ends: not yet deployed — Railway needs a rebuild from this tree for `/openai/openrouter/models` to exist in production. Prompts/Tools/Functions community links and `/m/<user>/<model>` share links still point at the parked domain.

---

## 2026-11-12 — Web Search default-enabled for Venice: Uncensored
- Added `'defaultFeatureIds': ['web_search']` to `DEFAULT_MODEL_METADATA['venice-uncensored']` in `backend/qwythos/config.py:1904`.
- This ensures Venice: Uncensored loads with Web Search active by default on new chats without requiring users to manually toggle the switch in the UI.
- Added test in `test/test_tool_auto_mode.py` asserting `DEFAULT_MODEL_METADATA['venice-uncensored']` contains `defaultFeatureIds: ['web_search']`.
- Verified by: `python -m py_compile backend/qwythos/config.py` passes; `python test/test_tool_auto_mode.py` (7 tests pass); `python test/test_openrouter_credentials.py` (13 tests pass).
- Loose ends: none.

---

## 2026-11-12 — Venice live-search diagnosis
- Inspected the Railway app and Avatar chat. The current chat's Integrations → Enable Web Search switch was unchecked and the reply showed no web sources. `Chat.svelte` sends the switch as `features.web_search`; Venice's automatic search path in `middleware.py` only runs when that flag is true. The current UI does not prove the historical flag for the already-sent message.
- Verified by: production `/health` and `/api/version` returned HTTP 200; authenticated switch reported `aria-checked=false`; source inspection of the frontend request and Venice fallback.
- No code behavior changed; no live search request was sent from the chat.

## 2026-10-27 — Tool Auto Mode & Venice: Uncensored non-native tool fallback
- Fixed OpenRouter 400 error (`No endpoints found that support tool use. Try disabling "get_current_timestamp"`) on Venice: Uncensored and other models that do not support OpenAI native function calling.
- Added `model_supports_native_tools(model)` in `backend/qwythos/utils/tools.py:523` to detect models that lack native function-calling capability based on OpenRouter `supported_parameters`, explicit capabilities (`builtin_tools: false`, `tools: false`), and known non-tool provider families (Venice/Dolphin).
- Gated `use_builtin_tools` and `form_data['tools']` in `backend/qwythos/utils/middleware.py`: models without native tool support will never have `tools: [...]` sent to OpenRouter/provider endpoints, preventing 400 routing rejections.
- Implemented **Tool Auto Mode (Pre-Search RAG Fallback)** in `backend/qwythos/utils/middleware.py`: when Web Search is toggled on for a non-tool model like Venice: Uncensored, the backend automatically performs the web search upfront, emits real-time status and citation events to the UI, formats the search results into the prompt context via the RAG template, and dispatches the request clean without the `tools` parameter.
- Updated `DEFAULT_MODEL_METADATA` seed in `backend/qwythos/config.py:1882` to explicitly set `builtin_tools: False` and `citations: True` for `venice-uncensored`.
- Updated `backend/qwythos/utils/models.py:348` to properly apply per-model entries (e.g., `venice-uncensored`) from `DEFAULT_MODEL_METADATA` alongside global defaults.
- Added unit tests in `test/test_tool_auto_mode.py`.
- Verified by: `python -m py_compile` on all modified backend files; `python test/test_tool_auto_mode.py` (6 tests pass); `python test/test_openrouter_credentials.py` (13 tests pass).
- Loose ends: none.

---

## 2026-10-27 — Default model set to Venice: Uncensored
- Set `DEFAULT_MODELS` to `'venice-uncensored'` as the default model for new chats in `backend/qwythos/config.py:1820`. The model ID `venice-uncensored` corresponds to Venice Uncensored Dolphin Mistral 24B Venice Edition on OpenRouter — an uncensored instruct-tuned LLM by dphn.ai / Venice.ai, fine-tuned from Mistral-Small-24B-Instruct-2501. 33K context, $0.20/M input, $0.90/M output.
- Set `DEFAULT_PINNED_MODELS` to `'venice-uncensored'` so the model appears pinned at the top of the model selector.
- Added seed metadata for `venice-uncensored` in `DEFAULT_MODEL_METADATA` (`config.py:1870-1905`): display name "Venice: Uncensored", full description, capabilities (web_search enabled, vision/file_upload disabled), 33K context window, tags. User-provided `DEFAULT_MODEL_METADATA` env var overrides these defaults via dict merge.
- Updated `.env.example` with a "Default Model" section documenting `DEFAULT_MODELS` and `DEFAULT_PINNED_MODELS`, including the Venice Uncensored model details and pricing.
- Frontend automatically picks up the default: `Chat.svelte:197-198` filters default models against available models from OpenRouter. The model becomes available once the OpenRouter API key is configured and models are fetched.
- Verified by: `python -m py_compile backend/qwythos/config.py` passes; AST check confirms `DEFAULT_MODELS` and `DEFAULT_PINNED_MODELS` are set with correct defaults.
- Loose ends: did not verify the exact OpenRouter model ID `venice-uncensored` against the live OpenRouter API — this is based on OpenRouter's naming convention for Venice models. If the ID differs (e.g., `cognitivecomputations/dolphin-mistral-24b-venice-edition`), update `DEFAULT_MODELS` accordingly. The model only appears in the selector once OpenRouter returns it in the models list (requires valid API key).

---

## 2026-10-27 — Code-level API persistence across Railway builds
- Implemented code-level API key persistence so keys survive Railway rebuilds even when the database is wiped (no volume attached).
- **Volume mount detection** (`backend/start.sh`): bash-level check using `mountpoint` — warns loudly if `/app/backend/data` is not a mounted volume, with Railway-specific guidance (attach Volume in dashboard, or set env vars).
- **Volume mount detection** (`backend/qwythos/env.py`): Python-level check with `/proc/mounts` fallback. Exports `IS_RAILWAY` flag (detects `RAILWAY_ENVIRONMENT`/`RAILWAY_PROJECT_ID`/`RAILWAY_SERVICE_ID`). Logs warning if Docker/Railway detected without a mounted volume.
- **Forced env var → DB sync** (`backend/qwythos/config.py`): `FORCE_ENV_CONFIG` flag (auto-enabled on Railway) syncs critical API keys from environment variables into the database on EVERY startup, overriding DB values. Synced keys: `OPENROUTER_API_KEY`, `OPENROUTER_API_BASE_URL`, `OPENAI_API_KEY`, `OPENAI_API_BASE_URL`, `GEMINI_API_KEY`, `AUDIO_TTS_OPENAI_API_KEY`, `AUDIO_STT_OPENAI_API_KEY`. Only API keys are synced — user prefs/UI settings are never overridden.
- **API key backup/restore** (`backend/qwythos/config.py`): `backup_api_keys()` writes critical keys to `DATA_DIR/api_keys_backup.json` (permissions `0600`) on startup. `restore_api_keys_from_backup()` restores keys if DB is empty but backup file exists (volume survived, DB wiped).
- **Railway startup logging** (`backend/qwythos/main.py`): logs persistence status on Railway — `FORCE_ENV_CONFIG` state, backup file presence, and actionable warnings.
- **`.env.example`**: documented `DATA_DIR`, `FORCE_ENV_CONFIG`, and the API key backup mechanism with Railway guidance.
- **`docs/DATA_PERSISTENCE.md`**: added "Code-Level API Persistence" section covering volume detection, forced env sync (with env var → config key mapping table), backup file format, startup logging, and a Railway deployment checklist.
- **`backend/.gitignore`**: added `api_keys_backup.json` to ignore list (contains plaintext secrets).
- Verified by: `python3 -m py_compile` on all modified Python files passes; `git status` shows only intended changes.
- Loose ends: did not run the app in a live Railway/Docker environment to verify the volume detection and env sync end-to-end. The `mountpoint` command may not be available in all minimal containers — fallback to `/proc/mounts` is implemented. `FORCE_ENV_CONFIG` overrides DB values on every startup when enabled — this is intentional for ephemeral deployments but means admin UI changes to synced keys will be reverted on restart (documented in code comments).

---

## 2026-10-27 — Chat persistence across app builds
- Cloned `chromium-qwythos` from GitHub and audited the data persistence setup. The runtime data directory (`backend/data/` for source/desktop, `backend/qwythos/data/` for installed package) holds the SQLite database (`webui.db` — all chat history), uploads, cache, and the desktop webview profile. Docker persistence was already correct (named volume in `docker-compose.yaml`, `.dockerignore` excludes `backend/data/*`). Found that `backend/.gitignore` already ignored `/data/*` and `/qwythos/data/*` (plus `*.db` and `.webui_secret_key`), but had no `.gitkeep` exceptions — so directory structure wasn't visible in the repo.
- Updated `backend/.gitignore` to add `!/data/.gitkeep` and `!/qwythos/data/.gitkeep` exceptions, allowing the placeholder files to be tracked while keeping all runtime data (SQLite DB, uploads, webview profile) ignored.
- Simplified root `.gitignore` — removed redundant `backend/.webui_secret_key` and `backend/data/desktop-server.log` entries (already covered by `backend/.gitignore`), added a comment pointing to `backend/.gitignore` for chat persistence rules.
- Created `backend/data/.gitkeep` and `backend/qwythos/data/.gitkeep` with documentation explaining what lives in each directory and how persistence works across Docker, desktop, local dev, and installed-package scenarios.
- Added `docs/DATA_PERSISTENCE.md` — comprehensive guide covering: where data lives per deployment mode, what's inside the data directory, persistence behavior across frontend rebuilds / Docker restarts / package reinstalls, manual backup/restore commands, Docker volume backup/restore, a "what gets lost" matrix, and a security note.
- Linked the new doc from `README.md` under the Architecture section (`💾 Data Persistence →`).
- Verified by: `git add -n backend/data/ backend/qwythos/data/` shows only `.gitkeep` files would be staged; `git check-ignore -v` confirms `webui.db` files match the ignore patterns while `.gitkeep` files match the exceptions.
- Loose ends: did not run the app to create a live `webui.db` and verify the ignore patterns against real runtime files — the patterns follow standard gitignore semantics and were verified with `git check-ignore`. The `env.py` migration from `backend/data/` to `backend/qwythos/data/` on package install was not exercised.

---

## 2026-08-24 — Railway `npm ci` lockfile desync (vite-plugin-pwa)
- Railway Metal builder failed at `RUN npm ci --force` with `EUSAGE`: `package.json` listed `vite-plugin-pwa@^0.21.1` (added in `c8d6553` PWA commit, which only touched `package.json`) but `package-lock.json` had no `vite-plugin-pwa` / workbox / babel-preset-env tree. Secondary mismatch: lockfile `es-object-atoms@1.1.1` vs required `1.1.2`, and lock root still said `0.12.0` after the `0.12.1` bump.
- Regenerated `package-lock.json` with Node 22.22.1 / npm 10.9.4 via `npm install --package-lock-only`. Resolved `vite-plugin-pwa@0.21.2` and bumped lock root version to `0.12.1`. No `package.json` / Dockerfile changes.
- Verified by: `npm ci --dry-run --ignore-scripts` succeeded (`added 1528 packages`).
- Loose ends: lockfile is local-only until committed and pushed; Railway will keep failing on the previous commit. Did not run a full `npm ci` install or Docker/Railway rebuild.

## 2026-08-24 — Railway Dockerfile VOLUME rejection
- Railway Metal builder failed with `dockerfile invalid: docker VOLUME at Line 124 is not supported, use Railway Volumes`. Removed `VOLUME ["/app/backend/data"]` from the root `Dockerfile`. Left the `mkdir`/`chown` of that path and a comment that persistence is host-mounted (compose `-v` / Railway Volume), not a Dockerfile VOLUME.
- `railway.json` already had `"volume": { "mountPath": "/app/backend/data" }`. Docs now warn that a volume staged at `/data` will not persist app state and must be remounted to `/app/backend/data` in the Railway dashboard — that remount is not something the repo can do.
- Verified by: grep of `Dockerfile*` for `VOLUME` (none remaining); read of `docker-compose.yaml` (`qwythos:/app/backend/data` still present); `railway.json` mountPath unchanged.
- Loose ends: did not touch the Railway project/service. If `chromium-qwythos-data` is still mounted at `/data`, the image will build but SQLite/uploads still land on ephemeral disk. No image rebuild was run locally.

## 2026-08-24 — Dead-code cleanup (corrected orphan counts vs docs/ORPHANAGE_SCAN.md)
- `docs/ORPHANAGE_SCAN.md` claimed 37 dead Svelte components and 28 dead API functions. Both counts were produced by a `$lib/components/...`-alias-only grep that misses the dominant style inside the components tree itself: relative imports (`./Foo.svelte`). Proof: `admin/Settings/Connections.svelte` imports `AdminSettingRow`/`AdminSettingSection`/`AdminSettingField` via `./X.svelte` — all three were on the doc's dead list and are actively used.
- Rebuilt the scan to resolve the full import graph: `$lib/...` alias, relative `./`/`../`, and dynamic `import(...)`, across every `.svelte`/`.ts`/`.js` file in `src`, not just the components directory. Cross-checked disputed results (icons, `common/Overlay`, `common/Selector`, `chat/MessageInput/Commands/{Models,Prompts}`) with targeted substring/whole-word greps before deleting anything.
- **Result: 57 dead Svelte components** (not 37) — superset of the doc's list; it missed 4 `layout/Sidebar/icons/*` duplicates-of-unused-icons, `common/Overlay.svelte`, `common/Selector.svelte`, `chat/MessageInput/Commands/{Models,Prompts}.svelte` (confirmed via `CommandSuggestionList.svelte`, which wires up the other 5 of 7 siblings by name and never these two), and `admin/Settings.svelte` (the pre-restructure wrapper, superseded by routed `admin/Settings/*.svelte` panels).
- **Result: 31 dead API functions** (not 28, and not the doc's list verbatim). A symbol-level scan (bare-identifier search across every other file in `src`) initially flagged 33; 2 were false positives from same-file-only usage the scan doesn't credit as "used": `getOAuthClientAuthorizationUrl` (`apis/configs/index.ts`, called by the live `initiateOAuthRedirect`, used from `Chat.svelte`/`MessageInput.svelte`/`IntegrationsMenu.svelte`) and `getFileProcessStatus` (`apis/files/index.ts`, called by the live `uploadFile`, used throughout file-upload UI). Both were kept.
- Deleted: `bench/`, `rust-backend/` (zero build/CI/Docker references), `src/lib/utils/_template_old.ts`, `src/lib/apis/council/` (whole dir — its two exports, `getCouncilRunConfig`/`runCouncil`, had zero importers; the live LLM Council chat model runs through `utils/council.py` directly, not this REST client), `backend/qwythos/routers/council.py` plus its import and `app.include_router` registration in `main.py`. `utils/council.py` itself, and its consumers in `utils/chat.py` and `tools/builtin.py`, are untouched — those back the live `llm-council` chat model.
- Removed an now-unused `getTimeRange` import from `apis/notes/index.ts` left behind after deleting `getNotes` (the only caller in that file).
- Verified by: re-ran the corrected import-graph scanner after deletion — 599→542 components, 0 orphans, 0 unresolved references. Grepped for import statements naming any of the 31 removed API symbols across all of `src` — none found. Backend: `python3 -m py_compile backend/qwythos/main.py` passes; `python3 -m compileall backend/qwythos` shows only two pre-existing, unrelated failures (`retrieval/vector/factory.py`, `utils/code_interpreter.py` — both use Python 3.10+ `match` statements against this shell's Python 3.9.6, not touched by this change). Grepped for `routers.council`/`council.router` anywhere in `backend/` — clean.
- Loose ends: **`npm run build` / `npm run check` / `npm run lint` were NOT run** — no `node`/`npm` in this shell and no `node_modules` present. The import-graph re-scan is a strong proxy (it would have caught any now-missing `.svelte`/`.ts` file being imported) but does not catch TypeScript type errors, unused-import lint warnings on the surviving files, or Svelte-specific template errors. Run the full frontend toolchain before shipping. External HTTP consumers of the removed `/api/v1/council/*` endpoints cannot be verified from source alone — this is a public API surface change; flagging as a breaking change for anyone hitting those endpoints directly outside the SPA.

## 2026-08-24 — PERF-001a: adaptive render tier (frontend half)
- New module `src/lib/runtime/renderGovernor.ts`. `bootHints` (`deviceMemory`, `hardwareConcurrency`, `saveData`, `prefers-reduced-motion`) are captured once at module load via `detectBootHints()` and frozen with `Object.freeze`; only observed `requestAnimationFrame` deltas and a fall-back `PerformanceObserver({entryTypes:['longtask']})` move the live tier. The `renderTier` writable Svelte store holds `'static' | 'light' | 'full'` with a default of `'light'`; demote at <42 fps over 2 s, promote at >57 fps over 10 s. Tier transitions dispatch a `qwythos:render-tier-change` `CustomEvent` for downstream telemetry/observability hooks.
- `src/routes/+layout.svelte`: imported `startFrameGovernor`, captured the teardown handle into a module-level `stopFrameGovernor`, called it at the very top of `onMount`, and invoked the teardown alongside `bc.close()` in the existing `onDestroy`. The no-op default for `stopFrameGovernor` keeps `onDestroy` safe even if `onMount` was interrupted before starting the governor.
- `src/lib/components/chat/QwythosStackBackground.svelte`: subscribed to `$renderTier`. Root `.qwythos-stack` div toggles `qwythos-stack--static` via a Svelte `class:` directive; the `<animateMotion>` runner is now wrapped in `{#if $renderTier !== 'static'}` so SMIL itself is unmounted under tier `'static'`. A single CSS rule zeros CSS animations on twelve selectors under `.qwythos-stack--static`. The existing `prefers-reduced-motion: reduce` override at line 521 is intentionally untouched — it now sits behind the JS-side check as the canonical Q0 short-circuit.
- Bumped `package.json` → `0.12.1`. Backend half (OPENRTR-1, ring gating, telemetry sinks) remains an open ticket.
- Verified by: manual source review only. `node`/`npm` were not available on this shell, so `npm run check`, `npm run lint:frontend`, and `npm run build` were NOT executed. Logged as a known gap.
- Loose ends: no `qwythos:render-tier-change` listener yet (backend `EVENTS.*` symbols come with the backend patch). `light` and `full` behave identically today; the audit’s “animate only the active model” Q1 feature is an explicit follow-up. Possible hydration warning under `prefers-reduced-motion: reduce` because the store resolves to `'light'` on the server (no `navigator`) and to `'static'` on the client’s first tick; the reactive update brings the render into line.

## 2026-08-24 — v0.12 OpenRouter consolidation
- Added `openrouter.api_key` / `openrouter.base_url` (env `OPENROUTER_API_KEY`) as the production provider. One resolver in `utils/openrouter.py` is used by RAG embeddings, audio STT/TTS, and image gen/edit when those features have no explicit override.
- Seed/sync keeps `openai.api_base_urls` aligned with that key; existing OpenRouter chat connections are hydrated into `openrouter.*` on upgrade.
- Stopped config.py from forcing `OPENAI_API_BASE_URL` back to `https://api.openai.com/v1`, which had emptied every per-feature default on OpenRouter-only deploys. `/openai/audio/speech` no longer requires that URL in the connection list.
- Frontend: Connections shows the OpenRouter key first and folds extra OpenAI/Ollama editors under Advanced. First-run signup can paste the key. Documents/Audio/Images inherit instead of requiring a duplicate key.
- Bumped version to 0.12.0.
- Verified by: `python3 test/test_openrouter_credentials.py`; `python3 -c` import of config + openrouter helpers; `python3 -m py_compile` on touched backend modules.
- Loose ends: web-search provider keys and Ollama remain separate (not OpenAI-compatible). Anthropic token counting still does not trigger for OpenRouter-hosted Anthropic IDs. Did not run the full frontend/backend app in a browser.

## 2026-08-17 — Open WebUI remnants & disconnected artifacts audit
- Read-only audit (no code changes) mapping all leftover upstream artifacts.
- Found: `WEBUI_*` env vars (inherited API, keep), upstream author in
  `pyproject.toml`, 28+ `docs.qwythos.com` links (verify domain exists),
  phantom `github.com/qwythos/qwythos` commit URLs in CHANGELOG,
  duplicate static favicons (both needed), vestigial `static/opensearch.xml`,
  disconnected root files (3 GGUF PDFs = 14.5 MB, `banner.png`, `demo.png`,
  `contribution_stats.py`, `docker-compose-launcher.sh`, `docker-cleanup.sh`).
- Python imports fully clean (`open_webui` → `qwythos` complete).
- No `open_webui` or `open-webui` refs in source code (only in legal docs).
- Full report: see `open_webui_remnants.md` artifact.
- Loose ends: docs.qwythos.com domain status unknown; GGUF PDFs undocumented.

## 2026-08-17 — drop leftover Open WebUI PR CI
- Deleted `.github/workflows/backend.yaml` (Python CI / Ruff Format 3.11+3.12)
  and `frontend.yaml` (Format & Build, Unit Tests). They were upstream leftover
  format gates, not Qwythos product checks.
- Also deleted the already-inert `lint-backend.disabled`, `lint-frontend.disabled`,
  and `codespell.disabled` files so they stop sitting around as clutter.
- Left `docker.yaml`, `release.yml`, `release-pypi.yml`, and `issue-label.yaml`.
- Verified by: `ls .github/workflows/` after `git rm`.
- Loose ends: GitHub will keep showing the old failed jobs on the previous
  commit until this change is pushed; new commits will not schedule them.

---

## 2026-08-17 — llm-council as a first-class chat model
- Injected a synthetic `llm-council` model into `get_all_models()` when
  `council.enable` is on and a roster of 2+ models is configured. Same
  shape as arena: config-driven, no `models` table row, public read grant
  so non-admins see it in the chat dropdown.
- Chat completions for that model run the 3-stage council pipeline.
  Stage 1 members inherit the parent chat's builtin tools (web search,
  files, knowledge, etc.) and run a bounded tool loop; ranking and
  chairman synthesis stay text-only. The wrapper itself cannot call
  `run_llm_council` (recursion).
- Background tasks (title/tags/follow-up) resolve to the chairman instead
  of convening the council.
- Frontend: dropdown types, BrandMenu "LLM Council" starts a chat with
  `?model=llm-council`, roster picker excludes arena/council wrappers.
- Verified by: `ast.parse` on changed Python modules; access-control path
  matches arena (`is_virtual_model` in `check_model_access` /
  `get_filtered_models`).
- Loose ends: `/council` page still exists as a dedicated deliberation UI
  (no chat history/tools). Member tool-call citations do not bubble into
  the parent chat. Dedicated page is not removed.

---

## 2026-08-17 — LLM Council chat model + tool calling (kimi-code session)

- Fixed non-admin access to the config-driven `llm-council` chat model in
  `backend/qwythos/main.py`. The `chat_completion` handler now treats
  `owned_by: 'council'` (and `arena`) as virtual models and checks
  `meta.access_grants` instead of requiring a DB row, mirroring the
  `utils/models.py` list-filtering logic.
- Added streaming support to `backend/qwythos/utils/council.py`
  `generate_council_chat_completion` so selecting LLM Council in chat returns
  an OpenAI-style SSE stream instead of a raw dict.
- The council pipeline already passes `tools`/`tools_dict` to stage-1 member
  completions and runs a server-side tool-call loop (web search, knowledge,
  memory, code interpreter, etc.) from the parent chat's resolved builtins.
- Verified syntax with `python3 -m py_compile` on `main.py`, `utils/council.py`,
  `utils/models.py`, `config.py`.
- Note: much of the council-as-model scaffolding (`DEFAULT_COUNCIL_MODEL` in
  `config.py`, injection in `utils/models.py`, the `/council` page, and the
  tool loop in `utils/council.py`) was already present; this change closes the
  access and streaming gaps so it actually works from the chat dropdown.

## 2026-08-17 — initial scan (kimi-code session)

- Created `agents/` (README, REPO_MAP, this log) as the shared workspace for
  frontier agents, per matuxy's request.
- Performed full repository scan; findings recorded in `REPO_MAP.md`.
- Key findings:
  - Repo = Open WebUI fork "Qwythos" v0.11.0; FastAPI backend (~31 routers),
    SvelteKit frontend, Windows pywebview launcher, Rust spike.
  - `rust-backend` **does not compile**: `src/main.rs` declares `mod routes;`
    and `mod services;` but those dirs don't exist. Nothing depends on the
    crate (no CI/Docker references).
  - `bench/RESULTS.md` already concluded the Rust rewrite isn't worth it
    (~0.15–0.35 ms/req TTFT gain; ~10× memory win is the only real argument).
  - Branding: "qwythos" strings in auth page + settings + configs API;
    "wyvern" only in `src/routes/auth/+page.svelte`.
- Verified by: direct reads of `main.py`, `package.json`, `Cargo.toml`,
  `desktop/*.py*`, `bench/*.md`, workflow files; `ls`/`grep` sweeps of all
  major trees.
- Loose ends:
  - Did not enumerate `backend/qwythos/migrations/` revisions or
    `src/lib/i18n/` locale count precisely.
  - Two ~1 MB+ PDFs at repo root (`Qwythos-gguf*.pdf`) — undocumented purpose.
  - Whether `rust-backend` should be completed, fixed to compile, or deleted
    is an open decision for matuxy.

## 2026-11-21 — iOS top clearance for mobile headers (Claude)

- Symptom: on iPhone the sidebar toggle, the chat's top-right buttons (temporary
  chat) and the drawer's close button sat under the status bar clock and could
  not be tapped.
- Cause: top padding came from `env(safe-area-inset-top, <fallback>)`. iOS always
  defines `env()` and reports 0 when it sees no top inset, so the fallback never
  applied. Commit 6784763 had replaced the fixed `pt-1.5` (6px) with this.
- Change: `src/app.css` adds `.ios-safe-top` and sets the drawer's
  `.mobile-sidebar-content` top padding to `max(env(safe-area-inset-top, 0px), 3.75rem)`,
  inside `@supports (-webkit-touch-callout: none)` within the mobile media query.
  The class is applied to the chat and channel navbars, the admin, calendar,
  home, playground and workspace navs, the automations header row, the notes list
  row and the note editor header.
- Not verified on a physical iPhone. Chromium does not run the iOS-only branch.
  The 3.75rem floor is a guess sized to clear the Dynamic Island status bar.

## 2026-12-02 — OpenRouter web_search server tool as the default chat web search (Mistral Vibe)

- Motivation: KNOWN_FAILURES.md documents live web search failing across all
  models (ddgs rate limits on Railway IPs, `AIOHTTP_CLIENT_ALLOW_REDIRECTS=False`,
  empty USER_AGENT, non-JS loader). Qwythos is OpenRouter-only, so web search now
  runs on OpenRouter's side instead.
- Change: in `routers/openai.py` `generate_chat_completion`, when the resolved
  upstream connection is openrouter.ai and the outgoing payload contains the
  builtin `search_web` function tool (which `get_builtin_tools` only injects when
  web search is requested, permitted, and the model supports native tools), that
  tool is swapped for OpenRouter's `openrouter:web_search` server tool
  (`engine: auto` → native provider search for supported models, Exa fallback).
  Pure swap logic lives in `utils/openrouter.py`
  (`apply_openrouter_web_search_to_payload`); requests without `search_web`
  (guests, non-tool models like Venice, explicit tool sets) keep the old
  behavior, including the Tool Auto Mode fallback in middleware.
- Config: `web.search.openrouter.enable` (default true), `.engine` (auto),
  `.max_results` (5), `.max_uses` (5); env `WEB_SEARCH_OPENROUTER_*`; exposed in
  Admin Settings > Web Search as a new "OpenRouter Web Search" section
  (`src/lib/components/admin/Settings/WebSearch.svelte`); en-US strings added.
- Citations: no new response handling needed — middleware already emits `source`
  events from `url_citation` annotations for both streaming Chat Completions
  deltas and Responses `response.output_item.done` events.
- Tests: `test/test_openrouter_web_search.py` (10 tests, pure functions, pass).
  `test_openrouter_credentials.py`, `test_tool_auto_mode.py`,
  `test_auto_web_sources.py` still pass.
- Not verified live: an actual OpenRouter round-trip (engine auto/native
  behavior, annotation arrival on their chat-completions endpoint, Gemini
  requiring `engine: native` under auto), and non-streaming Chat Completions
  responses do not surface annotations as sources (only streaming paths do).
