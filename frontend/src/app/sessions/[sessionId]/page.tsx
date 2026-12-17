import { getSessionTimeline } from "@/lib/api/sessions";
import {
  getAnalysisStatus,
  listDetectionEvents,
} from "@/lib/api/analysis";
import { orNotFound } from "@/lib/api/client";
import { AnalysisIntegrityNotice } from "@/components/AnalysisIntegrityNotice";
import { EmptyState } from "@/components/EmptyState";
import { TurnEvidenceHeatmap } from "@/components/TurnEvidenceHeatmap";
import { VirtualizedTimeline } from "@/components/VirtualizedTimeline";
import { findingsByMessage } from "@/lib/evidence/turn-findings";

export default async function SessionTimelinePage({
  params,
}: PageProps<"/sessions/[sessionId]">) {
  const { sessionId } = await params;
  const [timeline, status, events] = await Promise.all([
    orNotFound(getSessionTimeline(sessionId, { limit: 10_000 })),
    orNotFound(getAnalysisStatus(sessionId)),
    orNotFound(listDetectionEvents(sessionId)),
  ]);

  if (timeline.messages.length === 0) {
    return (
      <EmptyState
        title="No messages yet"
        description="Messages will appear here once this session has ingested data."
      />
    );
  }

  return (
    <div className="space-y-6">
      <AnalysisIntegrityNotice status={status} />
      <TurnEvidenceHeatmap
        sessionId={sessionId}
        messages={timeline.messages}
        findingsByMessage={findingsByMessage(timeline.messages, events)}
        hasBeenAnalyzed={status.has_been_analyzed}
      />
      <VirtualizedTimeline messages={timeline.messages} />
    </div>
  );
}
