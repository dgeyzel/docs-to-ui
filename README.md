# Docs-to-UI

A single-user, local developer tool that turns an OpenAPI document or a Python codebase into a readable, navigable documentation page. You paste text or upload a file or `.zip`. The Docs app sends the source to an LLM in one direct call (through LiteLLM, so Gemini, Claude and other providers work), gets back the page's content as validated Pydantic types, and renders a styled page you can read in the app or export as a standalone HTML file. Every generation is traced end to end, and a second app, the Tuning app, evaluates and tunes the Docs app.

## Contents

- [About This Project](#about-this-project)
  - [Two apps, one database (SPEC v7)](#two-apps-one-database-spec-v7)
- [Features](#features)
  - [Generating documentation](#generating-documentation)
  - [The doc page](#the-doc-page)
  - [Export](#export)
  - [JSON API](#json-api)
  - [Feedback](#feedback)
  - [Tracing](#tracing)
  - [Models and prompts](#models-and-prompts)
  - [Evaluation and tuning (Tuning app)](#evaluation-and-tuning-tuning-app)
- [Tech Stack](#tech-stack)
- [Requirements](#requirements)
- [Installation](#installation)
- [Configuration](#configuration)
  - [docs_app/.env](#docs_appenv)
  - [Settings](#settings)
  - [The design system](#the-design-system)
  - [Models and prompt versions](#models-and-prompt-versions)
- [Building the Application](#building-the-application)
- [Running the Application](#running-the-application)
  - [Development servers](#development-servers)
  - [Stopping](#stopping)
- [Usage Guide](#usage-guide)
  - [1. Generate from pasted text](#1-generate-from-pasted-text)
  - [2. Generate from a file or a zip](#2-generate-from-a-file-or-a-zip)
  - [3. Follow progress](#3-follow-progress)
  - [4. Read the page](#4-read-the-page)
  - [5. Fix failures](#5-fix-failures)
  - [6. Give feedback](#6-give-feedback)
  - [7. Export](#7-export)
  - [8. Inspect traces](#8-inspect-traces)
  - [9. Choose trace backends and use Langfuse](#9-choose-trace-backends-and-use-langfuse)
  - [10. Curate gold sets](#10-curate-gold-sets)
  - [11. Run evals](#11-run-evals)
  - [12. Manage prompt versions](#12-manage-prompt-versions)
  - [13. Optimize a prompt with DSPy](#13-optimize-a-prompt-with-dspy)
  - [14. Switch themes](#14-switch-themes)
  - [15. Use the JSON API](#15-use-the-json-api)
- [Project Structure](#project-structure)
- [How It Works](#how-it-works)
  - [Request flow](#request-flow)
  - [The job](#the-job)
  - [Stable IDs](#stable-ids)
  - [OpenAPI handling](#openapi-handling)
  - [Python handling](#python-handling)
  - [Zip safety](#zip-safety)
  - [Tracing](#tracing-1)
  - [Untrusted text](#untrusted-text)
  - [Styles and themes](#styles-and-themes)
  - [Evaluation and tuning (Tuning app)](#evaluation-and-tuning-tuning-app-1)
- [Code Quality](#code-quality)
- [Testing](#testing)
  - [Installing test dependencies](#installing-test-dependencies)
  - [Running tests](#running-tests)
  - [Test structure](#test-structure)
- [Troubleshooting](#troubleshooting)
  - [`connection refused` or database errors](#connection-refused-or-database-errors)
  - [A generation stays at "Waiting for a worker…"](#a-generation-stays-at-waiting-for-a-worker)
  - [Generations fail with "Model provider error"](#generations-fail-with-model-provider-error)
  - [Langfuse is greyed out on the Settings page](#langfuse-is-greyed-out-on-the-settings-page)
  - [No new traces appear](#no-new-traces-appear)
  - [A trace page says "Waiting for spans…" or is missing spans](#a-trace-page-says-waiting-for-spans-or-is-missing-spans)
  - [Can't reach a production container](#cant-reach-a-production-container)
  - [Playwright can't start Chromium](#playwright-cant-start-chromium)
  - [`plain` says "No such command" or can't find the app](#plain-says-no-such-command-or-cant-find-the-app)
  - [CI fails with "stale: shared/src/d2u/ui/assets/css/tokens.css"](#ci-fails-with-stale-sharedsrcd2uuiassetscsstokenscss)
  - [Files show as changed after copying from Windows](#files-show-as-changed-after-copying-from-windows)
- [License](#license)

## About This Project

Docs-to-UI is built from two documents in this repository:

- [`SPEC.md`](SPEC.md) defines what to build: the architecture, contracts, settings and milestones.
- [`AGENTS.md`](AGENTS.md) defines how to build it: the rules every coding agent and contributor follows.

The visual design comes from an [OpenDesign](https://github.com/nexu-io/open-design) design-system package in `design/docs-to-ui/`, produced from [`DESIGN_BRIEF.md`](DESIGN_BRIEF.md). The apps consume only its `tokens.css`.

### Two apps, one database (SPEC v7)

The project is two Plain apps that share one Postgres database and a common library:

| App | Role |
| --- | --- |
| **Docs app** (`docs_app/`) | Generates and shows documentation pages. This is everything described in [Features](#features). |
| **Tuning app** (`tuning_app/`) | Evaluates and tunes the Docs app through a web UI. It has a dashboard, model management, prompt versions with promotion and rollback, gold sets, eval runs with every metric, results and run comparison, DSPy optimization runs, the Settings page (trace backends and the default judge) and the shared trace viewer. |

The shared `d2u` library (`shared/`) holds the contracts, parsers, telemetry, trace store and design system. The apps may later merge into one app with a Tuning section.

Models and prompt versions are managed in the Tuning app (see [Models and prompt versions](#models-and-prompt-versions)). Milestones, their status, and where the code deliberately differs from the spec are recorded in `SPEC.md` §18.

## Features

### Generating documentation

- Paste text, or upload a single file or a `.zip` archive (up to 1 MB)
- **OpenAPI** 3.0 and 3.1, in JSON or YAML, as one file or many files linked by relative `$ref`s
- **Python** source. Your code is never imported or run: it's checked for syntax with Python's `ast` and then read by the model (the `hybrid` and `parser` strategies extract the structure with `ast` instead). Source files are sent to the active model's provider.
- The language is detected automatically, or you can choose it
- For a zip with several OpenAPI entry files, choose one with the **Entry file** field
- Generation runs in a background job with one direct LLM call. The page shows a live stage stepper (Bundle → Generate → Merge) and, for large inputs split into parts, part progress
- Broken input (a YAML syntax error, a Python syntax error, an unsupported OpenAPI version) fails before any model call, with the file and line
- Three strategies: **`llm`** (the default: the model reads the source and writes the whole page), **`hybrid`** (a parser extracts the structure and the model writes the descriptions) and **`parser`** (no model, used as an eval baseline). The Docs app offers `hybrid` only when `PLAIN_GENERATIONS_ENABLE_HYBRID` is on
- Invalid input fails with an error that names the file and line, for example `src/acme/client.py:12`
- **Retry** and **Regenerate** start a fresh generation from the stored input
- A paged history of every generation, with its number, status and prompt version
- Cancelling a generation that is waiting or running

### The doc page

- An overview and sidebar groups written by the LLM, validated against the extracted operations
- One card per operation: method badge or signature, summary, description, parameter table, code examples, return value and source location (`acme/client.py:42`)
- Operation and parameter IDs are derived in code (`GET /pets`, `acme.Client.get`), never invented by the model, so pages from every strategy line up
- With the `hybrid` strategy, operations whose batch failed still render from the source's own descriptions, marked "Not enriched"
- Collapsible groups and cards, example tabs, copy buttons, active-section highlighting
- Light and dark themes: the app has a toggle, and exports follow the reader's system setting
- A print stylesheet that hides the sidebar and controls and wraps long code lines

### Export

- **HTML:** one self-contained file with every style and script inlined. It makes no network requests and works when opened straight from disk. It has no feedback controls, theme toggle or app links.
- **JSON:** the raw `DocPage` data behind the page.

### JSON API

- Everything the page offers, for scripts: submit a file, zip or text, poll or wait, then fetch the `DocPage` JSON or the standalone HTML
- List generations, regenerate, and send feedback
- An OpenAPI 3.1 description of the API at `/api/v1/openapi.json`
- `scripts/d2u_client.py`, a standard-library client that uploads, waits and saves the files

### Feedback

- 👍 / 👎 on the whole page or on any single operation, with an optional correction comment
- Stored in the database, and mirrored to Langfuse as a score when that backend is selected
- 👎 feedback with a correction can be imported into a Tuning app gold set as a draft example

### Tracing

- Every request, job stage and LLM call is an OpenTelemetry span. Spans from the request, the job and the LLM calls share one trace ID
- **Native backend:** spans stored in Postgres and shown in the in-app trace viewer (trace list, waterfall timeline, span details and a dedicated LLM call view with messages and token counts)
- **Langfuse backend:** spans sent over OTLP and feedback sent as scores
- Native, Langfuse, both or neither: chosen on the Tuning app's Settings page, applied to both apps within 10 seconds without a restart
- A summary strip on each generation page: LLM calls, total tokens, wall time and a **View trace** link
- Spans older than 30 days are pruned daily

### Models and prompts

- A shared registry of models (any LiteLLM model string, with its call parameters and the name of the environment variable holding its key) and prompt versions (instructions plus few-shot examples)
- The Docs app always uses the active model and the active prompt version for the input's language; both are chosen in the Tuning app, and the generation page records which were used, with tokens and cost
- Seeded defaults: Gemini 3.8 Flash as the generation model, Claude Sonnet 5.6 as the default judge, and a `baseline` prompt for each language and strategy

### Evaluation and tuning (Tuning app)

- **Models:** add and edit registry models, offered only the call parameters LiteLLM supports for each; Test connection; activate one for the Docs app
- **Prompt versions:** drafts, a diff between versions, promotion with the eval scores that justify it, one-click rollback, JSON import and export
- **Gold sets:** examples read exactly as the Docs app reads input, seeded from the parser or a model, or imported from generations, feedback or JSON; a form editor for the expected page; review, approval and train/dev/test splits
- **Eval runs:** every approved example of a split generated through the Docs app's own code, judged by a second model and scored on faithfulness, component accuracy, coverage, example validity and prose quality, with confidence intervals, per-example diffs and run comparison
- **Optimization:** DSPy (BootstrapFewShot, BootstrapFewShotWithRandomSearch, MIPROv2 or COPRO) searches for better instructions and examples; the result is a candidate prompt version, scored on the dev split before you promote it
- **Dashboard and settings:** the active choices, the latest scores per language, recent runs, trace backends and the default judge

## Tech Stack

- **Web framework:** [Plain](https://plainframework.com/) (a Django fork) with Jinja2 templates, `plain.elements` components and `plain.htmx`
- **Database and jobs:** Postgres through `plain.postgres`, with `plain.jobs` for background work
- **LLM:** [LiteLLM](https://docs.litellm.ai/) for every call, with Pydantic models as structured-output schemas; [DSPy](https://dspy.ai/) only in the Tuning app
- **Data models:** Pydantic v2 for every structure that crosses a boundary
- **Parsing:** PyYAML (`safe_load` semantics) for OpenAPI, Python's `ast` for Python, `zipfile` in memory for archives
- **Rendering:** markdown-it-py with output sanitized by nh3
- **Styling and scripts:** plain CSS with design-system custom properties (no Tailwind) and vanilla JavaScript
- **Observability:** OpenTelemetry SDK, `openinference-instrumentation-litellm` (both apps) and `-dspy` (Tuning app), a raw-psycopg span exporter, and the Langfuse SDK and OTLP exporter
- **Tooling:** a uv workspace, ruff and ty (through `plain code`), pytest, Playwright, Docker, GitHub Actions

## Requirements

- Linux or WSL (Ubuntu). Native Windows is not supported; see `AGENTS.md` §0.
- Python 3.14 (uv installs it for you)
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- Docker with Docker Compose, for Postgres. On Windows, use Docker Desktop with the WSL2 backend.
- A [Gemini API key](https://aistudio.google.com/apikey) for the seeded generation model, and an [Anthropic API key](https://console.anthropic.com/) for the seeded judge (used by eval and optimization runs). Without keys you can still try the app with the fake model (see [Configuration](#configuration)).

The repository must live on the Linux filesystem (a path under `/home/`), not on a Windows drive such as `/mnt/c/`.

## Installation

Clone the repository:

```bash
git clone https://github.com/dgeyzel/docs-to-ui.git
cd docs-to-ui
```

Run the install script. It copies each app's `.env.example` to `.env` (in `docs_app/` and `tuning_app/`) if you don't have one, and installs every workspace member with `uv sync --all-packages`:

```bash
./scripts/install
```

Start Postgres and create the schema. Both apps share the database; the Tuning app installs every shared package plus its own tables, so syncing from it creates everything:

```bash
docker compose up -d --wait
uv run --directory tuning_app plain postgres sync
```

Put your provider keys in both `docs_app/.env` and `tuning_app/.env` (the Tuning app runs evals, optimization and Test connection):

```bash
GEMINI_API_KEY=your-gemini-api-key
```

## Configuration

Settings are read from `PLAIN_`-prefixed environment variables. Each app has its own files in its directory: `plain dev` loads that app's `.env`, and its test suite loads the committed `.env.test` first, then `.env`. `.env` files are never committed; each `.env.example` lists every variable that app reads.

### docs_app/.env

```bash
PLAIN_DEBUG=true
PLAIN_SECRET_KEY=dev_secret_key
DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5432/docs_to_ui
GEMINI_API_KEY=your-gemini-api-key
```

To try the apps without a provider key, set this in both `.env` files, then on the Tuning app's **Models** page add a model with the LiteLLM model string `fake` and activate it. It answers from fixtures written for the test inputs (such as `tests/fixtures/openapi/petstore-3.0.yaml`), so other inputs fail with a validation error:

```bash
PLAIN_GENERATIONS_FAKE_RESPONSES=tests/fixtures/llm/fake.json
```

### Settings

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | required | Postgres connection. The default matches `docker-compose.yml`. |
| `PLAIN_SECRET_KEY` | required | Plain's secret key. Use any long random string locally. |
| `PLAIN_DEBUG` | `false` | `true` for development: serves assets from source. |
| `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, … | — | Provider keys, read by LiteLLM. Each registered model names the variable holding its key; the seeded models use these two. |
| `PLAIN_GENERATIONS_MAX_INPUT_BYTES` | `1048576` | Largest upload or paste (1 MB). |
| `PLAIN_GENERATIONS_TIMEOUT_S` | `900` | Soft time limit, checked between LLM calls. |
| `PLAIN_GENERATIONS_MAX_CONCURRENCY` | `4` | Parallel calls when an input is split, or for `hybrid` batches. |
| `PLAIN_GENERATIONS_ENABLE_HYBRID` | `false` | Offer the `hybrid` strategy in the Docs app's form. |
| `PLAIN_GENERATIONS_FAKE_RESPONSES` | `""` | Fixture file for the fake model (tests), relative to the repository root. |
| `PLAIN_API_MAX_WAIT_S` | `60` | Longest a JSON API request may wait for a generation to finish. |
| `PLAIN_SOURCES_ENABLED_ADAPTERS` | `["openapi","python"]` | Enabled language adapters. |
| `PLAIN_SOURCES_ZIP_MAX_UNCOMPRESSED_BYTES` | `52428800` | Total bytes a zip may expand to (50 MB). |
| `PLAIN_SOURCES_ZIP_MAX_FILE_BYTES` | `5242880` | Largest file inside a zip (5 MB). |
| `PLAIN_SOURCES_ZIP_MAX_ENTRIES` | `5000` | Most entries a zip may have. |
| `PLAIN_TELEMETRY_SERVICE_NAME` | `docs-to-ui` | Service name on traces. |
| `PLAIN_TELEMETRY_NATIVE_MAX_ATTRIBUTE_BYTES` | `262144` | Longer span attributes are truncated. |
| `PLAIN_TELEMETRY_SETTINGS_TTL_S` | `10` | How long each process caches the trace backends chosen in the Tuning app. |
| `PLAIN_TELEMETRY_EXPORT_ENABLED` | `true` | `false` attaches no trace backend at all, whatever is chosen. The test suites and the image build turn it off. |
| `PLAIN_TRACES_RETENTION_DAYS` | `30` | Native spans older than this are pruned daily. |
| `PLAIN_GOLDSETS_MAX_IMPORT_BYTES` | `10485760` | Largest gold-set JSON file the Tuning app imports (10 MB). |
| `PLAIN_TUNING_MAX_EVAL_CONCURRENCY` | `4` | Most examples an eval run evaluates at once. |
| `LANGFUSE_BASE_URL`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_PROJECT_ID` | — | Needed before Langfuse can be chosen. Set them in both apps' `.env` files. |

Which trace backends receive spans (native, Langfuse, both or none) isn't an environment variable: it is chosen on the Tuning app's **Settings** page and applies to both apps within `PLAIN_TELEMETRY_SETTINGS_TTL_S` seconds, with no restart.

### The design system

`design/docs-to-ui/` is the OpenDesign package, copied into the repository by hand. Nothing in the apps edits it. `shared/src/d2u/ui/assets/css/tokens.css` is a generated copy of its `tokens.css`, served to both apps. After the design package changes, validate it and refresh the copy:

```bash
uv run python scripts/sync_design.py
```

The script checks the manifest and all 87 required tokens (light values plus both dark-theme blocks), and rejects `url()` values that point to the network. CI runs it with `--check` and fails if the copy is stale.

### Models and prompt versions

Models, prompt versions and the active choices live in the shared database (the `d2u.registry` package) rather than in settings. Models are managed on the Tuning app's **Models** page and prompt versions on its **Prompts** page. The seeded defaults:

| Seeded entry | Value |
| --- | --- |
| Active generation model | `Gemini 3.8 Flash` (`gemini/gemini-3.8-flash`, key in `GEMINI_API_KEY`, `reasoning_effort: medium`) |
| Default judge | `Claude Sonnet 5.6` (`anthropic/claude-sonnet-5-6`, key in `ANTHROPIC_API_KEY`) |
| Active prompts | `baseline` for OpenAPI and Python, for both the `llm` and `hybrid` strategies, from `shared/src/d2u/prompts/` |

On the **Models** page (`https://localhost:8444/tuning/models`) you can add and edit models, run **Test connection** (a minimal structured-output call, run by the Tuning app's worker, showing latency or the error) and **Activate for the Docs app**. The form offers only the call parameters LiteLLM reports as supported for the model string. The default judge is chosen on the **Settings** page among models enabled for judging.

A model's parameters are passed to LiteLLM as given, except that Gemini 3 models never receive `temperature`, `top_p` or `top_k`, and keys the client sets itself (such as `api_key`) are refused. API keys are never stored; a model only names the environment variable that holds its key.

## Building the Application

With `PLAIN_DEBUG=true` there is no build step: assets are served straight from `shared/src/d2u/ui/assets/`.

The `Dockerfile` has four stages:

| Stage | Contents |
| --- | --- |
| `base` | The workspace and every member's runtime dependencies |
| `test` | Dev dependencies and headless Chromium; runs the full suite |
| `docs` | The Docs app alone, with only its own dependencies (the build fails if DSPy is importable) and compiled assets |
| `tuning` | The Tuning app, with its own dependencies (DSPy, and optuna for MIPROv2) and compiled assets |

```bash
docker build --target docs -t docs-to-ui:docs .
docker build --target tuning -t docs-to-ui:tuning .
```

Each image runs its app's web server by default and its job worker with `plain jobs worker --queue docs` or `--queue tuning`, so a full deployment is four containers sharing one Postgres.

Create or update the schema first, from the Tuning image (it installs every table). Tracing is off for this one-off command because the trace-backend lookup would run before its table exists:

```bash
docker run --rm --add-host=host.docker.internal:host-gateway \
  -e DATABASE_URL=postgresql://postgres:postgres@host.docker.internal:5432/docs_to_ui \
  -e PLAIN_SECRET_KEY=change-me -e PLAIN_TELEMETRY_EXPORT_ENABLED=false \
  docs-to-ui:tuning plain postgres sync
```

Then start the web servers with their ports published on your machine's loopback only, so nothing outside your machine can reach them. Inside a container the server listens on all interfaces, which is the only way Docker can forward to it; this is the one approved exception to the project's `127.0.0.1` rule (`AGENTS.md` §0). Always publish with `127.0.0.1:`, never plain `-p 8000:8000`:

```bash
env="--add-host=host.docker.internal:host-gateway \
  -e DATABASE_URL=postgresql://postgres:postgres@host.docker.internal:5432/docs_to_ui \
  -e PLAIN_SECRET_KEY=change-me -e PLAIN_HTTPS_REDIRECT_ENABLED=false \
  -e GEMINI_API_KEY=your-gemini-api-key -e ANTHROPIC_API_KEY=your-anthropic-api-key"

docker run -d --name docs-to-ui-docs-web -p 127.0.0.1:8000:8000 $env docs-to-ui:docs
docker run -d --name docs-to-ui-tuning-web -p 127.0.0.1:8001:8000 $env docs-to-ui:tuning
docker run -d --name docs-to-ui-docs-worker $env docs-to-ui:docs plain jobs worker --queue docs
docker run -d --name docs-to-ui-tuning-worker $env docs-to-ui:tuning plain jobs worker --queue tuning
```

The Docs app is then at `http://127.0.0.1:8000` and the Tuning app at `http://127.0.0.1:8001/tuning`. Workers publish no port. Pass the same variables to every container: provider keys, and the `LANGFUSE_*` variables if you use Langfuse. `host.docker.internal` reaches the Postgres from `docker-compose.yml`; `--add-host=host.docker.internal:host-gateway` makes that work on Linux without Docker Desktop too. `PLAIN_HTTPS_REDIRECT_ENABLED=false` is needed because the servers speak plain HTTP.

CI builds both images and runs this same setup against a Postgres service: it checks that both apps serve their pages, that the Docs worker processes a generation from its queue, and that every port is published on the loopback only.

## Running the Application

### Development servers

Run each app in its own terminal:

```bash
uv run --directory docs_app plain dev --hostname localhost --port 8443
uv run --directory tuning_app plain dev --hostname localhost --port 8444
```

Each command loads that app's `.env`, runs preflight checks and starts its web server with auto-reload, plus that app's background job worker (configured in `[tool.plain.dev.run]` in each `pyproject.toml`). The two apps share the job tables, so each worker serves only its own queue: `docs` for the Docs app, `tuning` for the Tuning app. Open the Docs app at `https://localhost:8443` and the Tuning app at `https://localhost:8444/tuning`; on Windows, WSL forwards localhost automatically. `--hostname localhost` avoids `plain dev` editing `/etc/hosts`, which needs `sudo`.

The workers are required: without the Docs app's, generations stay in "Waiting for a worker…"; without the Tuning app's, Test connection never finishes.

### Stopping

Press `Ctrl+C`. Postgres keeps running in Docker; stop it with:

```bash
docker compose down
```

Your data lives in the `postgres-data` Docker volume and survives restarts.

## Usage Guide

### 1. Generate from pasted text

Open the home page, select the **Paste** tab, paste an OpenAPI document or Python code, and click **Generate documentation**. Leave **Language** on **Auto-detect**, or choose one.

### 2. Generate from a file or a zip

Select **Upload file** and choose a `.yaml`, `.yml`, `.json` or `.py` file, or a `.zip` of a project (for example a GitHub "Download ZIP"). A single top-level folder is stripped automatically. For a Python package, tests, virtualenvs, `build/` and `dist/` are skipped. If the zip contains several OpenAPI documents, type the one to use in **Entry file**, for example `api/openapi.yaml`.

### 3. Follow progress

The generation page shows the stage stepper and, for a large input split into parts, "Generated N of M parts". It refreshes itself every two seconds and switches to the finished page when the job is done.

### 4. Read the page

The top card shows the status, strategy, model, prompt version, tokens and cost, **Files read (N included, M skipped)** (expand it to see every file and why any were skipped) and the trace summary strip. Below it is the doc page. Use the sidebar to jump to an operation, click a group name to collapse it, and click an operation's header to collapse its card.

### 5. Fix failures

If generation fails, the page shows the error type and, for input errors, the file and line. Fix your input and generate again, or click **Retry** to rerun the same input (useful after a provider error or timeout). **Regenerate** on a finished page reruns it with the current active model and prompt version.

### 6. Give feedback

At the end of every operation card, and at the end of the page, answer **Was this helpful?** with **Yes** or **No**. To add a correction, open **Add a correction**, type it, then click **Yes** or **No**. Your latest answer is shown on the page.

### 7. Export

Click **Export HTML** to download a standalone page you can open from disk, email or host anywhere. Click **Export JSON** to download the page's data.

### 8. Inspect traces

Click **View trace** on a generation, or **Traces** in the header for the list, filterable by generation and status. The waterfall shows every span, colored by type (request, job, stage, LLM, database), with errors labeled. Click a span to see its attributes and events; LLM spans also show the model, the messages and token counts. Spans arrive in batches every few seconds, so reload to see the newest ones.

### 9. Choose trace backends and use Langfuse

Open the Tuning app's **Settings** page (`https://localhost:8444/tuning/settings`) and tick **Native**, **Langfuse**, both or neither, then click **Save settings**. Both apps, web servers and workers alike, use the new choice within 10 seconds; nothing needs a restart. The Docs app shows the current choice, read-only, on its generation form and trace list.

Langfuse stays greyed out until its four `LANGFUSE_*` variables are set; the page names the missing ones. Set them in both `docs_app/.env` and `tuning_app/.env` and restart both apps once. With Langfuse chosen, traces appear in your Langfuse project, feedback appears as `user_feedback` scores, and **View trace** links to the first chosen backend with a viewer (native, if chosen). The in-app trace list shows native traces only.

### 10. Curate gold sets

A gold set is a named collection of examples for one language: an input, exactly as the Docs app would read it, and the reference page it should produce. Only approved examples are used by eval runs.

1. Open **Gold sets** in the Tuning app. Create a set, import a gold-set JSON file, or click **Load starter examples** for a draft set per language built from the shipped inputs.
2. In a set, click **Add example**, paste or upload source (a file or a `.zip`, up to 1 MB), and choose how to fill the expected page: start empty, seed from the parser, or seed from a model (the `llm` strategy with the active prompt, run by the Tuning app's worker; the page reloads when it's done).
3. Edit the expected page in the form editor: operations, parameters (name, location, type, required, default, description), summaries, descriptions and code examples. **Add** and **Remove** buttons change rows without saving; **Save expected page** validates everything. Operation and parameter IDs are derived from the method and path, or the qualified name, never typed in.
4. Set the split (train, dev or test) and reviewer notes, then **Approve**. Every change is kept in the example's history. On the set page, select examples and use **Assign split** to move many at once.
5. **Import a Docs app generation** copies a finished generation's input and page as a draft example. Only successful generations in the set's language are listed, up to the 20 newest. One flagged as missing operations or parameters needs its expected page fixed before you approve it.
6. **Import from feedback** lists 👎 feedback with a correction on finished generations in the set's language. Importing one creates a draft from the generation's input and page, with the correction (and the operation it was about) as the example's notes, so you can apply it in the editor before approving.

The set page shows a content hash of its approved examples; eval runs record it, so results can be tied to the exact examples they were measured on.

**A ready-made Python gold set.** `scripts/build_python_gold_set.py` builds a 100-example set to import:

```bash
uv run python scripts/build_python_gold_set.py   # writes gold-data/python-gold-set.json
```

- 65 examples are single modules or small packages from permissively licensed GitHub projects, each pinned to a release commit.
- 15 are perturbed copies of well-known modules (requests, click, Jinja, Werkzeug) with their public names and some defaults changed, so a model that answers from memory instead of the source loses faithfulness points.
- 20 are synthetic inputs in `scripts/gold_sources/python/synthetic/`, each aimed at one Python feature (untyped code, docstring styles, overloads, async, re-exports, src layout and so on).

Every input goes through the Docs app's intake, so it's stored exactly as an upload would be. Pages are seeded from the parser, and splits are assigned per project (60 train, 20 dev, 20 test). Each example's notes record its source, commit and license, plus any renames. The first run downloads about 22 MB of tarballs into `.plain/gold-sources/`; later runs reuse them. The output is gitignored, because the script rebuilds it.

Import the file on **Gold sets** as **Python gold v1**. Every example is a draft: the structure is exact, but review the prose before approving. To change the set, edit `SLICES` in the script or add a folder of synthetic inputs, then rerun it.

### 11. Run evals

1. Open **Evals** and click **New eval run**. Choose a gold set and split, a strategy (`llm`, `hybrid`, or `parser` as the no-model baseline), the generation model, a prompt version (empty means the active one), the judge and how many examples run at once. The form preselects the Docs app's model and the default judge, and warns when the judge is also the model being evaluated.
2. The Tuning app's worker generates every approved example of the split through the same code as the Docs app, asks the judge to grade each page, and scores it. The run page shows progress, then the summary: the total and every metric with a 95% confidence interval, component accuracy by component, tokens, generation and judge cost, and each example's scores and errors. **Traces** opens the trace list filtered to the run.
3. A failing example scores zero and shows its error; the run carries on. A failing judge call leaves faithfulness's judge half and prose quality at zero.

4. Click an example on the run page for its detail: the expected and generated pages side by side, operation by operation, with missing and invented operations and parameters and wrong fields highlighted, the judge's claims (unsupported ones marked) and prose rating, and links to the gold example and the run's trace.
5. To compare runs, tick two or more finished runs on the same gold set on the **Evals** page and click **Compare selected**. The oldest run is the baseline: every metric and component is shown for each run with its change from the baseline, and every example with its totals and whether it got better, worse or stayed the same. Comparing an `llm` run with a `parser` run shows what the model adds to the structural baseline. The page warns when the runs used different gold-set contents, splits or metric versions.

The **Metrics** page defines each metric and edits the weights; saving creates a new metric version, which new runs record. The **Dashboard** shows the Docs app's model, the default judge, the active prompts, the latest scores per language and recent runs.

### 12. Manage prompt versions

The Docs app always uses the active prompt version for the input's language and strategy, and shows the active ones on its generation form. On the Tuning app's **Prompts** page:

1. **New draft** copies any version under a new label (for example `v2`); **Import** reads a version JSON file, the format of **Download JSON** on a version's page. Both create drafts.
2. On a draft's page, edit the instructions (the system prompt) and the few-shot examples (JSON, validated on save). Active and candidate versions are read-only; copy them to change them. **Compare with** shows a line diff of the instructions and examples against another version.
3. **Promote** makes a version active; the previous active version becomes a candidate. Optionally choose one of the version's eval runs, and its dev-set means are copied onto the version as the scores that justified promotion. The Docs app uses the new version from its next generation.
4. **Roll back to …** on the Prompts page restores the version the latest promotion replaced, in one click. Every promotion and rollback is kept in the version's promotion history.

### 13. Optimize a prompt with DSPy

1. On **Optimization**, click **New optimization run**. Choose the base prompt version (an `llm` version), a gold set of the same language with approved train and dev examples, the task model, the judge and an optimizer: BootstrapFewShot, BootstrapFewShotWithRandomSearch, MIPROv2 or COPRO, each with its parameters (defaults from SPEC §9.4).
2. The Tuning app's worker wraps the base prompt's instructions and examples in a DSPy program and runs the optimizer on the train split. Its objective is the eval metric itself: each trial's page goes through the Docs app's conversion, the judge and the same scoring as eval runs.
3. The best program's instructions and demos become a candidate version (`opt-<run>`, source `optimization:<run>`), and an eval run of it on the dev split starts automatically, through the production path. The run page shows the stage, the optimizer's trial log, a diff against the base version and the eval's scores.
4. When the eval has finished, **Promote** makes the candidate active, with the dev-set scores as its evidence. It can be rolled back like any promotion.

MIPROv2 needs optuna, which isn't installed by default: `uv sync --all-packages --group optimize`. COPRO varies the temperature, so it's refused for models that don't accept one (such as Gemini 3). Every trial calls the task and judge models, so runs with real models cost money.

### 14. Switch themes

Click **Toggle theme** in the header. The choice is remembered in your browser. Exported pages follow the reader's system setting.

### 15. Use the JSON API

The Docs app serves a JSON API under `/api/v1/` (SPEC §12.1). Like the rest of the app it listens on `127.0.0.1` only and has no authentication. Generation is asynchronous: a submission answers `202` at once, and you poll, or pass `wait=<seconds>` (capped by `PLAIN_API_MAX_WAIT_S`) to block until the page is ready. The examples use `-k` because the dev server's certificate is local; drop it if you trust mkcert's CA.

```bash
# Upload a file (or a zip, adding -F entry=api/openapi.yaml if it holds several specs)
curl -k -F file=@tests/fixtures/openapi/petstore-3.0.yaml https://localhost:8443/api/v1/generations

# Or send pasted text as JSON
curl -k -H 'Content-Type: application/json' -d '{"text": "openapi: 3.0.0 ..."}' \
  https://localhost:8443/api/v1/generations

# Wait up to 60 s for the page and save it (409 not_ready if it isn't done, 422 if it failed)
curl -k "https://localhost:8443/api/v1/generations/<id>/page?wait=60" -o page.json
curl -k https://localhost:8443/api/v1/generations/<id>/page.html -o page.html
```

| Method and path | Does |
| --- | --- |
| `POST /api/v1/generations` | Start a generation (multipart `file` or `text`, plus `language`, `entry`, `strategy`; or JSON `text`) |
| `GET /api/v1/generations?status=&limit=` | List generations, newest first |
| `GET /api/v1/generations/<id>?wait=` | Status, input metadata, usage, error and links |
| `GET /api/v1/generations/<id>/page?wait=` | The `DocPage` JSON (the same as **Export JSON**) |
| `GET /api/v1/generations/<id>/page.html` | The standalone HTML (the same as **Export HTML**) |
| `POST /api/v1/generations/<id>/regenerate` | Rerun the same input |
| `POST /api/v1/generations/<id>/feedback` | JSON `{"operation_id": "GET /pets", "score": 1, "comment": ""}`; omit `operation_id` for the whole page |
| `GET /api/v1/openapi.json` | The OpenAPI description of all of this |

Errors share one shape: `{"error": {"code": ..., "message": ..., "fields": ..., "generation": ...}}`.

The client script does the upload, the waiting and the saving in one step:

```bash
uv run python scripts/d2u_client.py generate tests/fixtures/openapi/petstore-3.0.yaml \
  --out page.json --html page.html --insecure
```

It exits `0` when the files are written, `1` when the input is refused or the generation fails (printing the error and its file and line), and `3` on timeout. `--base-url` points it at another server; `--ca-file` trusts a CA instead of `--insecure`.

## Project Structure

```
docs-to-ui/
├── pyproject.toml               uv workspace root: members and shared dev tooling
├── shared/                      The d2u library (workspace member)
│   └── src/d2u/
│       ├── schemas/             Pydantic contracts: ApiSurface, Operation, DocPage, gold inputs, ...
│       ├── generation/          Plain-free: LiteLLM client, prompts, splitting, ID derivation,
│       │                        strategies (llm, hybrid, parser), batching and merging,
│       │                        running a strategy on a bundle (evals, seeding), parameter offers
│       ├── prompts/             Baseline prompt files per language and strategy, overview prompt
│       ├── registry/            Plain package: ModelConfig, PromptVersion, RuntimeSettings, seeds
│       ├── sources/             Bundles, input intake, the safe zip reader, adapters, registry
│       ├── generations/         Plain package: Generation and Feedback, input and fake-model helpers
│       ├── telemetry/           Plain package: tracer provider, backends, routing processor, api,
│       │                        MirrorFeedbackJob
│       ├── traces/              Plain package: TraceSpan, exporter, viewer, PruneTracesJob
│       └── ui/                  Plain package: tokens, component CSS, JS, shared elements
├── docs_app/                    The Docs app (Plain project "docs")
│   ├── pyproject.toml           Dependencies, dev worker, test paths
│   ├── .env.example, .env.test
│   └── app/
│       ├── settings.py, urls.py
│       ├── templates/           App shell and app-specific elements
│       ├── generate/            Form, pipeline, GenerateDocJob, views, export, presentation
│       └── api/                 JSON API under /api/v1/, its OpenAPI description
├── tuning_app/                  The Tuning app (Plain project "tuning")
│   ├── pyproject.toml           Dependencies (DSPy), optional optimize group, test paths
│   ├── .env.example, .env.test
│   ├── app/
│   │   ├── settings.py, urls.py Every route under /tuning/
│   │   ├── templates/           App shell
│   │   ├── dashboard/           Active choices, latest scores per language, recent runs
│   │   ├── models_ui/           Model registry: list, add, edit, Test connection, activate
│   │   ├── prompts/             Prompt versions: drafts, import and export, diff, promote, roll back
│   │   ├── goldsets/            Gold sets: examples, form editor, seeding, imports, starter inputs
│   │   ├── optimization/        DSPy program, optimizers, objective and LM (Plain-free), runs,
│   │   │                        OptimizationRunJob, DSPy tracing
│   │   ├── evals/               Eval runs, metrics, diffs and comparison (Plain-free), metric
│   │   │                        versions, results and comparison pages, EvalRunJob
│   │   └── settings_ui/         Settings page: trace backends, default judge
├── design/docs-to-ui/           OpenDesign package: manifest, DESIGN.md, tokens, reference mockups
├── scripts/
│   ├── install                  First-time setup
│   ├── sync_design.py           Validates the design package and copies its tokens
│   ├── d2u_client.py            Standard-library client for the Docs app's JSON API
│   ├── build_python_gold_set.py Builds the 100-example Python gold set to import
│   └── gold_sources/            Synthetic inputs for that gold set
├── tests/
│   ├── fixtures/                OpenAPI and Python inputs, fake-model responses, adapter contracts
│   ├── shared/                  Mirrors d2u (run by the Docs app's test suite)
│   ├── docs_app/                Docs app unit and integration tests
│   ├── tuning_app/              Tuning app and pipeline tests
│   └── e2e/                     Playwright journeys: docs/ (Docs app), tuning/ (Tuning app, cross-app)
├── .github/workflows/           ci.yml (every push)
├── Dockerfile                   base, test, docs and tuning stages
├── docker-compose.yml           Postgres for development
├── docker-compose.test.yml      The containerized suite
├── SPEC.md, AGENTS.md           What to build, and how
├── DESIGN_BRIEF.md              Input for OpenDesign
├── UAT_PLAN.md                  User acceptance test plan
└── LICENSE.md                   BSD 2-Clause License
```

## How It Works

### Request flow

The form posts to `/generations`. The view stores the raw input bytes on a new `Generation`, records the request's trace context, queues `GenerateDocJob` and redirects to `/generations/<id>`. That page polls `/generations/<id>/status` over HTMX every two seconds. When the job finishes, the status endpoint answers with `HX-Redirect` and the finished page loads; on failure it returns the error with **Retry** and HTTP 286, which stops polling.

### The job

`GenerateDocJob` first claims the generation with a single `pending → running` update, so running it twice never processes anything twice. It records the active model at that moment. Then:

1. **Bundle.** The input becomes a `SourceBundle`. A zip is read in memory (see below) and filtered to the chosen language's files; the manifest of included and skipped files is saved.
2. **Detect.** Each adapter scores the bundle, and the highest score wins unless you chose a language.
3. **Check.** For the `llm` strategy, the input is parsed to check its syntax, so broken input fails with its file and line before any model call. The parser also lists the operations the page must have.
4. **Generate.** The active prompt version is rendered into messages (instructions, few-shot examples, then the files, naming the OpenAPI entry file) and sent to the active model with `GeneratedPage` as the structured-output schema. An answer that doesn't validate, or that leaves out operations the parser found, is retried once with the problem; a second bad answer fails the generation with `validation_error`. An input too large for the model is split into parts, keeping directories together; parts run in parallel and one more call writes the overview.
5. **Merge.** IDs are derived in code, source locations that don't exist in the input are dropped, and the `DocPage` is stored with the tokens, cost and latency.

The `hybrid` strategy instead extracts the structure with a parser, sends batches of operations for descriptions (a failed batch shows its operations "Not enriched" unless more than 10% fail), and writes the overview. The `parser` strategy calls no model. The soft time limit is checked between calls. A worker that dies mid-job marks the generation `worker_lost`, and an unexpected error `internal_error`.

### Stable IDs

Every operation and parameter gets an ID derived only from the input: `GET /pets` and `GET /pets#limit` for HTTP, and `acme.Client.get` and `acme.Client.get#timeout` for Python. LLM output is matched back to the source by these IDs.

### OpenAPI handling

Documents are parsed with a safe YAML loader that keeps node positions, so every error and operation has a line number. Internal `$ref`s and relative file refs are followed within the bundle only. Remote refs, absolute paths and refs that climb above the bundle root are rejected, and nothing is ever fetched. Cycles are caught, and walking a document is protected against YAML alias bombs. JSON is read with the same loader; in valid JSON, emoji and other characters written as `\uXXXX` surrogate-pair escapes (the default output of `json.dumps`) are decoded first, because PyYAML rejects them, and invalid JSON with such escapes is reported at the line where the JSON breaks.

### Python handling

The package root is a `src/` layout if present, otherwise the parent of the shallowest folders containing `__init__.py`; folders without one are namespace packages. Public functions, classes and methods are documented with their signatures, annotations, defaults and docstrings. `__all__` is respected, and names starting with `_` are skipped. A name a package re-exports and lists in `__all__` is documented once, under its public path (`acme.Client`), with its source location still at the definition.

### Zip safety

Archives are read with `zipfile` from the stored bytes and never extracted to disk. Bytes are counted while reading rather than trusted from headers, and exceeding the total, per-file or entry limit fails the generation, which stops zip bombs. Absolute paths, `..` segments, drive letters and symlinks reject the archive. Nested archives, binary files, encrypted entries and files that aren't UTF-8 are skipped and listed in the manifest with the reason.

### Tracing

All instrumentation is OpenTelemetry: Plain's request, database and job spans, OpenInference spans for every LiteLLM call, and the job's own stage spans. At startup `d2u.telemetry` attaches to an existing tracer provider or installs one, adds a baggage processor that copies `docs.generation_id`, `docs.model` and `docs.prompt_version` onto every span, and attaches a processor for every backend it could use: native always, Langfuse when its variables are set. A routing processor in front of them forwards each finished span only to the backends chosen on the Tuning app's Settings page. It reads that choice from `RuntimeSettings` with its own short-lived psycopg connection (outside Plain's query instrumentation and any request transaction) and caches it for `PLAIN_TELEMETRY_SETTINGS_TTL_S` seconds; if the database can't be read, it keeps the last choice and tries again after the TTL. The job starts its root span as a child of the stored request context, so request, job and LLM spans share one trace ID; an integration test enforces this. The native exporter writes batches with its own psycopg connection in one parameterized statement, truncates long attributes and never raises. Only `d2u.telemetry` knows which backends exist.

### Untrusted text

Everything taken from the input and everything the LLM writes is treated as untrusted. Plain text is escaped by the templates. Markdown is rendered with raw HTML disabled and then cleaned with nh3: only a small set of tags is allowed, links may only use `http`, `https` or `mailto`, and images are removed so an exported page can never make a network request. Example code is displayed, never run.

### Styles and themes

Component CSS uses only `var(--…)` tokens from `tokens.css`, with no raw colors and no theme-specific rules; a unit test enforces both. Light values live in `:root`. Dark values override the same tokens under `[data-theme="dark"]`, and under `prefers-color-scheme: dark` when no theme is forced.

### Evaluation and tuning (Tuning app)

Evals always run the production code path (`d2u.generation`): each example goes through the same strategy functions as a Docs app generation, including the syntax check and ID derivation, and every score comes from that output (SPEC D13). Judges are ordinary registry models called through the same LiteLLM client, with a Pydantic verdict (per-claim faithfulness and a 1–5 prose rating). The metric code in `tuning_app/app/evals/metrics/` is Plain-free:

- **Faithfulness** = 0.5 × deterministic (share of generated operations, parameters and types found in the gold page or the parser's surface) + 0.5 × judge (share of supported claims).
- **Component accuracy**: operation F1 by derived ID, then parameter names, locations, types, required flags, defaults, returns, signatures and groups of matched operations, as a weighted mean.
- **Coverage**, **example validity** and **prose quality** as in SPEC §9.5. An output that fails, doesn't validate or leaves out operations (`llm` strategy) scores 0 on everything.

Examples run in worker threads that do no database work; the job's thread stores each result. Every span of a run carries `docs.eval_run_id`, which the native store indexes and the trace list filters on. DSPy only searches for better prompts: an optimization run wraps a prompt version in one `dspy.Predict` whose signature mirrors the Docs app's call (formatted files in, `GeneratedPage` out), and exports the best program's instructions and demos as a plain prompt version. Real models reach DSPy as `dspy.LM` with the registry's settings (keys are still resolved only by `d2u.generation`); the fake model becomes a `DummyLM` answering from the same fixtures. `openinference-instrumentation-dspy` traces DSPy's modules in the Tuning app only.

## Code Quality

Both apps' packages are named `app`, so checks run in three parts: the root run covers the shared library, scripts, the shared and E2E tests and all CSS/JS, and each app is checked from its own directory.

Auto-fix lint and formatting:

```bash
uv run plain-code fix
uv run --directory docs_app plain fix --skip-oxc . ../tests/docs_app
uv run --directory tuning_app plain fix --skip-oxc . ../tests/tuning_app
```

Check lint, formatting, types and annotation coverage without changing files: run the same three commands with `check` (`plain-code check`, `plain code check`) in place of `fix`.

Run Plain's preflight checks:

```bash
uv run --directory docs_app plain preflight
uv run --directory tuning_app plain preflight
```

The design package, the generated `tokens.css`, the Markdown docs and test fixtures are excluded from formatting (see `[tool.plain.code]` in each `pyproject.toml` and `.prettierignore`).

## Testing

### Installing test dependencies

The unit and integration tests need only `uv sync --all-packages` and a running Postgres. The end-to-end tests also need a Playwright browser and its system libraries (this step uses `sudo`):

```bash
uv run playwright install --with-deps chromium
```

### Running tests

Unit and integration tests (the default suite). Tests run from an app directory because `plain.pytest` boots that app; the Docs app's suite also runs the shared library's tests:

```bash
uv run --directory docs_app pytest
uv run --directory tuning_app pytest
```

End-to-end tests. Each test starts real servers and job workers against an isolated database and drives headless Chromium. Docs app journeys (`tests/e2e/docs/`) run from the Docs app; Tuning app and cross-app journeys (`tests/e2e/tuning/`) run from the Tuning app, whose test database also has the Tuning-only tables:

```bash
uv run --directory docs_app pytest -m e2e
uv run --directory tuning_app pytest -m e2e
```

The full containerized suite, the same checks CI runs, with nothing installed locally except Docker:

```bash
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit
```

Tests never call a real LLM: database tests make a fake model active, which answers through LiteLLM's mock responses from `tests/fixtures/llm/fake.json`, and E2E servers and workers run without any provider keys or Langfuse credentials. Unit and integration tests export no traces (`PLAIN_TELEMETRY_EXPORT_ENABLED=false` in `.env.test`); E2E servers turn tracing on and use the native store in their isolated database. Tests can't reach the internet either: `pytest-socket` blocks every connection except localhost.

### Test structure

```
tests/shared/              The d2u library: adapters (including the contract suite and escaped
                           emoji in JSON), the API client script, zip safety,
                           input intake, LiteLLM client, prompts, splitting, ID derivation and its
                           inverse, strategies and the bundle runner, parameter offers, registry,
                           exporter mapping, trace viewer logic, backend availability, routing
                           processor and selection cache, design sync, CSS rule
tests/docs_app/            Docs app: presentation, sanitizer, job states and failures, strategies, zips,
                           the no-DSPy guard,
                           feedback and mirroring, native export and trace viewer, telemetry
                           wiring (one trace ID), runtime backend switching, read-only selection,
                           the JSON API, its wait loop and its OpenAPI description
tests/tuning_app/          Tuning app skeleton, Settings page, model registry and Test connection,
                           job queues, prompt versions (drafts, diff, promotion, rollback),
                           gold sets, feedback import and the expected-page editor, optimizers, program export,
                           the DSPy objective, optimization runs, every metric,
                           summaries, page diffs, run comparison, eval runs (states, failures, judge
                           errors, spans), result and comparison pages, dashboard, metric versions
tests/e2e/                 Paste, zip upload, progress, failure and retry, trace viewer,
                           example tabs and copy, feedback, exports opened from disk, the API client (docs/);
                           switching trace backends, adding and testing a model, curating
                           and seeding gold examples, running, inspecting and comparing evals,
                           promoting a prompt the Docs app then uses, and rolling it back,
                           optimizing, evaluating and promoting a candidate (tuning/)
tests/fixtures/            OpenAPI (single and multi-file), a Python package, fake-model responses,
                           and each adapter's contract.json
```

## Troubleshooting

### `connection refused` or database errors

Postgres isn't running, or `DATABASE_URL` is missing from the app's `.env`. Start it and apply the schema:

```bash
docker compose up -d --wait
uv run --directory tuning_app plain postgres sync
```

If `docker` isn't found in WSL, turn on WSL integration for your distribution in Docker Desktop's settings.

### A generation stays at "Waiting for a worker…"

No job worker is running. The Docs app's `plain dev` starts one; otherwise run `uv run --directory docs_app plain jobs worker --queue docs` in another terminal.

### Generations fail with "Model provider error"

Check that the active model's key (for the seeded model, `GEMINI_API_KEY`) is set in `docs_app/.env` and valid, then click **Retry**. To try the app without a key, use the fake model described in [Configuration](#configuration).

### Langfuse is greyed out on the Settings page

Some `LANGFUSE_*` variables are missing from the Tuning app's environment; the page names them. Set them in both apps' `.env` files and restart both apps. If the Docs app's form says "Langfuse (not configured in this app)", the Docs app's `.env` is the one missing them.

### No new traces appear

Check the Tuning app's **Settings** page: if **Native** isn't ticked, nothing is written to the in-app trace store. A change takes up to 10 seconds to reach every process. `PLAIN_TELEMETRY_EXPORT_ENABLED=false` turns tracing off entirely. An old `PLAIN_TELEMETRY_BACKENDS` line in a `.env` file no longer does anything (preflight reports it as unused); delete it.

### A trace page says "Waiting for spans…" or is missing spans

Spans are exported in batches every few seconds, from both the web server and the worker. The page checks again on its own while empty; reload it to see spans that arrived later.

### Can't reach a production container

Check that the web container publishes its port with `docker port docs-to-ui-docs-web` (or `docs-to-ui-tuning-web`); it should show `8000/tcp -> 127.0.0.1:8000` (or `8001`). If the page redirects to `https://`, add `-e PLAIN_HTTPS_REDIRECT_ENABLED=false`. If the container logs show database connection errors, point `DATABASE_URL` at `host.docker.internal` rather than `127.0.0.1`, which inside a container means the container itself. If generations stay pending or Test connection never finishes, check that the matching worker container is running.

### Playwright can't start Chromium

Errors such as `Executable doesn't exist at .../ms-playwright/...` or `error while loading shared libraries: libnss3.so` mean the browser or its system libraries are missing:

```bash
uv run playwright install --with-deps chromium
```

### `plain` says "No such command" or can't find the app

Plain looks for `./app`, so app commands must run inside an app directory: use `uv run --directory docs_app …` or `uv run --directory tuning_app …`. Only `plain-code`, `plain docs` and `plain agent install` work from the repository root.

### CI fails with "stale: shared/src/d2u/ui/assets/css/tokens.css"

The design package changed but the app's copy wasn't refreshed. Run `uv run python scripts/sync_design.py` and commit the result.

### Files show as changed after copying from Windows

Files copied from Windows may have CRLF line endings. `.gitattributes` normalizes them to LF on commit, so `git status` may list them as changed once.

## License

Docs-to-UI is licensed under the BSD 2-Clause License. See [LICENSE.md](LICENSE.md).
