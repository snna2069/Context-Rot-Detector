# Changelog

## Unreleased

### Phase 4: evidence source viewer

- Resolve event evidence to stored messages, tool calls, or tool results and
  show citations beside the source with matched spans highlighted.
- Match normalized Unicode/whitespace excerpts while preserving source offsets;
  show explicit states for unavailable sources and unmappable spans.
- Bound event-detail timeline lookup to 1,000 messages.
- Add per-turn markers linked to verified findings that cite a message, tool
  call, or tool result. Neutral markers are explicitly not a clean result.
- Add a Chromium Playwright suite against Compose-seeded data, axe checks for
  serious/critical violations, browser error/network monitoring, and
  horizontal-overflow checks at 360px, 768px, and 1920px.
- Add keyboard-only navigation from the session list through Timeline,
  Context Health, Detection Events, and Hallucination Analysis, checking
  focus, keyboard activation, and serious/critical axe violations on each view.
- Fix small-text contrast on Context Health and the session identifier after
  browser accessibility checks exposed the violations.
- Add real browser journeys for trace upload, authentication failure, rate
  limiting, and API outage. Failure responses use explicit non-success copy
  and never render an import-success status.
- Virtualize the session timeline and raise timeline retrieval to a 10,000-
  message bounded page, avoiding a 10k-node DOM.
- Add desktop/mobile Playwright visual baselines and Lighthouse CI budgets for
  performance >= 90 and accessibility = 100.
- Validation: focused evidence and heatmap tests, full frontend tests, ESLint,
  frontend/SDK TypeScript checks, SDK unit tests, production build, and the
  Compose-backed Playwright suite (8 passed, including keyboard navigation,
  upload, auth/rate-limit/API-outage, axe, viewport, and visual checks)
  passed. Lighthouse passed the configured performance and accessibility
  budgets. Browser checks caught and fixed narrow-screen overflow from long
  tool payloads and small-text/table contrast failures.
- Move TypeScript SDK tests into the SDK package's Node test runner so the
  frontend container build does not depend on files outside its build context.

### CI container build reliability

- Remove the `next/font/google` build-time download so Docker builds do not
  depend on outbound access to Google Fonts; use system font stacks instead.

### Phase 3: trace import vertical slice

- Add atomic backend imports for normalized JSONL and OpenAI message-array
  traces, with strict size/shape validation and duplicate-ID checks.
- Add keyboard-accessible file selection and drag-and-drop on the Sessions
  page, with success links and visible failure messages.
- Reject unsupported tool-call records rather than discarding their data.
- Document accepted import shapes and unsupported formats.
- Validation: backend 242 passed / 6 PostgreSQL-only skips; frontend 35 tests,
  ESLint, TypeScript, and production build passed. Compose import/readback
  smoke test created and then removed its temporary session.

### Phase 3: SDKs and CLI

- Add a standard-library-only Python SDK and `crd analyze` CLI with JSON,
  Markdown, and SARIF output plus conservative `--fail-under` handling.
- Add a dependency-free TypeScript SDK package with API key support.

### Phase 3: session export and deletion

- Add authenticated JSON/CSV session exports, including verified findings
  only in JSON and spreadsheet-formula escaping in CSV.
- Add session deletion using the existing database cascade relationships.
- Enforce an export limit of 10,000 messages per session.
- Validation: SQLite backend suite (249 passed, 6 PostgreSQL-only skips) and
  PostgreSQL backend suite (255 passed), strict Mypy, Ruff, frontend
  lint/typecheck/Vitest/production build, Python package tests, and Python
  wheel build passed.

### CI container smoke test

- Disable Next.js telemetry in the production image.
- Add an HTTP smoke test for the built frontend container in the containers
  CI job so a successful image build cannot hide an application startup failure.
- Add `frontend/public/.gitkeep` so the production Dockerfile can copy the
  public directory even in a clean clone; this fixes container builds that
  previously failed because `/app/public` was absent.

### Phase 2: detection coverage

- Add an explicit plugin registry with declared required inputs, cost,
  determinism, detection types, descriptions, and known failure modes.
- Add deterministic coverage for canary needle recall, context pressure,
  compaction loss, prompt injection/tool poisoning, goal/persona/format drift,
  RAG identifier faithfulness, and cross-session memory conflicts.
- Distinguish insufficient evidence (`UNMEASURED`) from real detector exceptions.
- Add a dated model-context-limit registry and a Phase 2 detector catalog.

### Phase 1: audit and safeguards

- Verify every persisted detector finding against an exact stored message,
  tool-call, or tool-result source; discard invalid findings and mark the
  corresponding detector outcome as failed/unmeasured.
- Mark pre-existing findings as unverified and exclude them from detection
  responses and counts rather than trusting records created before citation
  verification existed.
- Add Hypothesis-based citation tests and ensure seeded detections also carry
  a verifiable source excerpt.
- Persist and expose per-detector `DETECTED`, `NOT_DETECTED`, or `UNMEASURED`
  states; empty inputs and unavailable semantic providers are unmeasured.
- Use a shared atomic counter store for analysis rate limits and LLM call
  budgets, with Redis required outside development.
- Add compatible `/v1` routes, hashed per-session analysis idempotency keys,
  structured API errors, OpenAPI request examples, and strict Mypy checks.
- Pin frontend dependencies, patch Next.js and Vitest advisories, and align
  the frontend runtime/CI/Docker images on Node 24.15 or newer.
- Label seeded dashboard data as `SAMPLE DATA`; remove unused starter SVGs.
- Record remaining product, testing, security, accessibility, and scale gaps
  in `AUDIT.md`; record implementation choices in `DECISIONS.md`.

### Validation

- Backend: Ruff, strict Mypy, full SQLite suite, full PostgreSQL suite, and
  Alembic migration round-trip.
- Frontend: ESLint, Vitest, TypeScript, and production build.
- Docker Compose: built services and verified healthy PostgreSQL/Redis,
  responsive API/frontend, and visible sample-data labeling.
