"""Conservative context-window utilization probe."""

from __future__ import annotations

from app.analysis.context import SessionContext
from app.analysis.signals import Evidence, Signal
from app.models import DetectionSeverity, DetectionType

START_WARNING_RATIO = 0.75


class ContextPressureDetector:
    name = "context_pressure"
    detection_types = frozenset({DetectionType.CONTEXT_PRESSURE})

    def detect(self, context: SessionContext) -> list[Signal]:
        if context.context_window_limit is None:
            return []
        estimated_tokens = sum(
            max(1, len(message.content) // 4) for message in context.messages
        )
        utilization = estimated_tokens / context.context_window_limit
        if utilization < START_WARNING_RATIO:
            return []
        latest = context.messages[-1]
        severity = (
            DetectionSeverity.HIGH if utilization >= 0.9 else DetectionSeverity.MEDIUM
        )
        return [
            Signal(
                detector_name=self.name,
                detection_type=DetectionType.CONTEXT_PRESSURE,
                severity=severity,
                confidence=min(0.9, 0.6 + utilization * 0.3),
                explanation=(
                    f"Approximate stored text is {estimated_tokens} tokens, "
                    f"{utilization:.1%} of the configured "
                    f"{context.context_window_limit}-token context limit."
                ),
                evidence=(
                    Evidence(
                        message_id=latest.id,
                        excerpt=latest.content[:200],
                        role="latest_context",
                    ),
                ),
                related_message_ids=(latest.id,),
                metadata={
                    "estimated_tokens": estimated_tokens,
                    "context_window_limit": context.context_window_limit,
                    "utilization": round(utilization, 4),
                    "model_name": context.model_name,
                },
            )
        ]
