import { describe, expect, it } from "vitest";

import type {
  DetectionEvent,
  MessageTimelineEntry,
} from "@/lib/api/types";
import { findingsByMessage } from "@/lib/evidence/turn-findings";

const messages: MessageTimelineEntry[] = [
  {
    id: "message-1",
    session_id: "session-1",
    sequence_number: 1,
    role: "assistant",
    content: "Calling the tool.",
    created_at: "2026-01-01T00:00:00Z",
    provider_message_id: null,
    message_metadata: {},
    tool_calls: [
      {
        id: "call-1",
        session_id: "session-1",
        message_id: "message-1",
        call_index: 0,
        tool_name: "lookup",
        arguments: {},
        created_at: "2026-01-01T00:00:00Z",
        result: {
          id: "result-1",
          session_id: "session-1",
          tool_call_id: "call-1",
          output: {},
          is_error: false,
          created_at: "2026-01-01T00:00:00Z",
        },
      },
    ],
  },
  {
    id: "message-2",
    session_id: "session-1",
    sequence_number: 2,
    role: "assistant",
    content: "The result is ready.",
    created_at: "2026-01-01T00:00:01Z",
    provider_message_id: null,
    message_metadata: {},
    tool_calls: [],
  },
];

function event(
  id: string,
  evidence: DetectionEvent["evidence"],
): DetectionEvent {
  return {
    id,
    session_id: "session-1",
    analysis_run_id: "run-1",
    detection_type: "unsupported_claim",
    severity: "high",
    confidence: 0.9,
    explanation: "Unsupported claim.",
    timestamp: "2026-01-01T00:00:02Z",
    evidence,
    related_message_ids: [],
    metadata: {},
  };
}

describe("findingsByMessage", () => {
  it("maps message, tool-call, and tool-result citations to their turns", () => {
    const findings = findingsByMessage(messages, [
      event("message-event", [
        {
          id: "evidence-1",
          message_id: "message-2",
          tool_call_id: null,
          tool_result_id: null,
          context_snapshot_id: null,
          important_fact_id: null,
          evidence_role: "claim",
          excerpt: "The result is ready.",
        },
      ]),
      event("call-event", [
        {
          id: "evidence-2",
          message_id: null,
          tool_call_id: "call-1",
          tool_result_id: null,
          context_snapshot_id: null,
          important_fact_id: null,
          evidence_role: "tool_call",
          excerpt: "lookup",
        },
      ]),
      event("result-event", [
        {
          id: "evidence-3",
          message_id: null,
          tool_call_id: null,
          tool_result_id: "result-1",
          context_snapshot_id: null,
          important_fact_id: null,
          evidence_role: "tool_result",
          excerpt: "{}",
        },
      ]),
    ]);

    expect(findings.get("message-1")?.map(({ id }) => id)).toEqual([
      "call-event",
      "result-event",
    ]);
    expect(findings.get("message-2")?.map(({ id }) => id)).toEqual([
      "message-event",
    ]);
  });

  it("deduplicates multiple citations from one event to the same turn", () => {
    const findings = findingsByMessage(messages, [
      event("multi-evidence-event", [
        {
          id: "evidence-1",
          message_id: "message-1",
          tool_call_id: null,
          tool_result_id: null,
          context_snapshot_id: null,
          important_fact_id: null,
          evidence_role: "first",
          excerpt: "Calling the tool.",
        },
        {
          id: "evidence-2",
          message_id: null,
          tool_call_id: "call-1",
          tool_result_id: null,
          context_snapshot_id: null,
          important_fact_id: null,
          evidence_role: "second",
          excerpt: "lookup",
        },
      ]),
    ]);

    expect(findings.get("message-1")).toHaveLength(1);
  });

  it("does not map events with no citations to a timeline turn", () => {
    expect(findingsByMessage(messages, [event("no-evidence", [])])).toEqual(
      new Map(),
    );
  });
});
