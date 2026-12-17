import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { VirtualizedTimeline } from "@/components/VirtualizedTimeline";
import type { MessageTimelineEntry } from "@/lib/api/types";

class ResizeObserverMock {
  observe() {}
  unobserve() {}
  disconnect() {}
}

describe("VirtualizedTimeline", () => {
  it("does not mount a 10k-message timeline as 10k DOM nodes", () => {
    vi.stubGlobal("ResizeObserver", ResizeObserverMock);
    const messages: MessageTimelineEntry[] = Array.from(
      { length: 10_000 },
      (_, index) => ({
        id: `message-${index}`,
        session_id: "session-1",
        sequence_number: index + 1,
        role: "assistant",
        content: `Turn ${index + 1}`,
        created_at: "2026-12-17T12:00:00Z",
        provider_message_id: null,
        message_metadata: {},
        tool_calls: [],
      }),
    );

    render(<VirtualizedTimeline messages={messages} />);

    expect(
      screen.getByLabelText("Virtualized session timeline"),
    ).toBeInTheDocument();
    expect(screen.queryAllByRole("listitem").length).toBeLessThan(200);
  });
});
