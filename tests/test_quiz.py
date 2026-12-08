"""확인 퀴즈 노드 (design.md §9). 모델은 가짜로 바꾼다."""
import pytest
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import ValidationError

from mongle import agent_loop, graph, quiz
from tests.fakes import FakeLLM

IMG = "data:image/jpeg;base64,AAAA"
TALK = [
    HumanMessage([{"type": "text", "text": "그림 같이 감상해요"}, {"type": "image_url", "image_url": IMG}]),
    AIMessage("가장 먼저 무엇이 보이나요?"),
    HumanMessage("노란 해바라기요"),
    AIMessage("해바라기가 어떤 느낌을 주나요?\n[아이디어 스케치를 그림: 해바라기 꽃밭]"),
    HumanMessage("퀴즈 내 주세요"),
]
SAMPLE = quiz.Quiz(items=[
    quiz.QuizItem(question="그림에서 가장 먼저 보인 것은 무엇이었나요?", options=["해바라기", "바다", "자동차", "눈사람"],
                  answer_index=0, explanation="대화에서 노란 해바라기가 가장 먼저 보인다고 했어요."),
    quiz.QuizItem(question="해바라기는 무슨 색이었나요?", options=["파란색", "초록색", "노란색", "보라색"],
                  answer_index=2, explanation="노란 해바라기라고 이야기했어요."),
])


def run(monkeypatch, llm, messages):
    monkeypatch.setattr(graph, "get_chat_model", lambda **kw: llm)
    monkeypatch.setattr(agent_loop, "get_chat_model", lambda **kw: llm)
    monkeypatch.setattr(quiz, "get_chat_model", lambda **kw: llm)
    return list(graph.graph.stream({"messages": messages, "prev_route": None}, stream_mode="custom"))


def test_enough_conversation_excludes_request():
    assert quiz.enough_conversation(TALK)
    assert not quiz.enough_conversation([HumanMessage("퀴즈 내 주세요")])
    assert not quiz.enough_conversation([HumanMessage("안녕하세요"), AIMessage("안녕하세요!"), HumanMessage("퀴즈 내 주세요")])


def test_transcript_has_no_image_data():
    text = quiz.to_transcript(TALK[:-1])
    assert text.startswith("학생: 그림 같이 감상해요 (그림을 함께 올림)\n몽글이: 가장 먼저 무엇이 보이나요?")
    assert "base64" not in text


def test_quiz_node_sends_quiz_card(monkeypatch):
    llm = FakeLLM(route="quiz", quiz=SAMPLE)
    events = run(monkeypatch, llm, TALK)
    assert [e["type"] for e in events] == ["route", "quiz"]
    assert events[1]["items"][1] == SAMPLE.items[1].model_dump()
    sent = llm.seen["quiz"][1].content
    assert "노란 해바라기요" in sent and "퀴즈 내 주세요" not in sent  # 퀴즈 요청 앞의 대화로만 출제


def test_quiz_node_asks_for_more_talk(monkeypatch):
    llm = FakeLLM(route="quiz", quiz=SAMPLE)
    events = run(monkeypatch, llm, [HumanMessage("퀴즈 내 주세요")])
    assert events == [{"type": "route", "value": "quiz"}, {"type": "text", "delta": quiz.NOT_ENOUGH}]
    assert "quiz" not in llm.seen  # 모델을 부르지 않음


def test_unparsed_quiz_raises(monkeypatch):
    with pytest.raises(ValueError):
        run(monkeypatch, FakeLLM(route="quiz", quiz=None), TALK)


def test_quiz_schema_limits():
    with pytest.raises(ValidationError):
        quiz.QuizItem(question="?", options=["a", "b", "c"], answer_index=0, explanation="x")
    with pytest.raises(ValidationError):
        quiz.Quiz(items=SAMPLE.items[:1])
