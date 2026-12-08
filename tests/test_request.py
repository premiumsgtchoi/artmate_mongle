"""요청 형식 검사 (design.md §5.1). 형식 오류는 400."""
import pytest
from fastapi.testclient import TestClient

import app as main
from mongle import config, events
from tests.fakes import FakeGraph

client = TestClient(main.app)
IMG = "data:image/jpeg;base64,AAAA"


@pytest.mark.parametrize("body", [
    {},                                                                  # messages 없음
    {"messages": []},                                                    # 빈 목록
    {"messages": [{"role": "system", "text": "안녕"}]},                  # 잘못된 역할
    {"messages": [{"role": "user", "text": "안녕"},
                  {"role": "assistant", "text": "안녕하세요"}]},         # 마지막이 학생이 아님
    {"messages": [{"role": "user", "text": "봐 주세요", "image": "http://x/a.jpg"}]},  # 데이터 URL 아님
    {"messages": [{"role": "user", "text": "봐 주세요", "image": "data:image/gif;base64,AAAA"}]},  # GIF
    {"messages": [{"role": "user", "text": "안녕"}], "prev_route": "drawing"},  # 없는 분류
])
def test_bad_request_returns_400(body):
    res = client.post("/api/chat", json=body)
    assert res.status_code == 400


def test_valid_request_accepted(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_API_KEY", "test-key")
    monkeypatch.setattr(main, "graph", FakeGraph([events.route("appreciation")]))
    body = {
        "messages": [
            {"role": "user", "text": "[앞에서 올린 그림, 지금은 볼 수 없음] 이거 봐 주세요"},
            {"role": "assistant", "text": "좋아요."},
            {"role": "user", "text": "이것도요", "image": IMG},
        ],
        "prev_route": "appreciation",
    }
    assert client.post("/api/chat", json=body).status_code == 200
