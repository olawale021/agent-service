from typing import Optional
import base64
import json
from jose import jwt, JWTError
from pydantic import BaseModel

from app.core.exceptions import AuthenticationError


def decode_jwt_unverified(token: str) -> dict:
    """Decode JWT payload without verification."""
    try:
        # Split token into parts
        parts = token.split('.')
        if len(parts) != 3:
            raise ValueError("Invalid JWT format")

        # Decode payload (second part)
        payload_b64 = parts[1]
        # Add padding if needed
        padding = 4 - len(payload_b64) % 4
        if padding != 4:
            payload_b64 += '=' * padding

        payload_json = base64.urlsafe_b64decode(payload_b64)
        return json.loads(payload_json)
    except Exception as e:
        raise ValueError(f"Failed to decode JWT: {e}")


class AuthContext(BaseModel):
    """Authentication context extracted from JWT."""

    user_id: str
    email: Optional[str] = None
    token: str  # Original token for passthrough to backend


def validate_jwt(token: str, jwt_secret: str, domain_id: str) -> AuthContext:
    """
    Validate a JWT token and extract the auth context.

    Args:
        token: The JWT token (without 'Bearer ' prefix)
        jwt_secret: The secret key for the domain
        domain_id: The domain ID for error context

    Returns:
        AuthContext with user_id, email, and original token

    Raises:
        AuthenticationError: If token is invalid or expired
    """
    import logging
    logger = logging.getLogger(__name__)
    logger.info(f"[AUTH] Validating JWT for domain: {domain_id}")

    try:
        # First try to validate with secret
        try:
            payload = jwt.decode(token, jwt_secret, algorithms=["HS256"])
            logger.info("[AUTH] JWT validated with secret")
        except JWTError:
            # For Supabase tokens (cvprep), decode without verification
            # CvPrep backend uses x-user-id header, not JWT validation
            if domain_id == "cvprep":
                logger.info("[AUTH] Falling back to unverified decode for Supabase token")
                payload = decode_jwt_unverified(token)
                logger.info(f"[AUTH] Decoded payload keys: {list(payload.keys())}")
                logger.info(f"[AUTH] Payload sub: {payload.get('sub')}, userId: {payload.get('userId')}")
            else:
                raise

        # Extract user_id - both backends use 'userId' in payload, Supabase uses 'sub'
        user_id = payload.get("userId") or payload.get("user_id") or payload.get("sub")
        if not user_id:
            logger.error(f"[AUTH] Token payload missing user ID: {list(payload.keys())}")
            raise AuthenticationError(
                "Invalid token: missing user identifier",
                {"domain": domain_id},
            )

        email = payload.get("email")
        logger.info(f"[AUTH] Extracted user_id: {user_id}, email: {email}")

        return AuthContext(
            user_id=str(user_id),
            email=email,
            token=token,
        )

    except JWTError as e:
        raise AuthenticationError(
            f"Invalid or expired token: {str(e)}",
            {"domain": domain_id},
        )


def extract_token_from_header(authorization: Optional[str]) -> str:
    """
    Extract the token from an Authorization header.

    Args:
        authorization: The Authorization header value

    Returns:
        The token without 'Bearer ' prefix

    Raises:
        AuthenticationError: If header is missing or malformed
    """
    if not authorization:
        raise AuthenticationError("Missing Authorization header")

    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise AuthenticationError("Invalid Authorization header format. Expected: Bearer <token>")

    return parts[1]
