# Trace import

The Sessions page accepts `.jsonl` and `.json` files up to 900 KB. The import
creates a session and its messages in one database transaction. Invalid input
does not leave a partial session behind.

## Normalized JSONL

Each non-empty line is a JSON object with `role` and `content`. Optional
fields are `id` (mapped to `provider_message_id`), `created_at`, and
`message_metadata`.

```jsonl
{"role":"user","content":"Check the deployment.","id":"message-1"}
{"role":"assistant","content":"The deployment is ready.","id":"message-2"}
```

## OpenAI message JSON

The `openai` format accepts a JSON array of message objects or an object with a
`messages` array. Each message must have a supported `role` and string
`content`; the message `id` is preserved when present.

```json
{
  "messages": [
    {"role": "user", "content": "Check the deployment."},
    {"role": "assistant", "content": "The deployment is ready."}
  ]
}
```

Tool-call records are rejected until the adapter can map both calls and
results without data loss. OTLP, Anthropic, LangChain/LangGraph, LlamaIndex,
Langfuse/LangSmith, and MCP formats are not supported by this initial import
slice.
