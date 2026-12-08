"""FastAPI 진입점: API 경로 + frontend/ 정적 연결 (design.md §3.1)."""
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from mongle import config

app = FastAPI()


@app.get("/api/health")
def health():
    # 키 값은 내보내지 않고 설정 여부만 알려 준다
    return {
        "google_api_key": bool(config.GOOGLE_API_KEY),
        "tavily_api_key": bool(config.TAVILY_API_KEY),
    }


# API 경로보다 반드시 뒤에 둔다
app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend")
