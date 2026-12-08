"""supervisor 분류와 실패 시 대체 분류 (design.md §6.3)."""
import pytest
from langchain_core.messages import AIMessage, HumanMessage

from mongle import graph
from mongle.prompts.supervisor import SUPERVISOR_PROMPT
from tests.fakes import FakeLLM

IMG = "data:image/jpeg;base64,AAAA"
HELLO = [HumanMessage("안녕하세요")]
WITH_IMAGE = HumanMessage([{"type": "text", "text": "이 그림 봐 주세요"}, {"type": "image_url", "image_url": IMG}])


def use(monkeypatch, llm):
    monkeypatch.setattr(graph, "get_chat_model", lambda **kw: llm)
    return llm


def sent_text(llm):
    return llm.seen["supervisor"][1].content[0]["text"]


def test_returns_model_route(monkeypatch):
    use(monkeypatch, FakeLLM(route="term"))
    assert graph.classify(HELLO, None).route == "term"


@pytest.mark.parametrize("prev, expected", [("appreciation", "appreciation"), (None, "chat")])
def test_fallback_on_error(monkeypatch, prev, expected):
    use(monkeypatch, FakeLLM(fail=True))
    r = graph.classify(HELLO, prev)
    assert r.route == expected and r.sketch_now is False


def test_fallback_on_unparsed_result(monkeypatch):
    use(monkeypatch, FakeLLM(none=True))
    assert graph.classify(HELLO, "expression").route == "expression"


def test_input_separates_previous_and_current(monkeypatch):
    llm = use(monkeypatch, FakeLLM())
    graph.classify([WITH_IMAGE, AIMessage("무엇이 먼저 보이나요?"), HumanMessage("빨간색이요")], "appreciation")
    text = sent_text(llm)
    assert "[직전 분류] appreciation" in text
    assert "[이전 대화]\n학생: 이 그림 봐 주세요 (그림을 함께 올림)\n몽글이: 무엇이 먼저 보이나요?" in text
    assert "[분류할 학생 메시지] 빨간색이요" in text
    assert "[이번 메시지의 그림] 없음" in text
    assert len(llm.seen["supervisor"][1].content) == 1  # 이번 메시지에 그림이 없으면 이미지를 보내지 않음


def test_current_image_is_attached(monkeypatch):
    llm = use(monkeypatch, FakeLLM())
    graph.classify([WITH_IMAGE], None)
    parts = llm.seen["supervisor"][1].content
    assert "[이전 대화]\n(없음)" in parts[0]["text"]
    assert "[이번 메시지의 그림] 있음" in parts[0]["text"]
    assert parts[1]["type"] == "image_url"


def test_short_exclamation_after_image_conversation(monkeypatch):
    # "야"가 appreciation으로 분류된 경우: 앞 대화에 그림이 있어도 이번 메시지에는 그림이 없다고 따로 알린다
    llm = use(monkeypatch, FakeLLM())
    graph.classify([WITH_IMAGE, AIMessage("가장 먼저 보이는 색은 무엇인가요?"), HumanMessage("야")], "appreciation")
    text = sent_text(llm)
    assert "[분류할 학생 메시지] 야" in text
    assert "[이번 메시지의 그림] 없음" in text
    assert len(llm.seen["supervisor"][1].content) == 1


def test_own_work_answer_rule(monkeypatch):
    # "직접 그린 작품인가요?" → "직접 그린 작품이에요"는 감상 흐름의 답이어도 expression 규칙이 먼저
    assert '"직접 그린 작품이에요"' in SUPERVISOR_PROMPT
    assert "규칙 6보다 이 규칙을 먼저 적용한다" in SUPERVISOR_PROMPT
    assert SUPERVISOR_PROMPT.index("직접 그린 작품이에요") < SUPERVISOR_PROMPT.index("6. 몽글이의 직전 질문")
    llm = use(monkeypatch, FakeLLM())
    graph.classify([WITH_IMAGE, AIMessage("직접 그린 작품인가요?"), HumanMessage("직접 그린 작품이에요")], "appreciation")
    text = sent_text(llm)
    assert "몽글이: 직접 그린 작품인가요?" in text and "[분류할 학생 메시지] 직접 그린 작품이에요" in text


def test_sketch_now_criteria_in_prompt():
    assert "sketch_now" in SUPERVISOR_PROMPT
    assert '"그냥 알아서 스케치해 줘" → true' in SUPERVISOR_PROMPT
    assert '"스케치 그려 주세요"(장면 없음) → false' in SUPERVISOR_PROMPT
    assert "sketch_now" in graph.Route.model_json_schema()["required"]


def test_prompt_has_conditions_for_short_messages_and_images():
    assert '짧은 감탄이나 부르는 말(예: "야"' in SUPERVISOR_PROMPT           # 짧은 감탄·인사 → chat
    assert "몽글이의 직전 질문에 대한 답" in SUPERVISOR_PROMPT                # prev_route 유지 조건
    assert '[이번 메시지의 그림]이 "없음"이면 이 규칙은 건너뛴다' in SUPERVISOR_PROMPT  # 이미지 규칙 조건
    assert "이전 대화에 그림이 있었다는 이유만으로 appreciation으로 분류하지 않는다" in SUPERVISOR_PROMPT
