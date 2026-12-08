"""/api/chat NDJSON 스트림 줄 형식 (design.md §5.2). 그래프는 가짜로 바꿔 API를 부르지 않는다."""
import json

import pytest
from fastapi.testclient import TestClient

import app as main
from mongle import config, events
from tests.fakes import FakeGraph

client = TestClient(main.app)
BODY = {"messages": [{"role": "user", "text": "안녕하세요"}]}


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_API_KEY", "test-key")


def post(monkeypatch, fake):
    monkeypatch.setattr(main, "graph", fake)
    res = client.post("/api/chat", json=BODY)
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("application/x-ndjson")
    assert res.text.endswith("\n")
    return [json.loads(line) for line in res.text.splitlines()]  # 줄마다 JSON 하나


def test_line_format():
    assert events.to_line(events.text("명암")) == '{"type": "text", "delta": "명암"}\n'


def test_graph_events_then_done(monkeypatch, key):
    out = post(monkeypatch, FakeGraph([events.route("chat"), events.text("안녕"), events.text("하세요")]))
    assert [e["type"] for e in out] == ["route", "text", "text", "done"]


def test_error_hides_exception(monkeypatch, key):
    out = post(monkeypatch, FakeGraph([events.route("chat")], error=RuntimeError("비밀 내부 오류")))
    assert out[-1] == {"type": "error", "message": events.ERROR_MESSAGE}
    assert "비밀" not in json.dumps(out, ensure_ascii=False)


def test_first_message_image_reaches_graph(monkeypatch, key):
    # 대화 첫 메시지에 그림: 그래프가 받는 메시지에 이미지 파트가 있어야 한다
    fake = FakeGraph([events.route("appreciation")])
    monkeypatch.setattr(main, "graph", fake)
    img = "data:image/jpeg;base64," + "A" * 4000
    client.post("/api/chat", json={"messages": [{"role": "user", "text": "그림 같이 감상해요", "image": img}]})
    (first,) = fake.state["messages"]
    assert first.content == [{"type": "text", "text": "그림 같이 감상해요"}, {"type": "image_url", "image_url": img}]


def test_missing_key(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_API_KEY", "")
    out = post(monkeypatch, FakeGraph([events.route("chat")]))
    assert out == [{"type": "error", "message": events.NO_KEY_MESSAGE}]
