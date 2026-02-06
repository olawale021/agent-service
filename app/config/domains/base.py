from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class ToolParameter(BaseModel):
    """Parameter definition for an OpenAI function."""

    name: str
    type: str = "string"  # string, integer, number, boolean, array
    description: str
    required: bool = True
    enum: Optional[List[str]] = None
    items_type: str = "string"  # For array types, the type of items (default: string)


class ToolDefinition(BaseModel):
    """Tool definition with OpenAI function schema and backend endpoint."""

    name: str
    description: str
    parameters: List[ToolParameter] = Field(default_factory=list)

    # Backend endpoint configuration
    method: Literal["GET", "POST", "PUT", "DELETE", "PATCH"] = "POST"
    endpoint: str  # e.g., "/api/resume/score-async"
    is_async: bool = False  # Whether this endpoint returns a job ID for polling
    poll_endpoint: Optional[str] = None  # e.g., "/api/generation-jobs/{job_id}"

    def to_openai_function(self) -> Dict[str, Any]:
        """Convert to OpenAI function calling format."""
        properties = {}
        required = []

        for param in self.parameters:
            prop: Dict[str, Any] = {
                "type": param.type,
                "description": param.description,
            }
            if param.enum:
                prop["enum"] = param.enum
            # For array types, add items specification
            if param.type == "array":
                prop["items"] = {"type": param.items_type}
            properties[param.name] = prop

            if param.required:
                required.append(param.name)

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            },
        }


class PersonaConfig(BaseModel):
    """Configuration for the agent's persona."""

    name: str
    role: str
    system_prompt: str
    greeting: str
    traits: List[str] = Field(default_factory=list)


class ConstraintsConfig(BaseModel):
    """Constraints and limits for the domain."""

    max_tools_per_turn: int = 3
    allowed_topics: List[str] = Field(default_factory=list)
    forbidden_topics: List[str] = Field(default_factory=list)
    response_guidelines: List[str] = Field(default_factory=list)


class DomainConfig(BaseModel):
    """Complete configuration for a domain."""

    domain_id: str  # "cvprep" or "stepmode"
    display_name: str
    persona: PersonaConfig
    constraints: ConstraintsConfig
    tools: List[ToolDefinition]
    backend_url: str
    jwt_secret: str
    supabase_url: str
    supabase_key: str

    def get_tool_by_name(self, name: str) -> Optional[ToolDefinition]:
        """Get a tool by its name."""
        for tool in self.tools:
            if tool.name == name:
                return tool
        return None

    def get_openai_tools(self) -> List[Dict[str, Any]]:
        """Get all tools in OpenAI function calling format."""
        return [tool.to_openai_function() for tool in self.tools]

    def build_system_prompt(self, user_context: Optional[Dict[str, Any]] = None) -> str:
        """Build the complete system prompt with persona and constraints."""
        from datetime import datetime

        # Get current date for template substitution
        current_date = datetime.now().strftime("%Y-%m-%d")

        # Substitute date placeholder in system prompt
        system_prompt = self.persona.system_prompt.replace("{current_date}", current_date)

        prompt_parts = [
            f"You are {self.persona.name}, {self.persona.role}.",
            "",
            system_prompt,
            "",
            "## Your Traits",
            *[f"- {trait}" for trait in self.persona.traits],
            "",
            "## Guidelines",
            *[f"- {guideline}" for guideline in self.constraints.response_guidelines],
        ]

        if self.constraints.forbidden_topics:
            prompt_parts.extend([
                "",
                "## Topics to Avoid",
                *[f"- {topic}" for topic in self.constraints.forbidden_topics],
            ])

        if user_context:
            prompt_parts.extend([
                "",
                "## Current User Context",
                *[f"- {k}: {v}" for k, v in user_context.items()],
            ])

        return "\n".join(prompt_parts)
