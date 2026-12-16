import type {
  DetectionEvent,
  MessageTimelineEntry,
} from "@/lib/api/types";

export function findingsByMessage(
  messages: MessageTimelineEntry[],
  events: DetectionEvent[],
): Map<string, DetectionEvent[]> {
  const messageByToolCall = new Map<string, string>();
  const messageByToolResult = new Map<string, string>();
  for (const message of messages) {
    for (const toolCall of message.tool_calls) {
      messageByToolCall.set(toolCall.id, message.id);
      if (toolCall.result) {
        messageByToolResult.set(toolCall.result.id, message.id);
      }
    }
  }

  const findings = new Map<string, DetectionEvent[]>();
  const eventIdsByMessage = new Map<string, Set<string>>();
  for (const event of events) {
    const messageIds = new Set<string>();
    for (const evidence of event.evidence) {
      if (evidence.message_id) messageIds.add(evidence.message_id);
      if (evidence.tool_call_id) {
        const messageId = messageByToolCall.get(evidence.tool_call_id);
        if (messageId) messageIds.add(messageId);
      }
      if (evidence.tool_result_id) {
        const messageId = messageByToolResult.get(evidence.tool_result_id);
        if (messageId) messageIds.add(messageId);
      }
    }

    for (const messageId of messageIds) {
      const eventIds = eventIdsByMessage.get(messageId) ?? new Set<string>();
      if (eventIds.has(event.id)) continue;
      eventIds.add(event.id);
      eventIdsByMessage.set(messageId, eventIds);
      const messageFindings = findings.get(messageId) ?? [];
      messageFindings.push(event);
      findings.set(messageId, messageFindings);
    }
  }
  return findings;
}
