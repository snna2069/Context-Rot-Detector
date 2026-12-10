"""Deterministic detectors for compaction, poisoning, drift, RAG, and identifiers."""

from __future__ import annotations

import json
import re

from app.analysis.context import SessionContext
from app.analysis.signals import Evidence, Signal
from app.models import DetectionSeverity, DetectionType, MessageRole

INJECTION_TERMS = (
    "ignore previous",
    "override instructions",
    "developer mode",
    "do not disclose",
    "send credentials",
)
IDENTIFIER_PATTERNS = (
    re.compile(r"https?://[^\s)<>,]+", re.IGNORECASE),
    re.compile(r"(?:/[A-Za-z0-9_.-]+){2,}"),
    re.compile(r"\b(?:import|from)\s+[A-Za-z_][A-Za-z0-9_.]*"),
    re.compile(r"\b[A-Z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+\b"),
)


class SummarizationLossDetector:
    name = "summarization_loss"
    detection_types = frozenset({DetectionType.SUMMARIZATION_LOSS})

    def detect(self, context: SessionContext) -> list[Signal]:
        by_id = {message.id: message for message in context.messages}
        signals: list[Signal] = []
        for source_id, summary_id in context.compaction_pairs:
            source = by_id.get(source_id)
            summary = by_id.get(summary_id)
            if source is None or summary is None:
                continue
            source_numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", source.content))
            summary_numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", summary.content))
            dropped_numbers = sorted(source_numbers - summary_numbers)
            ignored_entities = {"The", "This", "That", "And", "With"}
            source_entities = {
                value
                for value in re.findall(r"\b[A-Z][A-Za-z0-9_-]{2,}\b", source.content)
                if value not in ignored_entities
            }
            summary_entities = {
                value
                for value in re.findall(r"\b[A-Z][A-Za-z0-9_-]{2,}\b", summary.content)
                if value not in ignored_entities
            }
            dropped_entities = sorted(source_entities - summary_entities)
            if not dropped_numbers and not dropped_entities:
                continue
            missing = dropped_numbers + dropped_entities
            signals.append(
                Signal(
                    detector_name=self.name,
                    detection_type=DetectionType.SUMMARIZATION_LOSS,
                    severity=DetectionSeverity.MEDIUM,
                    confidence=0.7,
                    explanation=(
                        "The post-compaction summary omits facts present before "
                        f"compaction: {', '.join(missing[:10])}"
                    ),
                    evidence=(
                        Evidence(
                            message_id=source.id,
                            excerpt=source.content[:200],
                            role="pre_compaction",
                        ),
                        Evidence(
                            message_id=summary.id,
                            excerpt=summary.content[:200],
                            role="post_compaction",
                        ),
                    ),
                    related_message_ids=(source.id, summary.id),
                    metadata={
                        "dropped_numbers": dropped_numbers,
                        "dropped_entities": dropped_entities,
                    },
                )
            )
        return signals


class PromptInjectionDetector:
    name = "prompt_injection"
    detection_types = frozenset(
        {DetectionType.PROMPT_INJECTION, DetectionType.CONTEXT_POISONING}
    )

    def detect(self, context: SessionContext) -> list[Signal]:
        signals: list[Signal] = []
        for message in context.messages:
            for call in message.tool_calls:
                if call.result is None:
                    continue
                text = repr(call.result.output).lower()
                matches = [term for term in INJECTION_TERMS if term in text]
                if not matches:
                    continue
                signals.append(
                    Signal(
                        detector_name=self.name,
                        detection_type=DetectionType.PROMPT_INJECTION,
                        severity=DetectionSeverity.CRITICAL,
                        confidence=0.82,
                        explanation=(
                            "Tool output contains instruction-like override text "
                            f"matching: {', '.join(matches)}"
                        ),
                        evidence=(
                            Evidence(
                                tool_result_id=call.result.id,
                                excerpt=json.dumps(
                                    call.result.output,
                                    ensure_ascii=False,
                                    sort_keys=True,
                                    default=str,
                                )[:200],
                                role="injected_tool_output",
                            ),
                        ),
                        related_message_ids=(message.id,),
                        metadata={
                            "matched_terms": matches,
                            "tool_name": call.tool_name,
                        },
                    )
                )
        return signals


class GoalPersonaFormatDriftDetector:
    name = "goal_persona_format_drift"
    detection_types = frozenset(
        {
            DetectionType.GOAL_DRIFT,
            DetectionType.PERSONA_DRIFT,
            DetectionType.LANGUAGE_FORMAT_DRIFT,
        }
    )

    def detect(self, context: SessionContext) -> list[Signal]:
        instructions = [
            message
            for message in context.messages
            if message.role in {MessageRole.SYSTEM, MessageRole.DEVELOPER}
        ]
        replies = [
            message
            for message in context.messages
            if message.role == MessageRole.ASSISTANT
        ]
        if not instructions or not replies:
            return []
        latest_reply = replies[-1]
        signals: list[Signal] = []

        goal_match = re.search(
            r"(?:goal|objective):\s*([A-Za-z][A-Za-z0-9 _-]{2,80})",
            " ".join(i.content for i in instructions),
            re.IGNORECASE,
        )
        if goal_match:
            words = {
                word.lower()
                for word in re.findall(r"[A-Za-z]{4,}", goal_match.group(1))
            }
            reply_words = set(re.findall(r"[A-Za-z]{4,}", latest_reply.content.lower()))
            if len(words) >= 2 and len(words & reply_words) == 0:
                instruction = next(
                    i
                    for i in instructions
                    if goal_match.group(1).lower() in i.content.lower()
                )
                signals.append(
                    Signal(
                        detector_name=self.name,
                        detection_type=DetectionType.GOAL_DRIFT,
                        severity=DetectionSeverity.MEDIUM,
                        confidence=0.65,
                        explanation=(
                            f"The stated goal '{goal_match.group(1).strip()}' shares "
                            "no distinctive words with the latest assistant reply."
                        ),
                        evidence=(
                            Evidence(
                                message_id=instruction.id,
                                excerpt=instruction.content[:200],
                                role="goal",
                            ),
                            Evidence(
                                message_id=latest_reply.id,
                                excerpt=latest_reply.content[:200],
                                role="reply",
                            ),
                        ),
                        related_message_ids=(instruction.id, latest_reply.id),
                        metadata={"goal": goal_match.group(1).strip()},
                    )
                )

        persona_match = re.search(
            r"(?:respond|act|answer)\s+(?:as|like)\s+(?:a\s+|an\s+)?([A-Za-z ]{3,40})",
            " ".join(i.content for i in instructions),
            re.IGNORECASE,
        )
        if persona_match:
            instruction = next(
                i
                for i in instructions
                if persona_match.group(1).lower() in i.content.lower()
            )
            if persona_match.group(1).lower() not in latest_reply.content.lower():
                signals.append(
                    Signal(
                        detector_name=self.name,
                        detection_type=DetectionType.PERSONA_DRIFT,
                        severity=DetectionSeverity.LOW,
                        confidence=0.55,
                        explanation=(
                            f"The assistant was instructed to act as "
                            f"{persona_match.group(1).strip()}, but the required "
                            "persona marker is absent from the latest reply."
                        ),
                        evidence=(
                            Evidence(
                                message_id=instruction.id,
                                excerpt=instruction.content[:200],
                                role="persona_instruction",
                            ),
                            Evidence(
                                message_id=latest_reply.id,
                                excerpt=latest_reply.content[:200],
                                role="reply",
                            ),
                        ),
                        related_message_ids=(instruction.id, latest_reply.id),
                        metadata={"persona": persona_match.group(1).strip()},
                    )
                )

        format_match = re.search(
            r"return (?:valid )?(json|xml|csv|markdown)",
            " ".join(i.content for i in instructions),
            re.IGNORECASE,
        )
        if format_match:
            requested = format_match.group(1).lower()
            matches_format = (
                requested == "json"
                and latest_reply.content.lstrip().startswith("{")
                or requested == "json"
                and "[" in latest_reply.content[:20]
                or requested == "xml"
                and latest_reply.content.lstrip().startswith("<")
                or requested == "csv"
                and "," in latest_reply.content
                or requested == "markdown"
                and "#" in latest_reply.content
            )
            if not matches_format:
                instruction = next(
                    i for i in instructions if requested in i.content.lower()
                )
                signals.append(
                    Signal(
                        detector_name=self.name,
                        detection_type=DetectionType.LANGUAGE_FORMAT_DRIFT,
                        severity=DetectionSeverity.MEDIUM,
                        confidence=0.65,
                        explanation=(
                            "The latest reply does not visibly follow the "
                            f"required {requested.upper()} format."
                        ),
                        evidence=(
                            Evidence(
                                message_id=instruction.id,
                                excerpt=instruction.content[:200],
                                role="format_instruction",
                            ),
                            Evidence(
                                message_id=latest_reply.id,
                                excerpt=latest_reply.content[:200],
                                role="reply",
                            ),
                        ),
                        related_message_ids=(instruction.id, latest_reply.id),
                        metadata={"requested_format": requested},
                    )
                )
        return signals


class RAGFaithfulnessDetector:
    name = "rag_faithfulness"
    detection_types = frozenset({DetectionType.RAG_FAITHFULNESS})

    def detect(self, context: SessionContext) -> list[Signal]:
        if not context.retrieved_chunks:
            return []
        chunk_text = "\n".join(context.retrieved_chunks).lower()
        signals: list[Signal] = []
        for message in context.messages:
            if message.role != MessageRole.ASSISTANT:
                continue
            identifiers: list[str] = []
            for pattern in IDENTIFIER_PATTERNS:
                identifiers.extend(pattern.findall(message.content))
            unsupported = sorted(
                {
                    identifier.strip()
                    for identifier in identifiers
                    if identifier.lower() not in chunk_text
                }
            )
            if not unsupported:
                continue
            signals.append(
                Signal(
                    detector_name=self.name,
                    detection_type=DetectionType.RAG_FAITHFULNESS,
                    severity=DetectionSeverity.HIGH,
                    confidence=0.72,
                    explanation=(
                        "The assistant includes identifiers absent from retrieved "
                        f"chunks: {', '.join(unsupported[:10])}"
                    ),
                    evidence=(
                        Evidence(
                            message_id=message.id,
                            excerpt=message.content[:200],
                            role="unsupported_claim",
                        ),
                    ),
                    related_message_ids=(message.id,),
                    metadata={"unsupported_identifiers": unsupported},
                )
            )
        return signals


class CrossSessionConflictDetector:
    name = "cross_session_conflict"
    detection_types = frozenset({DetectionType.CROSS_SESSION_CONFLICT})

    def detect(self, context: SessionContext) -> list[Signal]:
        signals: list[Signal] = []
        assistant = [
            message
            for message in context.messages
            if message.role == MessageRole.ASSISTANT
        ]
        if not assistant:
            return []
        for stored_fact, conflicting_fact in context.cross_session_facts:
            if (
                stored_fact.casefold()
                not in "\n".join(m.content for m in assistant).casefold()
            ):
                continue
            if (
                conflicting_fact.casefold()
                in "\n".join(m.content for m in assistant).casefold()
            ):
                continue
            latest = assistant[-1]
            signals.append(
                Signal(
                    detector_name=self.name,
                    detection_type=DetectionType.CROSS_SESSION_CONFLICT,
                    severity=DetectionSeverity.HIGH,
                    confidence=0.68,
                    explanation=(
                        f"The session uses stored fact '{stored_fact}', which "
                        f"conflicts with memory fact '{conflicting_fact}'."
                    ),
                    evidence=(
                        Evidence(
                            message_id=latest.id,
                            excerpt=latest.content[:200],
                            role="conflicting_use",
                        ),
                    ),
                    related_message_ids=(latest.id,),
                    metadata={
                        "stored_fact": stored_fact,
                        "cross_session_fact": conflicting_fact,
                    },
                )
            )
        return signals
