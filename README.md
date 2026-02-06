# Unified AI Agent Service

A multi-tenant AI agent service built with FastAPI that enables domain-specific AI assistants with custom personas, tools, and constraints. Each domain connects to its own backend API while sharing core infrastructure.

## Features

- **Multi-Domain Support**: Single service hosts multiple AI agents, each with its own persona and capabilities
- **Tool Execution**: Agents call your backend APIs via configurable tool definitions
- **Async Job Polling**: Built-in support for long-running operations with automatic polling
- **Conversation Memory**: Redis-based short-term memory for conversation continuity
- **User Preferences**: Supabase-based long-term preference storage
- **SSE Streaming**: Real-time streaming responses
- **Action Buttons**: Return navigable buttons for mobile/web apps
- **JWT Authentication**: Validates tokens against domain-specific secrets

## Tech Stack

- **Framework**: FastAPI (Python 3.9+)
- **LLM**: OpenAI GPT-4o-mini with function calling
- **Short-term Memory**: Redis
- **Long-term Memory**: Supabase
- **HTTP Client**: httpx (async)

## Quick Start

### Installation

```bash
cd agent-service

# Install dependencies
poetry install

# Copy environment template
cp .env.example .env

# Configure your .env file (see Environment Variables section)

# Run the server
poetry run uvicorn app.main:app --reload --port 8000
```

### Docker

```bash
docker build -t agent-service .
docker run -p 8000:8000 --env-file .env agent-service
```

## Environment Variables

```env
# OpenAI
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini          # Optional, defaults to gpt-4o-mini
OPENAI_TEMPERATURE=0.7            # Optional, defaults to 0.7

# Redis (conversation memory)
REDIS_URL=redis://localhost:6379

# Per-domain configuration (repeat for each domain)
YOURDOMAIN_BACKEND_URL=http://localhost:3000
YOURDOMAIN_JWT_SECRET=your-jwt-secret
YOURDOMAIN_SUPABASE_URL=https://xxx.supabase.co
YOURDOMAIN_SUPABASE_KEY=your-service-role-key

# Server
HOST=0.0.0.0
PORT=8000
DEBUG=false

# Memory settings
MAX_CONVERSATION_MESSAGES=20      # Messages kept in context
CONVERSATION_TTL_SECONDS=3600     # 1 hour default
```

## API Reference

### POST /api/v1/agent/chat

Main chat endpoint for processing user messages.

**Request:**
```json
{
  "domain": "yourdomain",
  "message": "Hello, I need help with...",
  "conversation_id": "conv_abc123",
  "context": {
    "current_screen": "home",
    "selected_item_id": "item_xyz"
  },
  "stream": false
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `domain` | string | Yes | Domain identifier (e.g., "yourdomain") |
| `message` | string | Yes | User's message (1-10000 chars) |
| `conversation_id` | string | No | ID for conversation continuity |
| `context` | object | No | Client context (current screen, selections, etc.) |
| `stream` | boolean | No | Enable SSE streaming (default: false) |

**Response:**
```json
{
  "conversation_id": "conv_abc123",
  "message": "Here's what I found...",
  "tool_calls": [
    {
      "tool_name": "search_items",
      "success": true,
      "data": { "items": [...], "count": 5 },
      "execution_time_ms": 234
    }
  ],
  "action_buttons": [
    {
      "label": "View Results",
      "action": "navigate",
      "route": "/results",
      "params": { "query": "..." }
    }
  ],
  "suggested_actions": ["Search again", "Filter results"],
  "metadata": {
    "tokens_used": 1250,
    "model": "gpt-4o-mini",
    "processing_time_ms": 2500
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### SSE Streaming

When `stream: true`, the endpoint returns Server-Sent Events:

```
event: content
data: {"type": "content", "content": "Here's "}

event: content
data: {"type": "content", "content": "what I found..."}

event: tool_start
data: {"type": "tool_start", "tool_name": "search_items"}

event: tool_end
data: {"type": "tool_end", "tool_call": {"tool_name": "search_items", "success": true, ...}}

event: done
data: {"type": "done", "final_response": {...}}
```

### Health Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /api/v1/health` | Full health check with dependency status |
| `GET /api/v1/ready` | Kubernetes readiness probe |
| `GET /api/v1/live` | Kubernetes liveness probe |

## Adding a New Domain

To add a new domain (e.g., a new app/product), create a domain configuration file:

### 1. Create Domain Config

Create `app/config/domains/yourdomain.py`:

```python
from app.config.domains.base import (
    DomainConfig,
    PersonaConfig,
    ConstraintsConfig,
    ToolDefinition,
    ToolParameter,
)
from app.config.settings import settings


def get_yourdomain_config() -> DomainConfig:
    return DomainConfig(
        domain_id="yourdomain",
        display_name="Your App Assistant",
        backend_url=settings.yourdomain_backend_url,
        jwt_secret=settings.yourdomain_jwt_secret,
        supabase_url=settings.yourdomain_supabase_url,
        supabase_key=settings.yourdomain_supabase_key,

        persona=PersonaConfig(
            name="Assistant Name",
            role="your helpful assistant for [domain purpose]",
            greeting="Hi! I'm here to help you with...",
            system_prompt="""You are [Name], an assistant for [App Name].

YOUR CAPABILITIES:
- Capability 1 (tool_name_1)
- Capability 2 (tool_name_2)
- Capability 3 (tool_name_3)

GUIDELINES:
- Keep responses concise and helpful
- Always use tools when you need data
- Never make up information

WORKFLOW EXAMPLE:
1. When user asks for X, first call get_user_data
2. Then call process_request with the data
3. Present results clearly""",
            traits=[
                "Helpful and friendly",
                "Concise responses",
                "Action-oriented",
            ],
        ),

        constraints=ConstraintsConfig(
            max_tools_per_turn=3,
            allowed_topics=[
                "topic related to your domain",
                "another relevant topic",
            ],
            forbidden_topics=[
                "off-topic subject",
                "sensitive content",
            ],
            response_guidelines=[
                "Be concise - 2-3 sentences when possible",
                "Use plain language, no jargon",
                "Always confirm before destructive actions",
            ],
        ),

        tools=[
            # Synchronous tool example
            ToolDefinition(
                name="get_items",
                description="Get a list of items for the user. Use when user wants to see their items.",
                parameters=[
                    ToolParameter(
                        name="limit",
                        type="integer",
                        description="Maximum items to return",
                        required=False,
                    ),
                    ToolParameter(
                        name="status",
                        type="string",
                        description="Filter by status",
                        required=False,
                        enum=["active", "archived", "all"],
                    ),
                ],
                method="GET",
                endpoint="/api/items",
                is_async=False,
            ),

            # Tool with path parameters
            ToolDefinition(
                name="get_item_detail",
                description="Get details of a specific item by ID.",
                parameters=[
                    ToolParameter(
                        name="id",
                        type="string",
                        description="The item ID",
                        required=True,
                    ),
                ],
                method="GET",
                endpoint="/api/items/{id}",  # {id} replaced with param value
                is_async=False,
            ),

            # Async tool with job polling
            ToolDefinition(
                name="generate_report",
                description="Generate a detailed report. This may take some time.",
                parameters=[
                    ToolParameter(
                        name="report_type",
                        type="string",
                        description="Type of report to generate",
                        required=True,
                        enum=["summary", "detailed", "export"],
                    ),
                    ToolParameter(
                        name="date_range",
                        type="string",
                        description="Date range for the report",
                        required=False,
                    ),
                ],
                method="POST",
                endpoint="/api/reports/generate",
                is_async=True,
                poll_endpoint="/api/jobs/{job_id}",  # Polled until complete
            ),

            # POST tool with body parameters
            ToolDefinition(
                name="create_item",
                description="Create a new item.",
                parameters=[
                    ToolParameter(
                        name="name",
                        type="string",
                        description="Name of the item",
                        required=True,
                    ),
                    ToolParameter(
                        name="tags",
                        type="array",
                        description="Tags for the item",
                        required=False,
                    ),
                ],
                method="POST",
                endpoint="/api/items",
                is_async=False,
            ),

            # DELETE tool
            ToolDefinition(
                name="delete_item",
                description="Delete an item. ALWAYS confirm with user before deleting.",
                parameters=[
                    ToolParameter(
                        name="id",
                        type="string",
                        description="The item ID to delete",
                        required=True,
                    ),
                ],
                method="DELETE",
                endpoint="/api/items/{id}",
                is_async=False,
            ),
        ],
    )
```

### 2. Add Environment Variables

In `app/config/settings.py`, add your domain's settings:

```python
class Settings(BaseSettings):
    # ... existing settings ...

    # Your Domain
    yourdomain_backend_url: str = ""
    yourdomain_jwt_secret: str = ""
    yourdomain_supabase_url: str = ""
    yourdomain_supabase_key: str = ""
```

### 3. Register the Domain

In `app/config/domains/__init__.py`:

```python
from .yourdomain import get_yourdomain_config

DOMAIN_CONFIGS = {
    "yourdomain": get_yourdomain_config,
    # ... other domains
}
```

### 4. Add Result Truncation (Optional)

If your tools return large data, add truncation in `app/agent/tool_executor.py`:

```python
def truncate_tool_result(tool_name: str, data: Any, max_items: int = 10) -> Any:
    # ... existing truncation ...

    # Your domain truncation
    if tool_name == "get_items":
        if isinstance(data, list):
            return {"items": data[:max_items], "count": len(data[:max_items])}

    return data
```

### 5. Add Action Buttons (Optional)

In `app/agent/orchestrator.py`, add button mappings for your tools:

```python
def _extract_action_buttons(self, tool_calls: List[ToolCallResult], ...) -> List[ActionButton]:
    # ... existing logic ...

    if self.domain_config.domain_id == "yourdomain":
        if tool.tool_name == "generate_report" and tool.success:
            job_id = tool.data.get("job_id")
            if job_id:
                buttons.append(ActionButton(
                    label="View Report",
                    action="navigate",
                    route="/report/preview",
                    params={"job_id": job_id, "return_to": "/chat"}
                ))
```

## Action Buttons

Action buttons allow the agent to return navigable actions alongside text responses.

### Schema

```json
{
  "label": "View Result",
  "action": "navigate",
  "route": "/preview",
  "params": {
    "job_id": "abc123",
    "return_to": "/chat"
  }
}
```

| Field | Type | Description |
|-------|------|-------------|
| `label` | string | Button text (e.g., "Preview", "View Details") |
| `action` | string | Action type: `"navigate"` |
| `route` | string | Target screen/route in your app |
| `params` | object | Parameters passed to the destination |

### Best Practices

1. **Include `return_to`**: Let users navigate back to chat after actions
2. **Limit buttons**: Return 1-3 buttons per response
3. **Only on success**: Generate buttons only when tools succeed
4. **Clear labels**: Use action verbs ("View", "Preview", "Edit")

## Tool Configuration

### Parameter Types

| Type | Description | Example |
|------|-------------|---------|
| `string` | Text value | `"hello"` |
| `integer` | Whole number | `42` |
| `number` | Decimal number | `3.14` |
| `boolean` | True/false | `true` |
| `array` | List of items | `["a", "b"]` |
| `object` | JSON object | `{"key": "value"}` |

### Async Tools

For long-running operations, set `is_async=True` and provide a `poll_endpoint`:

```python
ToolDefinition(
    name="generate_report",
    # ...
    is_async=True,
    poll_endpoint="/api/jobs/{job_id}",
)
```

The agent will:
1. Call your endpoint, which returns `{"job_id": "..."}`
2. Poll the `poll_endpoint` every 2 seconds
3. Wait for status: `completed`, `complete`, `success`, or `done`
4. Return the final result to the conversation

**Poll Response Format:**
```json
{
  "status": "completed",
  "result_data": { ... }
}
```

Or with error:
```json
{
  "status": "failed",
  "error_message": "Something went wrong"
}
```

## Authentication

The service validates JWTs using domain-specific secrets. Your backend's JWT must include:

```json
{
  "userId": "user-uuid",
  "email": "user@example.com",
  "exp": 1234567890
}
```

The agent passes the original JWT to all backend API calls, so your backend can authorize requests normally.

## Memory Systems

### Short-term (Redis)

- Stores conversation history
- Key: `conversation:{conversation_id}`
- TTL: 1 hour (configurable)
- Keeps last 20 messages (configurable)

### Long-term (Supabase)

Optional table for storing learned user preferences:

```sql
CREATE TABLE agent_user_preferences (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL,
  domain_id TEXT NOT NULL,
  preferences JSONB DEFAULT '{}',
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  UNIQUE(user_id, domain_id)
);
```

## Project Structure

```
agent-service/
├── app/
│   ├── main.py                    # FastAPI entry point
│   ├── config/
│   │   ├── settings.py            # Environment configuration
│   │   └── domains/
│   │       ├── base.py            # Domain config base classes
│   │       └── yourdomain.py      # Your domain configuration
│   ├── api/v1/
│   │   ├── router.py              # Route aggregator
│   │   ├── endpoints/
│   │   │   ├── chat.py            # POST /agent/chat
│   │   │   └── health.py          # Health checks
│   │   └── dependencies.py        # Dependency injection
│   ├── agent/
│   │   ├── orchestrator.py        # Main agent logic
│   │   ├── openai_client.py       # OpenAI wrapper
│   │   └── tool_executor.py       # Backend API caller
│   ├── memory/
│   │   ├── short_term.py          # Redis conversations
│   │   └── long_term.py           # Supabase preferences
│   ├── core/
│   │   ├── auth.py                # JWT validation
│   │   └── exceptions.py          # Custom exceptions
│   └── schemas/
│       ├── requests.py            # Request models
│       └── responses.py           # Response models
├── migrations/
├── tests/
├── pyproject.toml
├── Dockerfile
└── .env.example
```

## Error Handling

| Exception | HTTP Code | Description |
|-----------|-----------|-------------|
| `AuthenticationError` | 401 | Invalid or expired JWT |
| `DomainNotFoundError` | 400 | Unknown domain identifier |
| `ToolExecutionError` | 500 | Tool execution failed |
| `BackendError` | varies | Backend API error (uses backend's status) |
| `JobTimeoutError` | 504 | Async job timed out (3 min default) |

## License

MIT
