from typing import Optional

from fastapi import Depends, Header

from app.config.domains.base import DomainConfig
from app.config.domains.cvprep import get_cvprep_config
from app.config.domains.stepmode import get_stepmode_config
from app.core.auth import AuthContext, validate_jwt, extract_token_from_header
from app.core.exceptions import DomainNotFoundError
from app.memory.long_term import UserPreferencesStore, create_preferences_store
from app.agent.orchestrator import AgentOrchestrator, create_orchestrator
from app.schemas.requests import ChatRequest


def get_domain_config(domain: str) -> DomainConfig:
    """Get the domain configuration for a given domain ID."""
    if domain == "cvprep":
        return get_cvprep_config()
    elif domain == "stepmode":
        return get_stepmode_config()
    else:
        raise DomainNotFoundError(
            f"Unknown domain: {domain}",
            {"valid_domains": ["cvprep", "stepmode"]},
        )


async def get_auth_context(
    authorization: Optional[str] = Header(None),
    domain: str = "",
) -> AuthContext:
    """
    Extract and validate JWT from Authorization header.

    This dependency requires the domain to be known first.
    Use get_auth_context_from_request for the complete flow.
    """
    token = extract_token_from_header(authorization)
    config = get_domain_config(domain)
    return validate_jwt(token, config.jwt_secret, config.domain_id)


class ChatDependencies:
    """Bundled dependencies for the chat endpoint."""

    def __init__(
        self,
        domain_config: DomainConfig,
        auth_context: AuthContext,
        preferences_store: Optional[UserPreferencesStore],
        orchestrator: AgentOrchestrator,
    ):
        self.domain_config = domain_config
        self.auth_context = auth_context
        self.preferences_store = preferences_store
        self.orchestrator = orchestrator


async def get_chat_dependencies(
    request: ChatRequest,
    authorization: Optional[str] = Header(None),
) -> ChatDependencies:
    """
    Get all dependencies needed for the chat endpoint.

    Resolves domain config, validates auth, creates preferences store and orchestrator.
    """
    # Get domain config
    domain_config = get_domain_config(request.domain)

    # Validate JWT
    token = extract_token_from_header(authorization)
    auth_context = validate_jwt(token, domain_config.jwt_secret, domain_config.domain_id)

    # Create preferences store
    preferences_store = create_preferences_store(
        domain_config.supabase_url,
        domain_config.supabase_key,
    )

    # Create orchestrator
    orchestrator = create_orchestrator(domain_config, auth_context, preferences_store)

    return ChatDependencies(
        domain_config=domain_config,
        auth_context=auth_context,
        preferences_store=preferences_store,
        orchestrator=orchestrator,
    )


# Dependency for cleaner endpoint signatures
def get_deps(request: ChatRequest, authorization: Optional[str] = Header(None)):
    return get_chat_dependencies(request, authorization)
