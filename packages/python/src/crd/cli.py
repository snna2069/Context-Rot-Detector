"""Command-line trace analysis."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from crd.client import ContextRotClient, ContextRotError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="crd")
    commands = parser.add_subparsers(dest="command", required=True)
    analyze = commands.add_parser("analyze", help="Import and analyze a trace file.")
    analyze.add_argument("trace", type=Path)
    analyze.add_argument("--fail-under", type=float)
    analyze.add_argument("--format", choices=("sarif", "json", "md"), default="json")
    analyze.add_argument(
        "--api-url", default=os.getenv("CRD_API_URL", "http://localhost:8000")
    )
    analyze.add_argument("--api-key", default=os.getenv("CRD_API_KEY"))
    analyze.add_argument("--session-name")
    return parser


def _format_output(
    result: dict[str, Any], session_id: str, trace_path: Path, output_format: str
) -> str:
    if output_format == "json":
        return json.dumps(result, indent=2, ensure_ascii=False)
    if output_format == "md":
        run = result.get("analysis_run", {})
        score = result.get("health_score")
        lines = [
            f"# Context Rot Detector report: {trace_path.name}",
            "",
            f"- Session: `{session_id}`",
            f"- Analysis status: `{run.get('status', 'unknown')}`",
            "- Overall health: "
            + (
                f"{score['overall_score'] * 100:.1f}%"
                if isinstance(score, dict)
                and isinstance(score.get("overall_score"), (int, float))
                else "unmeasured"
            ),
            "",
            "## Findings",
            "",
        ]
        events = result.get("detection_events", [])
        if not events:
            lines.append("No verified findings were returned.")
        for event in events:
            lines.extend(
                [
                    f"### {event.get('detection_type', 'unknown')} "
                    f"({event.get('severity', 'unknown')})",
                    "",
                    str(event.get("explanation", "")),
                    "",
                ]
            )
            for evidence in event.get("evidence", []):
                lines.append(
                    f"- Evidence `{evidence.get('evidence_role', 'supporting')}`: "
                    f"> {evidence.get('excerpt') or ''}"
                )
            lines.append("")
        return "\n".join(lines).rstrip()

    return json.dumps(_to_sarif(result, trace_path), indent=2, ensure_ascii=False)


def _to_sarif(result: dict[str, Any], trace_path: Path) -> dict[str, Any]:
    severity_levels = {
        "critical": "error",
        "high": "error",
        "medium": "warning",
        "low": "note",
        "info": "note",
    }
    rules: dict[str, dict[str, str]] = {}
    sarif_results: list[dict[str, Any]] = []
    for event in result.get("detection_events", []):
        detection_type = str(event.get("detection_type", "unknown"))
        rules[detection_type] = {
            "id": detection_type,
            "name": detection_type.replace("_", " ").title(),
        }
        evidence = event.get("evidence", [])
        sarif_results.append(
            {
                "ruleId": detection_type,
                "level": severity_levels.get(
                    str(event.get("severity", "info")).lower(), "warning"
                ),
                "message": {"text": str(event.get("explanation", ""))},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": trace_path.as_posix()}
                        }
                    }
                ],
                "properties": {
                    "confidence": event.get("confidence"),
                    "citations": [
                        {
                            "source_id": (
                                item.get("message_id")
                                or item.get("tool_call_id")
                                or item.get("tool_result_id")
                            ),
                            "role": item.get("evidence_role"),
                            "excerpt": item.get("excerpt"),
                        }
                        for item in evidence
                    ],
                    "evidence_verified": True,
                },
            }
        )
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "Context Rot Detector",
                        "informationUri": "https://github.com/snna2069/Context-Rot-Detector",
                        "rules": list(rules.values()),
                    }
                },
                "results": sarif_results,
                "properties": {
                    "analysis_status": result.get("analysis_run", {}).get("status"),
                    "session_id": result.get("analysis_run", {}).get("session_id"),
                },
            }
        ],
    }


def run_analyze(args: argparse.Namespace) -> int:
    if not args.trace.is_file():
        print(f"Trace file does not exist: {args.trace}", file=sys.stderr)
        return 2
    content = args.trace.read_text(encoding="utf-8")
    client = ContextRotClient(base_url=args.api_url, api_key=args.api_key)
    try:
        imported = client.import_trace(
            args.session_name or args.trace.stem,
            content,
            format="jsonl",
            session_metadata={"source": "crd-cli", "trace_file": args.trace.name},
        )
        session = imported.get("session")
        if not isinstance(session, dict) or not isinstance(session.get("id"), str):
            raise ContextRotError("Trace import did not return a session ID.")
        session_id = session["id"]
        result = client.analyze(session_id)
    except ContextRotError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    print(_format_output(result, session_id, args.trace, args.format))
    if args.fail_under is not None:
        health = result.get("health_score")
        score = health.get("overall_score") if isinstance(health, dict) else None
        if not isinstance(score, (int, float)):
            print(
                "Cannot apply --fail-under: health score is unmeasured.",
                file=sys.stderr,
            )
            return 2
        if score * 100 < args.fail_under:
            return 1
    return 0


def main() -> None:
    args = build_parser().parse_args()
    if args.command == "analyze":
        raise SystemExit(run_analyze(args))
    raise SystemExit(2)


if __name__ == "__main__":
    main()
