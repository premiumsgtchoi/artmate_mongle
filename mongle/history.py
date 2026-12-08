"""요청 형식 검사와 요청 이력 → 랭체인 메시지 변환 (design.md §5.1)."""
from typing import Literal

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from pydantic import BaseModel, Field, field_validator, model_validator

Route = Literal["appreciation", "expression", "term", "chat", "quiz"]
OLD_IMAGE_MARK = "[앞에서 올린 그림, 지금은 볼 수 없음]"  # 시스템 메모 (design §5.1, app.js와 같은 문구)


class Message(BaseModel):
    role: Literal["user", "assistant"]
    text: str = ""
    image: str | None = None  # 가장 최근 학생 이미지 1장만 (JPG/PNG 데이터 URL)

    @field_validator("image")
    @classmethod
    def check_image(cls, v):
        if v is not None and not v.startswith(("data:image/jpeg;base64,", "data:image/png;base64,")):
            raise ValueError("image는 JPG/PNG 데이터 URL이어야 합니다")
        return v

    @model_validator(mode="after")
    def check_not_empty(self):
        # 빈 학생 메시지(글도 그림도 없음)는 모델이 받지 않으므로 400 (design §13)
        if self.role == "user" and not self.text.strip() and not self.image:
            raise ValueError("빈 학생 메시지")
        return self


class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1)
    prev_route: Route | None = None

    @model_validator(mode="after")
    def check_last_is_user(self):
        if self.messages[-1].role != "user":
            raise ValueError("마지막 메시지는 학생 메시지여야 합니다")
        return self


def to_messages(messages: list[Message]) -> list[BaseMessage]:
    """학생 → HumanMessage(텍스트 + 이미지 파트), 몽글이 → AIMessage.
    이미지는 가장 최근 1장만 이미지 파트로 넣고, 그 앞의 이미지는 표시 글자로 바꾼다.
    연속된 학생 메시지는 글을 줄바꿈으로 이어 하나로 합친다 (design §5.1, 오류 뒤 재입력 대비)."""
    last_image = max((i for i, m in enumerate(messages) if m.image), default=-1)
    turns = []  # [역할, 글 목록, 이미지]
    for i, m in enumerate(messages):
        if m.role == "assistant":
            if m.text:  # 빈 답은 모델이 받지 않으므로 뺀다
                turns.append(["assistant", [m.text], None])
            continue
        text = f"{OLD_IMAGE_MARK} {m.text}".strip() if m.image and i != last_image else m.text
        image = m.image if i == last_image else None
        if turns and turns[-1][0] == "user":
            turns[-1][1].append(text)
            turns[-1][2] = image or turns[-1][2]
        else:
            turns.append(["user", [text], image])

    result = []
    for role, texts, image in turns:
        text = "\n".join(t for t in texts if t)
        if role == "assistant":
            result.append(AIMessage(text))
        elif image:
            parts = [{"type": "text", "text": text}] if text else []
            parts.append({"type": "image_url", "image_url": image})
            result.append(HumanMessage(parts))
        else:
            result.append(HumanMessage(text))
    return result


def has_image(message: BaseMessage) -> bool:
    return isinstance(message.content, list) and any(
        isinstance(p, dict) and p.get("type") == "image_url" for p in message.content
    )
