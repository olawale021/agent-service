import json
import logging
from typing import Optional

from fastapi import APIRouter, Depends, Header
from sse_starlette.sse import EventSourceResponse

from app.api.v1.dependencies import ChatDependencies, get_chat_dependencies
from app.schemas.requests import ChatRequest
from app.schemas.responses import ChatResponse

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    authorization: Optional[str] = Header(None),
):
    """
    Process a chat message and return the agent's response.

    This endpoint supports both regular responses and SSE streaming.

    - **domain**: The domain to use (cvprep or stepmode)
    - **message**: The user's message
    - **conversation_id**: Optional ID to continue an existing conversation
    - **context**: Optional context from the client app
    - **stream**: Set to true for SSE streaming response
    """
    deps = await get_chat_dependencies(request, authorization)

    if request.stream:
        return await _stream_response(request, deps)

    # Regular non-streaming response
    response = await deps.orchestrator.process_message(
        message=request.message,
        conversation_id=request.conversation_id,
        context=request.context,
    )

    return response


async def _stream_response(request: ChatRequest, deps: ChatDependencies):
    """Generate SSE streaming response."""

    async def event_generator():
        try:
            async for chunk in deps.orchestrator.process_message_stream(
                message=request.message,
                conversation_id=request.conversation_id,
                context=request.context,
            ):
                # Convert chunk to SSE data
                data = chunk.model_dump(exclude_none=True)
                yield {
                    "event": chunk.type,
                    "data": json.dumps(data),
                }

        except Exception as e:
            logger.error(f"Streaming error: {e}")
            yield {
                "event": "error",
                "data": json.dumps({"error": str(e)}),
            }

    return EventSourceResponse(event_generator())
