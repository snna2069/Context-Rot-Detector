# Decisions

## Phase 1

### Invalid or missing evidence

Detector findings are not persisted or presented as detections unless every
evidence item resolves to exactly one stored message, tool call, or tool
result and its excerpt matches that source. An omitted excerpt is filled from
the referenced source. Invalid evidence drops the finding and marks that
detector as failed, leaving its health dimension unmeasured rather than
healthy.

### Detector states

Each analysis run records one state per detector: `DETECTED` when at least
one verified finding was emitted, `NOT_DETECTED` only after a completed
detector emitted no finding, and `UNMEASURED` when the detector failed or the
run lacked messages/provider input. Pre-existing runs without detector
outcomes are migrated to a visible `UNMEASURED` legacy marker rather than
being reinterpreted as clean.

Pre-existing detection events also cannot be assumed to have passed the
citation verifier. They remain stored for auditability but are marked
`evidence_verified=false` during migration and excluded from detection
responses, counts, and trend explanations. New findings are persisted as
verified only after all their evidence has passed source validation.

### Quote matching

Evidence excerpts are checked against the source after Unicode NFKC
normalization, whitespace folding, and case folding. This tolerates harmless
formatting differences without accepting a quote that is absent from the
stored content. Tool-call and tool-result sources use canonical JSON.

### Shared limits

Rate-limit and per-analysis LLM-budget increments use the same atomic
counter-store interface. Development/test environments may use in-memory
counters for convenience; non-development environments require Redis so
replicas do not bypass limits independently.

### API compatibility and retries

The `/v1` routes are added alongside existing unversioned paths to avoid
breaking current consumers. Analysis idempotency keys are hashed before
persistence and scoped by session; retrying the same key returns the existing
run.

### Sample data

Seeded sessions are marked by their `source: seed` metadata and visibly
badged `SAMPLE DATA`. Seeded detections cite source excerpts just like
analysis-produced findings; demo content is not treated as a measured
production result.

### Frontend runtime

The full npm audit identified critical advisories in the existing Vitest
dependency tree. The patched Vitest release requires a newer Node runtime
than the previous Node 20 minimum, and the locked DOM-testing dependencies
also require Node 24.15 or newer. The frontend requirement, CI runtime, and
Docker image are therefore aligned at Node 24 rather than keeping a runtime
minimum that emitted unsupported-engine warnings.

### Phase 2 abstention

Missing required detector inputs are abstentions, not detector failures.
Engine outcomes carry an explicit insufficient-evidence flag so such states
remain `UNMEASURED`, are not counted as crashes, and cannot change a run to
partial or failed merely because an optional input was absent.

### Validation scope

The product roadmap is larger than Phase 1. `AUDIT.md` and the README
distinguish implemented safeguards from deferred detectors, assurance,
integrations, product pages, production hardening, and evaluation work.
Unrun scans, coverage thresholds, and browser/accessibility checks are
reported as unverified, not as passing.
