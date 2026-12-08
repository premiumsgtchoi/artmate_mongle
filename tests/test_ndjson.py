"""NDJSON 스트림 줄 형식 (design.md §5.2).

지금은 임시 /api/chat을 대상으로 한다. T3에서 가짜 그래프를 쓰는 테스트로 바꾼다.
"""
import json

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)
TYPES = {"route", "text", "sources", "sketch", "quiz", "error", "done"}


def stream(text):
    res = client.post("/api/chat", json={"messages": [{"role": "user", "text": text}]})
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("application/x-ndjson")
    body = res.text
    assert body.endswith("\n")
    return [json.loads(line) for line in body.splitlines()]  # 줄마다 JSON 하나


def test_every_line_is_event_with_known_type():
    events = stream("안녕하세요")
    assert all(e["type"] in TYPES for e in events)
    assert events[0]["type"] == "route"
    assert events[-1]["type"] == "done"


def test_text_event_order():
    types = [e["type"] for e in stream("안녕하세요")]
    # route → text… → sketch → sources → done
    assert types[1] == "text"
    assert types.index("sketch") > max(i for i, t in enumerate(types) if t == "text")
    assert types.index("sources") > types.index("sketch")


def test_quiz_event_shape():
    events = stream("퀴즈 내 주세요")
    assert [e["type"] for e in events] == ["route", "quiz", "done"]
    items = events[1]["items"]
    assert 2 <= len(items) <= 3
    for q in items:
        assert len(q["options"]) == 4
        assert 0 <= q["answer_index"] <= 3
        assert q["question"] and q["explanation"]
