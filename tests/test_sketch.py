"""SVG 정제와 draw_sketch (design.md §8.3). 모델은 가짜로 바꾼다."""
import pytest

from mongle import config
from mongle.tools import sketch
from tests.fakes import FakeLLM

GOOD = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">'
        '<rect width="400" height="300" fill="white"/><circle cx="200" cy="150" r="40" stroke="#3a2e2a" fill="none"/></svg>')


def test_removes_script_events_href_style():
    dirty = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 400 300" onload="alert(1)">'
             '<script>alert(1)</script><text>글자</text><image href="x.png"/>'
             '<g style="fill:red"><path d="M0 0 L10 10" onclick="x()" stroke="black"/></g>'
             '<a xlink:href="javascript:alert(1)"><circle r="5"/></a><rect xlink:href="#x" width="5" height="5"/></svg>')
    out = sketch.clean_svg(dirty)
    for bad in ("script", "alert", "onload", "onclick", "<text", "<image", "<a ", "href", "style"):
        assert bad not in out, bad
    assert "<path" in out and "<rect" in out and 'd="M0 0 L10 10"' in out


def test_default_line_style_when_fill_is_missing():
    # 실제 생성에서 도형에 fill이 빠져 검게 칠해진 경우: 루트 기본값으로 선 그림이 되게 한다
    out = sketch.clean_svg('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">'
                           '<rect width="400" height="300" fill="white"/><polygon points="0,0 10,0 5,8" stroke="#3a2e2a"/></svg>')
    assert out.startswith('<svg') and 'fill="none"' in out.split(">", 1)[0] and 'stroke="#3a2e2a"' in out.split(">", 1)[0]
    assert 'fill="white"' in out  # 배경처럼 직접 지정한 fill은 그대로
    kept = sketch.clean_svg('<svg xmlns="http://www.w3.org/2000/svg" fill="#ddd"><g/></svg>')
    assert 'fill="#ddd"' in kept and 'fill="none"' not in kept


def test_keeps_allowed_svg_without_prefix():
    out = sketch.clean_svg(GOOD)
    assert out.startswith("<svg") and "ns0:" not in out and "<circle" in out


@pytest.mark.parametrize("svg", [
    "<svg><rect></svg>",                                   # 파싱 실패
    '<html xmlns="http://www.w3.org/1999/xhtml"></html>',  # 루트가 svg가 아님
])
def test_invalid_svg_raises(svg):
    with pytest.raises(ValueError):
        sketch.clean_svg(svg)


def test_too_long_raises(monkeypatch):
    monkeypatch.setattr(config, "SKETCH_MAX_CHARS", 100)
    with pytest.raises(ValueError):
        sketch.clean_svg(GOOD)


def test_extract_svg_from_code_block():
    assert sketch.extract_svg(f"여기 있어요\n```svg\n{GOOD}\n```") == GOOD
    with pytest.raises(ValueError):
        sketch.extract_svg("그림을 그릴 수 없어요")


def test_draw_sketch_success_and_failure(monkeypatch):
    llm = FakeLLM(invoke_reply=f"```svg\n{GOOD}\n```")
    monkeypatch.setattr(sketch, "get_chat_model", lambda **kw: llm)
    content, art = sketch.draw_sketch.func("바닷가 모래성", "모래성, 파도", "모래성을 가운데 크게")
    assert content == "스케치를 그렸습니다: 바닷가 모래성"
    assert art["scene"] == "바닷가 모래성" and art["svg"].startswith("<svg")
    assert "모래성을 가운데 크게" in llm.seen["invoke"][0].content

    llm.invoke_reply = "죄송해요, 그릴 수 없어요."
    assert sketch.draw_sketch.func("바닷가", "파도", "가운데") == (sketch.FAILED, None)
