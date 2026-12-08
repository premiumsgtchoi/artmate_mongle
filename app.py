"""FastAPI 진입점: API 경로 + frontend/ 정적 연결 (design.md §3.1)."""
import logging

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from mongle import config, events
from mongle.graph import graph
from mongle.history import ChatRequest, to_messages

logging.basicConfig(level=logging.WARNING)
logging.getLogger("mongle").setLevel(logging.INFO)  # 분류 이유·교육과정 검색 코드는 서버 로그에만 (design §8.1)
logger = logging.getLogger("mongle.app")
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


@app.post("/api/chat")
def chat(req: ChatRequest):
    # 내용은 남기지 않고 메시지 수와 이미지 위치·크기만 기록한다 (design §5.3)
    images = [f"{i}번째 {len(m.image) // 1024}KB" for i, m in enumerate(req.messages) if m.image]
    logger.info("chat 요청: 메시지 %d개, 이미지 %s", len(req.messages), ", ".join(images) or "없음")
    if any(m.image and len(m.image) > config.MAX_IMAGE_CHARS for m in req.messages):
        return JSONResponse(status_code=413, content={"detail": "그림이 너무 커요."})  # design §13

    def gen():
        if not config.GOOGLE_API_KEY:
            yield events.to_line(events.error(events.NO_KEY_MESSAGE))
            return
        try:
            state = {"messages": to_messages(req.messages), "prev_route": req.prev_route}
            for event in graph.stream(state, stream_mode="custom"):
                yield events.to_line(event)
        except Exception:
            # 예외 내용은 학생에게 보내지 않고 서버 로그에만 남긴다
            logger.exception("응답 생성 실패")
            yield events.to_line(events.error())
            return
        yield events.to_line(events.done())

    return StreamingResponse(gen(), media_type="application/x-ndjson")


# API 경로보다 반드시 뒤에 둔다
app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend")
