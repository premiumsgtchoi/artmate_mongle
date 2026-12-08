"""그래프 연결: supervisor → 노드 → 스트림 이벤트 (가짜 모델, API 호출 없음)."""
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from mongle import agent_loop, config, graph
from mongle.prompts.agents import APPRECIATION_GUIDE, CHAT_GUIDE, EXPRESSION_GUIDE, TERM_GUIDE
from mongle.tools import curriculum, sketch, web
from tests.fakes import FakeLLM


def run(monkeypatch, llm, messages=None):
    monkeypatch.setattr(graph, "get_chat_model", lambda **kw: llm)
    monkeypatch.setattr(agent_loop, "get_chat_model", lambda **kw: llm)
    state = {"messages": messages or [HumanMessage("안녕하세요")], "prev_route": None}
    return list(graph.graph.stream(state, stream_mode="custom"))


def test_first_message_image_reaches_supervisor_and_agent(monkeypatch):
    img = "data:image/jpeg;base64,AAAA"
    first = HumanMessage([{"type": "text", "text": "그림 같이 감상해요"}, {"type": "image_url", "image_url": img}])
    llm = FakeLLM(route="appreciation", reply="가장 먼저 무엇이 보이나요?")
    run(monkeypatch, llm, [first])
    sup = llm.seen["supervisor"][1].content
    assert "[이번 메시지의 그림] 있음" in sup[0]["text"] and sup[1]["image_url"] == img
    assert llm.seen["agent"][1].content[1] == {"type": "image_url", "image_url": img}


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


def test_expression_injects_area(monkeypatch):
    seen = {}

    def fake_rank(vec, index, area=None, k=3):
        seen["area"] = area
        return [{"code": "6미02-01", "section": "성취기준", "area": "표현", "text": "[6미02-01] 아이디어를 발전시킨다."}]

    monkeypatch.setattr(curriculum, "rank", fake_rank)
    monkeypatch.setattr(curriculum, "load_index", lambda: [])
    monkeypatch.setattr(curriculum, "get_embeddings", lambda: type("E", (), {"embed_query": lambda s, q: [1.0]})())
    llm = FakeLLM(route="expression", rounds=[{"name": "search_curriculum", "args": {"query": "발상"}},
                                              "어떤 주제로 그려 보고 싶나요?"])
    events = run(monkeypatch, llm)
    assert seen["area"] == "표현"   # 모델이 아니라 노드가 영역을 채운다
    assert EXPRESSION_GUIDE in llm.seen["agent"][0].content
    assert "6미" not in llm.seen["agent"][-1].content  # 모델에 넘긴 도구 결과에 코드 없음
    assert not any(e["type"] == "sources" for e in events)


def test_term_searches_all_areas(monkeypatch):
    seen = {}
    monkeypatch.setattr(curriculum, "rank", lambda v, i, area=None, k=3: seen.setdefault("area", area) or [])
    monkeypatch.setattr(curriculum, "load_index", lambda: [])
    monkeypatch.setattr(curriculum, "get_embeddings", lambda: type("E", (), {"embed_query": lambda s, q: [1.0]})())
    llm = FakeLLM(route="term", rounds=[{"name": "search_curriculum", "args": {"query": "조형 요소 명암"}},
                                        "명암은 밝고 어두운 정도예요."])
    run(monkeypatch, llm)
    assert "area" in seen and seen["area"] is None
    assert TERM_GUIDE in llm.seen["agent"][0].content
    # 용어 노드는 첫 라운드에 search_curriculum을 강제하고, 다음 라운드는 도구 없이 마무리 (design §7)
    assert llm.bound == [(["search_curriculum"], "search_curriculum"), (["search_curriculum"], "none")]


def test_expression_draws_sketch_after_text(monkeypatch):
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300"><circle r="5"/></svg>'
    llm = FakeLLM(route="expression", invoke_reply=svg, rounds=[
        {"name": "draw_sketch", "args": {"scene": "바닷가 모래성", "subjects": "모래성", "composition": "가운데"}},
        "참고 스케치를 그렸어요. 더하고 싶은 것이 있나요?"])
    monkeypatch.setattr(sketch, "get_chat_model", lambda **kw: llm)
    events = run(monkeypatch, llm)
    types = [e["type"] for e in events]
    assert types[0] == "route" and types[-1] == "sketch" and "text" in types
    assert events[-1]["scene"] == "바닷가 모래성" and events[-1]["svg"].startswith("<svg")
    assert ["search_curriculum", "draw_sketch"] == llm.bound[0][0]


SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300"><circle r="5"/></svg>'
SKETCH_CALL = {"name": "draw_sketch", "args": {"scene": "가족 세 명이 나란히 선 초상화", "subjects": "가족", "composition": "가운데"}}


def test_sketch_now_forces_draw_sketch_then_no_tools(monkeypatch):
    llm = FakeLLM(route="expression", sketch_now=True, invoke_reply=SVG, rounds=[SKETCH_CALL, "참고 스케치를 그렸어요."])
    monkeypatch.setattr(sketch, "get_chat_model", lambda **kw: llm)
    events = run(monkeypatch, llm, [HumanMessage("가족 초상화 예시 스케치해줄래?"), AIMessage("누구를 그릴까요?"),
                                    HumanMessage("그냥 네가 알아서 스케치해줘")])
    assert [c for _, c in llm.bound] == ["draw_sketch", "none"]  # 첫 라운드 강제, 다음 라운드 도구 없음
    assert events[-1]["type"] == "sketch" and events[-1]["scene"] == "가족 세 명이 나란히 선 초상화"


def test_no_force_without_sketch_now(monkeypatch):
    llm = FakeLLM(route="expression", sketch_now=False, rounds=["무엇을 그려 볼까요?"])
    run(monkeypatch, llm, [HumanMessage("스케치 그려 주세요")])
    assert [c for _, c in llm.bound] == [None]


def test_sketch_now_ignored_outside_expression(monkeypatch):
    llm = FakeLLM(route="chat", sketch_now=True, rounds=["안녕하세요."])
    run(monkeypatch, llm)
    assert llm.bound == []  # 생각 노드에는 도구가 없고 강제도 없다


def test_tool_rounds_are_capped(monkeypatch):
    monkeypatch.setattr(config, "TAVILY_API_KEY", "")
    call = {"name": "web_search", "args": {"query": "x"}}
    llm = FakeLLM(route="appreciation", rounds=[call] * config.MAX_TOOL_ROUNDS + ["확인된 내용만 말할게요."])
    run(monkeypatch, llm)
    # 상한에 도달한 마지막 라운드는 도구를 더 부르지 못하게 한다
    assert [c for _, c in llm.bound] == [None] * config.MAX_TOOL_ROUNDS + ["none"]
