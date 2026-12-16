export type TraceFormat = "jsonl" | "openai";

export interface ImportedSession {
  session: { id: string; name: string };
  message_count: number;
  format: TraceFormat;
}

export interface AnalysisResult {
  analysis_run: {
    id: string;
    session_id: string;
    status: "pending" | "running" | "completed" | "partial" | "failed";
    [key: string]: unknown;
  };
  detection_events: Array<{
    detection_type: string;
    severity: string;
    confidence: number;
    explanation: string;
    evidence: Array<Record<string, unknown>>;
  }>;
  health_score: { overall_score: number | null } | null;
}

export class ContextRotApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ContextRotApiError";
    this.status = status;
  }
}

export class ContextRotClient {
  private readonly baseUrl: string;
  private readonly apiKey?: string;
  private readonly fetcher: typeof fetch;

  constructor(
    baseUrl = "http://localhost:8000",
    apiKey?: string,
    fetcher: typeof fetch = fetch,
  ) {
    this.baseUrl = baseUrl.replace(/\/+$/, "");
    this.apiKey = apiKey;
    this.fetcher = fetcher;
  }

  async importTrace(input: {
    name: string;
    format: TraceFormat;
    content: string;
    session_metadata?: Record<string, unknown>;
  }): Promise<ImportedSession> {
    return this.request<ImportedSession>("/sessions/import", {
      method: "POST",
      body: JSON.stringify({
        ...input,
        session_metadata: input.session_metadata ?? {},
      }),
    });
  }

  async analyze(sessionId: string): Promise<AnalysisResult> {
    if (!sessionId.trim()) throw new TypeError("sessionId must not be blank");
    return this.request<AnalysisResult>(
      `/sessions/${encodeURIComponent(sessionId)}/analyze`,
      { method: "POST", body: "{}" },
    );
  }

  private async request<T>(path: string, init: RequestInit): Promise<T> {
    let response: Response;
    try {
      response = await this.fetcher(`${this.baseUrl}/v1${path}`, {
        ...init,
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
          ...(this.apiKey ? { "X-API-Key": this.apiKey } : {}),
          ...init.headers,
        },
      });
    } catch (cause) {
      throw new ContextRotApiError(
        `Could not reach Context Rot Detector API: ${
          cause instanceof Error ? cause.message : String(cause)
        }`,
        0,
      );
    }
    if (!response.ok) {
      const body: unknown = await response.json().catch(() => undefined);
      const detail =
        body && typeof body === "object" && "detail" in body
          ? String(body.detail)
          : response.statusText;
      throw new ContextRotApiError(
        `CRD API returned HTTP ${response.status}: ${detail}`,
        response.status,
      );
    }
    return (await response.json()) as T;
  }
}
