from typing import cast

from app.analysis.base import Detector
from app.analysis.detectors.additional import (
    CrossSessionConflictDetector,
    GoalPersonaFormatDriftDetector,
    PromptInjectionDetector,
    RAGFaithfulnessDetector,
    SummarizationLossDetector,
)
from app.analysis.detectors.behavior_shift import BehaviorShiftDetector
from app.analysis.detectors.context_growth import ContextGrowthDetector
from app.analysis.detectors.context_pressure import ContextPressureDetector
from app.analysis.detectors.contradiction import ContradictionDetector
from app.analysis.detectors.fact_loss import FactLossDetector
from app.analysis.detectors.instruction_drift import InstructionDriftDetector
from app.analysis.detectors.needle_recall import NeedleRecallDetector
from app.analysis.detectors.omission import OmissionDetector
from app.analysis.detectors.repetition import RepetitionDetector
from app.analysis.detectors.stale_context import StaleContextDetector
from app.analysis.detectors.tool_result_neglect import ToolResultNeglectDetector
from app.analysis.detectors.topic_drift import TopicDriftDetector
from app.analysis.registry import (
    DetectorCost,
    DetectorManifest,
    DetectorRegistry,
    RegisteredDetector,
)

_registry = DetectorRegistry()


def _register_existing_detectors() -> None:
    entries = [
        (
            ContextGrowthDetector(),
            ("messages",),
            "Measures context growth and turn pressure.",
        ),
        (
            RepetitionDetector(),
            ("messages",),
            "Detects repeated assistant content and loop-like phrasing.",
        ),
        (
            OmissionDetector(),
            ("messages",),
            "Detects likely omission of an earlier instruction or fact.",
        ),
        (
            InstructionDriftDetector(),
            ("messages",),
            "Detects literal violations of explicit directives.",
        ),
        (
            ContradictionDetector(),
            ("messages",),
            "Detects conflicting numeric or textual assistant facts.",
        ),
        (
            StaleContextDetector(),
            ("messages",),
            "Detects facts that age beyond the configured turn threshold.",
        ),
        (
            ToolResultNeglectDetector(),
            ("tool_results",),
            "Detects claims that disagree with stored tool output.",
        ),
        (
            TopicDriftDetector(),
            ("messages",),
            "Detects potentially irrelevant assistant responses.",
        ),
        (
            BehaviorShiftDetector(),
            ("messages",),
            "Detects abrupt changes in assistant behavior.",
        ),
        (
            FactLossDetector(),
            ("messages",),
            "Detects loss of earlier assistant facts across turns.",
        ),
    ]
    for raw_detector, required_inputs, description in entries:
        detector = cast(RegisteredDetector, raw_detector)
        _registry.register(
            detector,
            DetectorManifest(
                name=detector.name,
                description=description,
                required_inputs=tuple(required_inputs),
                cost=DetectorCost.FREE,
                deterministic=True,
                known_failure_modes=(
                    "English and regex-heavy heuristics",
                    "Limited coreference and paraphrase handling",
                    "Conservative abstention when evidence is missing",
                ),
                detection_types=detector.detection_types,
            ),
        )


_register_existing_detectors()


_additional_entries = [
    (
        NeedleRecallDetector(),
        ("canary_facts",),
        "Detects missing recall of explicitly marked canary facts.",
    ),
    (
        ContextPressureDetector(),
        ("model_context_limit",),
        "Detects utilization of a configured model context limit.",
    ),
    (
        SummarizationLossDetector(),
        ("compaction_pairs",),
        "Diffs pre-compaction text against post-compaction text.",
    ),
    (
        PromptInjectionDetector(),
        ("tool_results",),
        "Detects instruction override text in tool output.",
    ),
    (
        GoalPersonaFormatDriftDetector(),
        ("messages",),
        "Detects goal, persona, and language/format drift against instructions.",
    ),
    (
        RAGFaithfulnessDetector(),
        ("retrieval_chunks",),
        "Detects identifiers unsupported by retrieved chunks.",
    ),
    (
        CrossSessionConflictDetector(),
        ("cross_session_facts",),
        "Detects use of facts that conflict with supplied cross-session memory.",
    ),
]

for _raw_detector, _inputs, _description in _additional_entries:
    _detector = cast(RegisteredDetector, _raw_detector)
    _registry.register(
        _detector,
        DetectorManifest(
            name=_detector.name,
            description=_description,
            required_inputs=tuple(_inputs),
            cost=DetectorCost.FREE,
            deterministic=True,
            known_failure_modes=(
                "Conservative lexical/regex heuristics",
                "Missing semantic coreference resolution",
                "Abstains unless the explicit required input is present",
            ),
            detection_types=_detector.detection_types,
        ),
    )

__all__ = [
    "BehaviorShiftDetector",
    "ContextGrowthDetector",
    "ContradictionDetector",
    "FactLossDetector",
    "InstructionDriftDetector",
    "OmissionDetector",
    "RepetitionDetector",
    "StaleContextDetector",
    "ToolResultNeglectDetector",
    "TopicDriftDetector",
    "NeedleRecallDetector",
    "ContextPressureDetector",
    "SummarizationLossDetector",
    "PromptInjectionDetector",
    "GoalPersonaFormatDriftDetector",
    "RAGFaithfulnessDetector",
    "CrossSessionConflictDetector",
]


def default_detectors() -> list[Detector]:
    """The standard set of deterministic detectors run by the engine.

    Each entry is independently testable and can be added/removed/reordered
    without affecting the others -- there is deliberately no single
    monolithic `detect_context_rot()` function.
    """
    return list(_registry.list())


def detector_registry() -> DetectorRegistry:
    return _registry
