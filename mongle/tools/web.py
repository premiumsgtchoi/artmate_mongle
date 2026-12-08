"""웹 검색 도구 web_search (design.md §8.2, 아트메이트 tools/web.py 참고)."""
import logging
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from urllib.parse import urlparse

from langchain_core.tools import ToolException, tool
from langchain_tavily import TavilySearch

from mongle import config

logger = logging.getLogger(__name__)
_POOL = ThreadPoolExecutor(max_workers=4)
FAILED ="웹 검색 실패: 확인된 정보만으로 짧게 답할 것"

# 신뢰 도메인과 출처 표기용 기관명 (OI-06)
TRUSTED_DOMAINS = {
    "mmca.go.kr": "국립현대미술관",
    "museum.go.kr": "국립중앙박물관",
    "emuseum.go.kr": "e뮤지엄",
    "encykorea.aks.ac.kr": "한국민족문화대백과",
    "ko.wikipedia.org": "위키백과",
    "artsandculture.google.com": "Google Arts & Culture",
}


@lru_cache
def get_tavily() -> TavilySearch:
    return TavilySearch(max_results=config.WEB_MAX_RESULTS, search_depth="basic",
                        tavily_api_key=config.TAVILY_API_KEY)


def _search(query: str, domains: list[str] | None) -> list[dict]:
    # 타빌리 클라이언트에는 시간 제한이 없어서 WEB_TIMEOUT을 넘기면 TimeoutError로 실패 처리한다
    future = _POOL.submit(get_tavily().invoke, {"query": query, "include_domains": domains})
    try:
        res = future.result(timeout=config.WEB_TIMEOUT)
    except ToolException:  # 결과 0건이면 TavilySearch가 예외를 낸다
        return []
    if "error" in res:
        raise RuntimeError(res["error"])
    return res["results"]


def site_name(url: str) -> str:
    host = urlparse(url).netloc.removeprefix("www.")
    return next((name for d, name in TRUSTED_DOMAINS.items() if host.endswith(d)), host)


@tool(response_format="content_and_artifact")
def web_search(query: str) -> tuple[str, list[dict]]:
    """작가, 작품, 미술사·시대 배경 같은 사실 정보를 신뢰할 수 있는 사이트에서 검색한다.
    미술 개념·학습 내용(명암, 구도, 감상 방법 등)은 이 도구로 찾지 않는다.

    이미 알고 있는 사실이라도 이 도구로 확인한 뒤 답한다.
    출처는 시스템이 답 아래에 자동으로 붙이므로 답에 쓰지 않는다."""
    if not config.TAVILY_API_KEY:
        logger.warning("web_search: TAVILY_API_KEY 없음")
        return FAILED, []
    try:
        results = _search(query, list(TRUSTED_DOMAINS))
        # 신뢰 도메인 결과가 부족하면 도메인 제한 없이 1회 재검색해 남은 자리를 채운다
        if len(results) < config.WEB_MIN_TRUSTED:
            seen = {r["url"] for r in results}
            extra = [r for r in _search(query, None) if r["url"] not in seen]
            results += extra[: config.WEB_MAX_RESULTS - len(results)]
    except Exception:
        logger.exception("web_search 실패")
        return FAILED, []
    if not results:
        return "웹 검색 결과 없음: 확인된 정보만으로 짧게 답할 것", []

    # 링크는 모델에 넘기지 않는다(출처는 시스템이 artifact의 URL로 붙임)
    content = "\n\n".join(
        f"[{i}] {r['title']} (사이트: {site_name(r['url'])})\n{r['content']}"
        for i, r in enumerate(results, 1)
    )
    return content, [{"name": site_name(r["url"]), "url": r["url"]} for r in results]


def merge_sources(items: list[dict]) -> list[dict]:
    """같은 사이트는 처음 나온 링크 하나만 남긴다 (sources 이벤트용)."""
    first = {}
    for it in items:
        if it.get("url"):
            first.setdefault(it["name"], it)
    return list(first.values())
