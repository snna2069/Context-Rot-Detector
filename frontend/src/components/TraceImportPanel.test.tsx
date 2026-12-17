import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { TraceImportPanel } from "@/components/TraceImportPanel";

describe("TraceImportPanel", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("uploads a selected JSONL trace and links to the imported session", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          session: { id: "session-123", name: "trace" },
          message_count: 2,
          format: "jsonl",
        }),
        { status: 201, headers: { "Content-Type": "application/json" } },
      ),
    );
    render(<TraceImportPanel />);

    const file = new File(
      ['{"role":"user","content":"hello"}\n'],
      "trace.jsonl",
      { type: "application/json" },
    );
    fireEvent.change(screen.getByLabelText("Choose trace file"), {
      target: { files: [file] },
    });
    fireEvent.click(screen.getByRole("button", { name: "Import trace" }));

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent("Imported 2 messages.");
    });
    expect(screen.getByRole("link", { name: "Open session" })).toHaveAttribute(
      "href",
      "/sessions/session-123",
    );
    expect(globalThis.fetch).toHaveBeenCalledWith(
      "/api/imports",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("reports the file-size limit without sending a request", () => {
    const fetch = vi.spyOn(globalThis, "fetch");
    render(<TraceImportPanel />);
    const file = new File([new Uint8Array(900_001)], "large.jsonl");
    fireEvent.change(screen.getByLabelText("Choose trace file"), {
      target: { files: [file] },
    });

    expect(screen.getByRole("alert")).toHaveTextContent(
      "File exceeds the 900 KB upload limit.",
    );
    expect(fetch).not.toHaveBeenCalled();
  });

  it.each([
    [401, "Authentication required"],
    [429, "Rate limit reached"],
    [503, "API unavailable"],
  ])("renders a non-success state for HTTP %i", async (status, message) => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Request failed" }), {
        status,
        headers: { "Content-Type": "application/json" },
      }),
    );
    render(<TraceImportPanel />);

    const file = new File(
      ['{"role":"user","content":"hello"}\n'],
      "trace.jsonl",
      { type: "application/json" },
    );
    fireEvent.change(screen.getByLabelText("Choose trace file"), {
      target: { files: [file] },
    });
    fireEvent.click(screen.getByRole("button", { name: "Import trace" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(message);
    });
    expect(
      screen.queryByRole("status", { name: "Import result" }),
    ).not.toBeInTheDocument();
  });
});
