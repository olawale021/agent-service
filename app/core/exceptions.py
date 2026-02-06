from typing import Optional, Dict
from fastapi import HTTPException, status


class AgentServiceError(Exception):
    """Base exception for agent service."""

    def __init__(self, message: str, details: Optional[Dict] = None):
        self.message = message
        self.details = details or {}
        super().__init__(message)


class AuthenticationError(AgentServiceError):
    """Raised when authentication fails."""

    pass


class DomainNotFoundError(AgentServiceError):
    """Raised when an unknown domain is requested."""

    pass


class ToolExecutionError(AgentServiceError):
    """Raised when a tool fails to execute."""

    def __init__(self, tool_name: str, message: str, details: Optional[Dict] = None):
        self.tool_name = tool_name
        super().__init__(f"Tool '{tool_name}' failed: {message}", details)


class BackendError(AgentServiceError):
    """Raised when the backend API returns an error."""

    def __init__(self, status_code: int, message: str, details: Optional[Dict] = None):
        self.status_code = status_code
        super().__init__(f"Backend error ({status_code}): {message}", details)


class ConversationNotFoundError(AgentServiceError):
    """Raised when a conversation is not found."""

    pass


class OpenAIError(AgentServiceError):
    """Raised when OpenAI API fails."""

    pass


class JobTimeoutError(AgentServiceError):
    """Raised when an async job times out."""

    def __init__(self, job_id: str, timeout_seconds: int):
        self.job_id = job_id
        self.timeout_seconds = timeout_seconds
        super().__init__(f"Job '{job_id}' timed out after {timeout_seconds} seconds")


def to_http_exception(error: AgentServiceError) -> HTTPException:
    """Convert an AgentServiceError to an HTTPException."""
    if isinstance(error, AuthenticationError):
        return HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"message": error.message, "details": error.details},
        )
    elif isinstance(error, DomainNotFoundError):
        return HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": error.message, "details": error.details},
        )
    elif isinstance(error, ToolExecutionError):
        return HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"message": error.message, "tool": error.tool_name, "details": error.details},
        )
    elif isinstance(error, BackendError):
        return HTTPException(
            status_code=error.status_code,
            detail={"message": error.message, "details": error.details},
        )
    elif isinstance(error, ConversationNotFoundError):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"message": error.message, "details": error.details},
        )
    elif isinstance(error, OpenAIError):
        return HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"message": error.message, "details": error.details},
        )
    elif isinstance(error, JobTimeoutError):
        return HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail={"message": error.message, "job_id": error.job_id, "details": error.details},
        )
    else:
        return HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"message": error.message, "details": error.details},
        )
