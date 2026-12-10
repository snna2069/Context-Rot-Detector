"""Model context-limit registry.

Every limit is advisory and must have a source and reviewed date before use.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelContextLimit:
    name: str
    context_tokens: int
    source: str
    reviewed_at: str


MODEL_CONTEXT_LIMITS = {
    "gpt-4.1": ModelContextLimit(
        name="gpt-4.1",
        context_tokens=1_047_576,
        source="https://platform.openai.com/docs/models/gpt-4.1",
        reviewed_at="2026-12-10",
    ),
    "gpt-4o": ModelContextLimit(
        name="gpt-4o",
        context_tokens=128_000,
        source="https://platform.openai.com/docs/models/gpt-4o",
        reviewed_at="2026-12-10",
    ),
    "claude-3-7-sonnet": ModelContextLimit(
        name="claude-3-7-sonnet",
        context_tokens=200_000,
        source="https://docs.anthropic.com/en/docs/about-claude/models",
        reviewed_at="2026-12-10",
    ),
}


def resolve_context_limit(model_name: str | None) -> int | None:
    if model_name is None:
        return None
    normalized = model_name.lower().strip()
    record = MODEL_CONTEXT_LIMITS.get(normalized)
    return record.context_tokens if record is not None else None
