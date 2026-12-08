"""chunks.json → embeddings.json: 초등 표현·감상 청크 13개를 임베딩한다 (design.md §8.1).
1회 실행: python -m scripts.build_embeddings"""
import json
import math

from mongle import config
from mongle.llm import get_embeddings
from mongle.tools.curriculum import strip_codes

AREAS = ("표현", "감상")
BATCH_SIZE = 100  # 한 요청에 보내는 문장 수


def select_chunks(chunks: list[dict]) -> list[dict]:
    """초등 표현·감상 청크만 고르고, 본문에서 성취기준 코드를 지운다."""
    return [
        {"id": c["id"], "area": m["area"], "code": m["code"], "section": m["section"], "text": strip_codes(c["text"])}
        for c in chunks
        if (m := c["metadata"])["school_level"] == "초등" and m["area"] in AREAS
    ]


def main():
    items = select_chunks(json.loads(config.CHUNKS_JSON.read_text(encoding="utf-8")))
    texts = [it["text"] for it in items]
    vectors = get_embeddings().embed_documents(texts, batch_size=BATCH_SIZE)
    for it, vec in zip(items, vectors):
        it["embedding"] = [round(x, 6) for x in vec]
    config.EMBEDDINGS_JSON.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    print(f"청크 {len(items)}개, 차원 {len(vectors[0])}, 임베딩 요청 {math.ceil(len(texts) / BATCH_SIZE)}회 → {config.EMBEDDINGS_JSON}")


if __name__ == "__main__":
    main()
