"""오류 경로 (design.md §13). 실제 API 없이 가짜 모델·가짜 타빌리로 확인한다.
원칙: 학생에게는 존댓말 안내 한 줄만 보이고, 예외 내용은 보내지 않으며, 대화는 계속할 수 있다."""
import json
import time

import pytest
from fastapi.testclient import TestClient

import app as main
from mongle import agent_loop, config, events, graph, llm, quiz
from mongle.tools import sketch, web
from tests.fakes import FakeLLM

client = TestClient(main.app)
SECRET = "내부 비밀 오류 내용"


@pytest.fixture(autouse=True)
def key(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_API_KEY", "test-key")
    monkeypatch.setattr(config, "TAVILY_API_KEY", "test-key")


def use(monkeypatch, fake):
    for module in (graph, agent_loop, sketch, quiz):
        monkeypatch.setattr(module, "get_chat_model", lambda **kw: fake)


def chat(messages, prev_route=None):
    res = client.post("/api/chat", json={"messages": messages, "prev_route": prev_route})
    lines = [json.loads(line) for line in res.text.splitlines()] if res.status_code == 200 else []
    return res.status_code, lines


def user(text, **kw):
    return {"role": "user", "text": text, **kw}


def assert_one_line_error(lines):
    assert lines[-1] == {"type": "error", "message": events.ERROR_MESSAGE}
    assert SECRET not in json.dumps(lines, ensure_ascii=False)
    assert "Traceback" not in json.dumps(lines)


# ---------- Gemini 실패·시간 초과 ----------
def test_gemini_fails_mid_stream(monkeypatch):
    use(monkeypatch, FakeLLM(route="chat", reply="안녕하세요. 저는", stream_error=TimeoutError(SECRET)))
    status, lines = chat([user("안녕하세요")])
    assert status == 200
    assert [e["type"] for e in lines][0] == "route" and "text" in [e["type"] for e in lines]
    assert_one_line_error(lines)  # 부분 답 뒤에 오류 한 줄 (브라우저는 부분 답을 지우고 다시 보내기)


def test_supervisor_failure_keeps_conversation(monkeypatch):
    use(monkeypatch, FakeLLM(fail=True, reply="네, 이어서 이야기해요."))
    status, lines = chat([user("빨간색이요")], prev_route="appreciation")
    assert lines[0] == {"type": "route", "value": "appreciation"} and lines[-1] == {"type": "done"}


def test_quiz_failure_is_error_event(monkeypatch):
    use(monkeypatch, FakeLLM(route="quiz", quiz=None))
    msgs = [user("그림 같이 감상해요"), {"role": "assistant", "text": "무엇이 보이나요?"}, user("해바라기요"),
            {"role": "assistant", "text": "어떤 느낌인가요?"}, user("퀴즈 내 주세요")]
    assert_one_line_error(chat(msgs)[1])


def test_llm_has_timeout_and_few_retries(monkeypatch):
    llm.get_chat_model.cache_clear()
    try:
        model = llm.get_chat_model()
        assert model.timeout == config.LLM_TIMEOUT and model.max_retries == config.LLM_MAX_RETRIES == 1
    finally:
        llm.get_chat_model.cache_clear()


# ---------- 타빌리 실패·시간 초과 ----------
def test_tavily_timeout_returns_search_failure(monkeypatch):
    monkeypatch.setattr(config, "WEB_TIMEOUT", 0.2)
    slow = type("Slow", (), {"invoke": lambda self, q: time.sleep(1) or {"results": []}})()
    monkeypatch.setattr(web, "get_tavily", lambda: slow)
    t = time.time()
    assert web.web_search.func("모나리자") == (web.FAILED, [])
    assert time.time() - t < 0.9


def test_tavily_failure_keeps_answer_without_sources(monkeypatch):
    monkeypatch.setattr(web, "_search", lambda q, d: (_ for _ in ()).throw(RuntimeError(SECRET)))
    use(monkeypatch, FakeLLM(route="appreciation", rounds=[{"name": "web_search", "args": {"query": "작가"}},
                                                            "확인된 내용만 짧게 말씀드릴게요."]))
    status, lines = chat([user("이 그림은 누가 그렸어요?")])
    types = [e["type"] for e in lines]
    assert types[-1] == "done" and "sources" not in types and "error" not in types


# ---------- 그림 형식·크기, 빈 메시지 ----------
@pytest.mark.parametrize("msg", [
    user("봐 주세요", image="data:image/gif;base64,AAAA"),  # 형식 오류
    user("   "),                                            # 빈 메시지
    user(""),
])
def test_bad_image_or_empty_message_is_400(msg):
    assert chat([msg])[0] == 400


def test_too_large_image_is_413(monkeypatch):
    monkeypatch.setattr(config, "MAX_IMAGE_CHARS", 1000)
    assert chat([user("봐 주세요", image="data:image/jpeg;base64," + "A" * 2000)])[0] == 413


def test_image_only_message_is_allowed(monkeypatch):
    use(monkeypatch, FakeLLM(route="appreciation", reply="무엇이 먼저 보이나요?"))
    assert chat([user("", image="data:image/jpeg;base64,AAAA")])[1][-1] == {"type": "done"}


# ---------- 스케치 생성·정제 실패: 글 답은 유지 ----------
@pytest.mark.parametrize("fake_kwargs", [
    {"invoke_reply": "<svg><rect></svg>"},          # 정제(파싱) 실패
    {"invoke_reply": "그릴 수 없어요"},              # SVG 없음
    {"invoke_error": TimeoutError(SECRET)},          # 생성 호출 실패·시간 초과
])
def test_sketch_failure_keeps_text_answer(monkeypatch, fake_kwargs):
    call = {"name": "draw_sketch", "args": {"scene": "바닷가 모래성", "subjects": "모래성", "composition": "가운데"}}
    fake = FakeLLM(route="expression", sketch_now=True, rounds=[call, "지금은 스케치 대신 말로 장면을 정리해 드릴게요."],
                   **fake_kwargs)
    use(monkeypatch, fake)
    status, lines = chat([user("바닷가 모래성 장면을 스케치해 주세요")])
    types = [e["type"] for e in lines]
    assert "sketch" not in types and "error" not in types and types[-1] == "done"
    assert "말로 장면을 정리" in "".join(e["delta"] for e in lines if e["type"] == "text")
    tool_result = fake.seen["agent"][-1]
    assert tool_result.content == sketch.FAILED and SECRET not in tool_result.content
