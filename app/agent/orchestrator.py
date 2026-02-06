import json
import re
import time
from typing import Any, AsyncIterator, Dict, List, Optional
from datetime import datetime
import logging

from app.config.domains.base import DomainConfig
from app.core.auth import AuthContext
from app.memory.short_term import conversation_memory
from app.memory.long_term import UserPreferencesStore
from app.agent.openai_client import openai_client
from app.agent.tool_executor import create_tool_executor
from app.schemas.responses import ChatResponse, ToolCallResult, ChatMetadata, StreamChunk, ActionButton
from app.config.settings import settings

logger = logging.getLogger(__name__)


def strip_markdown(text: str) -> str:
    """Remove markdown formatting from text."""
    # Remove bold/italic
    text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
    text = re.sub(r'\*([^*]+)\*', r'\1', text)
    # Remove headers
    text = re.sub(r'^#{1,6}\s*', '', text, flags=re.MULTILINE)
    # Remove horizontal rules
    text = re.sub(r'^---+$', '', text, flags=re.MULTILINE)
    # Convert markdown bullets to plain bullets
    text = re.sub(r'^[-*]\s+', '• ', text, flags=re.MULTILINE)
    # Remove inline code
    text = re.sub(r'`([^`]+)`', r'\1', text)
    return text.strip()


class AgentOrchestrator:
    """Main agent orchestrator that coordinates all components."""

    MAX_TOOL_ITERATIONS = 5

    def __init__(
        self,
        domain_config: DomainConfig,
        auth_context: AuthContext,
        preferences_store: Optional[UserPreferencesStore] = None,
    ):
        self.domain_config = domain_config
        self.auth_context = auth_context
        self.preferences_store = preferences_store
        self.tool_executor = create_tool_executor(domain_config, auth_context.token, auth_context.user_id)

    async def process_message(
        self,
        message: str,
        conversation_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> ChatResponse:
        """
        Process a user message and generate a response.

        Args:
            message: The user's message
            conversation_id: Optional existing conversation ID
            context: Optional context from the client app

        Returns:
            ChatResponse with the agent's response
        """
        start_time = time.time()
        total_tokens = 0
        all_tool_calls: List[ToolCallResult] = []

        # Get or create conversation
        if conversation_id:
            conversation = await conversation_memory.get_conversation(conversation_id)
            if not conversation:
                conversation_id = await conversation_memory.create_conversation(
                    self.auth_context.user_id,
                    self.domain_config.domain_id,
                )
        else:
            conversation_id = await conversation_memory.create_conversation(
                self.auth_context.user_id,
                self.domain_config.domain_id,
            )

        # Add user message to history
        await conversation_memory.add_message(conversation_id, "user", message)

        # Debug logging - User message
        logger.info("")
        logger.info("=" * 80)
        logger.info(f"💬 USER MESSAGE [{self.domain_config.domain_id.upper()}]")
        logger.info(f"   User ID: {self.auth_context.user_id}")
        logger.info(f"   Conv ID: {conversation_id}")
        logger.info(f"   Context: {json.dumps(context) if context else 'None'}")
        logger.info("-" * 80)
        logger.info(f"   \"{message}\"")
        logger.info("=" * 80)

        # Build system prompt
        user_context = context or {}
        if self.preferences_store:
            prefs = await self.preferences_store.get_preferences(
                self.auth_context.user_id,
                self.domain_config.domain_id,
            )
            user_context.update(prefs)

        system_prompt = self.domain_config.build_system_prompt(user_context)

        # Get conversation history
        history = await conversation_memory.get_messages_for_openai(conversation_id)

        # Build messages for OpenAI
        messages: List[Dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        messages.extend(history)

        # Get tools in OpenAI format
        tools = self.domain_config.get_openai_tools()

        # Main agent loop with tool calling
        for iteration in range(self.MAX_TOOL_ITERATIONS):
            response = await openai_client.chat_completion(messages, tools)
            total_tokens += response["usage"]["total_tokens"]

            # If no tool calls, we have the final response
            if not response["tool_calls"]:
                final_content = response["content"] or ""
                break

            # Process tool calls
            tool_calls_for_openai = [
                {
                    "id": tc["id"],
                    "type": "function",
                    "function": {"name": tc["name"], "arguments": tc["arguments"]},
                }
                for tc in response["tool_calls"]
            ]
            assistant_message: Dict[str, Any] = {
                "role": "assistant",
                "content": response["content"],
                "tool_calls": tool_calls_for_openai,
            }
            messages.append(assistant_message)

            # Save assistant message with tool calls to conversation memory
            await conversation_memory.add_message(
                conversation_id,
                "assistant",
                response["content"] or "",
                tool_calls=tool_calls_for_openai,
            )

            # Execute each tool call
            for tool_call in response["tool_calls"]:
                try:
                    arguments = json.loads(tool_call["arguments"])
                except json.JSONDecodeError:
                    arguments = {}

                logger.info("")
                logger.info(f"🔧 TOOL CALL: {tool_call['name']}")
                logger.info(f"   Arguments: {json.dumps(arguments)[:300]}")

                result = await self.tool_executor.execute(tool_call["name"], arguments)

                if result["success"]:
                    logger.info(f"   ✅ Success ({result['execution_time_ms']}ms)")
                    # Log truncated result data
                    result_str = json.dumps(result["data"]) if result["data"] else "null"
                    logger.info(f"   📦 Result: {result_str[:500]}{'...' if len(result_str) > 500 else ''}")
                else:
                    logger.info(f"   ❌ Error: {result['error']}")

                all_tool_calls.append(
                    ToolCallResult(
                        tool_name=tool_call["name"],
                        success=result["success"],
                        data=result["data"],
                        error=result["error"],
                        execution_time_ms=result["execution_time_ms"],
                    )
                )

                # Add tool result to messages
                tool_result_content = json.dumps(result["data"]) if result["success"] else result["error"]
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call["id"],
                    "content": tool_result_content or "No result",
                })

                # Save tool result to conversation memory
                await conversation_memory.add_message(
                    conversation_id,
                    "tool",
                    tool_result_content or "No result",
                    tool_call_id=tool_call["id"],
                )

        else:
            # Max iterations reached, get final response without tools
            response = await openai_client.chat_completion(messages, tools=None)
            total_tokens += response["usage"]["total_tokens"]
            final_content = response["content"] or ""

        # Save final assistant response to conversation
        await conversation_memory.add_message(conversation_id, "assistant", final_content)

        # Debug logging - Agent response
        logger.info("")
        logger.info("=" * 80)
        logger.info(f"🤖 AGENT RESPONSE [{self.domain_config.domain_id.upper()}]")
        logger.info("-" * 80)
        # Log full response with line breaks for readability
        for line in final_content.split('\n')[:20]:  # Max 20 lines
            logger.info(f"   {line}")
        if len(final_content.split('\n')) > 20:
            logger.info("   ... (truncated)")
        logger.info("=" * 80)

        # Strip markdown from response
        final_content = strip_markdown(final_content)

        # Extract suggested actions from response
        suggested_actions = self._extract_suggestions(final_content)

        # Extract action buttons from tool results
        action_buttons = self._extract_action_buttons(all_tool_calls, final_content)

        processing_time_ms = int((time.time() - start_time) * 1000)

        # Summary logging
        logger.info("")
        logger.info("📊 REQUEST SUMMARY")
        logger.info(f"   Tools called: {len(all_tool_calls)} ({', '.join([t.tool_name for t in all_tool_calls]) if all_tool_calls else 'none'})")
        logger.info(f"   Action buttons: {len(action_buttons)} ({', '.join([b.label for b in action_buttons]) if action_buttons else 'none'})")
        logger.info(f"   Tokens used: {total_tokens}")
        logger.info(f"   Processing time: {processing_time_ms}ms")
        logger.info("")

        return ChatResponse(
            conversation_id=conversation_id,
            message=final_content,
            tool_calls=all_tool_calls,
            suggested_actions=suggested_actions,
            action_buttons=action_buttons,
            metadata=ChatMetadata(
                tokens_used=total_tokens,
                model=settings.openai_model,
                processing_time_ms=processing_time_ms,
            ),
            timestamp=datetime.utcnow(),
        )

    async def process_message_stream(
        self,
        message: str,
        conversation_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> AsyncIterator[StreamChunk]:
        """
        Process a user message and stream the response.

        Args:
            message: The user's message
            conversation_id: Optional existing conversation ID
            context: Optional context from the client app

        Yields:
            StreamChunk objects as the response is generated
        """
        start_time = time.time()
        all_tool_calls: List[ToolCallResult] = []
        collected_content = ""

        # Get or create conversation
        if conversation_id:
            conversation = await conversation_memory.get_conversation(conversation_id)
            if not conversation:
                conversation_id = await conversation_memory.create_conversation(
                    self.auth_context.user_id,
                    self.domain_config.domain_id,
                )
        else:
            conversation_id = await conversation_memory.create_conversation(
                self.auth_context.user_id,
                self.domain_config.domain_id,
            )

        # Add user message to history
        await conversation_memory.add_message(conversation_id, "user", message)

        # Build system prompt
        user_context = context or {}
        if self.preferences_store:
            prefs = await self.preferences_store.get_preferences(
                self.auth_context.user_id,
                self.domain_config.domain_id,
            )
            user_context.update(prefs)

        system_prompt = self.domain_config.build_system_prompt(user_context)

        # Get conversation history and tools
        history = await conversation_memory.get_messages_for_openai(conversation_id)
        messages: List[Dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        messages.extend(history)
        tools = self.domain_config.get_openai_tools()

        # Stream the response
        pending_tool_calls: List[Dict] = []

        async for chunk in openai_client.chat_completion_stream(messages, tools):
            if chunk["type"] == "content":
                collected_content += chunk["content"]
                yield StreamChunk(type="content", content=chunk["content"])

            elif chunk["type"] == "tool_call":
                pending_tool_calls.append(chunk["tool_call"])
                yield StreamChunk(type="tool_start", tool_name=chunk["tool_call"]["name"])

            elif chunk["type"] == "finish":
                # If we have tool calls, execute them
                if pending_tool_calls:
                    for tc in pending_tool_calls:
                        try:
                            arguments = json.loads(tc["arguments"])
                        except json.JSONDecodeError:
                            arguments = {}

                        result = await self.tool_executor.execute(tc["name"], arguments)

                        tool_result = ToolCallResult(
                            tool_name=tc["name"],
                            success=result["success"],
                            data=result["data"],
                            error=result["error"],
                            execution_time_ms=result["execution_time_ms"],
                        )
                        all_tool_calls.append(tool_result)
                        yield StreamChunk(type="tool_end", tool_call=tool_result)

                    # Get final response after tool execution
                    # Add tool results to messages and get non-streaming final response
                    assistant_msg: Dict[str, Any] = {
                        "role": "assistant",
                        "content": collected_content,
                        "tool_calls": [
                            {
                                "id": tc["id"],
                                "type": "function",
                                "function": {"name": tc["name"], "arguments": tc["arguments"]},
                            }
                            for tc in pending_tool_calls
                        ],
                    }
                    messages.append(assistant_msg)

                    for tc, result in zip(pending_tool_calls, all_tool_calls):
                        tool_content = json.dumps(result.data) if result.success else (result.error or "Error")
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tc["id"],
                            "content": tool_content,
                        })

                    # Get final response
                    final_response = await openai_client.chat_completion(messages, tools=None)
                    collected_content = final_response["content"] or ""

                    # Stream the final content
                    yield StreamChunk(type="content", content=collected_content)

        # Save to conversation
        await conversation_memory.add_message(conversation_id, "assistant", collected_content)

        processing_time_ms = int((time.time() - start_time) * 1000)

        # Yield final response
        yield StreamChunk(
            type="done",
            final_response=ChatResponse(
                conversation_id=conversation_id,
                message=collected_content,
                tool_calls=all_tool_calls,
                suggested_actions=self._extract_suggestions(collected_content),
                metadata=ChatMetadata(
                    tokens_used=0,  # Not tracked in streaming mode
                    model=settings.openai_model,
                    processing_time_ms=processing_time_ms,
                ),
                timestamp=datetime.utcnow(),
            ),
        )

    def _extract_action_buttons(self, tool_calls: List[ToolCallResult], response_text: str = "") -> List[ActionButton]:
        """Extract action buttons from tool call results."""
        buttons = []
        all_exercises = []  # Collect all exercises for matching

        for tc in tool_calls:

            if not tc.success:
                continue

            # Handle workout plan generation - returns job_id for async generation
            if tc.tool_name == "generate_workout_plan":

                # Get job_id from response
                job_id = None
                if isinstance(tc.data, dict):
                    job_id = (
                        tc.data.get("job_id") or
                        tc.data.get("jobId") or
                        (tc.data.get("data", {}) or {}).get("job_id") or
                        (tc.data.get("data", {}) or {}).get("jobId")
                    )

                if job_id:
                    # Navigate to customize page with job ID
                    buttons.append(ActionButton(
                        label="Customize & Save Plan",
                        action="navigate",
                        route="/workout-planner/customize",
                        params={"jobId": job_id, "returnTo": "/ai-chat"}
                    ))
                else:
                    # Fallback to plans list if no job ID
                    buttons.append(ActionButton(
                        label="View My Plans",
                        action="navigate",
                        route="/workout-planner",
                        params={}
                    ))

            # Handle get_current_plan - show button to view the plan
            elif tc.tool_name == "get_current_plan":
                if isinstance(tc.data, dict):
                    plan_id = tc.data.get("id") or (tc.data.get("data", {}) or {}).get("id")
                    if plan_id:
                        buttons.append(ActionButton(
                            label="View Current Plan",
                            action="navigate",
                            route="/workout-planner/plan/[planId]",
                            params={"planId": plan_id}
                        ))

            # Handle get_progress - show button to view full progress
            elif tc.tool_name == "get_progress":
                buttons.append(ActionButton(
                    label="View Full Progress",
                    action="navigate",
                    route="/progress",
                    params={}
                ))

            # Handle get_achievements - show button to view achievements
            elif tc.tool_name == "get_achievements":
                buttons.append(ActionButton(
                    label="View Achievements",
                    action="navigate",
                    route="/progress",
                    params={}
                ))

            # Handle get_daily_workout - show button to start workout
            elif tc.tool_name == "get_daily_workout":
                if isinstance(tc.data, dict):
                    workout_id = tc.data.get("id") or (tc.data.get("data", {}) or {}).get("id")
                    if workout_id:
                        buttons.append(ActionButton(
                            label="Start Workout",
                            action="navigate",
                            route="/workout/[workoutId]",
                            params={"workoutId": workout_id}
                        ))

            # Handle get_next_workout - show button to start next workout
            elif tc.tool_name == "get_next_workout":
                if isinstance(tc.data, dict):
                    workout_id = tc.data.get("id") or (tc.data.get("data", {}) or {}).get("id")
                    if workout_id:
                        buttons.append(ActionButton(
                            label="Start Next Workout",
                            action="navigate",
                            route="/workout/[workoutId]",
                            params={"workoutId": workout_id}
                        ))

            # Handle get_challenges - show button to view challenges
            elif tc.tool_name == "get_challenges" or tc.tool_name == "get_my_challenges":
                buttons.append(ActionButton(
                    label="View Challenges",
                    action="navigate",
                    route="/challenges",
                    params={}
                ))

            # Handle get_saved_workouts - show button to view saved workouts
            elif tc.tool_name == "get_saved_workouts":
                buttons.append(ActionButton(
                    label="View Saved Workouts",
                    action="navigate",
                    route="/saved-workouts",
                    params={}
                ))

            # Handle exercise searches - collect exercises for later matching
            elif tc.tool_name in ("search_exercises", "get_exercises_by_body_part", "get_exercises_by_equipment"):
                if isinstance(tc.data, dict):
                    exercises = tc.data.get("exercises") or tc.data.get("data") or []
                    if isinstance(exercises, list):
                        all_exercises.extend(exercises)

            # ==================== CVPREP ACTION BUTTONS ====================

            # Handle resume optimization/creation - show button to preview
            elif tc.tool_name in ("optimize_resume", "create_resume"):
                job_id = None
                if isinstance(tc.data, dict):
                    job_id = tc.data.get("job_id") or tc.data.get("jobId")
                if job_id:
                    label = "Preview Created Resume" if tc.tool_name == "create_resume" else "Preview Optimized Resume"
                    buttons.append(ActionButton(
                        label=label,
                        action="navigate",
                        route="/resume/optimize",
                        params={"jobId": job_id, "returnTo": "/tools/ai-chat"}
                    ))

            # Handle resume scoring - show button to view score details
            elif tc.tool_name in ("score_resume", "score_optimization_result"):
                job_id = None
                if isinstance(tc.data, dict):
                    job_id = tc.data.get("job_id") or tc.data.get("jobId")
                if job_id:
                    buttons.append(ActionButton(
                        label="View Score Details",
                        action="navigate",
                        route="/resume/score-result",
                        params={"jobId": job_id, "returnTo": "/tools/ai-chat"}
                    ))

            # Handle cover letter generation - show button to preview/edit
            elif tc.tool_name in ("generate_cover_letter", "generate_cover_letter_from_job"):
                job_id = None
                if isinstance(tc.data, dict):
                    job_id = tc.data.get("job_id") or tc.data.get("jobId")
                if job_id:
                    buttons.append(ActionButton(
                        label="Preview Cover Letter",
                        action="navigate",
                        route="/tools/cover-letter",
                        params={"jobId": job_id, "returnTo": "/tools/ai-chat"}
                    ))

            # Handle personal statement generation
            elif tc.tool_name == "generate_personal_statement":
                job_id = None
                if isinstance(tc.data, dict):
                    job_id = tc.data.get("job_id") or tc.data.get("jobId")
                if job_id:
                    buttons.append(ActionButton(
                        label="Preview Statement",
                        action="navigate",
                        route="/tools/personal-statement",
                        params={"jobId": job_id, "returnTo": "/tools/ai-chat"}
                    ))

            # Handle interview questions generation
            elif tc.tool_name == "generate_interview_questions":
                job_id = None
                if isinstance(tc.data, dict):
                    job_id = tc.data.get("job_id") or tc.data.get("jobId")
                if job_id:
                    buttons.append(ActionButton(
                        label="Practice Interview",
                        action="navigate",
                        route="/tools/interview-prep",
                        params={"jobId": job_id, "returnTo": "/tools/ai-chat"}
                    ))

            # Handle saved resumes list - show button to manage resumes
            elif tc.tool_name == "get_saved_resumes":
                buttons.append(ActionButton(
                    label="Manage Resumes",
                    action="navigate",
                    route="/resume",
                    params={}
                ))

            # Handle add_resume_content - show button to view updated saved resume
            elif tc.tool_name == "add_resume_content":
                resume_id = None
                if isinstance(tc.data, dict):
                    resume_id = tc.data.get("id")
                if resume_id:
                    buttons.append(ActionButton(
                        label="View Updated Resume",
                        action="navigate",
                        route="/resume/[id]",  # Goes to tabbed view with Summary, Experience, Skills
                        params={"id": resume_id, "returnTo": "/tools/ai-chat"}
                    ))

            # Handle edit_job_result - show button to preview the edited job result
            elif tc.tool_name == "edit_job_result":
                job_id = None
                if isinstance(tc.data, dict):
                    job_id = tc.data.get("job_id") or tc.data.get("id") or tc.data.get("data", {}).get("id")
                if job_id:
                    buttons.append(ActionButton(
                        label="Preview Edited Resume",
                        action="navigate",
                        route="/resume/optimize",
                        params={"jobId": job_id, "returnTo": "/tools/ai-chat"}
                    ))

            # Handle job search - show button to browse jobs
            elif tc.tool_name == "search_jobs":
                buttons.append(ActionButton(
                    label="Browse Jobs",
                    action="navigate",
                    route="/jobs",
                    params={}
                ))

        # Match exercises mentioned in response text to create buttons
        if all_exercises and response_text:
            response_lower = response_text.lower()
            matched_count = 0
            for ex in all_exercises:
                ex_name = ex.get("name", "")
                ex_id = ex.get("id") or ex.get("exercise_id")
                # Check if exercise name is mentioned in response
                if ex_name and ex_id and ex_name.lower() in response_lower:
                    buttons.append(ActionButton(
                        label=f"View {ex_name[:25]}",
                        action="navigate",
                        route="/exercise-detail",
                        params={"exerciseId": ex_id}
                    ))
                    matched_count += 1
                    if matched_count >= 5:  # Limit to 5 exercise buttons
                        break

            # If no matches found, fall back to browse button
            if matched_count == 0 and all_exercises:
                buttons.append(ActionButton(
                    label="Browse Exercises",
                    action="navigate",
                    route="/browse-exercises",
                    params={}
                ))

        # Deduplicate buttons by label
        seen_labels = set()
        unique_buttons = []
        for btn in buttons:
            if btn.label not in seen_labels:
                seen_labels.add(btn.label)
                unique_buttons.append(btn)

        return unique_buttons

    def _extract_suggestions(self, content: str) -> List[str]:
        """Extract suggested actions from the response content."""
        suggestions = []

        # Look for common suggestion patterns
        lines = content.split("\n")
        in_suggestions = False

        for line in lines:
            line = line.strip()

            # Check for suggestion headers
            if any(
                header in line.lower()
                for header in ["suggested action", "next step", "you could", "recommendation"]
            ):
                in_suggestions = True
                continue

            # Extract bullet points after suggestion header
            if in_suggestions and line.startswith(("-", "*", "•", "1", "2", "3")):
                # Clean up the bullet point
                suggestion = line.lstrip("-*•0123456789. ")
                if suggestion and len(suggestion) < 100:
                    suggestions.append(suggestion)

            # Stop at empty lines after suggestions
            if in_suggestions and not line:
                in_suggestions = False

        # Limit to top 5 suggestions
        return suggestions[:5]


def create_orchestrator(
    domain_config: DomainConfig,
    auth_context: AuthContext,
    preferences_store: Optional[UserPreferencesStore] = None,
) -> AgentOrchestrator:
    """Factory function to create an AgentOrchestrator."""
    return AgentOrchestrator(domain_config, auth_context, preferences_store)
