"""Adapters for importing normalized JSONL and OpenAI chat-message traces."""

from __future__ import annotations

import json
from typing import Any

from pydantic import ValidationError

from app.schemas.messages import MessageCreate
from app.schemas.trace_import import TraceImportRequest

MAX_IMPORTED_MESSAGES = 10_000


class TraceImportError(ValueError):
    """A trace could not be mapped to the supported message model."""


def parse_trace(payload: TraceImportRequest) -> list[MessageCreate]:
    if payload.format == "jsonl":
        rows = _parse_jsonl(payload.content)
    else:
        rows = _parse_openai(payload.content)

    if not rows:
        raise TraceImportError("The trace contains no importable messages.")
    if len(rows) > MAX_IMPORTED_MESSAGES:
        raise TraceImportError(
            f"The trace contains more than {MAX_IMPORTED_MESSAGES} messages."
        )

    messages: list[MessageCreate] = []
    for index, row in enumerate(rows, start=1):
        if "tool_calls" in row:
            raise TraceImportError(
                f"Message {index} contains tool_calls; tool-call import is not "
                "supported yet, so import was rejected to avoid data loss."
            )
        role = row.get("role")
        if isinstance(role, str) and role in {"tool", "function"}:
            raise TraceImportError(
                f"Message {index} is a tool result; tool-call/result import is "
                "not supported yet, so import was rejected to avoid data loss."
            )
        if "message_metadata" in row and not isinstance(row["message_metadata"], dict):
            raise TraceImportError(f"Message {index} has non-object message_metadata.")
        message_data: dict[str, Any] = {
            "role": row.get("role"),
            "content": row.get("content"),
        }
        provider_id = row.get("provider_message_id", row.get("id"))
        if provider_id is not None:
            message_data["provider_message_id"] = provider_id
        if row.get("created_at") is not None:
            message_data["created_at"] = row["created_at"]
        metadata = row.get("message_metadata", {})
        message_data["message_metadata"] = metadata
        try:
            messages.append(MessageCreate.model_validate(message_data))
        except ValidationError as exc:
            detail = exc.errors(include_url=False)[0]
            location = ".".join(str(part) for part in detail["loc"])
            raise TraceImportError(
                f"Message {index} has invalid {location or 'fields'}: {detail['msg']}."
            ) from exc
    return messages


def _parse_jsonl(content: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_number, raw_line in enumerate(content.splitlines(), start=1):
        if not raw_line.strip():
            continue
        try:
            value = json.loads(raw_line)
        except json.JSONDecodeError as exc:
            raise TraceImportError(
                f"Line {line_number} is not valid JSON: {exc.msg}."
            ) from exc
        if not isinstance(value, dict):
            raise TraceImportError(f"Line {line_number} must contain a JSON object.")
        rows.append(value)
    return rows


def _parse_openai(content: str) -> list[dict[str, Any]]:
    try:
        value = json.loads(content)
    except json.JSONDecodeError as exc:
        raise TraceImportError(f"OpenAI trace is not valid JSON: {exc.msg}.") from exc

    if isinstance(value, list):
        messages = value
    elif isinstance(value, dict) and isinstance(value.get("messages"), list):
        messages = value["messages"]
    else:
        raise TraceImportError(
            "OpenAI import expects a message array or an object with a "
            "'messages' array."
        )
    if not all(isinstance(message, dict) for message in messages):
        raise TraceImportError("Each OpenAI message must be a JSON object.")
    return messages
