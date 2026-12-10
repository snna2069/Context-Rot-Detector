# Phase 1 audit

**Scope:** repository review and Phase 1 quality/security validation. This
documents verified implementation findings and explicitly separates them
from product capabilities that remain unbuilt. File references below include
the relevant source span as evidence.

## Findings addressed

### Citation integrity — fixed

Previously, detections could be persisted with missing or unsupported
evidence. The analysis pipeline now requires a source reference and verifies
the excerpt against stored content before persistence; invalid findings are
dropped and the relevant detector is failed so its health dimension remains
unmeasured. The verifier says: “An omitted excerpt is filled from the
referenced source by the server. A supplied excerpt must match its source
after Unicode and whitespace normalization” (`backend/app/analysis/evidence.py`).
Property-based coverage is in `backend/tests/analysis/test_evidence.py`.
The development seed also attaches the exact “migration pending” excerpt to
the stored tool result (`backend/app/seed.py`). A persisted verification flag
now defaults legacy findings to unverified; detection lists, API responses,
and dashboard counts exclude them. This avoids re-exposing historical
findings that predate citation verification.

### Explicit detector states — fixed

The previous API exposed only failed detector names, so a client could not
distinguish a detector that found nothing from one that had no input or an
unavailable provider. `AnalysisRun.detector_outcomes` now persists and
returns `DETECTED`, `NOT_DETECTED`, or `UNMEASURED`; legacy runs are migrated
with an explicit `UNMEASURED` marker. Empty sessions and unavailable semantic
providers are unmeasured, while only a completed detector with no finding is
`NOT_DETECTED`. The dashboard displays each state and gives `UNMEASURED` a
neutral, non-green style. Regression tests cover the API, database migration,
empty input, and UI treatment.

### Cross-replica rate limits and LLM budgets — fixed

Process-local limits did not coordinate across service replicas. Both
features now use an atomic counter-store abstraction with Redis in
non-development deployments; in-memory counters are development/test only.
Evidence: `backend/app/counters.py` defines `RedisCounterStore` and the
environment-aware store selection.

### API retries and compatibility — improved; pagination remains partial

The API exposes `/v1` routes while retaining legacy routes, supports hashed
per-session analysis idempotency keys, documents request examples, and uses
stable structured HTTP errors. Existing list pagination is not uniform:
analysis-run history remains limit-only, and list responses do not provide
total/next-page metadata (`ARCHITECTURE.md`, Phase 1 implementation notes).

### Typing, dependency pinning, and dead code — improved

Strict Mypy checking and pre-commit hooks are configured. Backend package
requirements are exact-version pinned; frontend direct dependencies are
exact-version pinned and the lockfile records the resolved graph. Five
unreferenced Next.js starter SVG assets were removed after confirming there
were no source references.

### Sample-data honesty — fixed

The root dashboard labels seeded sessions and aggregate figures
`SAMPLE DATA`; seeded findings carry a stored-source citation. This was
verified against the running Compose frontend after seeding.

## Remaining verified gaps

### Detection coverage and assurance

The root README’s “Product backlog (not implemented)” section lists the
unbuilt detector families and assurance requirements. In particular, it
states that “a second independent LLM verifier, self-consistency voting,
empirically calibrated confidence/ECE, and an independently annotated public
benchmark” are not available (`README.md`, Product backlog). Provider output
is JSON-object mode rather than schema-constrained output; no independent
verification or real-world calibration was found. The health score is
explicitly described as “not calibrated against any external ground truth”
(`ARCHITECTURE.md`, Phase 6 limitations).

### API and scale

Analysis is synchronous and processes a full session; no background job
queue, retry/dead-letter handling, streaming, or live score updates are
implemented (`ARCHITECTURE.md`, Phase 1 limitations and README backlog).
Large-session virtualization and measured load targets are not present.
Analysis-run history pagination and list total/continuation metadata remain
incomplete as noted above.

### Security and privacy

The API-key authentication is for an internal single-service deployment.
PII/secret redaction, scoped team keys, RBAC, an audit log, OIDC/SSO,
retention controls, and user export/deletion remain unimplemented (README
Product backlog). After updating Next.js and the Vitest dependency tree,
both full `npm audit` and `npm audit --omit=dev` report zero vulnerabilities.
The patched Vitest and locked DOM-testing dependencies require Node 24.15 or
newer, so the frontend prerequisite, CI runtime, and Docker images now agree
on that minimum. A full OWASP review, Python dependency audit,
container scan, CodeQL, SBOM, and secrets scan remain unverified/deferred.

### UI, accessibility, and test coverage

Frontend unit tests cover selected helpers/components, but there is no
automated browser E2E, axe, Lighthouse, or visual-regression suite
(`ARCHITECTURE.md`, Phase 7 limitations). Keyboard-only flows and WCAG 2.2
contrast have not been measured. Numerical backend/frontend coverage targets
were not measured; `pytest-cov` is not installed. One passing suite run does
not establish that tests are non-flaky.

### Benchmark and research claims

The existing evaluation corpus is a small author-written regression corpus,
not an independently annotated benchmark. No Cohen’s kappa, bootstrap
confidence intervals, ablations, provider/model sweep, or end-to-end
citation-invalid benchmark rate has been produced. README explicitly warns
that its current corpus is “a regression baseline, not a measure of
real-world accuracy.”

## Validation results

- Backend Ruff lint and formatting checks: passed.
- Backend strict Mypy: passed.
- Backend full SQLite test suite: 238 passed, 6 skipped because they require
  a PostgreSQL URL.
- Backend full PostgreSQL test suite: 244 passed, including migration drift
  and upgrade/downgrade/upgrade coverage.
- Frontend ESLint, Vitest (33 tests), TypeScript, production build, and npm
  audit: passed; npm audit reports zero vulnerabilities.
- Docker Compose services built and became healthy; API and frontend returned
  HTTP 200, and the seeded dashboard rendered the `SAMPLE DATA` label.
- One `StarletteTestClient` deprecation warning remains because the installed
  Starlette test client still uses `httpx`; no test failed because of it.
- Next.js emitted a warning about a `package-lock.json` in the user's parent
  directory outside this repository. The build succeeded; the external file
  was not changed.

These are Phase 1 checks, not a claim that the full product roadmap or
definition of done has been completed. The complete unbuilt feature list is
maintained in the README’s Product backlog.
