"use client";

import Link from "next/link";
import { useRef, useState } from "react";

const MAX_FILE_BYTES = 900_000;
type ImportFormat = "jsonl" | "openai";

interface ImportedTrace {
  session: { id: string; name: string };
  message_count: number;
  format: ImportFormat;
}

export function TraceImportPanel() {
  const fileInput = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [format, setFormat] = useState<ImportFormat>("jsonl");
  const [sessionName, setSessionName] = useState("");
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [imported, setImported] = useState<ImportedTrace | null>(null);

  function chooseFile(nextFile: File | undefined) {
    setError(null);
    setImported(null);
    if (!nextFile) return;
    if (nextFile.size > MAX_FILE_BYTES) {
      setFile(null);
      setError("File exceeds the 900 KB upload limit.");
      return;
    }
    setFile(nextFile);
    setSessionName(nextFile.name.replace(/\.(jsonl|json)$/i, ""));
    if (/\.json$/i.test(nextFile.name)) setFormat("openai");
    else setFormat("jsonl");
  }

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file) {
      setError("Choose a trace file before importing.");
      return;
    }
    setBusy(true);
    setError(null);
    setImported(null);
    try {
      const content = await file.text();
      const response = await fetch("/api/imports", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: sessionName, format, content }),
      });
      const body: unknown = await response.json();
      if (!response.ok) {
        const detail =
          body && typeof body === "object" && "detail" in body
            ? String(body.detail)
            : "";
        if (response.status === 401) {
          throw new Error("Authentication required. Sign in or configure a valid API key.");
        }
        if (response.status === 403) {
          throw new Error("Access denied. This API key does not allow trace imports.");
        }
        if (response.status === 429) {
          throw new Error("Rate limit reached. Wait before retrying the import.");
        }
        if (response.status >= 500) {
          throw new Error("API unavailable. The trace could not be imported; try again shortly.");
        }
        throw new Error(detail || `Import failed (${response.status}).`);
      }
      if (
        !body ||
        typeof body !== "object" ||
        !("session" in body) ||
        !body.session ||
        typeof body.session !== "object" ||
        !("id" in body.session) ||
        typeof body.session.id !== "string" ||
        !("name" in body.session) ||
        typeof body.session.name !== "string" ||
        !("message_count" in body) ||
        typeof body.message_count !== "number" ||
        !("format" in body) ||
        (body.format !== "jsonl" && body.format !== "openai")
      ) {
        throw new Error("The import service returned an unexpected response.");
      }
      setImported({
        session: { id: body.session.id, name: body.session.name },
        message_count: body.message_count,
        format: body.format,
      });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Trace import failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section
      aria-labelledby="trace-import-title"
      className="mb-8 rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
    >
      <h2 id="trace-import-title" className="text-base font-semibold text-slate-900">
        Import a trace
      </h2>
      <p className="mt-1 text-sm text-slate-600">
        Upload normalized JSONL or an OpenAI JSON message array (up to 900 KB).
      </p>
      <form className="mt-4 space-y-4" onSubmit={submit}>
        <input
          ref={fileInput}
          type="file"
          accept=".jsonl,.json,application/json"
          className="sr-only"
          aria-label="Choose trace file"
          onChange={(event) => chooseFile(event.currentTarget.files?.[0])}
        />
        <div
          className={`rounded-lg border-2 border-dashed p-5 text-center transition ${
            dragging ? "border-indigo-500 bg-indigo-50" : "border-slate-300"
          }`}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            chooseFile(event.dataTransfer.files[0]);
          }}
        >
          <p className="text-sm text-slate-600">
            {file ? file.name : "Drop a trace file here"}
          </p>
          <button
            type="button"
            className="mt-2 rounded-md px-3 py-1.5 text-sm font-medium text-indigo-700 outline-none hover:bg-indigo-50 focus-visible:ring-2 focus-visible:ring-indigo-600"
            onClick={() => fileInput.current?.click()}
          >
            Browse files
          </button>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="block text-sm font-medium text-slate-700">
            Session name
            <input
              required
              maxLength={200}
              value={sessionName}
              onChange={(event) => setSessionName(event.target.value)}
              className="mt-1 block w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
            />
          </label>
          <label className="block text-sm font-medium text-slate-700">
            Trace format
            <select
              value={format}
              onChange={(event) => setFormat(event.target.value as ImportFormat)}
              className="mt-1 block w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
            >
              <option value="jsonl">Normalized JSONL</option>
              <option value="openai">OpenAI messages JSON</option>
            </select>
          </label>
        </div>
        <button
          type="submit"
          disabled={busy || !file}
          className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-600 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {busy ? "Importing…" : "Import trace"}
        </button>
        {error ? (
          <p role="alert" className="text-sm text-red-700">
            {error}
          </p>
        ) : null}
        {imported ? (
          <p role="status" aria-label="Import result" className="text-sm text-emerald-800">
            Imported {imported.message_count} messages.{" "}
            <Link
              className="font-semibold underline"
              href={`/sessions/${imported.session.id}`}
            >
              Open session
            </Link>
          </p>
        ) : null}
      </form>
    </section>
  );
}
