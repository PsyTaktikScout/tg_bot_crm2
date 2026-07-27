from __future__ import annotations

import json
from typing import Any

import httpx
import structlog

from llm.schemas import LLMMessage, LLMResponse, LLMUsage, ToolCall, ToolDef

log = structlog.get_logger()

HTTP_STATUS_SERVER_ERROR = 500


CHAT_COMPLETIONS_PATH = "/chat/completions"


class LLMClient:
    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=30.0,
        )

    async def chat(
        self,
        messages: list[LLMMessage],
        temperature: float = 0.7,
        max_tokens: int | None = None,
    ) -> LLMResponse:
        payload: dict[str, object] = {
            "model": self.model,
            "messages": [m.model_dump() for m in messages],
            "temperature": temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        data = await self._post(payload)
        return self._parse_response(data)

    async def chat_json(
        self,
        messages: list[LLMMessage],
        temperature: float = 0.3,
        max_retries: int = 3,
    ) -> dict[str, object]:
        for attempt in range(max_retries):
            payload: dict[str, object] = {
                "model": self.model,
                "messages": [m.model_dump() for m in messages],
                "temperature": temperature,
                "response_format": {"type": "json_object"},
            }
            data = await self._post(payload)
            content = extract_message_content(data)

            result = self._try_parse_json(content, attempt)
            if result is not None:
                return result

        log.error("llm.chat_json.failed")
        raise ValueError("chat_json_parse_error")

    def _try_parse_json(self, content: str, attempt: int) -> dict[str, object] | None:
        try:
            result: dict[str, object] = json.loads(content)
        except json.JSONDecodeError:
            log.warning("llm.chat_json.retry", attempt=attempt + 1, content=content[:200])
            return None
        log.info("llm.chat_json.success", attempt=attempt + 1)
        return result

    async def chat_with_tools(
        self,
        messages: list[LLMMessage],
        tools: list[ToolDef],
        temperature: float = 0.7,
    ) -> LLMResponse:
        payload: dict[str, object] = {
            "model": self.model,
            "messages": [m.model_dump() for m in messages],
            "temperature": temperature,
            "tools": [self._tool_to_dict(t) for t in tools],
        }
        data = await self._post(payload)
        return self._parse_response(data)

    async def _post(self, payload: dict[str, object]) -> dict[str, Any]:
        prompt_length = len(json.dumps(payload))
        log.info("llm.request", prompt_length=prompt_length, model=self.model)

        response = await self._post_impl(payload)
        response.raise_for_status()
        data: dict[str, Any] = response.json()

        usage_raw = data.get("usage")
        if isinstance(usage_raw, dict):
            log.info(
                "llm.response",
                model=data.get("model", self.model),
                tokens=usage_raw.get("total_tokens", 0),
            )

        return data

    async def _post_impl(self, payload: dict[str, object]) -> httpx.Response:
        try:
            response = await self._client.post(CHAT_COMPLETIONS_PATH, json=payload)
        except httpx.TimeoutException:
            log.exception("llm.timeout")
            raise

        if response.status_code >= HTTP_STATUS_SERVER_ERROR:
            log.warning("llm.server_error.retry", status=response.status_code)
            try:
                response = await self._client.post(CHAT_COMPLETIONS_PATH, json=payload)
            except httpx.TimeoutException:
                log.exception("llm.timeout.retry")
                raise

        return response

    def _parse_response(self, data: dict[str, Any]) -> LLMResponse:
        choice = data["choices"][0]
        message = choice["message"]

        content = message.get("content", "") or ""

        tool_calls_raw = message.get("tool_calls", [])
        tool_calls = [
            ToolCall(id=tc["id"], function=tc["function"])
            for tc in tool_calls_raw
        ]

        usage_raw = data.get("usage")
        usage = None
        if isinstance(usage_raw, dict):
            usage = LLMUsage(
                prompt_tokens=int(usage_raw["prompt_tokens"]),
                completion_tokens=int(usage_raw["completion_tokens"]),
                total_tokens=int(usage_raw["total_tokens"]),
            )

        model = data.get("model", self.model)
        finish_reason = choice.get("finish_reason", "") or ""

        return LLMResponse(
            content=content,
            tool_calls=tool_calls,
            usage=usage,
            model=str(model),
            finish_reason=str(finish_reason),
        )

    def _tool_to_dict(self, tool: ToolDef) -> dict[str, object]:
        return {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            },
        }


def extract_message_content(data: dict[str, Any]) -> str:
    choice = data["choices"][0]
    message = choice["message"]
    content = message.get("content", "") or ""
    return str(content)
