# Detector Catalog

## Registry contract

Every detector declares:

- `name` and `detection_types`
- required inputs
- cost
- deterministic or semantic execution
- known failure modes
- a description

Detectors with missing required inputs return `UNMEASURED`. A missing input is
not a clean result and is never stored as a finding.

## Deterministic detectors

| Detector | Detects | Misses / failure modes |
|---|---|---|
| `contradiction` | Same-subject assistant facts with numeric or lexical conflicts | Broad entity coreference, synonyms, temporal updates, and implicit contradictions |
| `instruction_drift` | Literal violations of common English "never/don't" directives | Semantic violations, negated mentions, and non-English directives |
| `stale_context` | Facts not reaffirmed beyond the turn threshold | Real expiration dates, timeless facts, and semantic references |
| `repetition` | Near-repeated assistant or user content | Semantically repeated content with substantial rephrasing |
| `omission` | Likely omission of earlier requested facts | Informational omissions without an explicit source fact |
| `fact_loss` | Earlier facts absent from later assistant output | Facts that remain implicit or paraphrased |
| `tool_result_neglect` | Agent claims that conflict with stored tool output | Tool calls with missing results and semantic result interpretation |
| `topic_drift` | Lexical vocabulary drift between conversation turns | Legitimate topic changes and semantically relevant paraphrases |
| `behavior_shift` | Abrupt assistant-style/content shifts | Gradual drift and intentional role changes |
| `context_growth` | Growth toward the context-pressure range | A session-specific degradation threshold and model limits |
| `needle_recall` | Missing recall of `[CANARY FACT: ...]` probes | Canaries not explicitly marked, paraphrased recall, and position effects |
| `context_pressure` | Approximate utilization above 75% of a configured context limit | Exact tokenizer differences, effective-context degradation, and unknown models |
| `summarization_loss` | Numbers/entities omitted by a marked pre/post-compaction pair | Decisions, paraphrases, pronouns, and non-marked summaries |
| `prompt_injection` | Override/disclosure language in stored tool output | Benign instruction-like text and obfuscated injection |
| `goal_persona_format_drift` | Explicit goal, persona, JSON/XML/CSV/Markdown instruction failures | Semantic goal change and styles not reducible to markers |
| `rag_faithfulness` | Assistant identifiers absent from supplied retrieved chunks | Unsupported paraphrased claims and chunk/coreference limitations |
| `cross_session_conflict` | Supplied memory facts conflicting with their use | Unknown memory stores and semantic entity resolution |

## Semantic detectors

The existing semantic detectors require a configured provider and add
meaning-level checks for contradiction, instruction drift, topical relevance,
and tool-supported claims. They are bounded by lookback windows and confidence
thresholds. Provider-unavailable runs mark these detectors `UNMEASURED`.
The provider layer does not yet implement an independent verifier, structured
JSON schema output, or calibrated confidence.

## Evidence rule

A finding is emitted only if all evidence references an exact stored message,
tool call, or tool result and survives normalized quote verification.
Otherwise the finding is dropped and the detector is failed or recorded
unmeasured where the missing input was insufficient evidence.
