from collections.abc import Sequence
from typing import Any

import httpx
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_mistralai import ChatMistralAI
from pydantic import SecretStr

from whodunit.domain.errors import ModelUnavailable
from whodunit.ports.outbound import Message, Tool, ToolCall
from whodunit.settings import Secret

REPLY_TIMEOUT = 180
CHECK_TIMEOUT = 20
ATTEMPTS = 8
DEFAULT_REASONING = "default"


class ServiceBusy(Exception):
    pass


class PatientChatMistral(ChatMistralAI):
    def completion_with_retry(self, *args: Any, **kwargs: Any) -> Any:
        try:
            return super().completion_with_retry(*args, **kwargs)
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            if status == httpx.codes.TOO_MANY_REQUESTS or status >= httpx.codes.INTERNAL_SERVER_ERROR:
                raise ServiceBusy(f"HTTP {status}") from None
            raise ModelUnavailable(f"Mistral refused the request with HTTP {status}") from None


class MistralModel:
    def __init__(
        self, key: Secret, url: str, *, model: str, temperature: float, reasoning: str, label: str | None = None
    ) -> None:
        self._key = key
        self._url = url
        self._model = model
        self._temperature = temperature
        self._reasoning = reasoning
        self._label = label or model

    @property
    def name(self) -> str:
        return self._label

    def check_access(self) -> None:
        if not self._key:
            raise ModelUnavailable("Put MISTRAL_API_KEY=... in the .env file first.")
        try:
            headers = {"Authorization": f"Bearer {self._key.reveal()}"}
            response = httpx.get(f"{self._url}/models", headers=headers, timeout=CHECK_TIMEOUT)
        except httpx.HTTPError as error:
            raise ModelUnavailable(f"Cannot reach Mistral ({type(error).__name__}). Check the network.") from None
        if response.status_code == httpx.codes.UNAUTHORIZED:
            raise ModelUnavailable("Mistral refused the key. Check MISTRAL_API_KEY in .env or create a new key.")
        if response.status_code != httpx.codes.OK:
            raise ModelUnavailable(f"Mistral answered HTTP {response.status_code}")
        models = response.json().get("data", [])
        names = {name for model in models for name in (model["id"], *(model.get("aliases") or []))}
        if names and self._model not in names:
            raise ModelUnavailable(f"This key cannot use {self._model}.")

    def reply(self, messages: Sequence[Message], tools: Sequence[Tool], reasoning: str | None = None) -> Message:
        chat = self._chat(reasoning or self._reasoning).bind_tools(
            [{"type": "function", "function": _describe_tool(tool)} for tool in tools], tool_choice="any"
        )
        patient = chat.with_retry(
            retry_if_exception_type=(ServiceBusy, httpx.TransportError),
            stop_after_attempt=ATTEMPTS,
            wait_exponential_jitter=True,
        )
        try:
            answer = patient.invoke([_to_langchain(message) for message in messages])
        except (ServiceBusy, httpx.TransportError) as error:
            raise ModelUnavailable(f"Mistral did not answer ({type(error).__name__})") from None
        return _from_langchain(answer)

    def _chat(self, reasoning: str) -> ChatMistralAI:
        options: dict[str, Any] = {} if reasoning == DEFAULT_REASONING else {"reasoning_effort": reasoning}
        return PatientChatMistral(
            api_key=SecretStr(self._key.reveal()),
            base_url=self._url,
            model_name=self._model,
            temperature=self._temperature,
            timeout=REPLY_TIMEOUT,
            max_retries=6,
            **options,
        )


def _describe_tool(tool: Tool) -> dict[str, Any]:
    return {"name": tool.name, "description": tool.description, "parameters": dict(tool.parameters)}


def _to_langchain(message: Message) -> BaseMessage:
    if message.original is not None:
        return message.original
    if message.role == "system":
        return SystemMessage(message.text)
    if message.role == "tool":
        return ToolMessage(message.text, tool_call_id=message.answers)
    return HumanMessage(message.text)


def _from_langchain(answer: AIMessage) -> Message:
    usage = answer.usage_metadata
    return Message(
        role="assistant",
        text=_visible_text(answer.content),
        calls=tuple(ToolCall(call["id"] or "", call["name"], call["args"]) for call in answer.tool_calls),
        tokens_in=usage["input_tokens"] if usage else 0,
        tokens_out=usage["output_tokens"] if usage else 0,
        original=answer,
    )


def _visible_text(content: str | list) -> str:
    if isinstance(content, str):
        return content
    texts = [part if isinstance(part, str) else part.get("text", "") for part in content if _is_text(part)]
    return "\n".join(texts)


def _is_text(part: Any) -> bool:
    return isinstance(part, str) or part.get("type") == "text"
