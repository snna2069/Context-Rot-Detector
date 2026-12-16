import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { EvidenceSourceViewer } from "@/components/EvidenceSourceViewer";

describe("EvidenceSourceViewer", () => {
  it("shows the cited excerpt beside its highlighted stored source", () => {
    render(
      <EvidenceSourceViewer
        excerpt="deployment is ready"
        source={{
          label: "Message #4 · assistant",
          text: "The deployment is ready for review.",
        }}
      />,
    );

    expect(screen.getByLabelText("Cited excerpt")).toBeInTheDocument();
    expect(screen.getByLabelText("Stored source")).toHaveTextContent(
      "Message #4 · assistant",
    );
    expect(
      screen.getByLabelText("Stored source").querySelector("mark"),
    ).toHaveTextContent("deployment is ready");
  });

  it("states when a referenced source is not loaded", () => {
    render(<EvidenceSourceViewer excerpt="quoted text" source={null} />);

    expect(
      screen.getByText(/source is not in the loaded timeline/i),
    ).toBeInTheDocument();
  });

  it("does not highlight a quote that cannot be mapped to the source", () => {
    render(
      <EvidenceSourceViewer
        excerpt="different text"
        source={{ label: "Message #2 · user", text: "original source" }}
      />,
    );

    expect(
      screen.getByText(/could not map the excerpt/i),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Stored source").querySelector("mark")).toBeNull();
  });
});
