"""교육과정 검색: 코사인 순위(가짜 임베딩), 영역 필터, 코드 제거 (design.md §8.1)."""
import json

import pytest

from mongle import config
from mongle.tools import curriculum
from scripts.build_embeddings import select_chunks

INDEX = [
    {"id": "a", "area": "표현", "code": "6미02-01", "section": "성취기준", "text": "발상 주제", "embedding": [1.0, 0.0]},
    {"id": "b", "area": "감상", "code": "6미03-02", "section": "성취기준", "text": "작품 분석", "embedding": [0.9, 0.1]},
    {"id": "c", "area": "표현", "code": "", "section": "고려 사항", "text": "재료와 방법", "embedding": [0.0, 1.0]},
    {"id": "d", "area": "감상", "code": "", "section": "내용 체계", "text": "비평", "embedding": [-1.0, 0.0]},
]


class FakeEmbeddings:
    def __init__(self, vec):
        self.vec, self.queries = vec, []

    def embed_query(self, q):
        self.queries.append(q)
        return self.vec


@pytest.fixture
def index_file(tmp_path, monkeypatch):
    path = tmp_path / "embeddings.json"
    path.write_text(json.dumps(INDEX, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(config, "EMBEDDINGS_JSON", path)
    curriculum.load_index.cache_clear()
    yield path
    curriculum.load_index.cache_clear()


def test_rank_by_cosine():
    assert [it["id"] for it in curriculum.rank([1.0, 0.0], INDEX, k=3)] == ["a", "b", "c"]
    assert [it["id"] for it in curriculum.rank([0.0, 1.0], INDEX, k=2)] == ["c", "b"]


def test_area_filter():
    assert [it["id"] for it in curriculum.rank([1.0, 0.0], INDEX, area="감상")] == ["b", "d"]


def test_select_chunks_from_real_data_removes_codes():
    chunks = json.loads(config.CHUNKS_JSON.read_text(encoding="utf-8"))
    items = select_chunks(chunks)
    assert len(items) == 13
    assert {it["area"] for it in items} == {"표현", "감상"}
    assert sum(1 for it in items if it["code"]) == 9  # 성취기준 9 + 고려 사항 2 + 내용 체계 2
    assert not any(curriculum.CODE_RE.search(it["text"]) or "6미0" in it["text"] for it in items)


def test_tool_returns_text_without_codes(index_file, monkeypatch):
    monkeypatch.setattr(config, "RAG_TOP_K", 3)
    monkeypatch.setattr(curriculum, "get_embeddings", lambda: FakeEmbeddings([1.0, 0.0]))
    INDEX_WITH_CODE = [dict(INDEX[0], text="[6미02-01] 다양한 방법으로 아이디어를 연결한다.")] + INDEX[1:]
    index_file.write_text(json.dumps(INDEX_WITH_CODE, ensure_ascii=False), encoding="utf-8")
    content, labels = curriculum.search_curriculum.func("발상", area="표현")
    assert "6미" not in content and "다양한 방법으로" in content
    assert labels == ["6미02-01", "고려 사항·표현"]  # 코드 목록은 artifact(로그용)로만


def test_injected_area_is_hidden_from_model():
    schema = curriculum.search_curriculum.tool_call_schema.model_json_schema()
    assert list(schema["properties"]) == ["query"]


def test_missing_index_or_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "EMBEDDINGS_JSON", tmp_path / "없음.json")
    curriculum.load_index.cache_clear()
    monkeypatch.setattr(curriculum, "get_embeddings", lambda: FakeEmbeddings([1.0, 0.0]))
    assert curriculum.search_curriculum.func("명암") == (curriculum.NOT_FOUND, [])
    curriculum.load_index.cache_clear()
