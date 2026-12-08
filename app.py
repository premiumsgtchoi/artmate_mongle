"""FastAPI 진입점: API 경로 + frontend/ 정적 연결 (design.md §3.1)."""
import json
import time
from typing import Literal

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator

from mongle import config

Route = Literal["appreciation", "expression", "term", "chat", "quiz"]


# ----- 요청 형식 (design.md §5.1) -----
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


class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1)
    prev_route: Route | None = None

    @model_validator(mode="after")
    def check_last_is_user(self):
        if self.messages[-1].role != "user":
            raise ValueError("마지막 메시지는 학생 메시지여야 합니다")
        return self


app = FastAPI()


@app.exception_handler(RequestValidationError)
async def bad_request(request, exc):
    # 형식 오류는 400 (FastAPI 기본값 422 대신, design.md §13)
    return JSONResponse(status_code=400, content={"detail": "요청 형식이 올바르지 않습니다."})


@app.get("/api/health")
def health():
    # 키 값은 내보내지 않고 설정 여부만 알려 준다
    return {
        "google_api_key": bool(config.GOOGLE_API_KEY),
        "tavily_api_key": bool(config.TAVILY_API_KEY),
    }


# ======================================================================
# 임시 /api/chat — T3에서 삭제 (실제 그래프 호출로 교체)
# 화면 개발용으로 §5.2 이벤트를 고정 순서로 흘려보낸다. 이 블록 전체를 지운다.
# ======================================================================
TEMP_TEXT = (
    "임시 답변이에요. 지금은 **화면 흐름**을 확인하는 중이라 정해진 문장만 보내요.\n"
    "글자가 조금씩 흘러나오는지, 아래에 예시 스케치와 출처 줄이 잘 보이는지 확인해 주세요."
)
TEMP_SKETCH = {
    "scene": "언덕 위의 집과 나무",
    "svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">'
        '<rect width="400" height="300" fill="#ffffff"/>'
        '<g fill="none" stroke="#3a2e2a" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M10 250 Q200 215 390 250"/>'
        '<rect x="90" y="150" width="120" height="90"/>'
        '<polyline points="80,155 150,95 220,155"/>'
        '<rect x="135" y="190" width="30" height="50"/>'
        '<rect x="102" y="168" width="24" height="22"/>'
        '<rect x="174" y="168" width="24" height="22"/>'
        '<line x1="295" y1="240" x2="295" y2="175"/>'
        '<line x1="310" y1="240" x2="310" y2="175"/>'
        '<circle cx="302" cy="145" r="42"/>'
        '<circle cx="345" cy="55" r="20"/>'
        '</g></svg>'
    ),
}
TEMP_SOURCES = [
    {"name": "국립현대미술관", "url": "https://www.mmca.go.kr"},
    {"name": "국립중앙박물관", "url": "https://www.museum.go.kr"},
]
TEMP_QUIZ = [
    {
        "question": "명암을 표현할 때 가장 먼저 정하면 좋은 것은 무엇일까요?",
        "options": ["그림의 제목", "빛이 오는 방향", "색연필의 개수", "종이의 크기"],
        "answer_index": 1,
        "explanation": "빛이 오는 방향을 정해야 밝은 쪽과 어두운 쪽을 알 수 있어요.",
    },
    {
        "question": "따뜻한 느낌을 주는 색끼리 묶은 것은 무엇일까요?",
        "options": ["파랑, 초록", "남색, 보라", "회색, 검정", "빨강, 주황"],
        "answer_index": 3,
        "explanation": "빨강과 주황은 해나 불을 떠올리게 해서 따뜻한 느낌을 줘요.",
    },
]
TEMP_DELAY = 0.03  # 글자가 흘러나오는 모습을 보기 위한 지연(초)


def temp_events(req: ChatRequest):
    last = req.messages[-1]
    if "퀴즈" in last.text:
        yield {"type": "route", "value": "quiz"}
        yield {"type": "quiz", "items": TEMP_QUIZ}
    else:
        yield {"type": "route", "value": "chat"}
        text = ("그림을 잘 받았어요. " if last.image else "") + TEMP_TEXT
        for i in range(0, len(text), 2):
            yield {"type": "text", "delta": text[i:i + 2]}
        yield {"type": "sketch", **TEMP_SKETCH}
        yield {"type": "sources", "items": TEMP_SOURCES}
    yield {"type": "done"}


@app.post("/api/chat")
def chat(req: ChatRequest):
    def gen():
        for event in temp_events(req):
            time.sleep(TEMP_DELAY)
            yield json.dumps(event, ensure_ascii=False) + "\n"

    return StreamingResponse(gen(), media_type="application/x-ndjson")
# ======================================================================
# 임시 /api/chat 끝 — T3에서 삭제
# ======================================================================


# API 경로보다 반드시 뒤에 둔다
app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend")
