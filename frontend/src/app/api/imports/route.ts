import { NextResponse } from "next/server";

import { ApiError, apiFetch } from "@/lib/api/client";

export async function POST(request: Request) {
  let payload: unknown;
  try {
    payload = await request.json();
  } catch {
    return NextResponse.json(
      { error: "invalid_json", detail: "Import request must be valid JSON." },
      { status: 400 },
    );
  }

  try {
    const result = await apiFetch<unknown>("/sessions/import", {
      method: "POST",
      body: payload,
    });
    return NextResponse.json(result, { status: 201 });
  } catch (error) {
    if (error instanceof ApiError) {
      return NextResponse.json(
        { error: "backend_request_failed", detail: error.message },
        { status: error.status || 502 },
      );
    }
    return NextResponse.json(
      { error: "import_proxy_failed", detail: "Trace import failed." },
      { status: 502 },
    );
  }
}
