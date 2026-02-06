from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ToolCallResult(BaseModel):
    """Result of a single tool call."""

    tool_name: str = Field(..., description="Name of the tool that was called")
    success: bool = Field(..., description="Whether the tool call succeeded")
    data: Optional[Dict[str, Any]] = Field(None, description="Data returned by the tool")
    error: Optional[str] = Field(None, description="Error message if the tool call failed")
    execution_time_ms: int = Field(..., description="Time taken to execute the tool in milliseconds")


class ActionButton(BaseModel):
    """An action button that can navigate or perform actions."""

    label: str = Field(..., description="Button label to display")
    action: str = Field(..., description="Action type: 'navigate', 'send_message'")
    route: Optional[str] = Field(None, description="Route to navigate to (for 'navigate' action)")
    params: Optional[Dict[str, Any]] = Field(None, description="Route params or message data")


class ChatMetadata(BaseModel):
    """Metadata about the chat response."""

    tokens_used: Optional[int] = Field(None, description="Total tokens used for this response")
    model: str = Field(..., description="Model used for generating the response")
    processing_time_ms: int = Field(..., description="Total processing time in milliseconds")


class ChatResponse(BaseModel):
    """Response body for the chat endpoint."""

    conversation_id: str = Field(..., description="The conversation ID for continuity")
    message: str = Field(..., description="The agent's response message")
    tool_calls: List[ToolCallResult] = Field(
        default_factory=list,
        description="List of tool calls made during this response",
    )
    suggested_actions: List[str] = Field(
        default_factory=list,
        description="Suggested follow-up actions for the user",
    )
    action_buttons: List[ActionButton] = Field(
        default_factory=list,
        description="Action buttons for navigation or quick actions",
    )
    metadata: ChatMetadata = Field(..., description="Metadata about the response")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp of the response",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "conversation_id": "conv_abc123",
                    "message": "I've scored your resume against the job description. Your resume scored 72/100...",
                    "tool_calls": [
                        {
                            "tool_name": "score_resume",
                            "success": True,
                            "data": {"score": 72, "matched_skills": ["Python", "FastAPI"]},
                            "error": None,
                            "execution_time_ms": 2340,
                        }
                    ],
                    "suggested_actions": ["Optimize resume", "Generate cover letter"],
                    "metadata": {
                        "tokens_used": 1250,
                        "model": "gpt-4o-mini",
                        "processing_time_ms": 3500,
                    },
                    "timestamp": "2024-01-15T10:30:00Z",
                }
            ]
        }
    }


class StreamChunk(BaseModel):
    """A chunk of streamed response."""

    type: str = Field(..., description="Type of chunk: 'content', 'tool_start', 'tool_end', 'done'")
    content: Optional[str] = Field(None, description="Text content for 'content' type")
    tool_call: Optional[ToolCallResult] = Field(None, description="Tool result for 'tool_end' type")
    tool_name: Optional[str] = Field(None, description="Tool name for 'tool_start' type")
    final_response: Optional[ChatResponse] = Field(None, description="Final response for 'done' type")


class HealthResponse(BaseModel):
    """Response for health check endpoint."""

    status: str = Field(..., description="Service status")
    version: str = Field(..., description="Service version")
    dependencies: Dict[str, str] = Field(..., description="Status of dependencies")
