# Context Rot Detector Python SDK

Install from this directory with `pip install .` (or install a published
`context-rot-detector` package when available). No third-party runtime
dependency is required.

```python
from crd import ContextRotClient

client = ContextRotClient("http://localhost:8000", api_key="optional")
session = client.import_trace("support trace", open("trace.jsonl").read())
analysis = client.analyze(session["session"]["id"])
```

The CLI imports a JSONL trace through the configured CRD API, analyzes it, and
prints JSON, Markdown, or SARIF:

```text
crd analyze trace.jsonl --fail-under 70 --format sarif
```

Set `CRD_API_URL` and, when required by the server, `CRD_API_KEY`. Exit status
1 means a measured score fell below the threshold; status 2 means the input,
API, or measurement was unavailable. The CLI intentionally refuses to treat
an unmeasured score as passing.
