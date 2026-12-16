from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest.mock import patch

from crd.cli import _format_output, _to_sarif
from crd.client import ContextRotClient


class _Response:
    def __init__(self, value: dict[str, object]) -> None:
        self.value = value

    def __enter__(self) -> _Response:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps(self.value).encode("utf-8")


class ClientTests(unittest.TestCase):
    @patch("crd.client.urlopen")
    def test_import_sends_versioned_request_and_api_key(self, urlopen) -> None:
        urlopen.return_value = _Response(
            {
                "session": {"id": "session-1", "name": "trace"},
                "message_count": 1,
                "format": "jsonl",
            }
        )
        client = ContextRotClient("http://localhost:8000/", api_key="key")

        result = client.import_trace("trace", '{"role":"user","content":"hi"}')

        self.assertEqual(result["message_count"], 1)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "http://localhost:8000/v1/sessions/import")
        self.assertEqual(request.get_header("X-api-key"), "key")

    def test_rejects_unknown_trace_format_before_network_call(self) -> None:
        client = ContextRotClient()
        with self.assertRaises(ValueError):
            client.import_trace("trace", "{}", format="anthropic")


class SarifTests(unittest.TestCase):
    def test_sarif_output_keeps_evidence_citations(self) -> None:
        result = {
            "analysis_run": {"status": "completed", "session_id": "session-1"},
            "detection_events": [
                {
                    "detection_type": "contradiction",
                    "severity": "medium",
                    "confidence": 0.8,
                    "explanation": "Two quoted values conflict.",
                    "evidence": [
                        {
                            "message_id": "message-2",
                            "evidence_role": "supporting",
                            "excerpt": "The date is March 15.",
                        }
                    ],
                }
            ],
        }

        trace_path = Path("trace.jsonl")
        sarif = _to_sarif(result, trace_path)
        output = json.loads(_format_output(result, "session-1", trace_path, "sarif"))

        self.assertEqual(sarif["version"], "2.1.0")
        self.assertEqual(
            output["runs"][0]["results"][0]["properties"]["citations"][0]["excerpt"],
            "The date is March 15.",
        )


if __name__ == "__main__":
    unittest.main()
