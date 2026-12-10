from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session as DBSession

from app.auth import require_api_key
from app.database import get_db
from app.schemas.analysis import (
    AnalysisRunRead,
    AnalysisRunResult,
    AnalysisStatusRead,
    ContextHealthScoreRead,
    DetectionEventRead,
    HealthChangeExplanationRead,
    HealthTrendPointRead,
    HealthTrendRead,
)
from app.services import analysis as analysis_service

router = APIRouter(
    prefix="/sessions", tags=["analysis"], dependencies=[Depends(require_api_key)]
)


@router.post("/{session_id}/analyze", response_model=AnalysisRunResult, status_code=201)
def analyze_session(
    session_id: str,
    idempotency_key: str | None = Header(
        default=None,
        alias="Idempotency-Key",
        min_length=1,
        max_length=255,
        description="Optional key that makes analysis retries return the same run.",
    ),
    db: DBSession = Depends(get_db),
) -> AnalysisRunResult:
    if idempotency_key is not None:
        idempotency_key = idempotency_key.strip()
        if not idempotency_key:
            raise HTTPException(
                status_code=400, detail="Idempotency-Key cannot be blank."
            )
    run = analysis_service.run_analysis(db, session_id, idempotency_key=idempotency_key)
    health_score = run.health_scores[0] if run.health_scores else None
    return AnalysisRunResult(
        analysis_run=AnalysisRunRead.model_validate(run),
        detection_events=[
            DetectionEventRead.from_orm_event(event)
            for event in run.detection_events
            if event.evidence_verified
        ],
        health_score=(
            ContextHealthScoreRead.model_validate(health_score)
            if health_score is not None
            else None
        ),
    )


@router.get("/{session_id}/detection-events", response_model=list[DetectionEventRead])
def list_detection_events(
    session_id: str,
    limit: int = Query(default=500, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: DBSession = Depends(get_db),
) -> list[DetectionEventRead]:
    events = analysis_service.list_detection_events(
        db, session_id, limit=limit, offset=offset
    )
    return [DetectionEventRead.from_orm_event(event) for event in events]


@router.get("/{session_id}/analysis-status", response_model=AnalysisStatusRead)
def get_analysis_status(
    session_id: str, db: DBSession = Depends(get_db)
) -> AnalysisStatusRead:
    """Whether the stored analysis still covers the whole session.

    Lets a client distinguish "analysed and clean" from "analysed a while
    ago, and N messages have arrived since" -- the latter says nothing
    about those newer messages.
    """
    status = analysis_service.get_analysis_status(db, session_id)
    return AnalysisStatusRead(
        latest_run=(
            AnalysisRunRead.model_validate(status.latest_run)
            if status.latest_run is not None
            else None
        ),
        analyzed_through_sequence=status.analyzed_through_sequence,
        latest_message_sequence=status.latest_message_sequence,
        message_count=status.message_count,
        messages_since_analysis=status.messages_since_analysis,
        is_stale=status.is_stale,
        has_been_analyzed=status.has_been_analyzed,
    )


@router.get("/{session_id}/analysis-runs", response_model=list[AnalysisRunRead])
def list_analysis_runs(
    session_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    db: DBSession = Depends(get_db),
) -> list[AnalysisRunRead]:
    """Recent analysis runs, newest first.

    Exposes `status`, `error_message`, and `failed_detectors` so a client
    can tell whether the stored detections/health score came from a run
    where every detector actually completed. A `partial` or `failed` run
    means absent signals are unknown, not absent.
    """
    runs = analysis_service.list_analysis_runs(db, session_id, limit=limit)
    return [AnalysisRunRead.model_validate(run) for run in runs]


@router.get("/{session_id}/health-scores", response_model=list[ContextHealthScoreRead])
def list_health_scores(
    session_id: str,
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: DBSession = Depends(get_db),
) -> list[ContextHealthScoreRead]:
    scores = analysis_service.list_health_scores(
        db, session_id, limit=limit, offset=offset
    )
    return [ContextHealthScoreRead.model_validate(score) for score in scores]


@router.get("/{session_id}/health-trend", response_model=HealthTrendRead)
def get_health_trend(
    session_id: str, db: DBSession = Depends(get_db)
) -> HealthTrendRead:
    """Answers "was this session getting worse as it became longer?".

    Combines the score trend across every stored checkpoint
    (`app.analysis.health_trend`) with a plain-language explanation of
    the most recent change (`app.analysis.health_explain`), both derived
    directly from stored `ContextHealthScore`/`DetectionEvent` rows.
    """
    trend = analysis_service.get_health_trend(db, session_id)
    explanation = analysis_service.explain_latest_health_change(db, session_id)
    return HealthTrendRead(
        direction=trend.direction,
        slope_per_checkpoint=trend.slope_per_checkpoint,
        slope_per_context_length=trend.slope_per_context_length,
        is_degrading_with_length=trend.is_degrading_with_length,
        summary=trend.summary,
        points=[
            HealthTrendPointRead(
                measured_at=p.measured_at,
                overall_score=p.overall_score,
                context_length=p.context_length,
            )
            for p in trend.points
        ],
        explanation=HealthChangeExplanationRead(
            direction=explanation.direction,
            score_delta=explanation.score_delta,
            reasons=list(explanation.reasons),
            headline=explanation.headline,
        ),
    )
