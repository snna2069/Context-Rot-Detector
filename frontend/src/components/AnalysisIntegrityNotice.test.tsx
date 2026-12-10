import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { AnalysisIntegrityNotice } from "@/components/AnalysisIntegrityNotice";
import type { AnalysisStatus } from "@/lib/api/types";

describe("AnalysisIntegrityNotice detector states", () => {
  it("shows all outcomes and never styles UNMEASURED as healthy", () => {
    const status: AnalysisStatus = {
      latest_run: {
        id: "run-1",
        session_id: "session-1",
        analysis_version: "v1",
        prompt_version: "v1",
        provider_name: "test",
        model_name: "test",
        llm_call_count: 0,
        status: "completed",
        input_sequence_start: 1,
        input_sequence_end: 2,
        error_message: null,
        failed_detectors: [],
        detector_outcomes: [
          { detector: "detected", state: "DETECTED", error: null },
          { detector: "clean", state: "NOT_DETECTED", error: null },
          { detector: "offline", state: "UNMEASURED", error: "timeout" },
        ],
        created_at: "2026-01-01T00:00:00Z",
        completed_at: "2026-01-01T00:00:01Z",
      },
      analyzed_through_sequence: 2,
      latest_message_sequence: 2,
      message_count: 2,
      messages_since_analysis: 0,
      is_stale: false,
      has_been_analyzed: true,
    };

    render(<AnalysisIntegrityNotice status={status} />);

    expect(screen.getByText("DETECTED")).toBeInTheDocument();
    expect(screen.getByText("NOT_DETECTED")).toHaveClass(/emerald/);
    expect(screen.getByText("UNMEASURED")).not.toHaveClass(/emerald/);
    expect(screen.getByText("timeout")).toBeInTheDocument();
  });
});
