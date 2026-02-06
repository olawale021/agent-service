#!/usr/bin/env python3
"""Quick test script for the agent service."""

import os
import requests
from jose import jwt
from datetime import datetime, timedelta

# CvPrep JWT secret (from .env)
CVPREP_JWT_SECRET = os.environ.get("CVPREP_JWT_SECRET", "")

# StepMode JWT secret (from .env)
STEPMODE_JWT_SECRET = os.environ.get("STEPMODE_JWT_SECRET", "")

BASE_URL = "http://localhost:8000"


def create_test_token(secret: str, user_id: str = "test-user-123") -> str:
    """Create a test JWT token."""
    payload = {
        "userId": user_id,
        "email": "test@example.com",
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + timedelta(hours=1),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def test_health():
    """Test health endpoint."""
    print("\n=== Testing Health Endpoint ===")
    response = requests.get(f"{BASE_URL}/api/v1/health")
    print(f"Status: {response.status_code}")
    print(f"Response: {response.json()}")


def test_chat_cvprep():
    """Test chat with CvPrep domain."""
    print("\n=== Testing CvPrep Chat ===")
    token = create_test_token(CVPREP_JWT_SECRET)

    response = requests.post(
        f"{BASE_URL}/api/v1/agent/chat",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        json={
            "domain": "cvprep",
            "message": "Hello! Can you help me with my resume?",
            "stream": False,
        },
    )

    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"Conversation ID: {data.get('conversation_id')}")
        print(f"Message: {data.get('message')[:200]}...")
        print(f"Tool Calls: {len(data.get('tool_calls', []))}")
        print(f"Tokens Used: {data.get('metadata', {}).get('tokens_used')}")
    else:
        print(f"Error: {response.text}")


def test_chat_stepmode():
    """Test chat with StepMode domain."""
    print("\n=== Testing StepMode Chat ===")
    token = create_test_token(STEPMODE_JWT_SECRET)

    response = requests.post(
        f"{BASE_URL}/api/v1/agent/chat",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        json={
            "domain": "stepmode",
            "message": "Hi! I want to build muscle. Can you help me create a workout plan?",
            "stream": False,
        },
    )

    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"Conversation ID: {data.get('conversation_id')}")
        print(f"Message: {data.get('message')[:200]}...")
        print(f"Tool Calls: {len(data.get('tool_calls', []))}")
        print(f"Tokens Used: {data.get('metadata', {}).get('tokens_used')}")
    else:
        print(f"Error: {response.text}")


if __name__ == "__main__":
    print("Agent Service Test Script")
    print("=" * 50)

    test_health()
    test_chat_cvprep()
    test_chat_stepmode()

    print("\n" + "=" * 50)
    print("Tests complete!")
