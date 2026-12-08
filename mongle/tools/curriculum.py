"""교육과정 검색 도구 search_curriculum (design.md §8.1, 아트메이트 tools/curriculum.py 참고).
Chroma 대신 data/embeddings.json + 코사인 유사도(표준 라이브러리)."""
import json
import logging
import math
import re
from functools import lru_cache
from typing import Annotated

from langchain_core.tools import InjectedToolArg, tool

from mongle import config
from mongle.llm import get_embeddings

logger = logging.getLogger(__name__)
CODE_RE = re.compile(r"\[\d미\d{2}-\d{2}\] ?")
NOT_FOUND = "교육과정 근거를 찾지 못함: 초등 5~6학년 수준에 맞게 짧게 답할 것"


def strip_codes(text: str) -> str:
    return CODE_RE.sub("", text)


@lru_cache
def load_index() -> list[dict]:
    return json.loads(config.EMBEDDINGS_JSON.read_text(encoding="utf-8"))


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def rank(query_vec: list[float], index: list[dict], area: str | None = None, k: int = config.RAG_TOP_K) -> list[dict]:
    """영역 조건에 맞는 청크를 코사인 유사도 순으로 상위 k개."""
    candidates = [it for it in index if area is None or it["area"] == area]
    return sorted(candidates, key=lambda it: cosine(query_vec, it["embedding"]), reverse=True)[:k]


@tool(response_format="content_and_artifact")
def search_curriculum(query: str, area: Annotated[str | None, InjectedToolArg] = None) -> tuple[str, list[str]]:
    """2022 개정 미술과 교육과정(초등 5~6학년군)에서 관련 내용을 찾는다.
    학생에게 미술 개념이나 표현 방법을 설명하기 전에 초등 수준의 학습 내용을 확인할 때 쓴다.
    query는 학생 표현 그대로가 아니라 교육과정 용어로 바꿔 쓴다.
    예) 명암 → 조형 요소, 비평 → 감상, 색 섞기 → 표현 재료와 방법,
        그림 설명하기 → 작품의 내용과 형식 분석, 아이디어 떠올리기 → 발상
    작가·작품·시대 배경 같은 사실은 이 도구로 찾지 않는다.
    결과는 답의 수준과 방향을 정하는 내부 근거이다. 학생에게 인용하거나 출처로 밝히지 않는다."""
    try:
        hits = rank(get_embeddings().embed_query(query), load_index(), area)
    except Exception:
        logger.exception("search_curriculum 실패")
        return NOT_FOUND, []
    if not hits:
        return NOT_FOUND, []
    # 모델에는 코드를 지운 본문만 넘기고(spec P2), 코드 목록은 서버 로그에만 남긴다
    labels = [h["code"] or f"{h['section']}·{h['area']}" for h in hits]
    logger.info("search_curriculum query=%r area=%s → %s", query, area, labels)
    return "\n\n".join(strip_codes(h["text"]) for h in hits), labels
