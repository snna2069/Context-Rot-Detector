from __future__ import annotations

import unicodedata
from dataclasses import replace
from datetime import UTC, datetime

from hypothesis import given
from hypothesis import strategies as st

from app.analysis.context import MessageView, SessionContext
from app.analysis.evidence import verify_signal_evidence
from app.analysis.signals import Evidence, Signal
from app.models import DetectionSeverity, DetectionType, MessageRole


def _normalize(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).split()).casefold()


def _signal(excerpt: str | None) -> Signal:
    return Signal(
        detector_name="test",
        detection_type=DetectionType.CONTRADICTION,
        severity=DetectionSeverity.MEDIUM,
        confidence=0.5,
        explanation="test",
        evidence=(Evidence(message_id="message-1", excerpt=excerpt),),
    )


@given(source=st.text(min_size=1), start=st.integers(min_value=0))
def test_verified_findings_always_have_source_backed_quotes(
    source: str, start: int
) -> None:
    start %= len(source)
    excerpt = source[start : start + 40]
    if not excerpt.strip():
        return
    context = SessionContext(
        session_id="session-1",
        messages=[
            MessageView(
                id="message-1",
                sequence_number=1,
                role=MessageRole.ASSISTANT,
                content=source,
                created_at=datetime.now(UTC),
            )
        ],
    )

    verified = verify_signal_evidence(context, _signal(excerpt))

    assert verified is not None
    assert verified.evidence[0].message_id == "message-1"
    assert verified.evidence[0].excerpt is not None
    assert _normalize(verified.evidence[0].excerpt) in _normalize(source)


@given(source=st.text(min_size=1), quote=st.text(min_size=1))
def test_findings_with_fabricated_quotes_are_rejected(source: str, quote: str) -> None:
    context = SessionContext(
        session_id="session-1",
        messages=[
            MessageView(
                id="message-1",
                sequence_number=1,
                role=MessageRole.ASSISTANT,
                content=source,
                created_at=datetime.now(UTC),
            )
        ],
    )
    signal = _signal(quote)

    verified = verify_signal_evidence(context, signal)

    normalized_quote = _normalize(quote)
    normalized_source = _normalize(source)
    if normalized_quote and normalized_quote in normalized_source:
        assert verified is not None
    else:
        assert verified is None


def test_missing_excerpt_is_filled_from_exact_source() -> None:
    context = SessionContext(
        session_id="session-1",
        messages=[
            MessageView(
                id="message-1",
                sequence_number=1,
                role=MessageRole.ASSISTANT,
                content="The verified source text.",
                created_at=datetime.now(UTC),
            )
        ],
    )

    verified = verify_signal_evidence(context, _signal(None))

    assert verified is not None
    assert verified.evidence[0].excerpt == "The verified source text."


def test_unknown_or_ambiguous_evidence_reference_is_rejected() -> None:
    context = SessionContext(session_id="session-1")
    unknown_source = _signal("fabricated")
    ambiguous = replace(
        unknown_source,
        evidence=(Evidence(message_id="message-1", tool_result_id="result-1"),),
    )

    assert verify_signal_evidence(context, unknown_source) is None
    assert verify_signal_evidence(context, ambiguous) is None
