"""supervisor 분류와 실패 시 대체 분류 (design.md §6.3)."""
import pytest
from langchain_core.messages import AIMessage, HumanMessage

from mongle import graph
from tests.fakes import FakeLLM

IMG = "data:image/jpeg;base64,AAAA"
HELLO = [HumanMessage("안녕하세요")]


def use(monkeypatch, llm):
    monkeypatch.setattr(graph, "get_chat_model", lambda **kw: llm)
    return llm


def test_returns_model_route(monkeypatch):
    use(monkeypatch, FakeLLM(route="term"))
    assert graph.classify(HELLO, None) == "term"


@pytest.mark.parametrize("prev, expected", [("appreciation", "appreciation"), (None, "chat")])
def test_fallback_on_error(monkeypatch, prev, expected):
    use(monkeypatch, FakeLLM(fail=True))
    assert graph.classify(HELLO, prev) == expected


def test_fallback_on_unparsed_result(monkeypatch):
    use(monkeypatch, FakeLLM(none=True))
    assert graph.classify(HELLO, "expression") == "expression"


def test_input_has_transcript_prev_route_and_last_image(monkeypatch):
    llm = use(monkeypatch, FakeLLM())
    history = [
        HumanMessage([{"type": "text", "text": "이 그림 봐 주세요"}, {"type": "image_url", "image_url": IMG}]),
        AIMessage("무엇이 먼저 보이나요?"),
        HumanMessage("빨간색이요"),
    ]
    graph.classify(history, "appreciation")
    parts = llm.seen["supervisor"][1].content
    text = parts[0]["text"]
    assert "[직전 분류] appreciation" in text
    assert "학생: 이 그림 봐 주세요 (그림을 함께 올림)" in text
    assert "몽글이: 무엇이 먼저 보이나요?" in text
    assert len(parts) == 1  # 마지막 메시지에 그림이 없으면 이미지를 보내지 않음

    graph.classify(history[:1], None)
    assert llm.seen["supervisor"][1].content[1]["type"] == "image_url"
