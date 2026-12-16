"""Export and delete session-scoped user data."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from sqlalchemy.orm import Session as DBSession

from app.errors import SessionNotFoundError
from app.models import AgentSession
from app.repositories import analysis as analysis_repo
from app.repositories import messages as messages_repo
from app.repositories import tool_results as tool_results_repo
from app.repositories.sessions import get_by_id

MAX_EXPORT_MESSAGES = 10_000


def export_session(
    db: DBSession, session_id: str, output_format: str
) -> tuple[str, str, str]:
    session = get_by_id(db, session_id)
    if session is None:
        raise SessionNotFoundError(session_id)
    messages = messages_repo.list_by_session(
        db, session_id, limit=MAX_EXPORT_MESSAGES + 1
    )
    if len(messages) > MAX_EXPORT_MESSAGES:
        raise ValueError(
            f"Export is limited to {MAX_EXPORT_MESSAGES} messages per session."
        )
    results_by_call_id = {
        result.tool_call_id: result
        for result in tool_results_repo.list_by_session(db, session_id)
    }

    rows = []
    for message in messages:
        message_calls = []
        for call in message.tool_calls:
            result = results_by_call_id.get(call.id)
            message_calls.append(
                {
                    "id": call.id,
                    "tool_name": call.tool_name,
                    "arguments": call.arguments,
                    "result": (
                        {
                            "id": result.id,
                            "output": result.output,
                            "is_error": result.is_error,
                        }
                        if result is not None
                        else None
                    ),
                }
            )
        rows.append(
            {
                "id": message.id,
                "sequence_number": message.sequence_number,
                "role": str(message.role),
                "content": message.content,
                "created_at": message.created_at.isoformat(),
                "provider_message_id": message.provider_message_id,
                "message_metadata": message.message_metadata,
                "tool_calls": message_calls,
            }
        )

    if output_format == "csv":
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(
            stream,
            fieldnames=(
                "sequence_number",
                "role",
                "content",
                "created_at",
                "provider_message_id",
                "message_metadata",
                "tool_calls",
            ),
        )
        writer.writeheader()
        for row in rows:
            csv_row = {
                key: json.dumps(value, ensure_ascii=False, sort_keys=True)
                if isinstance(value, (dict, list))
                else value
                for key, value in row.items()
                if key != "id"
            }
            writer.writerow(
                {
                    key: _escape_csv_formula(str(value)) if value is not None else ""
                    for key, value in csv_row.items()
                }
            )
        return stream.getvalue(), "text/csv; charset=utf-8", f"{session_id}.csv"

    runs = analysis_repo.list_runs_by_session(db, session_id, limit=None)
    events = analysis_repo.list_detection_events_by_session(db, session_id)
    scores = analysis_repo.list_health_scores_by_session(db, session_id)
    payload: dict[str, Any] = {
        "session": {
            "id": session.id,
            "name": session.name,
            "status": str(session.status),
            "started_at": session.started_at.isoformat(),
            "ended_at": (
                session.ended_at.isoformat() if session.ended_at is not None else None
            ),
            "session_metadata": session.session_metadata,
        },
        "messages": rows,
        "analysis_runs": [
            {
                "id": run.id,
                "status": str(run.status),
                "analysis_version": run.analysis_version,
                "prompt_version": run.prompt_version,
                "provider_name": run.provider_name,
                "model_name": run.model_name,
                "llm_call_count": run.llm_call_count,
                "detector_outcomes": run.detector_outcomes,
                "created_at": run.created_at.isoformat(),
            }
            for run in runs
        ],
        "detection_events": [
            {
                "id": event.id,
                "analysis_run_id": event.analysis_run_id,
                "detection_type": str(event.detection_type),
                "severity": str(event.severity),
                "confidence": event.confidence,
                "explanation": event.explanation,
                "timestamp": event.timestamp.isoformat(),
                "evidence": [
                    {
                        "message_id": evidence.message_id,
                        "tool_call_id": evidence.tool_call_id,
                        "tool_result_id": evidence.tool_result_id,
                        "evidence_role": evidence.evidence_role,
                        "excerpt": evidence.excerpt,
                    }
                    for evidence in event.evidence
                ],
            }
            for event in events
            if event.evidence_verified
        ],
        "health_scores": [
            {
                "analysis_run_id": score.analysis_run_id,
                "overall_score": score.overall_score,
                "relevance_score": score.relevance_score,
                "consistency_score": score.consistency_score,
                "instruction_adherence_score": score.instruction_adherence_score,
                "information_retention_score": score.information_retention_score,
                "tool_utilization_score": score.tool_utilization_score,
                "hallucination_risk_score": score.hallucination_risk_score,
                "measured_at": score.measured_at.isoformat(),
            }
            for score in scores
        ],
    }
    return (
        json.dumps(payload, ensure_ascii=False, indent=2),
        "application/json",
        f"{session_id}.json",
    )


def delete_session(db: DBSession, session_id: str) -> None:
    session: AgentSession | None = get_by_id(db, session_id)
    if session is None:
        raise SessionNotFoundError(session_id)
    db.delete(session)
    db.commit()


def _escape_csv_formula(value: str) -> str:
    if value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value
