"""소개 페이지 (spec §5.2, design §11.4). API 호출 없음."""
import re

from fastapi.testclient import TestClient

import app as main

client = TestClient(main.app)


def test_about_page_is_served_with_assets():
    res = client.get("/about/")
    assert res.status_code == 200 and "몽글 소개" in res.text
    for path in ("/about/about.css", "/styles.css", "/assets/mongle-mascot.svg"):
        assert client.get(path).status_code == 200, path


def test_about_contents_and_back_to_chat():
    html = client.get("/about/").text
    for tag in ("감상", "표현", "스케치", "용어", "퀴즈"):
        assert f'<span class="tag">{tag}</span>' in html
    assert "초등학교 5~6학년" in html and "이렇게 물어보세요" in html
    assert "저장하지 않아요" in html and "참고 스케치는 직접 그리기 위한 것이에요" in html
    assert html.count('href="/"') >= 3                       # 로고, 상단·바닥 "대화로 돌아가기", "대화 시작하기"
    assert html.count("btn-primary") == 1                     # 화면에 berry 주 버튼은 하나


def test_chat_header_links_to_about_and_chat_page_unchanged():
    chat = client.get("/").text
    assert '<a class="toplink" href="/about/">몽글 소개</a>' in chat
    assert "about.css" not in chat


def test_about_text_is_polite():
    text = re.sub(r"<[^>]+>", " ", client.get("/about/").text)
    for informal in ("해 줘", "물어봐 ", "줄래?", "이야.", "했어.", "볼까?"):
        assert informal not in text, informal
