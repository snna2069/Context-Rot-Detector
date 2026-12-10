from __future__ import annotations

from fastapi.testclient import TestClient


def test_import_jsonl_creates_ordered_session_and_messages(client: TestClient) -> None:
    response = client.post(
        "/v1/sessions/import",
        json={
            "name": "jsonl import",
            "format": "jsonl",
            "content": (
                '{"role":"user","content":"Check status.","id":"m-1"}\n'
                '{"role":"assistant","content":"Status is pending.","id":"m-2"}\n'
            ),
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["format"] == "jsonl"
    assert body["message_count"] == 2
    assert body["session"]["session_metadata"] == {
        "source": "import",
        "import_format": "jsonl",
    }

    messages = client.get(f"/sessions/{body['session']['id']}/messages").json()
    assert [message["sequence_number"] for message in messages] == [1, 2]
    assert [message["provider_message_id"] for message in messages] == ["m-1", "m-2"]


def test_import_openai_message_array(client: TestClient) -> None:
    response = client.post(
        "/sessions/import",
        json={
            "name": "openai import",
            "format": "openai",
            "content": (
                '{"messages":[{"role":"user","content":"hello"},'
                '{"role":"assistant","content":"hi"}]}'
            ),
        },
    )

    assert response.status_code == 201
    assert response.json()["message_count"] == 2


def test_invalid_trace_is_rejected_without_creating_session(client: TestClient) -> None:
    before = len(client.get("/sessions").json())

    response = client.post(
        "/sessions/import",
        json={
            "name": "bad import",
            "format": "jsonl",
            "content": '{"role":"user","content":"ok"}\nnot-json',
        },
    )

    assert response.status_code == 422
    assert "Line 2" in response.json()["detail"]
    assert len(client.get("/sessions").json()) == before


def test_tool_calls_are_rejected_instead_of_silently_discarded(
    client: TestClient,
) -> None:
    response = client.post(
        "/sessions/import",
        json={
            "name": "tool import",
            "format": "jsonl",
            "content": (
                '{"role":"assistant","content":"","tool_calls":[{"id":"call-1"}]}'
            ),
        },
    )

    assert response.status_code == 422
    assert "tool-call import is not supported" in response.json()["detail"]


def test_tool_results_are_rejected_instead_of_losing_call_association(
    client: TestClient,
) -> None:
    response = client.post(
        "/sessions/import",
        json={
            "name": "tool result import",
            "format": "jsonl",
            "content": ('{"role":"tool","content":"result","tool_call_id":"call-1"}'),
        },
    )

    assert response.status_code == 422
    assert "tool-call/result import is not supported" in response.json()["detail"]
