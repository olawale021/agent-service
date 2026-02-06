from typing import Any, AsyncIterator, Dict, List, Optional
import logging

from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam, ChatCompletionToolParam

from app.config.settings import settings
from app.core.exceptions import OpenAIError

logger = logging.getLogger(__name__)


class OpenAIClient:
    """Async OpenAI client wrapper with function calling support."""

    def __init__(self):
        self._client = AsyncOpenAI(api_key=settings.openai_api_key)
        self._model = settings.openai_model
        self._temperature = settings.openai_temperature

    async def chat_completion(
        self,
        messages: List[ChatCompletionMessageParam],
        tools: Optional[List[ChatCompletionToolParam]] = None,
        tool_choice: str = "auto",
    ) -> Dict[str, Any]:
        """
        Create a chat completion with optional function calling.

        Args:
            messages: List of messages in OpenAI format
            tools: Optional list of tool definitions
            tool_choice: "auto", "none", or specific tool name

        Returns:
            Dict with 'content', 'tool_calls', and 'usage' keys
        """
        try:
            kwargs: Dict[str, Any] = {
                "model": self._model,
                "messages": messages,
                "temperature": self._temperature,
            }

            if tools:
                kwargs["tools"] = tools
                kwargs["tool_choice"] = tool_choice

            response = await self._client.chat.completions.create(**kwargs)

            message = response.choices[0].message

            result: Dict[str, Any] = {
                "content": message.content,
                "tool_calls": None,
                "usage": {
                    "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                    "completion_tokens": response.usage.completion_tokens if response.usage else 0,
                    "total_tokens": response.usage.total_tokens if response.usage else 0,
                },
                "finish_reason": response.choices[0].finish_reason,
            }

            if message.tool_calls:
                result["tool_calls"] = [
                    {
                        "id": tc.id,
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    }
                    for tc in message.tool_calls
                ]

            return result

        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            raise OpenAIError(f"Failed to get completion: {str(e)}")

    async def chat_completion_stream(
        self,
        messages: List[ChatCompletionMessageParam],
        tools: Optional[List[ChatCompletionToolParam]] = None,
        tool_choice: str = "auto",
    ) -> AsyncIterator[Dict[str, Any]]:
        """
        Create a streaming chat completion.

        Args:
            messages: List of messages in OpenAI format
            tools: Optional list of tool definitions
            tool_choice: "auto", "none", or specific tool name

        Yields:
            Dicts with 'type' and 'content' or 'tool_call' keys
        """
        try:
            kwargs: Dict[str, Any] = {
                "model": self._model,
                "messages": messages,
                "temperature": self._temperature,
                "stream": True,
            }

            if tools:
                kwargs["tools"] = tools
                kwargs["tool_choice"] = tool_choice

            stream = await self._client.chat.completions.create(**kwargs)

            current_tool_calls: Dict[int, Dict] = {}

            async for chunk in stream:
                delta = chunk.choices[0].delta if chunk.choices else None
                if not delta:
                    continue

                # Content chunks
                if delta.content:
                    yield {"type": "content", "content": delta.content}

                # Tool call chunks
                if delta.tool_calls:
                    for tc_delta in delta.tool_calls:
                        idx = tc_delta.index
                        if idx not in current_tool_calls:
                            current_tool_calls[idx] = {
                                "id": tc_delta.id or "",
                                "name": tc_delta.function.name if tc_delta.function else "",
                                "arguments": "",
                            }
                        else:
                            if tc_delta.id:
                                current_tool_calls[idx]["id"] = tc_delta.id
                            if tc_delta.function and tc_delta.function.name:
                                current_tool_calls[idx]["name"] = tc_delta.function.name

                        if tc_delta.function and tc_delta.function.arguments:
                            current_tool_calls[idx]["arguments"] += tc_delta.function.arguments

                # Check for finish
                if chunk.choices[0].finish_reason:
                    if chunk.choices[0].finish_reason == "tool_calls":
                        for tc in current_tool_calls.values():
                            yield {"type": "tool_call", "tool_call": tc}
                    yield {"type": "finish", "reason": chunk.choices[0].finish_reason}

        except Exception as e:
            logger.error(f"OpenAI streaming error: {e}")
            raise OpenAIError(f"Streaming failed: {str(e)}")


# Singleton instance
openai_client = OpenAIClient()
