"""NDJSON 스트림 이벤트 만들기 (design.md §5.2). 한 줄에 JSON 하나."""
import json

ERROR_MESSAGE = "지금은 답을 만들 수 없어요. 잠시 뒤 다시 보내 주세요."
NO_KEY_MESSAGE = "지금은 몽글이가 대화할 준비가 되지 않았어요. 선생님께 알려 주세요."


def route(value: str) -> dict:
    return {"type": "route", "value": value}


def text(delta: str) -> dict:
    return {"type": "text", "delta": delta}


def sketch(svg: str, scene: str) -> dict:
    return {"type": "sketch", "svg": svg, "scene": scene}


def quiz(items: list[dict]) -> dict:
    return {"type": "quiz", "items": items}


def sources(items: list[dict]) -> dict:
    return {"type": "sources", "items": items}


def error(message: str = ERROR_MESSAGE) -> dict:
    return {"type": "error", "message": message}


def done() -> dict:
    return {"type": "done"}


def to_line(event: dict) -> str:
    return json.dumps(event, ensure_ascii=False) + "\n"
