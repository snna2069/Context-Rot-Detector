# Context Rot Detector

Context Rot Detector monitors long-running AI-agent sessions and surfaces
evidence-backed context degradation signals: contradictions, instruction
drift, stale context, information loss, tool-result neglect, and
hallucination risk. Every detection carries a confidence score, supporting
evidence, and an explanation -- the system never reports a suspicious signal
as an unqualified fact.

Equally, it never reports an *unmeasured* signal as a clean one. If a
detector fails (for example a semantic detector whose LLM call times out),
the analysis run is recorded as `partial` or `failed`, the health
dimensions that detector covered are reported as "not assessed" rather
than scored, and the dashboard says so. An absent detection from a failed
detector is not evidence that the condition is absent.
Each analysis run also persists the explicit per-detector states
`DETECTED`, `NOT_DETECTED`, or `UNMEASURED` across the database, API, and UI.
Missing input and unavailable semantic providers are reported as
`UNMEASURED`.

The current implementation includes:

- **Ingestion** -- provider-agnostic APIs for creating sessions and recording
  messages, tool calls, and tool results with validated ordering.
- **Deterministic detectors** -- composable, independently-testable signals
  for context growth, repetition, omission, instruction drift, contradiction,
  staleness, tool-result neglect, topic drift, behavior shifts, and fact loss.
- **Semantic/LLM analysis** -- an evidence-based pipeline (claim -> evidence
  -> comparison -> confidence -> classification) behind a swappable
  `AnalysisProvider` interface; unit tests use deterministic fixtures, no live
  LLM API is required.
- **Context health scoring** -- a transparent, configurably-weighted score
  across six dimensions, tracked over time with plain-language explanations
  of why it changed.
- **Dashboard** -- a Next.js UI over real backend data: sessions list, session
  timeline, health trend, detection events, and hallucination analysis, all
  with loading/empty/error states and no hard-coded production data.

See `ARCHITECTURE.md` for the current audit, data model, and architectural
decisions. `AUDIT.md` tracks verified gaps and completed Phase 1 work;
`DECISIONS.md` records compatibility and deployment choices. Phase 2 detector
coverage and known misses are documented in [`docs/detector-catalog.md`](./docs/detector-catalog.md).

## Repository layout

- `frontend/` - Next.js (App Router), React, TypeScript, and Tailwind
  dashboard. See `frontend/README.md` for frontend-specific notes.
- `backend/` - FastAPI, Pydantic, SQLAlchemy, and PostgreSQL integration:
  domain models, ingestion API, detectors, analysis pipeline, and health
  scoring.
- `backend/migrations/` - Alembic migrations (schema is the source of truth
  for persistent data; nothing is stored as an opaque blob where querying
  matters).
- `ARCHITECTURE.md` - repository audit and architectural decisions, updated
  after every phase.

## Prerequisites

- Node.js 24.15 or newer
- Python 3.13 or newer
- PostgreSQL 14 or newer

## Local setup

From the repository root:

1. Create local environment files:

   ```powershell
   Copy-Item .env.example backend\.env
   Copy-Item frontend\.env.example frontend\.env.local
   ```

2. Create or select a PostgreSQL database named `context_rot`, then update
   `DATABASE_URL` in `backend\.env` if needed.

3. Install backend dependencies:

   ```powershell
   Set-Location backend
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

4. Start the backend:

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
   ```

5. In another terminal, install and start the frontend:

   ```powershell
   Set-Location frontend
   npm ci
   npm run dev
   ```

Open `http://localhost:3000`. The sessions list will be empty until you apply
migrations and load the seed data (below).

## Using the dashboard

Once seeded, `http://localhost:3000` shows the sessions list. Open a session
to see its timeline, then use the tab navigation to switch between context
health, detection events, and hallucination analysis. The "Run analysis"
button triggers a new `AnalysisRun` against the backend for that session.
Seeded development sessions and their aggregate figures are explicitly marked
`SAMPLE DATA`; they are not production measurements.

The Sessions page also supports drag-and-drop or browse-to-import for
normalized JSONL traces and OpenAI message-array JSON. Imports are atomic and
reject tool-call records until their call/result relationships can be
preserved. See [`docs/trace-import.md`](./docs/trace-import.md) for accepted
shapes and current limitations.

## Database migrations

The Phase 2 domain migration creates the session, message,
tool, snapshot, fact, detection, health, and analysis tables:

```powershell
Set-Location backend
.\.venv\Scripts\alembic.exe upgrade head
```

To load the small realistic development dataset after applying migrations:

```powershell
.\.venv\Scripts\python.exe -m app.seed
```

## Checks

Frontend:

```powershell
Set-Location frontend
npm run lint
npx tsc --noEmit
npm run build
npm test
```

Browser tests run against the Docker Compose app and seeded sample session.
The CI job builds and starts the stack, seeds it, then runs the Chromium
Playwright journey and serious/critical axe checks:

```powershell
$env:CRD_BACKEND_PORT = "18000"
$env:CRD_FRONTEND_PORT = "13000"
docker compose -p crd-e2e up --build -d
docker compose -p crd-e2e exec -T backend python -m app.seed
Set-Location frontend
$env:PLAYWRIGHT_BASE_URL = "http://localhost:13000"
npx playwright install chromium
npm run test:e2e
Set-Location ..
docker compose -p crd-e2e down --volumes
Remove-Item Env:CRD_BACKEND_PORT, Env:CRD_FRONTEND_PORT, Env:PLAYWRIGHT_BASE_URL
```

This initial browser suite covers navigation from a cited turn to its
highlighted source, the seeded session's accessibility state, and horizontal
overflow at 360px, 768px, and 1920px. It is not yet a substitute for the
remaining upload/auth/API-failure, keyboard-only, visual-regression, or
Lighthouse scenarios in the product roadmap.

The TypeScript SDK has an independent test and typecheck command:

```powershell
npm --prefix packages/typescript test
Set-Location frontend
npx tsc --noEmit -p ..\packages\typescript\tsconfig.json
```

`npm test` runs the Vitest suite for the pure formatting/presentation
helpers in `src/lib/format` and for the API client and response
validators in `src/lib/api`.

Backend:

```powershell
Set-Location backend
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\python.exe -m mypy --strict
.\.venv\Scripts\python.exe -m pytest
```

The backend suite covers domain models, ingestion (including
concurrency-conflict handling), every deterministic detector, the
semantic analysis pipeline (mocked provider, no live LLM calls), health
scoring, and analysis-failure handling.

### Running the tests against PostgreSQL

By default the suite runs on in-memory SQLite with the schema built by
`Base.metadata.create_all()`, so it needs no database and never executes
a migration. Set `TEST_DATABASE_URL` to run the **same** suite against a
real PostgreSQL database whose schema is built by applying the Alembic
migrations, which additionally enables the migration tests (including the
model/migration drift check):

```powershell
docker run -d --name crd-test-pg `
  -e POSTGRES_PASSWORD=postgres -e POSTGRES_USER=postgres `
  -e POSTGRES_DB=context_rot_test -p 55432:5432 postgres:16-alpine

$env:TEST_DATABASE_URL = "postgresql+psycopg2://postgres:postgres@localhost:55432/context_rot_test"
.\.venv\Scripts\python.exe -m pytest
```

Tear the container down with `docker rm -f crd-test-pg`. Anything not
covered by a PostgreSQL run -- JSON column behaviour, constraint
enforcement, transactional DDL -- is only exercised in this mode, so run
it before changing models or migrations.

### Detection-quality evaluation

The test suite answers "does the code behave as written?". A separate
harness answers "do the detectors actually identify context rot, and is
their confidence meaningful?":

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m evaluation          # human-readable report
.\.venv\Scripts\python.exe -m evaluation --json   # machine-readable
```

It runs the deterministic detectors over a labeled corpus of agent
sessions in `backend/evaluation/corpus/` and reports per-detector
precision, recall, false-positive rate and a confidence-calibration
curve. No LLM is called, so a run is free, offline and reproducible.

The corpus is small, author-written and single-labeled, so the numbers
are a **regression baseline, not a measure of real-world accuracy**. The
measured baseline is recorded in `backend/evaluation/baseline.json`, and
`tests/test_evaluation_harness.py` fails if quality drops below it. Read
`backend/evaluation/corpus/README.md` before adding scenarios -- labels
must come from the scenario's intent, never from what the detectors
happen to output.

CI also runs these checks; run them locally before committing for faster
feedback.

### Docker Compose

The repository includes a minimal single-service deployment shape with
PostgreSQL, the FastAPI backend, and the Next.js frontend:

```powershell
docker compose up --build
```

The backend applies Alembic migrations before starting. Open
`http://localhost:3000`; the API is available at `http://localhost:8000`.
The compose setup is intended for local/internal deployment, not as a
complete production orchestration or secret-management solution.

### CI

`.github/workflows/ci.yml` runs backend linting, the full backend suite
against a migration-built PostgreSQL service, the detection-quality
baseline, frontend lint/tests/build, and both container builds. The
PostgreSQL job is important: SQLite remains useful for fast local tests,
but CI also exercises the production database engine and the real
migration chain.

### Analysis provenance

Every `AnalysisRun` records `analysis_version`, `prompt_version`,
`provider_name`, `model_name`, and `llm_call_count`. This identifies which
detector/prompt/provider configuration produced persisted results without
persisting raw prompt text or duplicating session content. The prompt
version is currently `semantic-prompts-v2`.

### Internal-service security

The API is designed for an internal single-service deployment in this
phase. Set `API_KEY` in `backend/.env`; non-development environments
require it and reject missing or incorrect `X-API-Key` headers with 401.
When `AUTH_ENABLED` is omitted, development remains convenient without a
key, while all other environments fail closed. Do not put the key in the
frontend or in `NEXT_PUBLIC_*` configuration.

Analysis rate limits and per-analysis LLM call budgets use the shared
atomic counter store. Set `REDIS_URL` for multi-replica deployments; an
in-memory store is allowed only in development. If Redis is unavailable,
analysis requests fail closed with 503 rather than bypassing the limit.

## API compatibility and retries

The versioned API is available under `/v1` (for example
`POST /v1/sessions`); existing unversioned paths remain available for
backward compatibility. Resource list endpoints that support pagination
accept bounded `limit` and `offset` query parameters. Retrying
`POST /v1/sessions/{id}/analyze` with the same `Idempotency-Key` returns
the original analysis run; keys are hashed before persistence. Error
responses use stable `error` codes and `detail` fields. Request schemas
include examples in the generated OpenAPI document at `/openapi.json`.
Analysis-run responses include one explicit state per detector; an
unmeasured detector is never represented as a clean result.

## Product backlog (not implemented)

The current application is an evidence-backed analysis prototype, not the
complete product described by the roadmap. The following capabilities are
not available yet:

- **Detection coverage:** richer numeric/temporal/entity contradiction
  resolution, position-by-position needle recall studies, compaction diffing
  beyond numbers/entities, semantic RAG/retrieval adjudication, and
  cross-session memory integration with real memory stores.
- **Analysis assurance:** a second independent LLM verifier, self-consistency
  voting, empirically calibrated confidence/ECE, and an independently
  annotated public benchmark. Current provider output uses JSON-object mode;
  thresholds are not calibrated against real-world data.
- **Ingestion and developer tools:** OTLP/GenAI and most provider/framework
  adapters, tool-call import.
- **Live operations:** streaming analysis, live rot-score updates, webhook/
  Slack/email alerts, a GitHub CI gate, background jobs/retries/dead letters,
  and production dashboards/metrics.
- **Investigation and reports:** context repair suggestions, compare mode,
  cost/token dashboard, shareable HTML/PDF reports, full analysis-report
  exports, and virtualized large-session views. Individual-session JSON/CSV
  export is available through the authenticated API.
- **Privacy and teams:** PII/secret redaction, local-only model provider,
  retention controls, bulk/user-level data export/deletion beyond the
  individual-session API, projects, scoped API keys, RBAC, audit log, and
  OIDC/SSO.
- **Product UI and release assets:** dedicated detector catalog, compare,
  alert, settings, onboarding, and reports pages; complete Playwright/axe
  coverage beyond the initial seeded journey, keyboard-only and API-failure
  workflows, visual-regression snapshots, and Lighthouse budgets; generated
  benchmark metrics, paper, hero GIF, release metadata, and a deployment Helm
  chart. Detection-event details
  include a side-by-side evidence/source view with matched spans highlighted
  when the source is available in the loaded timeline. The session timeline
  also shows per-turn markers for verified findings that cite each turn;
  neutral markers are not treated as healthy or measured outcomes.
- **Production hardening:** formal OWASP review, dependency/container scans,
  CodeQL, SBOM, secrets scanning, measured load-test targets, backup/restore
  procedures, and query-plan validation on large production datasets.

Additional limitations documented in the architecture include bounded
semantic comparison windows, no live-provider test coverage, provider/model
identity stored in event metadata rather than dedicated columns, shared
health-score dimensions, simple trend analysis that can be sensitive to
outliers, and fetching an event's details from the full session event list.
Analysis-run history does not yet support offset pagination or total/next-page
metadata. These limits are implementation constraints, not validated
performance or accuracy claims.

Additional detector and UI limitations are maintained in
[`ARCHITECTURE.md`](./ARCHITECTURE.md) and [`AUDIT.md`](./AUDIT.md). Do not
interpret development-mode counters or the small author-written evaluation
corpus as production-scale validation.

### SDKs and CLI

The Python SDK and CLI source are in `packages/python`; install locally with
`python -m pip install ./packages/python`. The TypeScript SDK source is in
`packages/typescript` and exports `ContextRotClient`. Both use the `/v1`
session-import and analysis APIs. The CLI supports JSON, Markdown, and SARIF:

```powershell
crd analyze trace.jsonl --fail-under 70 --format sarif
```

Set `CRD_API_URL` and `CRD_API_KEY` as appropriate. `--fail-under` exits
nonzero when a measured score is below threshold and reports unmeasured scores
as an error rather than treating them as passing.

## Environment variables

See `.env.example` for backend settings and `frontend/.env.example` for the
browser-visible API base URL. Do not commit `.env`, `.env.local`, or secrets.
