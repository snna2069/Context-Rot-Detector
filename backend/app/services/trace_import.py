"""Persist validated imported traces atomically."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DBSession

from app.errors import ConcurrentIngestionError
from app.ingestion.trace_import import parse_trace
from app.models import AgentSession, Message, utc_now
from app.schemas.trace_import import TraceImportRequest


def import_trace(
    db: DBSession, payload: TraceImportRequest
) -> tuple[AgentSession, int]:
    messages = parse_trace(payload)
    provider_ids = [
        message.provider_message_id
        for message in messages
        if message.provider_message_id is not None
    ]
    if len(provider_ids) != len(set(provider_ids)):
        raise ValueError("The trace contains duplicate provider message IDs.")

    started_at = min(
        (message.created_at for message in messages if message.created_at is not None),
        default=utc_now(),
    )
    metadata = {
        **payload.session_metadata,
        "source": "import",
        "import_format": payload.format,
    }
    session = AgentSession(
        name=payload.name.strip(),
        started_at=started_at,
        session_metadata=metadata,
    )
    db.add(session)
    try:
        db.flush()
        db.add_all(
            [
                Message(
                    session_id=session.id,
                    sequence_number=sequence,
                    role=message.role,
                    content=message.content,
                    created_at=(
                        message.created_at
                        or started_at + timedelta(microseconds=sequence - 1)
                    ),
                    provider_message_id=message.provider_message_id,
                    message_metadata=message.message_metadata,
                )
                for sequence, message in enumerate(messages, start=1)
            ]
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConcurrentIngestionError(
            "The imported trace could not be persisted."
        ) from exc
    db.refresh(session)
    return session, len(messages)
