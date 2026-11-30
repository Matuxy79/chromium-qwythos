# Known Failures — Live Web Search, In-Web-App Visuals, and Image Generation

_Documented: 2026-11-30 · Branch `main` @ `37d822e` · Scope: **all models** (both non-native-tool models such as `Venice: Uncensored` and native function-calling models via OpenRouter)._

> **Status: FAILING across all models.** None of the three capabilities below currently work reliably end-to-end in Qwythos. No application code was changed while compiling this record; line numbers reflect commit `37d822e`. See also [`PLAN_auto_tools.md`](./PLAN_auto_tools.md) for the earlier auto-tools fix order.

---

## Summary Matrix

| Capability | Non-native models (e.g. `Venice: Uncensored`) | Native-tool models (OpenRouter FC models) | Status |
|---|---|---|---|
| **Live Web Search** | Pre-search runs on raw prompt, but returns SEO snippets / boilerplate or fails to load JS/redirected pages | `search_web` + `fetch_url` hit the same DuckDuckGo rate limits, no-redirect / empty-UA blocks, and non-JS HTML loader | **FAIL** |
| **In-Web-App Visuals** | No visual guidance; Code Interpreter toggle is ON but `execute_code` is never injected; Artifacts/Markdown rendering has sandbox, wrapping, and mobile gaps | No visual guidance; Pyodide only captures `plt.show()` and does not emit `chat:message:files`; Artifacts iframe throws `SecurityError`, nests full HTML, drops SVGs when HTML/CSS/JS present, and never auto-opens on mobile | **FAIL** |
| **Image Generation & Editing** | Server flags off, UI toggle hidden/off, non-native routing crack skips both legacy handler and builtin tool, no OpenRouter image engine | Server flags off, UI toggle hidden/off, no OpenRouter image engine (`openai` posts to `/images/generations` with `dall-e-2`), `modalities` never sent, temp/inline `data:` images unaddressable | **FAIL** |

---

## 1. Failure: Live Web Search (All Models)

### Observed Symptom
- **Live test (Railway, chat `"Epl Table"`, model `Venice: Uncensored`, 2026-11-30):**
  - Prompt: `"Epl table today nov 29"` with Web Search (globe) and Code Interpreter toggles both active in the composer.
  - UI displayed `Found 3 web results for "Epl table today nov 29"` citing `premierleague.com`, `theguardian.com`, and `livescore.com`.
  - The model had **no live standings data** and responded by telling the user to visit `premierleague.com`, `theguardian.com`, and `livescore.com` themselves.
- Even after commit `f077d13` (`load_auto_web_sources`) is deployed, live web retrieval still fails across both non-native and native-tool models for the structural reasons below.

### Root Causes (Verified in Code)
1. **HTTP redirects are disabled by default (`backend/qwythos/env.py:664`)**
   - `AIOHTTP_CLIENT_ALLOW_REDIRECTS` defaults to `False`.
   - Both `_get_content_from_url_sync` (`backend/qwythos/retrieval/utils.py:248`) and `SafeWebBaseLoader.__init__` (`backend/qwythos/retrieval/web/utils.py:787-790`) pass `allow_redirects=AIOHTTP_CLIENT_ALLOW_REDIRECTS`.
   - Any search result URL that redirects (`http://` → `https://`, apex → `www.`, trailing slash, locale/canonical redirect) returns a 3xx redirect body instead of the target page.
2. **Default `USER_AGENT` is empty (`backend/qwythos/env.py:669`)**
   - `USER_AGENT` defaults to `''`.
   - `SafeWebBaseLoader.__init__` (`backend/qwythos/retrieval/web/utils.py:772-778`) only sets a browser-like `User-Agent` header `if USER_AGENT:`. With the default empty string, fetches go out with the default `python-requests` user agent and are routinely blocked (403 / Cloudflare / bot challenge) by live news, sports, and reference sites.
3. **Default web loader has no JavaScript rendering (`backend/qwythos/config.py:1357`, `backend/qwythos/retrieval/web/utils.py:907-921`)**
   - `WEB_LOADER_ENGINE` defaults to `''` → `SafeWebBaseLoader` (plain HTTP + BeautifulSoup `soup.get_text()`).
   - Live-data pages (sports tables like `premierleague.com` / `livescore.com`, financial quotes, weather, schedules) render their tables client-side via JS/XHR or bury them behind cookie banners and navigation chrome.
   - `load_auto_web_sources` (`backend/qwythos/utils/middleware.py:1361-1387`) runs raw `get_content_from_url` with a 12s timeout and slices the first 12,000 raw characters (without stripping `<nav>`/`<footer>`/boilerplate) or falls back to the search snippet on failure.
4. **Fragile default search provider (`backend/qwythos/config.py:1325, 1334`, `backend/qwythos/retrieval/web/duckduckgo.py:13-60`)**
   - `WEB_SEARCH_ENGINE` defaults to `'duckduckgo'` via the `ddgs` scraping library with `WEB_SEARCH_RESULT_COUNT = 3`.
   - From cloud/datacenter IPs (such as Railway), `ddgs` frequently throws `RatelimitException`, which is caught and silently turned into `[]` (`duckduckgo.py:46-48`).
   - For hub/table URLs, DuckDuckGo snippets are only SEO meta descriptions (e.g., *"provides the latest standings, form guides, and season archives"*), containing zero live facts.
5. **No query rewriting in Tool Auto Mode (`backend/qwythos/utils/middleware.py:2969-3055`)**
   - Non-native fallback passes the raw user prompt verbatim to `search_web(query=prompt, ...)` without rewriting or anchoring the year/date (e.g. `"Epl table today nov 29"`).
   - `chat_web_search_handler` (`middleware.py:1390`), which called `generate_queries`, is not invoked anywhere in `process_chat_payload`.
6. **Same broken fetch/search layer affects native-tool models (`backend/qwythos/tools/builtin.py:282-350`)**
   - Native models receive `search_web` and `fetch_url`, which call the exact same DuckDuckGo dispatcher and `get_content_from_url` loader — hitting the same rate limits, `allow_redirects=False`, empty `USER_AGENT`, and non-JS failures.
7. **Orphaned / unwired SerpAPI attempt (`backend/qwythos/tools/web_search.py`)**
   - Commit `c4376a1` added a standalone `WebSearchTool` (`langchain.utilities.SerpAPIWrapper`) that crashed startup and was detached from `main.py` in `37d822e`; the unused file still sits in `backend/qwythos/tools/web_search.py` and is not wired into `get_builtin_tools`.

---

## 2. Failure: In-Web-App Visuals (All Models)

### Observed Symptom
- Models cannot reliably create or present interactive visuals, charts, diagrams, or rendered visual components inside the Qwythos chat web app.

### Root Causes (Verified in Code)
1. **Zero model prompting / capability advertisement**
   - Across `backend/qwythos/config.py`, `backend/qwythos/utils/middleware.py`, and `backend/qwythos/tools/builtin.py`, **no system prompt or tool description informs models** that Qwythos can render fenced `html`/`svg` Artifacts, `mermaid` diagrams, or `vega`/`vega-lite` charts, nor what sandbox/CSP rules apply.
   - Models therefore respond with plain text/ASCII, refuse (*"I cannot render visuals"*), or emit React/JSX/external-CDN snippets that Qwythos does not execute.
2. **Code Interpreter / Pyodide visual generation silently breaks on non-native models (`backend/qwythos/utils/middleware.py:2588-2618, 2664-2673`)**
   - Code Interpreter is now enabled by default in the UI (`src/lib/constants.ts:128-131`, visibly active on `Venice: Uncensored` in the screenshot).
   - Under the default non-legacy `function_calling` mode (`metadata.params.function_calling != 'legacy'`), `middleware.py:2593-2617` skips the legacy `<code_interpreter>` XML prompt and instead appends `CODE_INTERPRETER_PYODIDE_PROMPT` assuming `execute_code` will be injected as a native tool.
   - Then `use_builtin_tools` evaluates to `False` for non-native models (`middleware.py:2664-2673`), so `execute_code` is **never injected**. The model gets Pyodide filesystem instructions for a tool it cannot call.
3. **Pyodide visual capture and inline display gaps on native-tool models (`src/lib/workers/pyodide.worker.ts:194-220`, `backend/qwythos/tools/builtin.py:551-653`, `scripts/prepare-pyodide.js:1-25`)**
   - The Pyodide worker only intercepts visuals when the code string contains `'matplotlib'` AND calls `plt.show()` (monkey-patching it to print a `data:image/png;base64,...` line). Plots saved via `plt.savefig(...)`, or created with `plotly`, `altair`, `bokeh`, `PIL`/`Pillow`, or `graphviz`, are not captured (and those libraries are not bundled in `scripts/prepare-pyodide.js`).
   - Unlike `generate_image`, `execute_code` (`tools/builtin.py:616-652`) replaces base64 strings with `![Output Image](url)` inside the JSON tool return string **without emitting `chat:message:files`**. Unless the model explicitly echoes that markdown image link into its prose reply, the chart remains buried inside a collapsed tool-call/execution block (`CodeExecutions.svelte` / `CodeExecutionModal.svelte`).
   - Pyodide requires an active Socket.IO `__event_call__` to the browser (`tools/builtin.py:554-557`) and aborts after 60s (`src/routes/+layout.svelte:378-402`) if WASM package loading is slow.
4. **Artifacts side-pane bugs and narrow language support**
   - **Cross-origin `SecurityError` on every iframe load (`src/lib/components/chat/Artifacts.svelte:41-70, 246-260`):** The iframe renders with `sandbox="allow-scripts allow-downloads"` (`iframeSandboxAllowSameOrigin` defaults `false`), giving it an opaque `null` origin. `iframeLoadHandler` immediately calls `iframeElement.contentWindow.addEventListener(...)` without a `try/catch`, throwing a `SecurityError` on load.
   - **Full HTML documents get corrupted by double-wrapping (`src/lib/components/chat/Chat.svelte:1745-1771`):** `getContents()` unconditionally wraps every extracted `html` block inside a boilerplate `<!DOCTYPE html><html><head><style>body { background-color: white; }</style></head><body>...</body></html>`. Complete HTML pages output by models become nested inside `<body>` and forced onto a white background.
   - **SVGs dropped when HTML/CSS/JS coexists (`src/lib/components/chat/Chat.svelte:1745-1779`):** The `if (htmlGroups.length > 0) ... else { SVG }` branch discards SVG artifacts whenever a message also contains any `html`, `css`, or `js` fenced block.
   - **Unsupported frameworks & case-sensitive triggers (`src/lib/utils/index.ts:2077-2169`, `src/lib/components/chat/Messages/CodeBlock.svelte:535`):** `getCodeBlockContents` only detects `html`, `css`, `js`/`javascript`, and `svg`/`xml(<svg)`. Modern model outputs (`jsx`, `tsx`, `react`, `svelte`, `chartjs`, `canvas`) render as plain code blocks. `CodeBlock.svelte:535` checks `['html', 'svg'].includes(lang)` case-sensitively, omitting the `Preview` button for `HTML`, `SVG`, or `xml` containing `<svg>`.
   - **Disabled auto-open on mobile & unsaved chats (`src/lib/components/chat/Messages/ContentRenderer.svelte:149-161`):** Auto-opening Artifacts is gated on `!$mobile && $chatId`, so users on mobile viewports or temporary chats never see artifacts open automatically.
5. **Inline Markdown rendering restrictions (`src/lib/components/chat/Messages/Markdown/HTMLToken.svelte:17-130`, `src/lib/utils/index.ts:1959-2075`)**
   - Raw inline `<svg>`, `<canvas>`, `<div>`, or `<style>` in assistant markdown falls through to `{token.text}` (rendered literally as escaped text). Generic `<iframe src="...">` uses bare `sandbox` (disabling scripts) and does not support `srcdoc`.
   - `vega` / `vega-lite` renders via `new vega.View(..., { renderer: 'none' }).toSVG()` (`src/lib/utils/index.ts:2072-2073`) — static SVG only, with no interactive tooltips/pan/zoom and all external data URLs blocked.
   - `mermaid` initializes with `htmlLabels: false` (`src/lib/utils/index.ts:1965`) and falls back to raw `<pre>` text on minor syntax errors (`CodeBlock.svelte:461-470`).

---

## 3. Failure: Image Generation & Editing (All Models)

### Observed Symptom
- No model can generate new images or edit attached images in chat (neither automatically on request nor via the composer toggle). Previously observed in `"White Background Revision"` with `OpenAI: GPT-6.1 Terra` and confirmed across all models including `Venice: Uncensored`.

### Root Causes (Verified in Code)
1. **Server-side image features default OFF with empty model IDs (`backend/qwythos/config.py:1497-1501, 1671-1675`)**
   - `ENABLE_IMAGE_GENERATION` defaults `False`; `ENABLE_IMAGE_EDIT` defaults `False`.
   - `IMAGE_GENERATION_MODEL` and `IMAGE_EDIT_MODEL` both default to `''`.
   - None of these variables are set in `Dockerfile`, `railway.json`, `.env.example`, or `backend/.env`.
   - Because `get_builtin_tools` (`backend/qwythos/utils/tools.py:735-750`) gates `generate_image` and `edit_image` on `image_generation.enable` / `images.edit.enable`, the tools are never offered under default configuration.
2. **Composer toggle defaults OFF and is hidden (`src/lib/constants.ts:128-131`, `src/lib/components/chat/MessageInput.svelte:672-676`)**
   - `DEFAULT_ENABLED_CHAT_FEATURES` only includes `web_search` and `code_interpreter` — `image_generation` has no default-on entry.
   - `showImageGenerationButton` is hidden unless `$config.features.enable_image_generation` is true AND every selected model reports `image_generation` capability (Venice's seed explicitly sets `image_generation: False`, `config.py:1882-1909`).
3. **Non-native models fall through a routing crack (`backend/qwythos/utils/middleware.py:2577-2587, 2664-2673`)**
   - `chat_image_generation_handler` only runs when `metadata.params.function_calling == 'legacy'`.
   - Under the default (non-legacy) setting, `middleware.py` skips `chat_image_generation_handler` assuming native function calling will inject `generate_image`, while `use_builtin_tools` is `False` for non-native models — so **neither** path runs even if `features.image_generation` is true.
4. **No OpenRouter image engine; default `openai` engine hits incompatible routes (`backend/qwythos/routers/images.py:241-248, 655-714, 1008-1085`)**
   - Qwythos consolidates credentials around a single `OPENROUTER_API_KEY` (`backend/qwythos/utils/openrouter.py`).
   - Supported engines in `routers/images.py` are only `openai`, `gemini`, `comfyui`, and `automatic1111` (and edit engines: `openai`, `gemini`, `comfyui`). There is **no `openrouter` engine**.
   - With default `IMAGE_GENERATION_ENGINE = 'openai'` and `IMAGE_EDIT_ENGINE = 'openai'`, `image_generations` POSTs to `{base_url}/images/generations` with fallback model `'dall-e-2'`, and `image_edits` POSTs multipart form data to `{base_url}/images/edits` with empty model `''`. Neither matches OpenRouter's image generation interface (`/api/v1/chat/completions` with `modalities` or `/api/v1/images`).
5. **Native OpenRouter image-output chat models are never enabled (`backend/qwythos/routers/openai.py`, `backend/qwythos/utils/middleware.py:1580-1598, 4654-4657`)**
   - `/openai/openrouter/models` drops OpenRouter's `architecture` (`input_modalities` / `output_modalities`), so capabilities are never derived from the catalog.
   - Nothing in the backend ever adds `"modalities": ["image", "text"]` to OpenRouter chat completion payloads, so image-output models never stream `delta.images`.
   - Even if `delta.images` were returned, `get_image_urls()` (`middleware.py:1593`) only uploads `data:image/png;base64` and skips JPEG/WebP data URLs.
6. **Temporary / inline `data:` attached images cannot be addressed by `edit_image` (`src/lib/components/chat/MessageInput.svelte:941-948`, `backend/qwythos/utils/middleware.py:1605-1606, 1637-1641`)**
   - In temporary chats (or any inline image attachment), images are stored as `data:` URLs. `add_file_context()` returns early when `not is_saved_chat_id(chat_id)` and explicitly filters out `data:` URLs, leaving models without an addressable URL for `edit_image(image_urls=[...])`.

---

## Verification & Open Items
- **Verified by:** direct source inspection across backend (`env.py`, `config.py`, `utils/middleware.py`, `utils/tools.py`, `tools/builtin.py`, `routers/images.py`, `routers/retrieval.py`, `retrieval/utils.py`, `retrieval/web/utils.py`, `retrieval/web/duckduckgo.py`) and frontend (`constants.ts`, `MessageInput.svelte`, `Chat.svelte`, `ChatControls.svelte`, `Artifacts.svelte`, `ContentRenderer.svelte`, `CodeBlock.svelte`, `HTMLToken.svelte`, `CodeExecutions.svelte`, `CodeExecutionModal.svelte`, `pyodide.worker.ts`, `utils/index.ts`, `scripts/prepare-pyodide.js`) plus observed Railway screenshot (`Epl Table`).
- **Not verified live:** live Railway admin DB overrides (e.g., whether any search/image settings were manually toggled in Admin UI) and live deployment state of commits `f077d13` and `37d822e`.
