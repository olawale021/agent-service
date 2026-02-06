import json
import uuid
from typing import Any, Dict, List, Optional
from datetime import datetime

import redis.asyncio as redis

from app.config.settings import settings


class ConversationMemory:
    """Short-term conversation memory using Redis."""

    def __init__(self):
        self._client: Optional[redis.Redis] = None

    async def get_client(self) -> redis.Redis:
        """Get or create Redis client."""
        if self._client is None:
            self._client = redis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True,
            )
        return self._client

    def _get_key(self, conversation_id: str) -> str:
        """Get Redis key for a conversation."""
        return f"conversation:{conversation_id}"

    async def create_conversation(self, user_id: str, domain_id: str) -> str:
        """Create a new conversation and return its ID."""
        conversation_id = f"conv_{uuid.uuid4().hex[:12]}"
        client = await self.get_client()

        conversation_data = {
            "id": conversation_id,
            "user_id": user_id,
            "domain_id": domain_id,
            "messages": [],
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat(),
        }

        await client.setex(
            self._get_key(conversation_id),
            settings.conversation_ttl_seconds,
            json.dumps(conversation_data),
        )

        return conversation_id

    async def get_conversation(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        """Get a conversation by ID."""
        client = await self.get_client()
        data = await client.get(self._get_key(conversation_id))

        if data is None:
            return None

        return json.loads(data)

    async def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        tool_calls: Optional[List[Dict]] = None,
        tool_call_id: Optional[str] = None,
    ) -> None:
        """Add a message to a conversation."""
        client = await self.get_client()
        key = self._get_key(conversation_id)
        data = await client.get(key)

        if data is None:
            raise ValueError(f"Conversation {conversation_id} not found")

        conversation = json.loads(data)
        message: Dict[str, Any] = {
            "role": role,
            "content": content,
            "timestamp": datetime.utcnow().isoformat(),
        }

        if tool_calls:
            message["tool_calls"] = tool_calls
        if tool_call_id:
            message["tool_call_id"] = tool_call_id

        conversation["messages"].append(message)
        conversation["updated_at"] = datetime.utcnow().isoformat()

        # Keep only the last N messages
        if len(conversation["messages"]) > settings.max_conversation_messages:
            conversation["messages"] = conversation["messages"][-settings.max_conversation_messages :]

        await client.setex(
            key,
            settings.conversation_ttl_seconds,
            json.dumps(conversation),
        )

    async def get_messages(self, conversation_id: str) -> List[Dict[str, Any]]:
        """Get all messages in a conversation."""
        conversation = await self.get_conversation(conversation_id)
        if conversation is None:
            return []
        return conversation.get("messages", [])

    async def get_messages_for_openai(self, conversation_id: str) -> List[Dict[str, Any]]:
        """Get messages formatted for OpenAI chat completion."""
        messages = await self.get_messages(conversation_id)
        openai_messages = []

        for msg in messages:
            openai_msg: Dict[str, Any] = {
                "role": msg["role"],
                "content": msg["content"],
            }

            if "tool_calls" in msg:
                openai_msg["tool_calls"] = msg["tool_calls"]
            if "tool_call_id" in msg:
                openai_msg["tool_call_id"] = msg["tool_call_id"]

            openai_messages.append(openai_msg)

        return openai_messages

    async def delete_conversation(self, conversation_id: str) -> bool:
        """Delete a conversation."""
        client = await self.get_client()
        result = await client.delete(self._get_key(conversation_id))
        return result > 0

    async def close(self) -> None:
        """Close the Redis connection."""
        if self._client:
            await self._client.close()
            self._client = None


# Singleton instance
conversation_memory = ConversationMemory()
