import Link from "next/link";

import type {
  DetectionEvent,
  DetectionSeverity,
  MessageTimelineEntry,
} from "@/lib/api/types";
import { compareSeverityDesc, severityColorClasses, severityLabels } from "@/lib/format";

const neutralMarkClasses = "border-slate-300 bg-slate-100";
const heatmapSeverities: DetectionSeverity[] = [
  "info",
  "low",
  "medium",
  "high",
  "critical",
];

function primaryFinding(findings: DetectionEvent[]): DetectionEvent {
  return [...findings].sort(
    (left, right) =>
      compareSeverityDesc(left.severity, right.severity) ||
      right.timestamp.localeCompare(left.timestamp),
  )[0];
}

function severityClass(severity: DetectionSeverity): string {
  return severityColorClasses[severity];
}

export function TurnEvidenceHeatmap({
  sessionId,
  messages,
  findingsByMessage,
  hasBeenAnalyzed,
}: {
  sessionId: string;
  messages: MessageTimelineEntry[];
  findingsByMessage: Map<string, DetectionEvent[]>;
  hasBeenAnalyzed: boolean;
}) {
  const markedCount = messages.filter(
    (message) => (findingsByMessage.get(message.id)?.length ?? 0) > 0,
  ).length;

  return (
    <section
      aria-labelledby="turn-evidence-heading"
      className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2
          id="turn-evidence-heading"
          className="text-sm font-semibold text-slate-900"
        >
          Finding references by turn
        </h2>
        <span className="text-xs text-slate-500">
          {markedCount} of {messages.length} turns cited
        </span>
      </div>
      <p className="mt-1 text-xs leading-relaxed text-slate-600">
        {hasBeenAnalyzed
          ? "Colored marks identify turns cited by verified findings. Neutral marks only mean no finding cites that turn; they are not a clean result."
          : "No analysis has run for this session. Neutral marks are unmeasured, not a clean result."}
      </p>
      <ul
        aria-label="Finding severity legend"
        className="mt-3 flex flex-wrap gap-x-3 gap-y-1 text-xs text-slate-600"
      >
        <li className="inline-flex items-center gap-1.5">
          <span
            aria-hidden="true"
            className="h-3 w-3 rounded-sm border border-slate-300 bg-slate-100"
          />
          Neutral
        </li>
        {heatmapSeverities.map((severity) => (
          <li key={severity} className="inline-flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className={`h-3 w-3 rounded-sm border ${severityClass(severity)}`}
            />
            {severityLabels[severity]}
          </li>
        ))}
      </ul>
      <div
        role="group"
        aria-label="Per-turn finding markers; unmarked turns are not confirmed healthy"
        className="mt-3 flex flex-wrap gap-1"
      >
        {messages.map((message) => {
          const findings = findingsByMessage.get(message.id) ?? [];
          const markerClasses =
            "block h-3.5 w-3.5 rounded-sm border transition hover:scale-125 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600";
          if (findings.length === 0) {
            return (
              <span
                key={message.id}
                aria-hidden="true"
                title={`Turn ${message.sequence_number}: no verified finding cites this turn`}
                className={`${markerClasses} ${neutralMarkClasses}`}
              />
            );
          }

          const finding = primaryFinding(findings);
          const countDescription =
            findings.length === 1
              ? "1 verified finding cites"
              : `${findings.length} verified findings cite`;
          const accessibleLabel =
            `Turn ${message.sequence_number}: ` +
            `${countDescription} this turn; ` +
            `highest severity ${severityLabels[finding.severity]}. Open finding.`;
          return (
            <Link
              key={message.id}
              href={`/sessions/${sessionId}/events/${finding.id}`}
              aria-label={accessibleLabel}
              title={accessibleLabel}
              className={`${markerClasses} h-6 w-6 ${severityClass(finding.severity)}`}
            />
          );
        })}
      </div>
    </section>
  );
}
