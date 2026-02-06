from fastapi import APIRouter

from app.api.v1.endpoints import health, chat

api_router = APIRouter()

# Health check endpoints
api_router.include_router(health.router, tags=["health"])

# Agent chat endpoint
api_router.include_router(chat.router, prefix="/agent", tags=["agent"])
