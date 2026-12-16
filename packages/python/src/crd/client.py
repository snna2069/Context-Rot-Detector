"""Small standard-library-only HTTP client for the CRD API."""

from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class ContextRotError(RuntimeError):
    """A network or API error returned by Context Rot Detector."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class ContextRotClient:
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        api_key: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def import_trace(
        self,
        name: str,
        content: str,
        *,
        format: str = "jsonl",
        session_metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if format not in {"jsonl", "openai"}:
            raise ValueError("format must be 'jsonl' or 'openai'")
        return self._request(
            "POST",
            "/sessions/import",
            {
                "name": name,
                "format": format,
                "content": content,
                "session_metadata": session_metadata or {},
            },
        )

    def analyze(self, session_id: str) -> dict[str, Any]:
        return self._request("POST", f"/sessions/{session_id}/analyze", {})

    def _request(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        headers = {"Accept": "application/json"}
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode("utf-8")
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        request = Request(
            f"{self.base_url}/v1{path}",
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read())
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise ContextRotError(
                f"CRD API returned HTTP {exc.code}: {detail}",
                status_code=exc.code,
            ) from exc
        except (URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise ContextRotError(f"Could not complete CRD API request: {exc}") from exc
        if not isinstance(result, dict):
            raise ContextRotError("CRD API returned an unexpected response shape.")
        return result
