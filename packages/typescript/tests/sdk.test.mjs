import assert from "node:assert/strict";
import { test } from "node:test";

import {
  ContextRotApiError,
  ContextRotClient,
} from "../src/index.ts";

test("imports a trace with API key and analyzes the created session", async () => {
  const requests = [];
  const responses = [
    new Response(
      JSON.stringify({
        session: { id: "session-1", name: "trace" },
        message_count: 2,
        format: "jsonl",
      }),
      { status: 201 },
    ),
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
  ];
  const client = new ContextRotClient(
    "http://crd.example/",
    "secret",
    async (url, init) => {
      requests.push({ url, init });
      return responses.shift();
    },
  );

  const imported = await client.importTrace({
    name: "trace",
    format: "jsonl",
    content: '{"role":"user","content":"hello"}',
  });
  const analysis = await client.analyze(imported.session.id);

  assert.equal(analysis.analysis_run.status, "completed");
  assert.equal(requests[0].url, "http://crd.example/v1/sessions/import");
  assert.equal(requests[0].init.headers["X-API-Key"], "secret");
  assert.equal(
    requests[1].url,
    "http://crd.example/v1/sessions/session-1/analyze",
  );
});

test("preserves API errors for the caller", async () => {
  const client = new ContextRotClient(
    "http://crd.example",
    undefined,
    async () =>
      new Response(JSON.stringify({ detail: "invalid trace" }), {
        status: 422,
      }),
  );

  await assert.rejects(
    client.importTrace({
      name: "bad",
      format: "jsonl",
      content: "bad",
    }),
    (error) => {
      assert.ok(error instanceof ContextRotApiError);
      assert.equal(error.status, 422);
      return true;
    },
  );
});
