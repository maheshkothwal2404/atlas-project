import json

from fastapi.testclient import TestClient

from backend.playground import stream_demo


def parse_sse_events(body: str) -> list[tuple[str, str]]:
    events = []
    for frame in body.strip().split("\n\n"):
        lines = frame.splitlines()
        event = next(
            line.removeprefix("event: ")
            for line in lines
            if line.startswith("event: ")
        )
        data = next(
            line.removeprefix("data: ")
            for line in lines
            if line.startswith("data: ")
        )
        events.append((event, data))
    return events


def test_stream_sends_all_words_and_done_event(monkeypatch) -> None:
    monkeypatch.setattr(stream_demo, "WORD_DELAY_SECONDS", 0)

    with TestClient(stream_demo.app) as client:
        response = client.post("/stream", json={"query": ""})

    events = parse_sse_events(response.text)
    tokens = [json.loads(data) for event, data in events if event == "token"]

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert len(tokens) == 40
    assert events[-1] == ("done", "{}")


def test_fail_mode_sends_error_event_after_twenty_words(monkeypatch) -> None:
    monkeypatch.setattr(stream_demo, "WORD_DELAY_SECONDS", 0)

    with TestClient(stream_demo.app) as client:
        response = client.post("/stream?fail=true", json={"query": ""})

    events = parse_sse_events(response.text)
    token_events = [event for event, _ in events if event == "token"]

    assert response.status_code == 200
    assert len(token_events) == 20
    assert events[-1] == (
        "error",
        '{"message": "Demo stream failed after word 20."}',
    )


def test_stream_searches_and_sends_matching_saved_record(monkeypatch) -> None:
    monkeypatch.setattr(stream_demo, "WORD_DELAY_SECONDS", 0)
    monkeypatch.setattr(
        stream_demo,
        "search_documents",
        lambda query: [
            {
                "id": "account-access",
                "title": "Getting back into your account",
                "category": "Account access",
                "summary": "Reset your password and troubleshoot sign-in issues.",
            }
        ]
        if query == "reset password"
        else [],
    )

    with TestClient(stream_demo.app) as client:
        response = client.post(
            "/stream",
            json={"query": "reset password"},
        )

    events = parse_sse_events(response.text)
    answer = " ".join(
        json.loads(data) for event, data in events if event == "token"
    )

    assert response.status_code == 200
    assert "Getting back into your account" in answer
    assert "account-access" in answer
    assert events[-1] == ("done", "{}")
