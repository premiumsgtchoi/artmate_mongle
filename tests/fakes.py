"""테스트용 가짜 모델·가짜 그래프 (API 호출 없음)."""
import json

from langchain_core.messages import AIMessageChunk


class FakeLLM:
    """구조화 출력, 도구 연결, 스트림만 흉내 낸다. 받은 메시지는 seen에 기록한다.
    rounds: 라운드별 응답. 문자열이면 글자 답, dict면 도구 호출({"name", "args"})."""

    def __init__(self, route="chat", reply="안녕하세요. 저는 몽글이에요.", fail=False, none=False, rounds=None,
                 invoke_reply="", quiz=None, sketch_now=False, stream_error=None, invoke_error=None):
        self.route, self.fail, self.none, self.sketch_now = route, fail, none, sketch_now
        self.stream_error, self.invoke_error = stream_error, invoke_error  # 스트림 중간·스케치 호출 실패 흉내
        self.rounds = list(rounds) if rounds else [reply]
        self.invoke_reply, self.quiz = invoke_reply, quiz
        self.seen, self.bound = {}, []

    def invoke(self, messages):  # 스케치 그리기용 1회 호출
        from langchain_core.messages import AIMessage
        self.seen["invoke"] = messages
        if self.invoke_error:
            raise self.invoke_error
        return AIMessage(self.invoke_reply)

    def with_structured_output(self, schema):
        outer = self

        class Runner:
            def invoke(self, messages):
                if schema.__name__ == "Quiz":  # 퀴즈 노드
                    outer.seen["quiz"] = messages
                    return outer.quiz
                outer.seen["supervisor"] = messages
                if outer.fail:
                    raise RuntimeError("사용량 초과")
                return None if outer.none else schema(route=outer.route, sketch_now=outer.sketch_now, reason="테스트")

        return Runner()

    def bind_tools(self, tools, tool_choice=None):
        self.bound.append(([t.name for t in tools], tool_choice))
        return self

    def stream(self, messages):
        self.seen["agent"] = messages
        step = self.rounds.pop(0)
        if isinstance(step, dict):
            yield AIMessageChunk(content="", tool_call_chunks=[
                {"name": step["name"], "args": json.dumps(step["args"], ensure_ascii=False), "id": "call-1", "index": 0}])
            return
        for i in range(0, len(step), 3):
            yield AIMessageChunk(content=step[i:i + 3])
        if self.stream_error:
            raise self.stream_error


class FakeGraph:
    def __init__(self, events=(), error=None):
        self.events, self.error = list(events), error
        self.state = None

    def stream(self, state, stream_mode):
        self.state = state
        yield from self.events
        if self.error:
            raise self.error
