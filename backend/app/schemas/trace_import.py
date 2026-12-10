"""Request/response schemas for trace imports."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import MAX_METADATA_BYTES, ensure_json_payload_within_limit
from app.schemas.sessions import AgentSessionRead

MAX_TRACE_CONTENT_LENGTH = 1_800_000


class TraceImportRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "name": "agent-session",
                    "format": "jsonl",
                    "content": (
                        '{"role":"user","content":"Check the deployment."}\n'
                        '{"role":"assistant","content":"Deployment is ready."}'
                    ),
                    "session_metadata": {},
                }
            ]
        }
    )

    name: str = Field(min_length=1, max_length=200)
    format: Literal["jsonl", "openai"]
    content: str = Field(min_length=1, max_length=MAX_TRACE_CONTENT_LENGTH)
    session_metadata: dict[str, object] = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def reject_blank_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("name must not be blank")
        return value

    @field_validator("content")
    @classmethod
    def reject_blank_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("content must not be blank")
        return value

    @field_validator("session_metadata")
    @classmethod
    def limit_metadata_size(cls, value: dict[str, object]) -> dict[str, object]:
        return ensure_json_payload_within_limit(
            value, MAX_METADATA_BYTES, "session_metadata"
        )


class TraceImportResponse(BaseModel):
    session: AgentSessionRead
    message_count: int
    format: Literal["jsonl", "openai"]
