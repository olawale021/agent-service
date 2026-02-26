# Unified AI Agent Service

A multi-tenant AI agent microservice that powers multiple products through a single endpoint. One service, multiple AI personas — each with its own personality, tools, and backend.

Currently powering:
- **CvPrep** — AI career coach ("Alex") with 22 tools for resume optimization, cover letters, interview prep, and job search
- **StepMode** — AI fitness coach ("Step") with 24 tools for workout planning, exercise discovery, progress tracking, and challenges

## Architecture

[![Architecture Diagram] ](https://excalidraw.com/#json=WwRukWzvG9YMAGt9NGZX_,PLpS9vJKCYREzJl936cqXw)


## How It Works

### The Agentic Loop

The core of the service is a function-calling loop. When a user sends a message:

1. **Domain routing** — The `domain` field maps to the right AI persona, system prompt, and tool definitions
2. **LLM call** — The message + conversation history + available tools are sent to GPT-4o-mini
3. **Tool execution** — If the model returns `tool_calls`, the executor fires HTTP requests to the appropriate backend (forwarding the user's JWT for auth)
4. **Loop** — Tool results are appended to the conversation and sent back to the model. This repeats up to **5 iterations** until the model produces a final text response
5. **Post-processing** — The response is cleaned (markdown stripped), action buttons are injected based on tool results, and suggested follow-up actions are extracted

### Tool Execution

Tools are executed as HTTP calls to the product backends. Two modes:

- **Synchronous** — Call endpoint, return result immediately
- **Asynchronous** — Call endpoint, receive a `job_id`, poll every 2 seconds until completion (3-minute timeout, 90 max attempts)

Results are truncated to prevent context overflow — exercises simplified to essential fields, lists capped at 10 items, long text previewed at 500 chars.

### Memory

- **Short-term (Redis)** — 20-message sliding window per conversation, 1-hour TTL. Keeps context without blowing up token usage
- **Long-term (Supabase)** — Persistent user preferences per domain, so the agent remembers things like fitness goals or career preferences across sessions

### Streaming

SSE (Server-Sent Events) for real-time responses:

```
event: content        → Incremental text chunks
event: tool_start     → Tool execution began (show loading UI)
event: tool_end       → Tool finished (show result)
event: done           → Full response payload
```

### Action Buttons

The service injects navigable buttons into responses based on tool results. When `score_resume` succeeds, the response includes a "View Score Details" button with the route and params the mobile app needs to navigate there — no client-side parsing required.

## Deployed Domains

### CvPrep — "Alex" (Career Coach)

22 tools including: `score_resume`, `optimize_resume`, `create_resume`, `generate_cover_letter`, `simulate_interview`, `search_jobs`, `generate_personal_statement`, `get_interview_answer_tips`

### StepMode — "Step" (Fitness Coach)

24 tools including: `generate_workout_plan`, `complete_workout`, `get_progress`, `search_exercises`, `get_exercises_by_equipment`, `get_achievements`, `join_challenge`, `get_workout_stats`

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Framework | FastAPI (Python 3.9+) |
| LLM | OpenAI GPT-4o-mini with function calling |
| Short-term Memory | Redis |
| Long-term Memory | Supabase (Postgres) |
| HTTP Client | httpx (async) |
| Streaming | SSE via EventSourceResponse |
| Auth | JWT validation per domain |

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

## API Reference

### POST /api/v1/agent/chat

**Request:**
```json
{
  "domain": "cvprep",
  "message": "Score my resume against this job posting",
  "conversation_id": "conv_abc123",
  "context": {
    "current_screen": "resume_list",
    "selected_resume_id": "res_xyz"
  },
  "stream": false
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `domain` | string | Yes | Domain identifier (`"cvprep"`, `"stepmode"`) |
| `message` | string | Yes | User's message (1-10000 chars) |
| `conversation_id` | string | No | ID for conversation continuity |
| `context` | object | No | Client context (current screen, selections) |
| `stream` | boolean | No | Enable SSE streaming (default: false) |

**Response:**
```json
{
  "conversation_id": "conv_abc123",
  "message": "I've scored your resume against the job description. Your resume scored 72/100...",
  "tool_calls": [
    {
      "tool_name": "score_resume",
      "success": true,
      "data": { "score": 72, "matched_skills": ["Python", "FastAPI"] },
      "execution_time_ms": 2340
    }
  ],
  "action_buttons": [
    {
      "label": "View Score Details",
      "action": "navigate",
      "route": "/resume/score-result",
      "params": { "job_id": "abc123" }
    }
  ],
  "suggested_actions": ["Optimize resume", "Generate cover letter"],
  "metadata": {
    "tokens_used": 1250,
    "model": "gpt-4o-mini",
    "processing_time_ms": 3500
  }
}
```

### SSE Streaming

When `stream: true`, the endpoint returns Server-Sent Events:

```
event: content
data: {"type": "content", "content": "Here's what I found..."}

event: tool_start
data: {"type": "tool_start", "tool_name": "score_resume"}

event: tool_end
data: {"type": "tool_end", "tool_call": {"tool_name": "score_resume", "success": true, ...}}

event: done
data: {"type": "done", "final_response": {...}}
```

### Health Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /api/v1/health` | Full health check with dependency status |
| `GET /api/v1/ready` | Kubernetes readiness probe |
| `GET /api/v1/live` | Kubernetes liveness probe |

## Environment Variables

```env
# OpenAI
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
OPENAI_TEMPERATURE=0.7

# Redis (conversation memory)
REDIS_URL=redis://localhost:6379

# CvPrep
CVPREP_BACKEND_URL=http://localhost:9090
CVPREP_JWT_SECRET=your-jwt-secret
CVPREP_SUPABASE_URL=https://xxx.supabase.co
CVPREP_SUPABASE_KEY=your-service-role-key

# StepMode
STEPMODE_BACKEND_URL=http://localhost:3009
STEPMODE_JWT_SECRET=your-jwt-secret
STEPMODE_SUPABASE_URL=https://xxx.supabase.co
STEPMODE_SUPABASE_KEY=your-service-role-key

# Server
HOST=0.0.0.0
PORT=8000
DEBUG=false

# Memory
MAX_CONVERSATION_MESSAGES=20
CONVERSATION_TTL_SECONDS=3600
```

## Adding a New Domain

1. **Create domain config** — `app/config/domains/yourdomain.py` with persona, system prompt, constraints, and tool definitions
2. **Add env vars** — Backend URL, JWT secret, Supabase credentials in `app/config/settings.py`
3. **Register the domain** — Add to `DOMAIN_CONFIGS` in `app/config/domains/__init__.py`
4. **Add result truncation** (optional) — Custom truncation logic in `app/agent/tool_executor.py`
5. **Add action buttons** (optional) — Button mappings in `app/agent/orchestrator.py`

See the existing `cvprep.py` and `stepmode.py` configs for reference.

## Project Structure

```
agent-service/
├── app/
│   ├── main.py                    # FastAPI entry point
│   ├── config/
│   │   ├── settings.py            # Environment configuration
│   │   └── domains/
│   │       ├── base.py            # Domain config base classes
│   │       ├── cvprep.py          # Alex — career coach (22 tools)
│   │       └── stepmode.py        # Step — fitness coach (24 tools)
│   ├── api/v1/
│   │   ├── router.py              # Route aggregator
│   │   ├── endpoints/
│   │   │   ├── chat.py            # POST /agent/chat
│   │   │   └── health.py          # Health checks
│   │   └── dependencies.py        # Domain routing + DI
│   ├── agent/
│   │   ├── orchestrator.py        # Agentic loop + post-processing
│   │   ├── openai_client.py       # OpenAI wrapper
│   │   └── tool_executor.py       # Backend HTTP calls + async polling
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

## License

MIT
