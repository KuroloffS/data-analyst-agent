"""A scripted chat model for tests and demos: replays a fixed list of messages, tool calls included."""

from __future__ import annotations

from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import PrivateAttr


def tool_call(name: str, call_id: str, **args: Any) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id, "type": "tool_call"}])


class ScriptedChatModel(BaseChatModel):
    responses: list[AIMessage]
    _position: int = PrivateAttr(default=0)

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        scripted = self.responses[min(self._position, len(self.responses) - 1)]
        # Fresh message and tool-call ids on every call: LangGraph merges messages that share an id.
        message = scripted.model_copy(
            update={
                "id": None,
                "tool_calls": [{**call, "id": f"{call['id']}-{self._position}"} for call in scripted.tool_calls],
            }
        )
        self._position += 1
        return ChatResult(generations=[ChatGeneration(message=message)])

    def bind_tools(self, tools, **kwargs):  # tools are ignored: the script decides
        return self
