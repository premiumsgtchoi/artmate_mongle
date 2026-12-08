"""모델명, 경로, 상수 (design.md §4)."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")  # 배포(Vercel)에서는 파일이 없고 환경 변수를 그대로 읽는다

# API 키
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")

# 모델
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
THINKING_LEVEL = "minimal"  # 채팅 모델 생각 수준: 첫 글자 시간 단축 (design §2)

# 경로
DATA_DIR = ROOT_DIR / "data"
CHUNKS_JSON = DATA_DIR / "chunks.json"
EMBEDDINGS_JSON = DATA_DIR / "embeddings.json"
FRONTEND_DIR = ROOT_DIR / "frontend"

# 상수
IMAGE_MAX_SIDE = 1024
IMAGE_JPEG_QUALITY = 0.85
RAG_TOP_K = 3
MAX_TOOL_ROUNDS = 3
WEB_MAX_RESULTS = 3
WEB_MIN_TRUSTED = 2
QUIZ_MIN_STUDENT_MESSAGES = 2  # 이보다 학생 메시지가 적으면 퀴즈 대신 안내
SKETCH_MAX_CHARS = 20000  # 스케치 SVG 길이 상한
LLM_TIMEOUT = 25          # Gemini 호출 한 번의 시간 상한(초)
LLM_MAX_RETRIES = 1       # 기본값 6이면 사용량 초과 때 Vercel 60초를 넘김
WEB_TIMEOUT = 10          # 타빌리 검색 한 번의 시간 상한(초)
MAX_IMAGE_CHARS = 3_000_000  # 요청 속 이미지 데이터 URL 길이 상한(약 2.2MB), 넘으면 413
