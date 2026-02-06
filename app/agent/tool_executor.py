import asyncio
import json
import time
from typing import Any, Dict, List
import logging

import httpx

from app.config.domains.base import ToolDefinition, DomainConfig
from app.core.exceptions import ToolExecutionError, BackendError, JobTimeoutError

logger = logging.getLogger(__name__)

# Job polling configuration
MAX_POLL_ATTEMPTS = 90  # 90 attempts * 2 seconds = 3 minutes max
POLL_INTERVAL_SECONDS = 2
JOB_TIMEOUT_SECONDS = 180  # 3 minutes for plan generation

# Fields to keep for exercises (minimize context size)
EXERCISE_FIELDS = {"id", "name", "bodyPart", "target", "difficulty", "equipment", "secondaryMuscles"}


def simplify_exercise(exercise: Dict[str, Any]) -> Dict[str, Any]:
    """Keep only essential fields from an exercise object."""
    return {k: v for k, v in exercise.items() if k in EXERCISE_FIELDS}


def truncate_tool_result(tool_name: str, data: Any, max_items: int = 10) -> Any:
    """Truncate tool results to prevent context overflow."""
    if data is None:
        return data

    # Handle exercise-related tools
    if tool_name in ("search_exercises", "get_exercises_by_body_part", "get_exercises_by_equipment"):
        if isinstance(data, dict):
            exercises = data.get("exercises") or data.get("data") or []
            if isinstance(exercises, list):
                # Simplify and limit exercises
                simplified = [simplify_exercise(ex) for ex in exercises[:max_items]]
                return {"exercises": simplified, "count": len(simplified), "total": len(exercises)}
        elif isinstance(data, list):
            simplified = [simplify_exercise(ex) for ex in data[:max_items]]
            return {"exercises": simplified, "count": len(simplified), "total": len(data)}

    # Handle plan-related tools (already have essential data)
    if tool_name in ("get_all_plans", "get_current_plan"):
        if isinstance(data, dict) and "daily_workouts" in data:
            # For single plan, limit workout details
            plan = data.copy()
            if "daily_workouts" in plan and isinstance(plan["daily_workouts"], list):
                # Keep only summary for each workout
                plan["daily_workouts"] = [
                    {
                        "id": w.get("id"),
                        "workout_name": w.get("workout_name"),
                        "scheduled_date": w.get("scheduled_date"),
                        "status": w.get("status"),
                        "exercise_count": len(w.get("exercises", []))
                    }
                    for w in plan["daily_workouts"][:7]  # Max 7 days
                ]
            return plan

    # Handle workout history
    if tool_name == "get_workout_history":
        if isinstance(data, dict) and "workouts" in data:
            workouts = data.get("workouts", [])[:max_items]
            return {"workouts": workouts, "count": len(workouts)}
        elif isinstance(data, list):
            return {"workouts": data[:max_items], "count": len(data[:max_items])}

    # Handle saved workouts
    if tool_name == "get_saved_workouts":
        if isinstance(data, dict) and "workouts" in data:
            workouts = data.get("workouts", [])[:max_items]
            # Simplify each workout
            simplified = [
                {"id": w.get("id"), "workout_name": w.get("workout_name"), "focus_area": w.get("focus_area")}
                for w in workouts
            ]
            return {"workouts": simplified, "count": len(simplified)}

    # Handle challenges
    if tool_name in ("get_challenges", "get_my_challenges"):
        if isinstance(data, list):
            return data[:max_items]
        elif isinstance(data, dict) and "challenges" in data:
            return {"challenges": data["challenges"][:max_items]}

    # ==================== CVPREP TRUNCATION ====================

    # Handle saved resumes - only essential fields
    if tool_name == "get_saved_resumes":
        if isinstance(data, list):
            simplified = [
                {"id": r.get("id"), "title": r.get("title"), "created_at": r.get("created_at")}
                for r in data[:max_items]
            ]
            return {"resumes": simplified, "count": len(simplified)}
        elif isinstance(data, dict) and "resumes" in data:
            resumes = data.get("resumes", [])[:max_items]
            simplified = [
                {"id": r.get("id"), "title": r.get("title"), "created_at": r.get("created_at")}
                for r in resumes
            ]
            return {"resumes": simplified, "count": len(simplified)}

    # Handle resume scoring results - summarize
    if tool_name in ("score_resume", "score_optimization_result"):
        if isinstance(data, dict):
            return {
                "job_id": data.get("job_id") or data.get("jobId"),
                "match_percentage": data.get("match_percentage") or data.get("score") or data.get("match_score"),
                "matched_skills": (data.get("matched_skills") or [])[:10],
                "missing_skills": (data.get("missing_skills") or [])[:10],
                "recommendations": (data.get("recommendations") or [])[:5],
                "summary": str(data.get("summary", ""))[:500],
            }

    # Handle resume optimization/creation results - only return job_id
    if tool_name in ("optimize_resume", "create_resume"):
        if isinstance(data, dict):
            action = "created" if tool_name == "create_resume" else "optimized"
            return {
                "job_id": data.get("job_id") or data.get("jobId"),
                "status": "completed",
                "message": f"Resume {action} successfully. Use the button to preview."
            }

    # Handle cover letter results - return job_id and preview
    if tool_name in ("generate_cover_letter", "generate_cover_letter_from_job"):
        if isinstance(data, dict):
            return {
                "job_id": data.get("job_id") or data.get("jobId"),
                "preview": str(data.get("cover_letter", data.get("content", "")))[:500] + "...",
            }

    # Handle interview questions - limit questions
    if tool_name == "generate_interview_questions":
        if isinstance(data, dict):
            questions = data.get("questions") or []
            return {
                "job_id": data.get("job_id") or data.get("jobId"),
                "questions": [q.get("question") if isinstance(q, dict) else q for q in questions[:5]],
                "count": len(questions)
            }

    # Handle edit_job_result - return job_id and confirmation
    if tool_name == "edit_job_result":
        if isinstance(data, dict):
            inner_data = data.get("data", data)
            return {
                "job_id": inner_data.get("id"),
                "status": inner_data.get("status"),
                "message": inner_data.get("message", "Resume updated successfully"),
            }

    # Handle get_recent_jobs - return only essential job info
    if tool_name == "get_recent_jobs":
        if isinstance(data, dict):
            jobs = data.get("data") or []
            simplified = [
                {"id": j.get("id"), "job_type": j.get("job_type"), "created_at": j.get("created_at")}
                for j in jobs[:5]  # Last 5 jobs is enough
            ]
            return {"jobs": simplified, "count": len(simplified)}

    # Handle job search results - simplify jobs
    if tool_name == "search_jobs":
        jobs = []
        if isinstance(data, dict):
            jobs = data.get("jobs") or data.get("data") or []
        elif isinstance(data, list):
            jobs = data

        simplified = [
            {
                "id": j.get("id") or j.get("job_id"),
                "title": j.get("job_title") or j.get("title"),
                "company": j.get("employer_name") or j.get("company"),
                "location": j.get("job_city") or j.get("location"),
            }
            for j in jobs[:max_items]
        ]
        return {"jobs": simplified, "count": len(simplified)}

    # For lists, limit to max_items
    if isinstance(data, list) and len(data) > max_items:
        return data[:max_items]

    return data


class ToolExecutor:
    """Executes tools by calling backend APIs."""

    def __init__(self, domain_config: DomainConfig, auth_token: str, user_id: str = None):
        self.domain_config = domain_config
        self.auth_token = auth_token
        self.user_id = user_id
        self.backend_url = domain_config.backend_url.rstrip("/")

    async def execute(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Execute a tool by calling the backend API.

        Args:
            tool_name: Name of the tool to execute
            arguments: Tool arguments as a dict

        Returns:
            Dict with 'success', 'data', 'error', and 'execution_time_ms' keys
        """
        start_time = time.time()

        tool = self.domain_config.get_tool_by_name(tool_name)
        if not tool:
            return {
                "success": False,
                "data": None,
                "error": f"Unknown tool: {tool_name}",
                "execution_time_ms": int((time.time() - start_time) * 1000),
            }

        try:
            result = await self._call_backend(tool, arguments)

            # For async tools, poll for completion so user gets the result
            job_id = None
            if tool.is_async:
                # Check common locations for job_id
                job_id = (
                    result.get("job_id") or
                    result.get("jobId") or
                    (result.get("data", {}) or {}).get("job_id") or
                    (result.get("data", {}) or {}).get("jobId")
                )
                if job_id:
                    logger.info(f"🚀 Async job started: {job_id}, polling for completion...")
                    # Poll until job completes
                    result = await self._poll_job(tool, job_id)
                    # Include job_id in result for action button
                    result["job_id"] = job_id

            # Truncate result to prevent context overflow
            truncated_result = truncate_tool_result(tool_name, result)

            return {
                "success": True,
                "data": truncated_result,
                "error": None,
                "execution_time_ms": int((time.time() - start_time) * 1000),
            }

        except (ToolExecutionError, BackendError, JobTimeoutError) as e:
            logger.error(f"Tool execution failed: {e}")
            return {
                "success": False,
                "data": None,
                "error": str(e.message),
                "execution_time_ms": int((time.time() - start_time) * 1000),
            }
        except Exception as e:
            logger.error(f"Unexpected error executing tool {tool_name}: {e}")
            return {
                "success": False,
                "data": None,
                "error": f"Unexpected error: {str(e)}",
                "execution_time_ms": int((time.time() - start_time) * 1000),
            }

    async def _call_backend(
        self,
        tool: ToolDefinition,
        arguments: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Make the actual HTTP request to the backend."""
        # Build URL with path parameters
        endpoint = tool.endpoint
        for key, value in list(arguments.items()):
            placeholder = f"{{{key}}}"
            if placeholder in endpoint:
                endpoint = endpoint.replace(placeholder, str(value))
                del arguments[key]

        url = f"{self.backend_url}{endpoint}"

        headers = {
            "Authorization": f"Bearer {self.auth_token}",
            "Content-Type": "application/json",
        }

        # CvPrep backend uses x-user-id header for authentication
        if self.user_id and self.domain_config.domain_id == "cvprep":
            headers["x-user-id"] = self.user_id

        async with httpx.AsyncClient(timeout=120.0) as client:  # 2 min for plan generation
            if tool.method == "GET":
                # Pass remaining arguments as query params
                response = await client.get(url, headers=headers, params=arguments)
            elif tool.method == "POST":
                response = await client.post(url, headers=headers, json=arguments)
            elif tool.method == "PUT":
                response = await client.put(url, headers=headers, json=arguments)
            elif tool.method == "DELETE":
                response = await client.delete(url, headers=headers, params=arguments)
            elif tool.method == "PATCH":
                response = await client.patch(url, headers=headers, json=arguments)
            else:
                raise ToolExecutionError(tool.name, f"Unsupported HTTP method: {tool.method}")

            if response.status_code >= 400:
                error_detail = response.text
                try:
                    error_json = response.json()
                    error_detail = error_json.get("message", error_json.get("error", response.text))
                except json.JSONDecodeError:
                    pass
                raise BackendError(response.status_code, error_detail)

            return response.json()

    async def _poll_job(
        self,
        tool: ToolDefinition,
        job_id: str,
    ) -> Dict[str, Any]:
        """Poll an async job until completion."""
        if not tool.poll_endpoint:
            raise ToolExecutionError(tool.name, "Async tool missing poll_endpoint")

        poll_url = f"{self.backend_url}{tool.poll_endpoint.replace('{job_id}', job_id)}"

        headers = {
            "Authorization": f"Bearer {self.auth_token}",
            "Content-Type": "application/json",
        }

        # CvPrep backend uses x-user-id header for authentication
        if self.user_id and self.domain_config.domain_id == "cvprep":
            headers["x-user-id"] = self.user_id

        async with httpx.AsyncClient(timeout=120.0) as client:  # 2 min for plan generation
            for attempt in range(MAX_POLL_ATTEMPTS):
                response = await client.get(poll_url, headers=headers)

                if response.status_code >= 400:
                    raise BackendError(response.status_code, f"Job poll failed: {response.text}")

                job_data = response.json()
                # Handle nested data structure (backend returns { success, data: { status, ... } })
                inner_data = job_data.get("data", job_data)
                status = (inner_data.get("status") or job_data.get("status") or "").lower()

                logger.info(f"⏳ Job {job_id} poll #{attempt + 1}: status={status}")

                # Check for completion statuses
                if status in ("completed", "complete", "success", "done"):
                    # Return the result_data or the full job data
                    return inner_data.get("result_data") or inner_data.get("result") or inner_data

                if status in ("failed", "error"):
                    error_msg = inner_data.get("error_message") or inner_data.get("error") or job_data.get("message", "Job failed")
                    raise ToolExecutionError(tool.name, error_msg)

                if status in ("cancelled", "canceled"):
                    raise ToolExecutionError(tool.name, "Job was cancelled")

                # Still pending/processing, wait and retry
                await asyncio.sleep(POLL_INTERVAL_SECONDS)

            # Timeout
            raise JobTimeoutError(job_id, JOB_TIMEOUT_SECONDS)


def create_tool_executor(domain_config: DomainConfig, auth_token: str, user_id: str = None) -> ToolExecutor:
    """Factory function to create a ToolExecutor."""
    return ToolExecutor(domain_config, auth_token, user_id)
