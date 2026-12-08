"""확인 퀴즈: 대화 내용으로 객관식 문항을 구조화 출력으로 만든다 (design.md §9, 아트메이트 quiz.py 참고)."""
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from mongle import config
from mongle.history import has_image
from mongle.llm import get_chat_model
from mongle.prompts.quiz import QUIZ_PROMPT

NOT_ENOUGH = "조금 더 이야기를 나눈 뒤에 퀴즈를 내 볼게요. 먼저 그림을 함께 볼까요?"


class QuizItem(BaseModel):
    question: str = Field(description="문항")
    options: list[str] = Field(min_length=4, max_length=4, description="선택지 4개")
    answer_index: int = Field(ge=0, le=3, description="정답 선택지 번호(0~3)")
    explanation: str = Field(description="대화 내용을 근거로 한 1~2문장 해설")


class Quiz(BaseModel):
    items: list[QuizItem] = Field(min_length=2, max_length=3)


def enough_conversation(messages: list[BaseMessage]) -> bool:
    """출제 재료 조건: 마지막 퀴즈 요청을 뺀 학생 메시지가 QUIZ_MIN_STUDENT_MESSAGES개 이상 (횟수 제한 아님)."""
    return sum(isinstance(m, HumanMessage) for m in messages[:-1]) >= config.QUIZ_MIN_STUDENT_MESSAGES


def to_transcript(messages: list[BaseMessage]) -> str:
    """'학생: … / 몽글이: …' 텍스트. 이미지는 보내지 않고 표시만 넣는다."""
    return "\n".join(
        f"{'학생' if isinstance(m, HumanMessage) else '몽글이'}: {m.text}" + (" (그림을 함께 올림)" if has_image(m) else "")
        for m in messages
    )


def make_quiz(messages: list[BaseMessage]) -> Quiz:
    """마지막 퀴즈 요청 앞의 대화로 1회 출제한다. 해석하지 못하면 예외(→ error 이벤트)."""
    quiz = get_chat_model().with_structured_output(Quiz).invoke([
        SystemMessage(QUIZ_PROMPT),
        HumanMessage(f"[대화]\n{to_transcript(messages[:-1])}"),
    ])
    if quiz is None:
        raise ValueError("퀴즈 응답을 해석하지 못함")
    return quiz
