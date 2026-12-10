"""Persistence orchestration for the context-analysis engine.

This is the only module that bridges the pure, DB-free `app.analysis`
package to the database: it loads a session's stored messages/tool
calls/tool results, builds a `SessionContext`, runs the `AnalysisEngine`,
and persists the resulting signals and health score as
`DetectionEvent`/`DetectionEvidence`/`ContextHealthScore` rows.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import sha256
from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DBSession

from app.analysis.context import build_session_context
from app.analysis.detectors import default_detectors
from app.analysis.engine import AnalysisEngine, DetectorOutcome
from app.analysis.evidence import verify_signal_evidence
from app.analysis.health import HealthScoreWeights, compute_health_score
from app.analysis.health_explain import HealthChangeExplanation, explain_health_change
from app.analysis.health_trend import (
    HealthTrendPoint,
    HealthTrendResult,
    analyze_health_trend,
)
from app.analysis.semantic import semantic_detectors
from app.analysis.signals import Signal
from app.config import get_settings
from app.counters import get_counter_store
from app.models import (
    AnalysisRun,
    AnalysisRunStatus,
    ContextHealthScore,
    DetectionEvent,
    DetectionEvidence,
    DetectionState,
    DetectionType,
    Message,
    utc_now,
)
from app.repositories import analysis as analysis_repo
from app.repositories import messages as messages_repo
from app.repositories import tool_calls as tool_calls_repo
from app.repositories import tool_results as tool_results_repo
from app.services.ingestion import get_session
from app.services.llm.factory import get_analysis_provider
from app.services.llm.prompts import PROMPT_VERSION
from app.services.llm.provider import AnalysisProvider

# Identifies which version of the detector set produced a given
# `AnalysisRun`. Bump this string whenever detector logic changes in a
# way that would make results non-comparable to earlier runs, so
# `ContextHealthScore` history stays interpretable over time.
ANALYSIS_VERSION = "deterministic-v1+semantic-v1+health-v2"


def run_analysis(
    db: DBSession,
    session_id: str,
    provider: AnalysisProvider | None = None,
    weights: HealthScoreWeights | None = None,
    idempotency_key: str | None = None,
) -> AnalysisRun:
    """Run the analysis engine against a session and persist the results.

    Runs synchronously. The deterministic detectors are fast, in-memory,
    and have no LLM/network calls; the semantic detectors (see
    `app.analysis.semantic`) do call out to `provider`, but each is
    already isolated by the engine's per-detector exception handling and
    bounded by small lookback/lookahead windows, so no background job
    queue is needed for this version either.

    `provider` defaults to `get_analysis_provider()`, which resolves to
    the safe `UnavailableAnalysisProvider` when no LLM is configured --
    semantic detectors are always included, never conditionally skipped,
    because that fallback provider already guarantees they emit nothing
    without a real LLM behind them.

    `weights` defaults to `HealthScoreWeights.from_settings(get_settings())`
    so the relative weighting of each health dimension is configurable via
    environment variables (see `app.config.Settings`) without requiring a
    code change; tests and other callers may inject an explicit
    `HealthScoreWeights` to exercise specific weighting scenarios.
    """
    session = get_session(db, session_id)
    persisted_idempotency_key = (
        sha256(idempotency_key.encode("utf-8")).hexdigest()
        if idempotency_key is not None
        else None
    )
    if persisted_idempotency_key is not None:
        existing_run = analysis_repo.get_run_by_idempotency_key(
            db, session_id, persisted_idempotency_key
        )
        if existing_run is not None:
            return existing_run

    messages = messages_repo.list_by_session(db, session_id)
    tool_calls = tool_calls_repo.list_by_session(db, session_id)
    tool_results = tool_results_repo.list_by_session(db, session_id)

    session = get_session(db, session_id)
    context = build_session_context(
        session_id,
        messages,
        tool_calls,
        tool_results,
        session_metadata=session.session_metadata,
    )
    provider = provider or get_analysis_provider(
        counter_store=get_counter_store(
            get_settings().redis_url, get_settings().environment
        ),
        budget_key=str(uuid4()),
    )
    weights = weights or HealthScoreWeights.from_settings(get_settings())
    deterministic_detectors = default_detectors()
    semantic_detector_list = semantic_detectors(provider)
    engine = AnalysisEngine(
        detectors=[*deterministic_detectors, *semantic_detector_list], weights=weights
    )
    result = engine.run(context)
    if not getattr(provider, "available", True):
        semantic_detector_names = {detector.name for detector in semantic_detector_list}
        outcomes = [
            replace(
                outcome,
                ok=False,
                error=(outcome.error or "No semantic-analysis provider is configured."),
            )
            if outcome.detector_name in semantic_detector_names
            else outcome
            for outcome in result.outcomes
        ]
        result = replace(
            result,
            outcomes=outcomes,
            health_score=compute_health_score(
                result.signals,
                weights,
                assessed_types=_assessed_detection_types(outcomes, result.signals),
            ),
        )

    verified_signals = []
    invalid_detector_names: set[str] = set()
    for signal in result.signals:
        verified_signal = verify_signal_evidence(context, signal)
        if verified_signal is None:
            invalid_detector_names.add(signal.detector_name)
        else:
            verified_signals.append(verified_signal)

    if invalid_detector_names:
        outcomes = [
            replace(
                outcome,
                ok=False,
                error=(f"{outcome.error}; " if outcome.error else "")
                + "one or more emitted findings had invalid citations and were dropped",
            )
            if outcome.detector_name in invalid_detector_names
            else outcome
            for outcome in result.outcomes
        ]
        result = replace(
            result,
            signals=verified_signals,
            outcomes=outcomes,
            health_score=compute_health_score(
                verified_signals,
                weights,
                assessed_types=_assessed_detection_types(outcomes, verified_signals),
            ),
        )

    # A detector that raised produced no signals, so its dimensions are
    # unassessed -- never "clean". Reflect that in the run's status
    # instead of reporting every run as COMPLETED, which previously made
    # an LLM outage look like a healthier session.
    failures = result.failed_outcomes
    if not failures:
        status = AnalysisRunStatus.COMPLETED
        error_message = None
    elif result.health_score.overall_score is None:
        status = AnalysisRunStatus.FAILED
        error_message = (
            f"All {len(failures)} detector(s) failed; no health dimension "
            "could be assessed."
        )
    else:
        status = AnalysisRunStatus.PARTIAL
        error_message = (
            f"{len(failures)} of {len(result.outcomes)} detector(s) failed; "
            f"unassessed dimensions: "
            f"{', '.join(result.health_score.unassessed_dimensions) or 'none'}."
        )

    analysis_run = AnalysisRun(
        session_id=session.id,
        idempotency_key=persisted_idempotency_key,
        analysis_version=ANALYSIS_VERSION,
        prompt_version=PROMPT_VERSION,
        provider_name=getattr(provider, "provider_name", None),
        model_name=getattr(provider, "model_name", None),
        llm_call_count=int(getattr(provider, "call_count", 0)),
        status=status,
        input_sequence_start=messages[0].sequence_number if messages else None,
        input_sequence_end=messages[-1].sequence_number if messages else None,
        error_message=error_message,
        failed_detectors=[
            {"detector": o.detector_name, "error": o.error} for o in failures
        ],
        detector_outcomes=[
            {
                "detector": outcome.detector_name,
                "state": (
                    DetectionState.DETECTED.value
                    if any(
                        signal.detector_name == outcome.detector_name
                        for signal in result.signals
                    )
                    else DetectionState.NOT_DETECTED.value
                    if outcome.ok
                    else DetectionState.UNMEASURED.value
                ),
                "error": outcome.error,
            }
            for outcome in result.outcomes
        ],
        completed_at=utc_now(),
    )
    try:
        analysis_repo.create_run(db, analysis_run)
    except IntegrityError as exc:
        db.rollback()
        if persisted_idempotency_key is not None and _is_idempotency_key_conflict(exc):
            existing_run = analysis_repo.get_run_by_idempotency_key(
                db, session_id, persisted_idempotency_key
            )
            if existing_run is not None:
                return existing_run
        raise

    messages_by_id: dict[str, Message] = {m.id: m for m in messages}

    for signal in result.signals:
        _persist_signal(db, session.id, analysis_run.id, signal, messages_by_id)

    # No dimension could be assessed: persisting a health score here
    # would be fabricating a number, so the run carries its failure
    # instead and the dashboard shows "not assessed".
    if result.health_score.overall_score is not None:
        analysis_repo.create_health_score(
            db,
            ContextHealthScore(
                session_id=session.id,
                analysis_run_id=analysis_run.id,
                overall_score=result.health_score.overall_score,
                relevance_score=result.health_score.relevance_score,
                consistency_score=result.health_score.consistency_score,
                instruction_adherence_score=(
                    result.health_score.instruction_adherence_score
                ),
                information_retention_score=(
                    result.health_score.information_retention_score
                ),
                tool_utilization_score=result.health_score.tool_utilization_score,
                hallucination_risk_score=result.health_score.hallucination_risk_score,
                measured_at=utc_now(),
            ),
        )

    db.commit()
    run = analysis_repo.get_run_by_id(db, analysis_run.id)
    assert run is not None  # just created in this same transaction
    return run


def _assessed_detection_types(
    outcomes: list[DetectorOutcome], signals: list[Signal]
) -> frozenset[DetectionType]:
    successful = {
        detection_type
        for outcome in outcomes
        if outcome.ok
        for detection_type in outcome.detection_types
    }
    failed = {
        detection_type
        for outcome in outcomes
        if not outcome.ok
        for detection_type in outcome.detection_types
    }
    successful_names = {outcome.detector_name for outcome in outcomes if outcome.ok}
    detected_by_successful = {
        signal.detection_type
        for signal in signals
        if signal.detector_name in successful_names
    }
    return frozenset((successful - failed) | detected_by_successful)


def _is_idempotency_key_conflict(error: IntegrityError) -> bool:
    diagnostic = getattr(error.orig, "diag", None)
    if getattr(diagnostic, "constraint_name", None) == (
        "uq_analysis_runs_session_idempotency_key"
    ):
        return True
    return (
        "UNIQUE constraint failed: analysis_runs.session_id, "
        "analysis_runs.idempotency_key"
    ) in str(error.orig)


def _persist_signal(
    db: DBSession,
    session_id: str,
    analysis_run_id: str,
    signal: Signal,
    messages_by_id: dict[str, Message],
) -> None:
    detection_event = DetectionEvent(
        session_id=session_id,
        analysis_run_id=analysis_run_id,
        detection_type=signal.detection_type,
        severity=signal.severity,
        confidence=signal.confidence,
        explanation=signal.explanation,
        timestamp=utc_now(),
        event_metadata=dict(signal.metadata),
        evidence_verified=True,
    )
    detection_event.related_messages = [
        messages_by_id[message_id]
        for message_id in signal.related_message_ids
        if message_id in messages_by_id
    ]
    analysis_repo.create_detection_event(db, detection_event)

    for evidence in signal.evidence:
        analysis_repo.create_detection_evidence(
            db,
            DetectionEvidence(
                detection_event_id=detection_event.id,
                message_id=evidence.message_id,
                tool_call_id=evidence.tool_call_id,
                tool_result_id=evidence.tool_result_id,
                evidence_role=evidence.role,
                excerpt=evidence.excerpt,
            ),
        )


def list_detection_events(
    db: DBSession, session_id: str, *, limit: int | None = None, offset: int = 0
) -> list[DetectionEvent]:
    get_session(db, session_id)
    return analysis_repo.list_detection_events_by_session(
        db, session_id, limit=limit, offset=offset
    )


def list_health_scores(
    db: DBSession, session_id: str, *, limit: int | None = None, offset: int = 0
) -> list[ContextHealthScore]:
    get_session(db, session_id)
    return analysis_repo.list_health_scores_by_session(
        db, session_id, limit=limit, offset=offset
    )


@dataclass(frozen=True)
class AnalysisStatus:
    """Whether a session's stored analysis still reflects its messages.

    Analysis runs only when explicitly triggered, so messages ingested
    afterwards are not covered by the stored detections or health score.
    Without this, the dashboard would keep presenting an old score as if
    it described the whole session -- a quieter version of the same
    "stale/absent data looks like good news" problem as a failed run.
    """

    latest_run: AnalysisRun | None
    analyzed_through_sequence: int | None
    latest_message_sequence: int | None
    message_count: int
    messages_since_analysis: int
    is_stale: bool
    has_been_analyzed: bool


def get_analysis_status(db: DBSession, session_id: str) -> AnalysisStatus:
    get_session(db, session_id)
    latest_run = analysis_repo.get_latest_run_by_session(db, session_id)
    latest_message_sequence = messages_repo.get_last_sequence_number(db, session_id)
    message_count = messages_repo.count_by_session(db, session_id)

    if latest_message_sequence == 0 and message_count == 0:
        latest_sequence: int | None = None
    else:
        latest_sequence = latest_message_sequence

    analyzed_through = latest_run.input_sequence_end if latest_run is not None else None

    if latest_run is None or latest_sequence is None:
        messages_since = 0
    elif analyzed_through is None:
        # The run analyzed an empty session; every message arrived after.
        messages_since = message_count
    else:
        messages_since = messages_repo.count_after_sequence(
            db, session_id, analyzed_through
        )

    return AnalysisStatus(
        latest_run=latest_run,
        analyzed_through_sequence=analyzed_through,
        latest_message_sequence=latest_sequence,
        message_count=message_count,
        messages_since_analysis=messages_since,
        is_stale=latest_run is not None and messages_since > 0,
        has_been_analyzed=latest_run is not None,
    )


def list_analysis_runs(
    db: DBSession, session_id: str, *, limit: int = 50
) -> list[AnalysisRun]:
    """Recent analysis runs, newest first.

    Lets a caller see whether the most recent run actually completed, so
    an incomplete run is never mistaken for a clean result.
    """
    get_session(db, session_id)
    return analysis_repo.list_runs_by_session(db, session_id, limit=limit)


def get_health_trend(db: DBSession, session_id: str) -> HealthTrendResult:
    """Trend the session's health score across every analysis-run checkpoint.

    Answers "was this session getting worse as it became longer?" by
    regressing `overall_score` against both checkpoint order and, where
    the underlying `AnalysisRun` recorded it, the number of messages
    analyzed at each checkpoint (`context_length`). See
    `app.analysis.health_trend` for the regression itself.
    """
    get_session(db, session_id)
    # Stored newest-first; the trend must be computed oldest-first.
    scores = list(reversed(analysis_repo.list_health_scores_by_session(db, session_id)))
    points = [
        HealthTrendPoint(
            measured_at=score.measured_at,
            overall_score=score.overall_score,
            context_length=(
                score.analysis_run.input_sequence_end
                if score.analysis_run is not None
                else None
            ),
        )
        for score in scores
    ]
    return analyze_health_trend(points)


def explain_latest_health_change(
    db: DBSession, session_id: str
) -> HealthChangeExplanation:
    """Explain the most recent health-score change in plain language.

    Compares the two most recent analysis runs' detection events (by
    type) and reports which problem categories increased, per
    `app.analysis.health_explain.explain_health_change`. Returns an
    `"initial"` explanation when fewer than one analysis run exists yet.
    """
    get_session(db, session_id)
    # Newest-first, as stored.
    scores = analysis_repo.list_health_scores_by_session(db, session_id)
    if not scores:
        return explain_health_change(
            current_overall_score=1.0,
            current_detection_types=[],
            previous_overall_score=None,
        )

    current = scores[0]
    current_types = analysis_repo.list_detection_types_by_run(
        db, current.analysis_run_id
    )

    if len(scores) < 2:
        return explain_health_change(
            current_overall_score=current.overall_score,
            current_detection_types=current_types,
        )

    previous = scores[1]
    previous_types = analysis_repo.list_detection_types_by_run(
        db, previous.analysis_run_id
    )
    return explain_health_change(
        current_overall_score=current.overall_score,
        current_detection_types=current_types,
        previous_overall_score=previous.overall_score,
        previous_detection_types=previous_types,
    )
