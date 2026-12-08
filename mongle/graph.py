"""랭그래프: 상태, supervisor, 노드 6개, 그래프 조립 (design.md §6)."""
import logging
from typing import TypedDict

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from mongle import events
from mongle.agent_loop import run_agent
from mongle.history import Route as RouteName, has_image
from mongle.llm import get_chat_model
from mongle.prompts.agents import APPRECIATION_GUIDE, CHAT_GUIDE, EXPRESSION_GUIDE, TERM_GUIDE, build_system
from mongle.prompts.supervisor import SUPERVISOR_PROMPT
from mongle.quiz import NOT_ENOUGH, enough_conversation, make_quiz
from mongle.tools.curriculum import search_curriculum
from mongle.tools.sketch import draw_sketch
from mongle.tools.web import merge_sources, web_search

logger = logging.getLogger(__name__)
SUPERVISOR_RECENT = 6  # supervisor에 보내는 최근 메시지 수


class MongleState(TypedDict):
    messages: list[BaseMessage]   # 요청마다 브라우저 이력으로 새로 만든다
    prev_route: str | None        # 직전 분류
    route: str                    # supervisor 분류 결과


class Route(BaseModel):
    route: RouteName
    reason: str   # 개발 확인용, 화면 표시 안 함


# ---------- supervisor ----------
def _supervisor_input(messages: list[BaseMessage], prev_route: str | None) -> HumanMessage:
    """이전 대화, 분류할 메시지, 이번 메시지의 그림 유무를 나눠 적는다 (design §6.3).
    이번 메시지에 그림이 있으면 이미지 파트를 함께 붙인다."""
    *before, last = messages[-SUPERVISOR_RECENT:]
    lines = []
    for m in before:
        who = "학생" if isinstance(m, HumanMessage) else "몽글이"
        mark = " (그림을 함께 올림)" if has_image(m) else ""
        lines.append(f"{who}: {m.text}{mark}")
    image = has_image(last)
    text = (
        f"[직전 분류] {prev_route or '없음'}\n\n"
        f"[이전 대화]\n{chr(10).join(lines) or '(없음)'}\n\n"
        f"[분류할 학생 메시지] {last.text or '(글 없음)'}\n"
        f"[이번 메시지의 그림] {'있음' if image else '없음'}"
    )
    parts = [{"type": "text", "text": text}]
    if image:
        parts += [p for p in last.content if isinstance(p, dict) and p.get("type") == "image_url"]
    return HumanMessage(parts)


def classify(messages: list[BaseMessage], prev_route: str | None) -> str:
    """구조화 출력 1회로 분류한다. 실패하면 prev_route, 그것도 없으면 chat (대화는 끊기지 않음)."""
    try:
        result = get_chat_model().with_structured_output(Route).invoke(
            [SystemMessage(SUPERVISOR_PROMPT), _supervisor_input(messages, prev_route)]
        )
        if result is None:
            raise ValueError("분류 응답을 해석하지 못함")
        logger.info("route=%s reason=%s", result.route, result.reason)
        return result.route
    except Exception:
        logger.exception("supervisor 분류 실패, 대체 분류 사용")
        return prev_route or "chat"


def supervisor(state: MongleState) -> dict:
    route = classify(state["messages"], state.get("prev_route"))
    get_stream_writer()(events.route(route))
    return {"route": route}


# ---------- 에이전트 노드 ----------
def _agent(guide: str = "", tools: tuple = (), inject: dict | None = None):
    def node(state: MongleState) -> dict:
        artifacts = run_agent(build_system(guide), state["messages"], tools, inject)
        write = get_stream_writer()
        # 이벤트 순서: text… → sketch → sources (design §5.2)
        for name, art in artifacts:
            if name == draw_sketch.name and art:
                write(events.sketch(art["svg"], art["scene"]))
        # 웹 검색 출처는 루프가 끝난 뒤 같은 사이트를 합쳐 sources 이벤트로 보낸다 (design §8.2)
        found = merge_sources([s for name, art in artifacts if name == web_search.name for s in art])
        if found:
            write(events.sources(found))
        return {}
    return node


def quiz_node(state: MongleState) -> dict:
    """대화가 충분하면 구조화 출력 1회로 퀴즈 카드, 아니면 안내 문장 (design §9). 실패는 error 이벤트로."""
    write = get_stream_writer()
    if not enough_conversation(state["messages"]):
        write(events.text(NOT_ENOUGH))
        return {}
    write(events.quiz([item.model_dump() for item in make_quiz(state["messages"]).items]))
    return {}


NODES = {
    "appreciation": _agent(APPRECIATION_GUIDE, (web_search,)),
    # 표현 노드는 교육과정 검색 영역을 "표현"으로 고정해 주입한다 (design §6.4)
    "expression": _agent(EXPRESSION_GUIDE, (search_curriculum, draw_sketch), {search_curriculum.name: {"area": "표현"}}),
    "term": _agent(TERM_GUIDE, (search_curriculum,)),
    "chat": _agent(CHAT_GUIDE),
    "quiz": quiz_node,
}


def build_graph():
    g = StateGraph(MongleState)
    g.add_node("supervisor", supervisor)
    for name, node in NODES.items():
        g.add_node(name, node)
        g.add_edge(name, END)
    g.add_edge(START, "supervisor")
    g.add_conditional_edges("supervisor", lambda s: s["route"], list(NODES))
    return g.compile()


graph = build_graph()
