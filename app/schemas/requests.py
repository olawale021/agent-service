from typing import Dict, Literal, Optional
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Request body for the chat endpoint."""

    domain: Literal["cvprep", "stepmode"] = Field(
        ...,
        description="The domain to use for this chat (cvprep or stepmode)",
    )
    message: str = Field(
        ...,
        min_length=1,
        max_length=10000,
        description="The user's message",
    )
    conversation_id: Optional[str] = Field(
        None,
        description="Optional conversation ID for continuity. If not provided, a new conversation is started.",
    )
    context: Optional[Dict] = Field(
        None,
        description="Optional context from the client app (current screen, selected items, etc.)",
    )
    stream: bool = Field(
        False,
        description="Whether to stream the response using SSE",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "domain": "cvprep",
                    "message": "Help me improve my resume for a software engineer role",
                    "conversation_id": "conv_abc123",
                    "context": {
                        "current_screen": "resume_list",
                        "selected_resume_id": "res_xyz",
                    },
                    "stream": False,
                },
                {
                    "domain": "stepmode",
                    "message": "Create a workout plan for building muscle",
                    "conversation_id": None,
                    "context": None,
                    "stream": True,
                },
            ]
        }
    }
