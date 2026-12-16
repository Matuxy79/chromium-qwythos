# Repository Map — Qwythos (chromium-qwythos)

_Last scan: 2026-11-30 · version 0.13.0 ("QwythDream Byte 13") · Python 3.11–3.12 · Svelte 5 / SvelteKit 2_

> 2026-11-30 refresh: removed entries for `rust-backend/`, `bench/` and the
> `LICENSE_HISTORY` / `LICENSE_NOTICE` / `FORK_NOTICE.md` files (all deleted in
> `2f3cf9d` / `1448527`), corrected the LLM Council entry, and added **Chat tool
> pipeline** below. Later sections not touched by this refresh may still be dated
> 2026-08-24 — trust `git ls-files` over this map when they disagree.

## What this repo is

Private fork of **Open WebUI**, rebranded **Qwythos**, maintained by John
Matukutire. Fork-specific additions on top of upstream:

- **Chromium Wyvern** interface/branding (auth screen + model-stack animation)
- **Windows pywebview desktop launcher** (`desktop/`)
- **LLM Council** (`utils/council.py`, `utils/subagents.py`, builtin tool
  `run_llm_council`; frontend route `(app)/council`). **No `routers/council.py` and no
  `src/lib/apis/council` exist any more** (removed in the orphanage cleanup) — the
  `(app)/council` page is therefore suspect; verify before relying on it. Also a
  first-class chat model `llm-council` injected in `utils/models.py` (arena-shaped,
  config-driven) when a roster is configured. `main.py` grants access via
  `meta.access_grants`; `utils/council.py` runs the 3-stage pipeline with
  streaming support and a server-side tool-call loop so members can use the
  chat's built-in tools (web search, knowledge, memory, code interpreter, etc.).
- Skills, terminals, automations, calendar, notes, channels (some fork-added,
  some newer upstream features — check git blame before assuming)

License: only `LICENSE` remains at the root (the history/notice/fork-notice files
were dropped). Check it — the Open WebUI branding condition — before any
redistribution.

## Top-level layout

| Path | What it is |
|---|---|
| `backend/qwythos/` | FastAPI backend package (the bulk of the app, ~109k LOC) |
| `src/` | SvelteKit frontend (built to `build/`, adapter-static) |
| `agents/` | This map, `LOG.md`, `KNOWN_FAILURES.md`, and plans (`PLAN_auto_tools.md`) — see `agents/README.md` |
| `desktop/` | Windows pywebview launcher (`launcher.pyw` → `app.py`) |
| `build/` | Generated frontend build output (adapter-static); not source |
| `docs/` | Human docs: ARCHITECTURE, CODEBASE_MAP, DATA_PERSISTENCE, ORPHANAGE_SCAN, PUBLISHING_GUIDE, RAILWAY_DEPLOYMENT, SECURITY + `design/`, `screenshots/` |
| `scripts/` | `prepare-pyodide.js` (build step), `generate-brand-icons.py`, `generate-sbom.sh` |
| `static/` | Public assets incl. `pyodide/` (fetched at build time) and `static/static/` brand icons |
| `test/test_files/` | Sample documents for manual RAG testing |
| `.github/workflows/` | CI: docker.yaml, release.yml, release-pypi.yml, issue-label.yaml |

## Backend — `backend/qwythos/`

Entry point: `main.py` (uvicorn `qwythos.main:app`, port 8080). Mounts Socket.IO
at `/ws`, plus routers (all from `routers/`):

- Model/provider: `ollama` `/ollama`, `openai` `/openai` (includes
  `openrouter.api_key` on GET/POST `/openai/config`), `pipelines`, `models`
- Core: `auths`, `users`, `groups`, `chats`, `folders`, `files`, `configs`, `utils`
- Guest mode: `guest` `/api/v1/guest` — stateless HMAC-signed sessions
  (`utils/guest.py`) that reuse the admin's OpenRouter key for a *guest pass*
  of `GUEST_PROMPT_LIMIT` prompts (default 3). The pass opens with the first
  prompt and refills all at once after `GUEST_WINDOW_SECONDS` (default 4h).
  It is keyed by `sha256(ip|ua)` (Redis `guest-pass:<fp>`, in-process
  fallback), with tools and chat persistence disabled. `/guest/status` and
  every 402 `guest_limit` carry `reset_in`; the UI counts down from it
  (`stores/guest.ts`, `qwyth/branding/GuestPassBanner.svelte`,
  `GuestLimitModal`). The stored `guest.window_seconds`/`guest.prompt_limit`
  config rows are not what the ledger enforces (env constants are). **On by default**; disable with
  `ENABLE_GUEST=false` (env wins when set; `guest.enable` in DB otherwise).
- Fork-era features: `channels`, `notes`, `memories`, `automations`,
  `calendar`, `terminals`, `skills`, `analytics`, `notifications`
  (routers present as of 2026-11-30: analytics audio auths automations calendar
  channels chats configs evaluations files folders functions groups images
  knowledge memories models notes notifications ollama openai pipelines prompts
  retrieval scim skills tasks terminals tools users utils)
- Knowledge/RAG: `knowledge`, `retrieval`
- Extensibility: `tools`, `functions`, `prompts`, `evaluations`
- Misc: `tasks`, `images`, `audio`, `scim` (conditional), `webhooks via utils`
- Observatory: `observatory` `/api/v1/observatory` reads bounded, user-owned saved
  message summaries. It does not expose prompts, tool arguments or results, and its
  reconstructed observations are not live traces or proof of execution order.
  Endpoints (all `get_verified_user`, own data only): `/runs`, `/runs/{chat_id}/{message_id}`,
  `/memory`, `/rag`, `/consensus`, `/security`. Pure helpers live in
  `utils/observatory.py`; tests in `test/test_observatory.py` (`python test/test_observatory.py`,
  12 tests). Each response carries a `provenance` block (`live: false`, note, limitations) —
  keep it and show it; per-turn memory injection, similarity scores, council agreement and
  injection alerts are NOT recorded anywhere yet.

Middleware stack (order matters, `main.py:870-907`): CORS → Compress →
Redirect → SecurityHeaders → CommitSession → AuthToken → WebsocketUpgradeGuard.

Other key modules:

- `config.py` / `env.py` — persistent config + env var loading (AppConfig pattern)
- `models/` — 26 SQLAlchemy model modules; sessions via `internal/db.py`
- `utils/` — ~50 modules: `auth.py`, `oauth.py`, `chat.py`, `middleware.py`,
  `plugin.py`, `filter.py`, `tools.py`, `mcp/`, `telemetry/`, `images/`,
  `council.py`, `subagents.py`, `context_compaction.py`, `openrouter.py`,
  `perception.py` (hosted vision model describes images for text-only models, cached by image hash)
  (v0.12 OpenRouter key resolver used by chat, RAG, audio, images)
- `retrieval/` — RAG: `loaders/` (10 engines), `vector/dbs/` (15 vector backends),
  `web/` (33 search providers), `models/` (rerankers)
- `socket/main.py` — Socket.IO server; `storage/provider.py` — local/S3/GCS/Azure
- `migrations/` — alembic (`alembic.ini` in package root)
- `tools/builtin.py`, `tools/knowledge_fs.py` — built-in tool implementations

Run scripts: `backend/dev.sh` (reload, CORS for 5173/8080), `backend/start.sh`
(container entrypoint: secret key, Ollama/CUDA/Playwright handling).
Deps: `requirements.txt` (full), `requirements-min.txt` (slim).

## Frontend — `src/`

SvelteKit 2 + Svelte 5 + Vite 5 + TS + Tailwind 4. Build runs
`node scripts/prepare-pyodide.js` first (every `dev`/`build` script).

- `src/routes/` — `(app)/` is the main shell: `home`, `c` (chats), `admin`,
  `workspace`, `playground`, `channels`, `notes`, `calendar`, `automations`,
  `council`, `folders`, and `observatory` (six tabs: Execution Graph, Model Analytics, Memory, RAG, Consensus, Security — components in `src/lib/components/observatory/`, client in `src/lib/apis/observatory/`).
  Plus `auth/`, `s/` (shared), `watch/`, `error/`.
- `src/lib/apis/` — one directory per backend feature (~30), mirrors the router
  list above, plus `streaming/`.
- `src/lib/components/` — `chat/` (the beast: MessageInput, Messages/, Settings/,
  ModelSelector/), `qwyth/` (v0.13 QwythDream-Byte13 "Ember & Midnight" modular theme
  subsystem: `theme/` tokens/CSS/store/provider, `surfaces/` 3-layer `QwythSurface`/
  `QwythFrame`/`QwythBackdrop`/`QwythCorner`, `branding/` `QwythReleaseBanner`/
  `QwythInsignia`/`CapabilityIndicator`, `conversation/` `QwythFollowUpCard`/
  `QwythFooterDivider`, `runtime/` state observer & indicators; shared WebP artwork
  in `static/themes/qwyth/`), `admin/`, `workspace/`, `layout/`, `common/`, `icons/`, etc.
- `src/lib/stores/`, `src/lib/utils/`, `src/lib/i18n/` (60+ locales),
  `src/lib/pyodide/`, `src/lib/workers/`, `src/lib/runtime/`
  (frontend device-runtime governors; e.g. `renderGovernor.ts` adapts the
  QwythosStackBackground under FPS pressure).
- Config: `svelte.config.js` (adapter-static), `vite.config.ts`,
  `i18next-parser.config.ts` (`npm run i18n:parse` regenerates locales).

Brand strings ("qwythos") live in auth page, settings About/General, config API
defaults. Only "wyvern" hit in code: `src/routes/auth/+page.svelte`.

### Brand assets — the Q icon (added 2026-11-30)
- **Source of truth is `static/static/*`** (SvelteKit copies it to `build/static/`).
  At import, `backend/qwythos/config.py:260-294` wipes `STATIC_DIR`
  (`backend/qwythos/static/`) and re-copies `build/static/` into it, so editing
  only the backend copy does not stick. Both folders are tracked; keep them
  identical. Root `static/favicon.png|ico` serve `/favicon.png` (the `onerror`
  fallbacks and `safeImageUrl`).
- Files: `favicon.png` = `logo.png` = `splash.png` = `splash-dark.png` (512²,
  transparent), `favicon.ico` + `qwythos.ico` (16–256, built from `favicon.png` by
  `scripts/generate-brand-icons.py`, needs Pillow — the project `.venv` has none,
  use the system Python), `favicon.svg` (a 256px PNG wrapped in SVG),
  `favicon-96x96`, `apple-touch-icon` (180), `web-app-manifest-192/512`. The
  cleaned masters live outside the repo in `dev/logo/clean/`.
- **Render rule:** the Q is transparent and its tail reaches the lower-right
  corner. `rounded-full` / `rounded-2xl` chops the tail (≈5.6% of the artwork) and
  `dark:invert` recolours it — use `object-contain` instead. Still circle-cropped
  on purpose: model avatars (`chat/Messages/ProfileImage`, `chat/ChatPlaceholder`,
  `chat/Placeholder`), because they also show uploaded photos. `app.html`
  `html.her #logo-her` still has `filter: invert(1)` (the "her" theme only).
- **Caching:** `vite.config.ts` PWA precaches only the icons + manifest (hash
  revisions; they refresh on the next service-worker update). Runtime caches:
  navigations `NetworkFirst` (3 s timeout, one `qwythos-shell` entry), hashed
  `/_app/immutable/*` `CacheFirst`, `/static/*`, images and fonts `CacheFirst`
  (30 days), and the server sends `Cache-Control: max-age=86400`. A returning
  browser may need a hard refresh; Chrome's tab-favicon cache is sticky.
  **Trap:** Workbox matches a RegExp `urlPattern` against the *full* URL, so
  `/^\/static/` never matches — use `({ url, sameOrigin }) => …` matchers.
  Do not widen `globPatterns` back to `**/*.js`: that precached ~51 MB.

## Mobile shell & standby (added 2026-12-14)

- `(app)/+layout.svelte` sizes `.app` to `visualViewport.height` on coarse
  pointers of any width (iPads in landscape included) and calls `scrollTo(0, 0)`
  when iOS leaves a keyboard pan behind (that pan stranded the header/banner
  under the status bar).
- **Safe areas (status bar, home indicator):** `app.css` defines `--safe-top` /
  `--safe-bottom` from `env(safe-area-inset-*)` (0 on desktop and inside
  Safari's toolbars). Chrome on a screen edge adds them to its own padding at
  every width: `pt-[calc(var(--safe-top)+0.5rem)]` on page navs, the chat navbar
  and the collapsed sidebar rail; `pt-[var(--safe-top)]` / `pb-[var(--safe-bottom)]`
  on the Controls and Notes side panes and their drawers and the image preview
  bar; `.mobile-sidebar-content` for the open (fixed) sidebar. Phones (< 768px,
  the JS `mobile` store) keep the iOS `max(env, 3.75rem)` floor on `.ios-safe-top`
  / `.mobile-sidebar-content`, which overrides those utilities; an iPad
  home-screen app gets a 24px floor on `--safe-top`. New top-edge chrome must use
  `--safe-top`, or it sits under the iPad clock and battery.
  **Trap:** don't pad `.app` itself instead — most pages are
  `h-screen max-h-[100dvh]` and would overflow the padded shell, losing their bottom.
- `renderGovernor.ts` ignores the frame that carries a sleep gap (≥250 ms), takes
  no samples for 3 s after resume / bfcache restore, and counts long tasks only
  inside the 2 s window. Its promote path (light → full) is inert in practice —
  the demote check prunes the shared buffer to 2 s, so the 10 s window never
  fills — and Auto maps `full` to Standard anyway (Cinematic is opt-in only).
- Socket `connect` fires on every wake; the first refetches often fail. Chat
  list (`stores/chatList.ts`), sidebar folders (`Sidebar.svelte initFolders`)
  and folder page (`FolderPlaceholder.svelte`) keep what is on screen on a
  failed refresh — only an initial load seeds an empty list.
- The same layout sets `html[data-keyboard='open']` (visible height ≥120px below
  the tallest seen at this width, and an editable element focused); `app.css`
  hides `.qwyth-banner-slot` then. Touch-only perf rules key off
  `(pointer: coarse)` so tablets get them, not just ≤800px.
- **Trap — centring scroll content:** never `align-items: center` on a scroll
  container whose content can outgrow it; the overflow goes above the scroll
  origin and is unreachable. The empty-chat / folder pane in `Chat.svelte`
  centres with Placeholder's `m-auto` inside a `flex-col overflow-y-auto` box.

## Chat tool pipeline — web search, image generation, code (added 2026-11-30)

How a chat message ends up with tools. Read this before touching "automatic" tool use;
current cross-model failures (live web search, in-web-app visuals, image generation) are
documented in [`KNOWN_FAILURES.md`](./KNOWN_FAILURES.md), and the earlier auto-tools fix
order is in [`PLAN_auto_tools.md`](./PLAN_auto_tools.md).

1. **Browser** (`src/lib/components/chat/`): `Chat.svelte` decides the composer switches
   (`webSearchEnabled`, `imageGenerationEnabled`, `codeInterpreterEnabled`) and sends
   them as `features`. Web search / code interpreter default on via
   `lib/constants.ts` `DEFAULT_ENABLED_CHAT_FEATURES` and the inline defaults in `Chat.svelte`
   (server feature flags and user permissions gate both switches; code interpreter also
   checks model capability and terminal exclusivity; web search works across models).
   Image generation is exposed independently of the selected chat model when its
   service and permission are available. The image composer action requests an
   explicit image; native tool-capable OpenRouter models can use its image server
   tool in normal chat, with the configured image model. OpenRouter Responses image
   items are saved as chat files and inline image data is replaced with file URLs.
   Clear image requests on models without native tools use the direct route.
   Uploaded chat images can be stored as `data:` URLs (`MessageInput.svelte` ~953).
2. **`utils/middleware.py`** `process_chat_payload`: `use_builtin_tools` (~2646) =
   native-capable model AND UI request AND `function_calling != 'legacy'` AND
   `capabilities.builtin_tools` (default true). Then `get_builtin_tools(...)` (~2894)
   fills `form_data['tools']`. `add_file_context` (~1572) tells the model about files by
   URL but skips `data:` URLs. **Tool Auto Mode**: when the native web tool is unavailable
   and `features.web_search` is set,
   search the raw prompt and load up to three pages into cited context (or use snippets
   when the loader is bypassed or fails). Native models get a prompt to search when needed.
3. **`utils/tools.py`**: `model_supports_native_tools` (523 — false for Venice, for
   `capabilities.builtin_tools/tools == False`, or OpenRouter `supported_parameters`
   without `tools`) and `get_builtin_tools` (559) — each tool needs: builtin category on
   (`meta.builtinTools`), global config on, model capability (missing key = true),
   `features.<name>` from the client, user permission.
4. **`tools/builtin.py`**: `search_web`, `fetch_url`, `generate_image`, `edit_image`
   (takes `image_urls`), `execute_code`, knowledge/notes/memory/etc.
5. **Backends**: web search → `retrieval/web/` (default engine `duckduckgo`, config
   `web.search.*`); images → `routers/images.py` (`image_generations`, `image_edits`;
   engines openrouter/openai/gemini/comfyui/automatic1111). The OpenRouter adapter uses
   the configured OpenRouter key and the Images API for creation and reference edits.
6. **Config switches** (`config.py`): `ENABLE_WEB_SEARCH` default **true** (1313);
   `ENABLE_IMAGE_GENERATION` and `ENABLE_IMAGE_EDIT` default **true**, with OpenRouter
   and Seedream 5.5 as the new-install defaults; stored settings still take precedence.
   Model capability seeds: `DEFAULT_MODEL_METADATA`
   (~1882, Venice only), applied in `utils/models.py` (~347); stored DB values beat the seed.

**Traps:** (a) the `openai` image engine posts to `/images/generations` and falls back to
`dall-e-2` (and `/images/edits` with empty model), and
`"modalities": ["image", "text"]` is never sent for OpenRouter image-output chat models;
(b) OpenRouter `architecture` (modalities) is dropped in `routers/openai.py` `/openrouter/models`,
so vision / image-output capability is never derived; (c) editing `DEFAULT_MODEL_METADATA` does
not change existing installs; (d) `AIOHTTP_CLIENT_ALLOW_REDIRECTS=False` (`env.py:664`),
`USER_AGENT=''` (`env.py:669`), non-JS `SafeWebBaseLoader`, and DuckDuckGo rate-limiting break
live web search retrieval for all models; (e) non-native models still lack native builtin
tool injection and the legacy `<code_interpreter>` path; image requests have a direct route;
(f) `Artifacts.svelte` guards opaque-origin `iframeLoadHandler` access and isolates
artifact styling (`data-qwyth-isolated="true"`), though `Chat.svelte` still double-wraps
some full HTML docs and drops SVGs when HTML/CSS/JS coexists. See [`KNOWN_FAILURES.md`](./KNOWN_FAILURES.md).

## desktop/ — Windows launcher

`launcher.pyw` (stdlib only, tkinter progress UI): creates `.venv`, installs
`backend/requirements.txt` + pywebview, hands off to `app.py`.
`app.py`: starts/reuses uvicorn on 127.0.0.1:8080 (scans 20 ports), verifies the
production build in `build/` incl. brand assets, opens pywebview window; kills
the server on close only if it started it. `Create Desktop Shortcut.ps1` makes
the shortcut.

## Build / dev / CI

- Frontend: `npm ci && npm run build` (or `npm run dev`, port 5173).
- Backend dev: `cd backend && ./dev.sh` (needs venv with requirements).
- Lint/test: `npm run lint` (eslint + svelte-check + pylint),
  `npm run test:frontend` (vitest), pre-commit hooks configured.
- Python packaging: `pyproject.toml` (hatch, `hatch_build.py`), package `qwythos`,
  Python >=3.11 <3.13.
- Docker: root `Dockerfile` + many `docker-compose.*.yaml` variants (gpu, amd,
  api, data, otel, playwright, a1111-test). Makefile wraps compose. The
  Dockerfile must not declare `VOLUME` — Railway's Metal builder rejects it;
  persist `/app/backend/data` via compose/`docker run -v` or a Railway Volume
  (see `docs/RAILWAY_DEPLOYMENT.md`, `railway.json`).
- Workflows: `docker.yaml` (image publish), `release.yml`, `release-pypi.yml`,
  `issue-label.yaml`. Legacy Open WebUI format/lint PR checks (`backend.yaml`
  Python CI / Ruff, `frontend.yaml` Format & Build / Unit Tests, plus the
  already-disabled codespell/lint workflows) were removed.

## Conventions for agents

- Indent with **tabs** in JS/TS/Svelte (prettier config); Python follows ruff.
- Backend package is `qwythos`, import as `from qwythos...` (renamed from
  `open_webui` — don't reintroduce the old name).
- New backend feature = router in `routers/` + model in `models/` +
  `include_router` in `main.py` + API dir in `src/lib/apis/` + i18n strings.
- Don't commit secrets; `.env.example` lists the supported env vars.
- Update `agents/LOG.md` and this map when you change structure.
