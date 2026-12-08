"""그래프 연결: supervisor → 노드 → 스트림 이벤트 (가짜 모델, API 호출 없음)."""
from langchain_core.messages import HumanMessage, ToolMessage

from mongle import agent_loop, config, graph
from mongle.prompts.agents import APPRECIATION_GUIDE, CHAT_GUIDE
from mongle.tools import web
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


def test_appreciation_calls_web_search_and_sends_sources(monkeypatch):
    monkeypatch.setattr(config, "TAVILY_API_KEY", "test")
    monkeypatch.setattr(web, "_search", lambda q, d: [
        {"title": "모나리자", "url": "https://ko.wikipedia.org/wiki/a", "content": "다빈치"},
        {"title": "다빈치", "url": "https://ko.wikipedia.org/wiki/b", "content": "화가"},
    ])
    llm = FakeLLM(route="appreciation", rounds=[{"name": "web_search", "args": {"query": "모나리자 작가"}},
                                                "레오나르도 다빈치가 그렸어요."])
    events = run(monkeypatch, llm)
    assert [e["type"] for e in events][0] == "route" and events[-1]["type"] == "sources"
    assert "".join(e["delta"] for e in events if e["type"] == "text") == "레오나르도 다빈치가 그렸어요."
    assert events[-1]["items"] == [{"name": "위키백과", "url": "https://ko.wikipedia.org/wiki/a"}]  # 같은 사이트는 하나
    assert APPRECIATION_GUIDE in llm.seen["agent"][0].content
    assert llm.bound[0] == (["web_search"], None)
    assert isinstance(llm.seen["agent"][-1], ToolMessage)  # 도구 결과가 다음 라운드에 들어감


def test_tool_rounds_are_capped(monkeypatch):
    monkeypatch.setattr(config, "TAVILY_API_KEY", "")
    call = {"name": "web_search", "args": {"query": "x"}}
    llm = FakeLLM(route="appreciation", rounds=[call] * config.MAX_TOOL_ROUNDS + ["확인된 내용만 말할게요."])
    run(monkeypatch, llm)
    # 상한에 도달한 마지막 라운드는 도구를 더 부르지 못하게 한다
    assert [c for _, c in llm.bound] == [None] * config.MAX_TOOL_ROUNDS + ["none"]
