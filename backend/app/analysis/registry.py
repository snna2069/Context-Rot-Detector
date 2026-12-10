"""Detector registry and declared operational metadata."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from app.analysis.context import SessionContext
from app.analysis.signals import Signal
from app.models import DetectionType


class DetectorCost(StrEnum):
    FREE = "free"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass(frozen=True)
class DetectorManifest:
    name: str
    description: str
    required_inputs: tuple[str, ...]
    cost: DetectorCost
    deterministic: bool
    known_failure_modes: tuple[str, ...]
    detection_types: frozenset[DetectionType]


class RegisteredDetector(Protocol):
    name: str
    detection_types: frozenset[DetectionType]
    manifest: DetectorManifest

    def detect(self, context: SessionContext) -> list[Signal]: ...


class DetectorRegistry:
    def __init__(self) -> None:
        self._detectors: dict[str, RegisteredDetector] = {}
        self._manifests: dict[str, DetectorManifest] = {}

    def register(
        self, detector: RegisteredDetector, manifest: DetectorManifest
    ) -> RegisteredDetector:
        if detector.name != manifest.name:
            raise ValueError(
                f"Detector name {detector.name!r} does not match manifest "
                f"name {manifest.name!r}"
            )
        if manifest.detection_types != detector.detection_types:
            raise ValueError(
                f"Detection types for {detector.name!r} do not match its manifest"
            )
        detector.manifest = manifest
        self._detectors[manifest.name] = detector
        self._manifests[manifest.name] = manifest
        return detector

    def list(self) -> list[RegisteredDetector]:
        return [self._detectors[name] for name in sorted(self._detectors)]

    def manifests(self) -> tuple[DetectorManifest, ...]:
        return tuple(self._manifests[name] for name in sorted(self._manifests))

    def manifest_for(self, name: str) -> DetectorManifest | None:
        return self._manifests.get(name)
