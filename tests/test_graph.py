"""그래프 연결: supervisor → 노드 → 스트림 이벤트 (가짜 모델, API 호출 없음)."""
from langchain_core.messages import HumanMessage

from mongle import agent_loop, graph
from mongle.prompts.agents import CHAT_GUIDE
from tests.fakes import FakeLLM


def run(monkeypatch, llm):
    monkeypatch.setattr(graph, "get_chat_model", lambda **kw: llm)
    monkeypatch.setattr(agent_loop, "get_chat_model", lambda **kw: llm)
    state = {"messages": [HumanMessage("안녕하세요")], "prev_route": None}
    return list(graph.graph.stream(state, stream_mode="custom"))


def test_route_then_streamed_text(monkeypatch):
    llm = FakeLLM(route="chat", reply="안녕하세요. 저는 몽글이에요.")
    events = run(monkeypatch, llm)
    assert events[0] == {"type": "route", "value": "chat"}
    assert all(e["type"] == "text" for e in events[1:])
    assert "".join(e["delta"] for e in events[1:]) == "안녕하세요. 저는 몽글이에요."
    assert CHAT_GUIDE in llm.seen["agent"][0].content  # 생각 노드는 생각 지침을 받는다


def test_other_nodes_use_base_prompt_only(monkeypatch):
    llm = FakeLLM(route="term", reply="명암은 밝고 어두운 정도예요.")
    events = run(monkeypatch, llm)
    assert events[0]["value"] == "term"
    assert CHAT_GUIDE not in llm.seen["agent"][0].content
