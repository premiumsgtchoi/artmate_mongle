"""채팅 모델 설정: 생각 수준 minimal, 객체 재사용 (design.md §2). 네트워크 호출 없음."""
from mongle import config, llm


def test_chat_model_is_cached_with_minimal_thinking(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_API_KEY", "test-key")
    llm.get_chat_model.cache_clear()
    try:
        first = llm.get_chat_model()
        assert first is llm.get_chat_model()
        assert first.reasoning_effort == "minimal"
    finally:
        llm.get_chat_model.cache_clear()
