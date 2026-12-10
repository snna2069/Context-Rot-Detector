"""Citation validation for detector outputs."""

from __future__ import annotations

import json
import unicodedata
from dataclasses import replace

from app.analysis.context import SessionContext
from app.analysis.signals import Signal

MAX_GENERATED_EXCERPT_LENGTH = 200


def verify_signal_evidence(context: SessionContext, signal: Signal) -> Signal | None:
    """Return a signal with validated source excerpts, or reject it.

    An omitted excerpt is filled from the referenced source by the server.
    A supplied excerpt must match its source after Unicode and whitespace
    normalization; unsupported or ambiguous references reject the signal.
    """
    sources: dict[tuple[str, str], str] = {}
    for message in context.messages:
        sources[("message_id", message.id)] = message.content
        for tool_call in message.tool_calls:
            sources[("tool_call_id", tool_call.id)] = json.dumps(
                {"tool_name": tool_call.tool_name, "arguments": tool_call.arguments},
                ensure_ascii=False,
                sort_keys=True,
                default=str,
            )
            if tool_call.result is not None:
                sources[("tool_result_id", tool_call.result.id)] = json.dumps(
                    tool_call.result.output,
                    ensure_ascii=False,
                    sort_keys=True,
                    default=str,
                )

    if not signal.evidence:
        return None

    verified_evidence = []
    for evidence in signal.evidence:
        references = [
            (field, value)
            for field, value in (
                ("message_id", evidence.message_id),
                ("tool_call_id", evidence.tool_call_id),
                ("tool_result_id", evidence.tool_result_id),
            )
            if value is not None
        ]
        if len(references) != 1:
            return None
        source = sources.get(references[0])
        if source is None:
            return None

        excerpt = evidence.excerpt
        if excerpt is None:
            excerpt = source[:MAX_GENERATED_EXCERPT_LENGTH]
        if not excerpt.strip() or not _contains_normalized(source, excerpt):
            return None
        verified_evidence.append(replace(evidence, excerpt=excerpt))

    return replace(signal, evidence=tuple(verified_evidence))


def _normalize_quote(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).split()).casefold()


def _contains_normalized(source: str, excerpt: str) -> bool:
    normalized_excerpt = _normalize_quote(excerpt)
    return bool(normalized_excerpt) and normalized_excerpt in _normalize_quote(source)
