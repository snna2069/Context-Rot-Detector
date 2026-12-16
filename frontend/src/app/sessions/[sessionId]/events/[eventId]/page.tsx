import { notFound } from "next/navigation";
import Link from "next/link";
import { listDetectionEvents } from "@/lib/api/analysis";
import { getSessionTimeline } from "@/lib/api/sessions";
import { orNotFound } from "@/lib/api/client";
import { SeverityBadge } from "@/components/SeverityBadge";
import {
  EvidenceSourceViewer,
  type EvidenceSource,
} from "@/components/EvidenceSourceViewer";
import { NotVerifiedTag } from "@/components/NotVerifiedTag";
import { detectionTypeLabel } from "@/components/DetectionEventCard";
import { ArrowLeftIcon, ChatBubbleIcon, InformationCircleIcon, ListIcon } from "@/components/icons";
import {
  formatScorePercent,
  formatTimestamp,
  hallucinationClassificationLabels,
  isHallucinationClassification,
} from "@/lib/format";
import type { MessageTimelineEntry } from "@/lib/api/types";

/** There is no dedicated single-event backend endpoint yet -- this fetches
 * the full events list (already small and cached per-request by the
 * backend) and picks the one we need. See ARCHITECTURE.md Phase 7 notes
 * for the tradeoff. */
export default async function DetectionEventDetailPage({
  params,
}: PageProps<"/sessions/[sessionId]/events/[eventId]">) {
  const { sessionId, eventId } = await params;
  const [events, timeline] = await Promise.all([
    orNotFound(listDetectionEvents(sessionId)),
    orNotFound(getSessionTimeline(sessionId, { limit: 1000, offset: 0 })),
  ]);

  const event = events.find((e) => e.id === eventId);
  if (!event) {
    notFound();
  }

  const messagesById = new Map<string, MessageTimelineEntry>(
    timeline.messages.map((m) => [m.id, m]),
  );
  const evidenceSources = new Map<string, EvidenceSource>();
  for (const message of timeline.messages) {
    evidenceSources.set(`message:${message.id}`, {
      label: `Message #${message.sequence_number} · ${message.role}`,
      text: message.content,
    });
    for (const toolCall of message.tool_calls) {
      evidenceSources.set(`tool_call:${toolCall.id}`, {
        label: `Tool call · ${toolCall.tool_name}`,
        text: stableJsonStringify({
          tool_name: toolCall.tool_name,
          arguments: toolCall.arguments,
        }),
      });
      if (toolCall.result) {
        evidenceSources.set(`tool_result:${toolCall.result.id}`, {
          label: `Tool result · ${toolCall.tool_name}`,
          text: stableJsonStringify(toolCall.result.output),
        });
      }
    }
  }

  const classification = event.metadata["classification"];
  const externalVerification = event.metadata["external_verification_available"];

  return (
    <div className="space-y-6">
      <Link
        href={`/sessions/${sessionId}/events`}
        className="inline-flex items-center gap-1.5 text-sm text-slate-500 transition hover:text-indigo-600"
      >
        <ArrowLeftIcon className="h-4 w-4" />
        Back to detection events
      </Link>

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div
          className={`h-1.5 w-full ${
            event.severity === "critical"
              ? "bg-gradient-to-r from-red-500 to-red-400"
              : event.severity === "high"
                ? "bg-gradient-to-r from-orange-500 to-orange-400"
                : event.severity === "medium"
                  ? "bg-gradient-to-r from-amber-500 to-amber-400"
                  : "bg-gradient-to-r from-blue-400 to-slate-300"
          }`}
        />
        <div className="p-6">
        <div className="flex flex-wrap items-center gap-2">
          <SeverityBadge severity={event.severity} />
          <h1 className="text-xl font-semibold text-slate-900">
            {detectionTypeLabel(event.detection_type)}
          </h1>
          {isHallucinationClassification(classification) ? (
            <>
              <span className="rounded-full border border-slate-300 bg-slate-50 px-2 py-0.5 text-xs font-medium text-slate-700">
                {hallucinationClassificationLabels[classification]}
              </span>
              <NotVerifiedTag />
            </>
          ) : null}
        </div>
        <p className="mt-1 text-xs text-slate-400">
          Detected {formatTimestamp(event.timestamp)} · Confidence{" "}
          {formatScorePercent(event.confidence)}
        </p>
        <p className="mt-4 text-sm leading-relaxed text-slate-800">
          {event.explanation}
        </p>
        {typeof externalVerification === "boolean" && !externalVerification ? (
          <p className="mt-3 flex gap-2 rounded-md bg-slate-50 px-3 py-2 text-xs text-slate-500">
            <InformationCircleIcon className="mt-0.5 h-3.5 w-3.5 flex-none text-slate-400" />
            No external verification was available for this claim -- this
            detection is based solely on comparing statements within this
            session.
          </p>
        ) : null}
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="inline-flex items-center gap-2 font-medium text-slate-900">
          <ListIcon className="h-4 w-4 text-indigo-500" />
          Evidence
        </h2>
        {event.evidence.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">
            No structured evidence records were attached to this event.
          </p>
        ) : (
          <ul className="mt-3 space-y-3">
            {event.evidence.map((evidence) => (
              <li
                key={evidence.id}
                className="rounded-md border border-slate-200 bg-slate-50 p-3 text-sm"
              >
                <div className="text-xs font-medium uppercase tracking-wide text-slate-500">
                  {evidence.evidence_role}
                </div>
                <EvidenceSourceViewer
                  excerpt={evidence.excerpt}
                  source={
                    evidence.message_id
                      ? evidenceSources.get(`message:${evidence.message_id}`) ??
                        null
                      : evidence.tool_call_id
                        ? evidenceSources.get(
                            `tool_call:${evidence.tool_call_id}`,
                          ) ?? null
                        : evidence.tool_result_id
                          ? evidenceSources.get(
                              `tool_result:${evidence.tool_result_id}`,
                            ) ?? null
                          : null
                  }
                />
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="inline-flex items-center gap-2 font-medium text-slate-900">
          <ChatBubbleIcon className="h-4 w-4 text-indigo-500" />
          Related messages
        </h2>
        {event.related_message_ids.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">
            No specific source messages were linked to this event.
          </p>
        ) : (
          <ul className="mt-3 space-y-3">
            {event.related_message_ids.map((messageId) => {
              const message = messagesById.get(messageId);
              return (
                <li
                  key={messageId}
                  className="rounded-md border border-slate-200 p-3 text-sm"
                >
                  <div className="text-xs text-slate-400">
                    {message
                      ? `#${message.sequence_number} · ${message.role}`
                      : messageId}
                  </div>
                  <p className="mt-1 whitespace-pre-wrap text-slate-700">
                    {message?.content ?? "(message no longer available)"}
                  </p>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {Object.keys(event.metadata).length > 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="font-medium text-slate-900">Detector metadata</h2>
          <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
            {Object.entries(event.metadata).map(([key, value]) => (
              <div key={key} className="contents">
                <dt className="text-slate-500">{key}</dt>
                <dd className="text-slate-800">{String(value)}</dd>
              </div>
            ))}
          </dl>
        </div>
      ) : null}
    </div>
  );
}

function stableJsonStringify(value: unknown): string {
  if (value === null || typeof value !== "object") {
    return JSON.stringify(value) ?? "null";
  }
  if (Array.isArray(value)) {
    return `[${value.map(stableJsonStringify).join(", ")}]`;
  }

  const entries = Object.entries(value as Record<string, unknown>)
    .filter(([, entryValue]) => entryValue !== undefined)
    .sort(([left], [right]) => (left < right ? -1 : left > right ? 1 : 0));
  return `{${entries
    .map(
      ([key, entryValue]) =>
        `${JSON.stringify(key)}: ${stableJsonStringify(entryValue)}`,
    )
    .join(", ")}}`;
}
