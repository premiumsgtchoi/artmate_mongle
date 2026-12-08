"""아이디어 스케치 도구 draw_sketch와 SVG 정제 (design.md §8.3, 아트메이트 sketch.py 참고)."""
import logging
import re
import xml.etree.ElementTree as ET

from langchain_core.messages import HumanMessage
from langchain_core.tools import tool

from mongle import config
from mongle.llm import get_chat_model
from mongle.prompts.sketch import SKETCH_PROMPT

logger = logging.getLogger(__name__)
SVG_NS = "http://www.w3.org/2000/svg"
ALLOWED_TAGS = {"svg", "g", "path", "line", "polyline", "polygon", "rect", "circle", "ellipse"}
FAILED = "지금은 스케치를 그릴 수 없어요. 스케치 대신 말로 장면을 정리해 줄 것"

ET.register_namespace("", SVG_NS)  # 직렬화할 때 ns0: 접두사가 붙지 않게


def extract_svg(text: str) -> str:
    """응답에서 첫 <svg …>…</svg>를 꺼낸다 (코드 블록 표시 등은 버림)."""
    m = re.search(r"<svg\b.*?</svg>", text, re.DOTALL)
    if m is None:
        raise ValueError("응답에 SVG가 없음")
    return m.group(0)


def clean_svg(svg: str) -> str:
    """허용 태그만 남기고 on…·href·style 속성을 지운다. 길이 초과·파싱 실패·루트 오류는 ValueError."""
    if len(svg) > config.SKETCH_MAX_CHARS:
        raise ValueError(f"SVG가 너무 김({len(svg)}자)")
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as e:
        raise ValueError(f"SVG 형식 오류: {e}") from e
    local = lambda name: name.rsplit("}", 1)[-1]
    if local(root.tag) != "svg":
        raise ValueError("루트가 svg가 아님")
    for el in list(root.iter()):
        for child in list(el):
            if local(child.tag) not in ALLOWED_TAGS:
                el.remove(child)
        for attr in list(el.attrib):
            name = local(attr).lower()
            if name.startswith("on") or name in ("href", "style"):
                del el.attrib[attr]
    # 모델이 fill을 빠뜨리면 SVG 기본값(검정)으로 칠해지므로 선 그림 기본값을 루트에 둔다 (자식에 상속)
    root.attrib.setdefault("fill", "none")
    root.attrib.setdefault("stroke", "#3a2e2a")
    return ET.tostring(root, encoding="unicode")


@tool(response_format="content_and_artifact")
def draw_sketch(scene: str, subjects: str, composition: str) -> tuple[str, dict | None]:
    """학생이 정한 장면을 흑백 선으로 그린 아이디어 스케치를 만든다.
    scene: 장면 한 문장, subjects: 주요 소재, composition: 배치·구도.
    학생이 장면을 정했거나 결정을 맡겼을 때만 쓴다. 정하지 않았으면 먼저 무엇을 그릴지 1개 묻는다.
    수정 요청이면 앞선 스케치의 장면에 바뀐 점을 반영해 다시 부른다.
    스케치는 화면에 자동으로 표시되므로 답에 SVG 코드나 그림 설명을 길게 쓰지 않는다."""
    try:
        reply = get_chat_model().invoke([HumanMessage(
            SKETCH_PROMPT.format(scene=scene, subjects=subjects, composition=composition))])
        svg = clean_svg(extract_svg(reply.text))
    except Exception:
        logger.exception("draw_sketch 실패")
        return FAILED, None
    return f"스케치를 그렸습니다: {scene}", {"svg": svg, "scene": scene}
