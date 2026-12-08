"""Gemini 채팅·임베딩 객체 생성."""
from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings

from mongle import config


@lru_cache
def get_chat_model(**kwargs) -> ChatGoogleGenerativeAI:
    # 같은 설정의 객체는 한 번만 만들어 재사용한다 (호출마다 접속 준비를 반복하지 않음)
    return ChatGoogleGenerativeAI(
        model=config.GEMINI_MODEL,
        google_api_key=config.GOOGLE_API_KEY,
        thinking_level=config.THINKING_LEVEL,
        timeout=config.LLM_TIMEOUT,
        max_retries=config.LLM_MAX_RETRIES,
        **kwargs,
    )


@lru_cache
def get_embeddings() -> GoogleGenerativeAIEmbeddings:
    return GoogleGenerativeAIEmbeddings(
        model=config.EMBEDDING_MODEL, google_api_key=config.GOOGLE_API_KEY
    )


if __name__ == "__main__":
    # 호출 테스트: python -m mongle.llm (채팅 1회 + 임베딩 1회)
    reply = get_chat_model().invoke("미술을 한 문장으로 소개해 주세요.")
    print(f"[채팅] {config.GEMINI_MODEL}: {reply.text}")

    vec = get_embeddings().embed_query("명암")
    print(f"[임베딩] {config.EMBEDDING_MODEL}: 차원 {len(vec)}, 앞 5개 {vec[:5]}")
