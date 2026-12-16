import { describe, expect, it, vi } from "vitest";

import {
  ContextRotApiError,
  ContextRotClient,
} from "../../../../packages/typescript/src/index";

describe("ContextRotClient", () => {
  it("imports a trace with API key and analyzes the created session", async () => {
    const fetcher = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            session: { id: "session-1", name: "trace" },
            message_count: 2,
            format: "jsonl",
          }),
          { status: 201 },
        ),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            analysis_run: {
              id: "run-1",
              session_id: "session-1",
              status: "completed",
            },
            detection_events: [],
            health_score: { overall_score: 1 },
          }),
          { status: 201 },
        ),
      );
    const client = new ContextRotClient(
      "http://crd.example/",
      "secret",
      fetcher,
    );

    const imported = await client.importTrace({
      name: "trace",
      format: "jsonl",
      content: '{"role":"user","content":"hello"}',
    });
    const analysis = await client.analyze(imported.session.id);

    expect(analysis.analysis_run.status).toBe("completed");
    expect(fetcher).toHaveBeenNthCalledWith(
      1,
      "http://crd.example/v1/sessions/import",
      expect.objectContaining({
        method: "POST",
        headers: expect.objectContaining({ "X-API-Key": "secret" }),
      }),
    );
    expect(fetcher).toHaveBeenNthCalledWith(
      2,
      "http://crd.example/v1/sessions/session-1/analyze",
      expect.any(Object),
    );
  });

  it("preserves API errors for the caller", async () => {
    const client = new ContextRotClient(
      "http://crd.example",
      undefined,
      vi.fn<typeof fetch>().mockResolvedValue(
        new Response(JSON.stringify({ detail: "invalid trace" }), {
          status: 422,
        }),
      ),
    );

    await expect(
      client.importTrace({
        name: "bad",
        format: "jsonl",
        content: "bad",
      }),
    ).rejects.toMatchObject<Partial<ContextRotApiError>>({ status: 422 });
  });
});
