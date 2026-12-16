import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { TurnEvidenceHeatmap } from "@/components/TurnEvidenceHeatmap";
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
    content: "A cited statement.",
    created_at: "2026-01-01T00:00:00Z",
    provider_message_id: null,
    message_metadata: {},
    tool_calls: [],
  },
  {
    id: "message-2",
    session_id: "session-1",
    sequence_number: 2,
    role: "user",
    content: "A later turn.",
    created_at: "2026-01-01T00:00:01Z",
    provider_message_id: null,
    message_metadata: {},
    tool_calls: [],
  },
];

const finding: DetectionEvent = {
  id: "event-1",
  session_id: "session-1",
  analysis_run_id: "run-1",
  detection_type: "unsupported_claim",
  severity: "high",
  confidence: 0.9,
  explanation: "This statement is unsupported.",
  timestamp: "2026-01-01T00:00:02Z",
  evidence: [
    {
      id: "evidence-1",
      message_id: "message-1",
      tool_call_id: null,
      tool_result_id: null,
      context_snapshot_id: null,
      important_fact_id: null,
      evidence_role: "claim",
      excerpt: "A cited statement.",
    },
  ],
  related_message_ids: ["message-1"],
  metadata: {},
};

describe("TurnEvidenceHeatmap", () => {
  it("links cited turns to a finding and describes neutral marks conservatively", () => {
    render(
      <TurnEvidenceHeatmap
        sessionId="session-1"
        messages={messages}
        findingsByMessage={findingsByMessage(messages, [finding])}
        hasBeenAnalyzed
      />,
    );

    expect(
      screen.getByRole("link", {
        name: /Turn 1: 1 verified finding cites this turn; highest severity High/,
      }),
    ).toHaveAttribute("href", "/sessions/session-1/events/event-1");
    expect(screen.getByText(/not a clean result/i)).toBeInTheDocument();
    expect(screen.getByText("1 of 2 turns cited")).toBeInTheDocument();
  });

  it("labels all turns as unmeasured before any analysis", () => {
    render(
      <TurnEvidenceHeatmap
        sessionId="session-1"
        messages={messages}
        findingsByMessage={new Map()}
        hasBeenAnalyzed={false}
      />,
    );

    expect(screen.getByText(/No analysis has run/i)).toBeInTheDocument();
    expect(screen.getByText("0 of 2 turns cited")).toBeInTheDocument();
  });
});
