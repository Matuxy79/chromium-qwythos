# Plan — make web search and image generation automatic

_Written 2026-11-30 from a read-only code trace (no app code changed). Trigger: the
"White Background Revision" chat on the Railway app, model **OpenAI: GPT-6.1 Terra**
(multimodal), where the model said "I can see the draft, but I can't access the image
file to edit it" after calling only `execute_code` and `search_knowledge_files`._

Line numbers are for the tree at this date; grep the function name if they drift.

## 1. Why it is not automatic — four independent causes

"Automatic" needs all four to hold. Today none of them fully does for images, and web
search holds only conditionally.

### A. Tools are offered only when the composer toggle was on (client-controlled)
`utils/tools.py:get_builtin_tools` (559) injects `search_web`/`fetch_url` only if
`features.get('web_search')` (724-732), and `generate_image`/`edit_image` only if
`features.get('image_generation')` (734-751). `features` is whatever the browser sent.
- Web search: the in-flight uncommitted work (`DEFAULT_ENABLED_CHAT_FEATURES`,
  `src/lib/utils/chatFeatures.ts`, see LOG 2026-11-21) now opens it **on**.
- Image generation: still `imageGenerationEnabled = false` on every chat
  (`MessageInput.svelte` Escape handler, `Chat.svelte`); it is **not** in
  `DEFAULT_ENABLED_CHAT_FEATURES`, and the toggle is hidden entirely unless
  `$config.features.enable_image_generation` is true (`MessageInput.svelte:682-684`).

### B. Image generation is switched off at the server by default
`config.py`: `ENABLE_IMAGE_GENERATION` defaults **False** (1497), `ENABLE_IMAGE_EDIT`
defaults **False** (1671), `IMAGE_GENERATION_MODEL` and `IMAGE_EDIT_MODEL` default `''`
(1501, 1675), `IMAGE_SIZE` 512x512 (1509). `Dockerfile`, `railway.json`, `.env.example`
and `docs/RAILWAY_DEPLOYMENT.md` never set any of them. `get_builtin_tools` also requires
`image_generation.enable` / `images.edit.enable` (736-751), so with defaults the model is
never handed `generate_image` or `edit_image`. This matches the transcript: it reached for
`execute_code` and `search_knowledge_files`, never an image tool. (I cannot see the live
Railway admin settings — if someone enabled these in the admin panel, B is already
fixed there and C/D below still apply.)

### C. The image engine cannot talk to the one key the app is built around
The app inherits a single OpenRouter key for chat/embeddings/images
(`utils/openrouter.py`, `.env.example`). But the `openai` image engine posts to
`{base_url}/images/generations` with fallback model `dall-e-2`
(`routers/images.py:239-242, 667`). OpenRouter's image API is `POST /api/v1/images`
(and chat-completions with `modalities`), not an OpenAI-style `/images/generations`
([OpenRouter docs](https://openrouter.ai/docs/guides/overview/multimodal/image-generation)).
I found no evidence of an alias but did not rule one out — **verify with one curl before
building** (see Step 0).

### D. An attached image has no address the model can use
`MessageInput.svelte:953` stores chat images as `{type:'image', url:'data:image/…'}`.
`add_file_context` (`utils/middleware.py:1572`) lists files for the model as
`<file url=…>` tags but **skips `data:` URLs** (1608-1612). So the multimodal model *sees*
the pixels but has no URL to pass as `edit_image(image_urls=[…])` (`tools/builtin.py:423`),
and the code-interpreter sandbox never receives the bytes either. Even with A–C fixed,
"make the background white" on an attached picture would still fail.

### Also relevant
- **Model optionality.** Native tools are optional — GPT-6.1 Terra *chooses* whether to
  search. Nothing in the prompt tells it when it should. (Search was available in the
  test — globe highlighted, native tools evidently active — it just didn't need it.)
- **Default model is non-native.** `model_supports_native_tools` returns False for any
  Venice model (`utils/tools.py:553`), and the Venice seed has `builtin_tools: False`,
  `image_generation: False` (`config.py:1882-1909`). On Venice, "automatic" web search is
  the fork's *Tool Auto Mode*: a forced pre-search on **every** message using the raw
  prompt as the query (`middleware.py:2941-3044`). No image tools exist there at all.
- **Multimodality is never derived.** `/openai/openrouter/models` drops OpenRouter's
  `architecture` block (`routers/openai.py:848-858`); no backend or frontend code reads
  `input_modalities`/`output_modalities`. Missing capability keys default to **true**, so
  Terra works by luck and a text-only model would be shown as vision-capable.
- **Seeds do not reach existing installs.** `utils/models.py:347-388` applies
  `models.default_metadata`, but the stored DB value wins and `seed_defaults` never
  overwrites an existing key (LOG 2026-11-21). Prefer deriving at read time over seeding.

## 2. The plan, in dependency order

**Step 0 — verify and configure (no code, ~30 min).**
1. `curl -X POST https://openrouter.ai/api/v1/images` with your key to confirm the route
   and learn the accepted model ids (`GET /api/v1/images/models`). Also try
   `/images/generations` once to settle C.
2. Decide the provider (see Questions). If it is OpenRouter, Step 3 is required; if it is
   OpenAI directly, set `ENABLE_IMAGE_GENERATION=true`, `ENABLE_IMAGE_EDIT=true`,
   `IMAGES_OPENAI_API_BASE_URL`, `IMAGES_OPENAI_API_KEY`, `IMAGE_GENERATION_MODEL`,
   `IMAGE_EDIT_MODEL` on Railway and Step 3 can be skipped.

**Step 1 — offer image tools by default (small, frontend + test).** Extend the other agent's
`ChatFeature` union/`FEATURE_GATES` in `src/lib/utils/chatFeatures.ts` with
`image_generation` (`configKey: enable_image_generation`, setting key `imageGeneration`)
and add it to `DEFAULT_ENABLED_CHAT_FEATURES`. Result: the toggle means "tool available",
the model decides. Add vitest cases next to the existing 12.
_Do this only after the in-progress merge is committed — it touches `Chat.svelte`._

**Step 2 — make attached images addressable (backend, the one that fixes the test).**
In `add_file_context`, for `type:'image'` data-URL files: persist the bytes through the
existing files store, then emit `<file type="image" url="/api/v1/files/{id}/content">`.
`image_edits` already resolves that URL form (`routers/images.py:976-990`). Same file id
also lets the pyodide/jupyter sandbox read it. Cap size; dedupe by hash.

**Step 3 — an `openrouter` image engine (backend), only if Step 0 says it is needed.**
New branch in `image_generations` / `image_edits` that calls OpenRouter's image route (or
chat-completions + `modalities`) with the already-resolved OpenRouter credentials; pick
the default model from `GET /api/v1/images/models`, never `dall-e-2`. Reuse
`with_openrouter_headers`. Update `/images/config` so the admin panel shows the engine.

**Step 4 — tell the model when to use the tools (backend, small).** When native tools are
injected, append a short policy to the system message (same mechanism as
`CODE_INTERPRETER_PYODIDE_PROMPT`, `middleware.py:2594-2599`): search for anything after
your knowledge cutoff or time-sensitive; call `generate_image` when asked to
draw/make/create an image; call `edit_image` (or `execute_code` for exact pixel work such
as true transparency) when an image is attached and a change is requested. Gate it on
which tools were actually injected so it never promises a missing tool.

**Step 5 — derive capabilities from the catalog (backend).** At model-list time, map
OpenRouter `architecture.input_modalities` → `vision`, `output_modalities` containing
`image` → `image_generation`, and `supported_parameters` → `tools`. Apply at read time
(not seeded) so existing installs get it. Fixes the "text-only model shown as vision"
case and stops the image toggle appearing on models that cannot use it.

**Step 6 (optional) — Venice path.** Replace "pre-search every message with the raw
prompt" with a cheap decision/query-rewrite step via the task model, so Tool Auto Mode
searches only when needed with a real query. Lowest priority.

## 3. Acceptance test (run on the Railway build, model GPT-6.1 Terra)
1. New chat, ask for something time-sensitive → a `search_web` call appears, citations render.
2. "Draw a small logo of a teal Q" → `generate_image`, picture appears in the chat.
3. Attach `logo1.jpg`, "make the background transparent" → either `edit_image` succeeds or
   `execute_code` returns a PNG with real alpha. (Generative edits often cannot emit alpha;
   expect Step 4's code-for-exact-pixels hint to matter here.)
4. Same chat on Venice → web search still works (Tool Auto Mode); no image toggle shown.
5. `python test/test_tool_auto_mode.py` and `vitest run src/lib/utils/chatFeatures.test.ts` green.

## 4. Questions only the owner can answer
- **Provider for images:** OpenRouter only, or do you have an OpenAI/other key? (Decides
  whether Step 3 is needed.)
- **Cost guard:** should image generation be offered to every user by default, or admin-only
  until a spend cap exists? Image calls cost real money and the model decides when to call.
- **Which model is the image default?** (Needs a name once Step 0 lists what is available.)

## 5. Not verified
No backend or frontend was run for this trace; findings are from reading code plus the
screenshot. Not confirmed: live Railway admin/env values for image settings, whether
OpenRouter exposes a `/images/generations` alias, and that the deployed Railway build
contains the uncommitted default-on web-search change.
