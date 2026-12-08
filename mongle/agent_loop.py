"""도구 호출 루프: 에이전트 4개가 공유 (design.md §7, 아트메이트 agent.py 참고)."""
import logging

from langchain_core.messages import BaseMessage, SystemMessage
from langgraph.config import get_stream_writer

from mongle import config, events
from mongle.llm import get_chat_model

logger = logging.getLogger(__name__)


def run_agent(system_prompt: str, history: list[BaseMessage], tools: list = (),
              inject: dict[str, dict] | None = None, force_tool: str | None = None) -> list[tuple[str, object]]:
    """글자 조각은 즉시 text 이벤트로 내보내고, 도구 실행 결과의 (도구 이름, artifact) 목록을 돌려준다.
    inject: {도구 이름: {숨김 인자: 값}} — 모델이 아니라 노드가 채우는 InjectedToolArg (design §7).
    force_tool: 첫 라운드에 반드시 부를 도구 이름. 다음 라운드는 도구 없이 답을 마무리한다."""
    write = get_stream_writer()
    llm = get_chat_model()
    by_name = {t.name: t for t in tools}
    messages = [SystemMessage(system_prompt), *history]
    artifacts = []

    for round_ in range(config.MAX_TOOL_ROUNDS + 1):
        if not tools:
            model = llm
        elif force_tool:
            # 강제 라운드 다음에는 같은 도구를 거듭 부르지 않게 도구 없이 답을 마무리한다
            model = llm.bind_tools(list(tools), tool_choice=force_tool if round_ == 0 else "none")
        elif round_ < config.MAX_TOOL_ROUNDS:
            model = llm.bind_tools(list(tools))
        else:
            # 상한에 도달하면 도구를 더 부르지 못하게 하고 답을 마무리시킨다
            model = llm.bind_tools(list(tools), tool_choice="none")

        # 라운드마다 스트림으로 받아 합친다. 도구 호출이 없으면 흘러나온 글자가 곧 최종 답이다
        response = None
        for chunk in model.stream(messages):
            response = chunk if response is None else response + chunk
            if chunk.text:
                write(events.text(chunk.text))
        if response is None or not response.tool_calls:
            logger.info("라운드 %d: 도구 호출 없음, 답 완료", round_ + 1)
            return artifacts
        logger.info("라운드 %d: 도구 호출 %s", round_ + 1, [c["name"] for c in response.tool_calls])

        messages.append(response)
        for call in response.tool_calls:
            args = {**call["args"], **(inject or {}).get(call["name"], {})}
            result = by_name[call["name"]].invoke({**call, "args": args})  # ToolMessage (artifact는 모델에 보내지 않음)
            messages.append(result)
            artifacts.append((call["name"], result.artifact))
    return artifacts
