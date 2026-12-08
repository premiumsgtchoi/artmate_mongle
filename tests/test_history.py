"""요청 이력 → 랭체인 메시지 변환 (최근 이미지만)."""
from langchain_core.messages import AIMessage, HumanMessage

from mongle import config
from mongle.history import OLD_IMAGE_MARK, Message, has_image, to_messages
from mongle.prompts.base import BASE_PROMPT

IMG1 = "data:image/jpeg;base64,AAAA"
IMG2 = "data:image/png;base64,BBBB"


def msgs(*items):
    return [Message(**m) for m in items]


def test_roles_are_mapped():
    out = to_messages(msgs({"role": "user", "text": "안녕"}, {"role": "assistant", "text": "안녕하세요"},
                           {"role": "user", "text": "명암이 뭐예요?"}))
    assert [type(m) for m in out] == [HumanMessage, AIMessage, HumanMessage]
    assert out[2].content == "명암이 뭐예요?"


def test_only_latest_image_is_sent():
    out = to_messages(msgs(
        {"role": "user", "text": "이 그림 봐 주세요", "image": IMG1},
        {"role": "assistant", "text": "좋아요."},
        {"role": "user", "text": "이것도요", "image": IMG2},
    ))
    assert not has_image(out[0])
    assert out[0].content == "[앞에서 올린 그림, 지금은 볼 수 없음] 이 그림 봐 주세요"
    assert has_image(out[2])
    assert out[2].content == [{"type": "text", "text": "이것도요"}, {"type": "image_url", "image_url": IMG2}]


def test_latest_image_stays_when_not_last_message():
    out = to_messages(msgs(
        {"role": "user", "text": "봐 주세요", "image": IMG1},
        {"role": "assistant", "text": "무엇이 보이나요?"},
        {"role": "user", "text": "나무요"},
    ))
    assert has_image(out[0]) and not has_image(out[2])


def test_image_only_message_and_empty_reply():
    out = to_messages(msgs(
        {"role": "user", "text": "안녕"},
        {"role": "assistant", "text": ""},          # 빈 답은 빼고, 이어진 학생 메시지는 합친다
        {"role": "user", "text": "", "image": IMG1},  # 그림만 올림
    ))
    assert len(out) == 1
    assert out[0].content == [{"type": "text", "text": "안녕"}, {"type": "image_url", "image_url": IMG1}]
    assert to_messages(msgs({"role": "user", "text": "", "image": IMG1}))[0].content == [{"type": "image_url", "image_url": IMG1}]


def test_consecutive_user_messages_are_merged():
    # 오류 뒤 다시 보내기 대신 새 메시지를 쓴 경우
    out = to_messages(msgs(
        {"role": "user", "text": "명암이 뭐예요?"},
        {"role": "user", "text": "다시 물어볼게요. 명암이 뭐예요?"},
    ))
    assert len(out) == 1 and out[0].content == "명암이 뭐예요?\n다시 물어볼게요. 명암이 뭐예요?"


def test_merge_keeps_latest_image_and_old_image_mark():
    out = to_messages(msgs(
        {"role": "user", "text": "이 그림 봐 주세요", "image": IMG1},
        {"role": "assistant", "text": "무엇이 보이나요?"},
        {"role": "user", "text": "해바라기요"},
        {"role": "user", "text": "이것도요", "image": IMG2},
    ))
    assert [type(m) for m in out] == [HumanMessage, AIMessage, HumanMessage]
    assert out[0].content == f"{OLD_IMAGE_MARK} 이 그림 봐 주세요"
    assert out[2].content == [{"type": "text", "text": "해바라기요\n이것도요"}, {"type": "image_url", "image_url": IMG2}]


def test_old_image_mark_is_same_everywhere():
    # 브라우저(app.js)·서버(history.py)·base 지침이 같은 시스템 메모 문구를 쓴다
    app_js = (config.FRONTEND_DIR / "app.js").read_text(encoding="utf-8")
    assert f"'{OLD_IMAGE_MARK}'" in app_js
    assert OLD_IMAGE_MARK in BASE_PROMPT
    assert "대괄호 메모 형식을 답에 직접 쓰지 않는다" in BASE_PROMPT  # 메모를 흉내 내지 않게
    assert "'[아이디어 스케치를 그림: '" in app_js and "'[퀴즈를 냄: '" in app_js
