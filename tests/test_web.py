"""web_search와 출처 합치기 (design.md §8.2). 타빌리는 가짜로 바꾼다."""
from mongle import config
from mongle.tools import web

WIKI = {"title": "모나리자", "url": "https://ko.wikipedia.org/wiki/모나리자", "content": "레오나르도 다빈치의 초상화"}
WIKI2 = {"title": "다빈치", "url": "https://ko.wikipedia.org/wiki/다빈치", "content": "이탈리아 화가"}
OTHER = {"title": "루브르", "url": "https://www.louvre.fr/mona-lisa", "content": "루브르 박물관 소장"}


def test_merge_keeps_one_link_per_site():
    items = [{"name": "위키백과", "url": WIKI["url"]}, {"name": "위키백과", "url": WIKI2["url"]},
             {"name": "louvre.fr", "url": OTHER["url"]}, {"name": "x", "url": ""}]
    assert web.merge_sources(items) == [{"name": "위키백과", "url": WIKI["url"]}, {"name": "louvre.fr", "url": OTHER["url"]}]


def test_site_name():
    assert web.site_name("https://www.museum.go.kr/site/main") == "국립중앙박물관"
    assert web.site_name("https://www.louvre.fr/a") == "louvre.fr"


def test_research_without_domains_when_trusted_results_are_few(monkeypatch):
    monkeypatch.setattr(config, "TAVILY_API_KEY", "test")
    calls = []

    def fake_search(query, domains):
        calls.append(domains)
        return [WIKI] if domains else [WIKI, OTHER]

    monkeypatch.setattr(web, "_search", fake_search)
    msg = web.web_search.invoke({"type": "tool_call", "id": "1", "name": "web_search", "args": {"query": "모나리자 작가"}})
    assert calls[0] == list(web.TRUSTED_DOMAINS) and calls[1] is None
    assert msg.artifact == [{"name": "위키백과", "url": WIKI["url"]}, {"name": "louvre.fr", "url": OTHER["url"]}]
    assert "http" not in msg.content  # 링크는 모델에 넘기지 않음


def test_failure_and_missing_key(monkeypatch):
    monkeypatch.setattr(config, "TAVILY_API_KEY", "")
    assert web.web_search.func("모나리자") == (web.FAILED, [])

    monkeypatch.setattr(config, "TAVILY_API_KEY", "test")
    monkeypatch.setattr(web, "_search", lambda q, d: (_ for _ in ()).throw(RuntimeError("네트워크")))
    assert web.web_search.func("모나리자") == (web.FAILED, [])
