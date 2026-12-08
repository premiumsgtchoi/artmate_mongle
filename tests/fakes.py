"""테스트용 가짜 모델·가짜 그래프 (API 호출 없음)."""
from langchain_core.messages import AIMessageChunk


class FakeLLM:
    """구조화 출력과 스트림만 흉내 낸다. 받은 메시지는 seen에 기록한다."""

    def __init__(self, route="chat", reply="안녕하세요. 저는 몽글이에요.", fail=False, none=False):
        self.route, self.reply, self.fail, self.none = route, reply, fail, none
        self.seen = {}

    def with_structured_output(self, schema):
        outer = self

        class Runner:
            def invoke(self, messages):
                outer.seen["supervisor"] = messages
                if outer.fail:
                    raise RuntimeError("사용량 초과")
                return None if outer.none else schema(route=outer.route, reason="테스트")

        return Runner()

    def stream(self, messages):
        self.seen["agent"] = messages
        for i in range(0, len(self.reply), 3):
            yield AIMessageChunk(content=self.reply[i:i + 3])


class FakeGraph:
    def __init__(self, events=(), error=None):
        self.events, self.error = list(events), error

    def stream(self, state, stream_mode):
        yield from self.events
        if self.error:
            raise self.error
