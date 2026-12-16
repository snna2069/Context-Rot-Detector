from __future__ import annotations

import csv
import io

from fastapi.testclient import TestClient


def _create_session(client: TestClient) -> str:
    response = client.post("/sessions", json={"name": "export test"})
    assert response.status_code == 201
    return response.json()["id"]


def test_json_export_contains_messages_and_tool_results(client: TestClient) -> None:
    session_id = _create_session(client)
    message = client.post(
        f"/sessions/{session_id}/messages",
        json={"role": "assistant", "content": "I checked the deployment."},
    ).json()
    call = client.post(
        f"/sessions/{session_id}/messages/{message['id']}/tool-calls",
        json={"tool_name": "deploy_status", "arguments": {"environment": "prod"}},
    ).json()
    client.post(
        f"/sessions/{session_id}/tool-calls/{call['id']}/result",
        json={"output": {"status": "ready"}},
    )

    response = client.get(f"/v1/sessions/{session_id}/export?format=json")

    assert response.status_code == 200
    exported = response.json()
    assert exported["session"]["id"] == session_id
    assert exported["messages"][0]["tool_calls"][0]["result"]["output"] == {
        "status": "ready"
    }


def test_csv_export_escapes_spreadsheet_formulas(client: TestClient) -> None:
    session_id = _create_session(client)
    client.post(
        f"/sessions/{session_id}/messages",
        json={"role": "user", "content": '=HYPERLINK("https://example.test")'},
    )

    response = client.get(f"/sessions/{session_id}/export?format=csv")

    assert response.status_code == 200
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert rows[0]["content"].startswith("'=")


def test_session_delete_removes_session_and_children(client: TestClient) -> None:
    session_id = _create_session(client)
    message_response = client.post(
        f"/sessions/{session_id}/messages",
        json={"role": "user", "content": "Delete this session."},
    )
    assert message_response.status_code == 201

    deleted = client.delete(f"/v1/sessions/{session_id}")

    assert deleted.status_code == 204
    assert client.get(f"/sessions/{session_id}").status_code == 404


def test_export_enforces_message_limit(client: TestClient, monkeypatch) -> None:
    session_id = _create_session(client)
    for content in ("First message.", "Second message."):
        response = client.post(
            f"/sessions/{session_id}/messages",
            json={"role": "user", "content": content},
        )
        assert response.status_code == 201
    monkeypatch.setattr("app.services.session_export.MAX_EXPORT_MESSAGES", 1)

    response = client.get(f"/sessions/{session_id}/export")

    assert response.status_code == 413
    assert "limited to 1" in response.json()["detail"]


def test_export_rejects_unknown_format(client: TestClient) -> None:
    session_id = _create_session(client)
    response = client.get(f"/sessions/{session_id}/export?format=xml")
    assert response.status_code == 422


def test_missing_session_export_returns_404(client: TestClient) -> None:
    response = client.get("/sessions/missing/export")
    assert response.status_code == 404
