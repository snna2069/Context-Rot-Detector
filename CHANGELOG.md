# Changelog

## Unreleased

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
