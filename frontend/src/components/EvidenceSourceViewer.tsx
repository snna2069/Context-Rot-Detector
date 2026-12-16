import { findExcerptRanges } from "@/lib/evidence/highlight";
import type { TextRange } from "@/lib/evidence/highlight";

export interface EvidenceSource {
  label: string;
  text: string;
}

const SOURCE_CONTEXT_LENGTH = 180;

function HighlightedExcerpt({
  text,
  range,
}: {
  text: string;
  range: TextRange | null;
}) {
  if (!range) return <>{text}</>;
  return (
    <>
      {text.slice(0, range.start)}
      <mark className="rounded bg-amber-200 px-0.5 text-slate-950">
        {text.slice(range.start, range.end)}
      </mark>
      {text.slice(range.end)}
    </>
  );
}

function sourceWindow(text: string, range: TextRange): TextRange {
  return {
    start: Math.max(0, range.start - SOURCE_CONTEXT_LENGTH),
    end: Math.min(text.length, range.end + SOURCE_CONTEXT_LENGTH),
  };
}

export function EvidenceSourceViewer({
  excerpt,
  source,
}: {
  excerpt: string | null;
  source: EvidenceSource | null;
}) {
  const matches =
    source && excerpt ? findExcerptRanges(source.text, excerpt) : [];
  const firstMatch = matches[0] ?? null;
  const sourceText = source?.text ?? "";
  const window = firstMatch ? sourceWindow(sourceText, firstMatch) : null;
  const windowText = window ? sourceText.slice(window.start, window.end) : "";
  const visibleMatch =
    firstMatch && window
      ? {
          start: firstMatch.start - window.start,
          end: firstMatch.end - window.start,
        }
      : null;

  return (
    <div className="mt-3 grid gap-3 md:grid-cols-2">
      <section
        aria-label="Cited excerpt"
        className="min-w-0 rounded-md border border-amber-200 bg-amber-50 p-3"
      >
        <h3 className="text-xs font-semibold uppercase tracking-wide text-amber-900">
          Cited excerpt
        </h3>
        {excerpt ? (
          <p className="mt-2 whitespace-pre-wrap break-words text-sm text-slate-800">
            <HighlightedExcerpt
              text={excerpt}
              range={{ start: 0, end: excerpt.length }}
            />
          </p>
        ) : (
          <p className="mt-2 text-sm text-slate-600">
            No excerpt was supplied for this evidence record.
          </p>
        )}
      </section>

      <section
        aria-label="Stored source"
        className="min-w-0 rounded-md border border-slate-200 bg-white p-3"
      >
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
          {source ? source.label : "Stored source"}
        </h3>
        {firstMatch && window ? (
          <p className="mt-2 whitespace-pre-wrap break-words text-sm text-slate-700">
            {window.start > 0 ? "…" : ""}
            <HighlightedExcerpt text={windowText} range={visibleMatch} />
            {window.end < sourceText.length ? "…" : ""}
          </p>
        ) : source ? (
          <p className="mt-2 text-sm text-amber-800">
            The source is available, but this viewer could not map the excerpt
            to a matching span.
          </p>
        ) : (
          <p className="mt-2 text-sm text-slate-600">
            This source is not in the loaded timeline. Load the relevant
            messages to compare the citation with its source.
          </p>
        )}
      </section>
    </div>
  );
}
