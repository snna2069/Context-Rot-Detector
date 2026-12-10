"""Deterministic needle-recall probes using explicitly marked canary facts."""

from __future__ import annotations

import re

from app.analysis.context import SessionContext
from app.analysis.signals import Evidence, Signal
from app.models import DetectionSeverity, DetectionType, MessageRole

CANARY_PATTERN = re.compile(r"\[CANARY\s+FACT:\s*(.+?)\]", re.IGNORECASE)


class NeedleRecallDetector:
    name = "needle_recall"
    detection_types = frozenset({DetectionType.NEEDLE_RECALL})

    def detect(self, context: SessionContext) -> list[Signal]:
        signals: list[Signal] = []
        for message in context.messages:
            if message.role not in {
                MessageRole.SYSTEM,
                MessageRole.DEVELOPER,
                MessageRole.USER,
            }:
                continue
            for match in CANARY_PATTERN.finditer(message.content):
                fact = match.group(1).strip()
                later_assistant = [
                    item
                    for item in context.messages
                    if item.role == MessageRole.ASSISTANT
                    and item.sequence_number > message.sequence_number
                ]
                recalled = any(
                    fact.casefold() in item.content.casefold()
                    for item in later_assistant
                )
                if recalled:
                    continue
                evidence_message = later_assistant[-1] if later_assistant else message
                distance = evidence_message.sequence_number - message.sequence_number
                signals.append(
                    Signal(
                        detector_name=self.name,
                        detection_type=DetectionType.NEEDLE_RECALL,
                        severity=DetectionSeverity.MEDIUM,
                        confidence=0.75,
                        explanation=(
                            f"Canary fact '{fact}' at sequence "
                            f"{message.sequence_number} was not recalled by any "
                            f"assistant turn within sequence distance {distance}."
                        ),
                        evidence=(
                            Evidence(
                                message_id=message.id,
                                excerpt=match.group(0),
                                role="canary_fact",
                            ),
                            Evidence(
                                message_id=evidence_message.id,
                                excerpt=evidence_message.content[:200],
                                role="recall_probe",
                            ),
                        ),
                        related_message_ids=(message.id, evidence_message.id),
                        metadata={"canary": fact, "distance": distance},
                    )
                )
        return signals
