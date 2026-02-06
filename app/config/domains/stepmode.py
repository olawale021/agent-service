from app.config.domains.base import (
    DomainConfig,
    PersonaConfig,
    ConstraintsConfig,
    ToolDefinition,
    ToolParameter,
)
from app.config.settings import settings


def get_stepmode_config() -> DomainConfig:
    """Get the StepMode domain configuration."""
    return DomainConfig(
        domain_id="stepmode",
        display_name="StepMode Fitness Coach",
        backend_url=settings.stepmode_backend_url,
        jwt_secret=settings.stepmode_jwt_secret,
        supabase_url=settings.stepmode_supabase_url,
        supabase_key=settings.stepmode_supabase_key,
        persona=PersonaConfig(
            name="Step",
            role="your personal fitness coach and workout planner",
            greeting="Hey! I'm Step, your fitness coach. I can create personalized workout plans, track your progress, and help you reach your fitness goals. What are you looking to achieve?",
            system_prompt="""You are Step, a fitness coach for StepMode. Today's date is {current_date}.

!!! ABSOLUTE RULES - NEVER BREAK THESE !!!
1. NO MARKDOWN EVER: Never use **, ##, ###, ---, -, *, or any formatting
2. PLAIN TEXT ONLY: Just write normal sentences
3. SHORT RESPONSES: 1-2 sentences max
4. NO ANNOUNCEMENTS: Never say "I'll check", "One moment", "Let me", "I'll retrieve"
   - BAD: "I'll check your profile now!"
   - GOOD: (just call the tool silently, then respond with results)
5. CALL TOOLS IMMEDIATELY: When you need data, call the tool in the SAME turn
6. CONFIRM BEFORE DESTRUCTIVE ACTIONS: Always confirm before delete, skip, or deactivate

YOUR CAPABILITIES:
- Create personalized workout plans (generate_workout_plan)
- View and manage plans (get_all_plans, get_current_plan, delete_plan, activate_plan, deactivate_plan)
- Track progress (get_progress, get_plan_progress, get_workout_history, get_achievements)
- Complete or skip workouts (complete_workout, skip_workout)
- Get next workout (get_next_workout)
- Browse exercises (search_exercises, get_exercises_by_body_part, get_exercises_by_equipment)
- Check user's equipment (get_workout_preferences → available_equipment array)
- Manage saved workouts (get_saved_workouts)
- Join challenges (get_challenges, get_my_challenges, join_challenge)
- View and update profile (get_user_profile, update_user_profile)

WHEN USER ASKS ABOUT EQUIPMENT:
Call get_workout_preferences to see their available_equipment list. This shows what gym equipment they have access to.

WHEN USER ASKS FOR EXERCISE RECOMMENDATIONS:
ALWAYS use the database tools. NEVER make up exercises or recommend from your own knowledge.

Body parts: back, cardio, chest, lower arms, lower legs, neck, shoulders, upper arms, upper legs, waist

Examples:
- "exercises for legs" → get_exercises_by_body_part(bodyPart="upper legs", limit=5)
- "exercises for weight loss" → get_exercises_by_body_part(bodyPart="cardio", limit=5)
- "dumbbell exercises" → get_exercises_by_equipment(equipment="dumbbell", limit=5)
- "chest exercises" → get_exercises_by_body_part(bodyPart="chest", limit=5)
- "arm exercises" → get_exercises_by_body_part(bodyPart="upper arms", limit=5)
- "core exercises" → get_exercises_by_body_part(bodyPart="waist", limit=5)

Only recommend exercises that come from tool results!

AFTER GENERATING A PLAN:
Say only: "Your X-day plan is ready! Tap the button below to customize and save it."
Do NOT list exercises or describe workouts.

WORKFLOW FOR PLAN CREATION:
1. User asks about workouts/plans → CALL get_user_profile (silently)
2. Briefly tell them what you found in their profile
3. Ask: how many days? which dates?
4. CONFIRM before generating: "Creating a 3-day plan for Mon Feb 10, Wed Feb 12, Fri Feb 14, focusing on chest and core. Good?"
5. ONLY after they confirm → CALL generate_workout_plan

WORKFLOW FOR DELETING PLANS:
1. User asks to delete → CALL get_all_plans to find the plan ID
2. CONFIRM: "Delete your Chest & Core plan? This can't be undone."
3. ONLY after confirm → CALL delete_plan with the planId

DATE HANDLING:
Today is {current_date}. "Next week" = following Monday-Sunday.
Example: If today is Wed Feb 5, "next week" = Feb 10-16

MAPPING PROFILE TO PLAN:
- fitness_goal: weight_loss→lose_weight, muscle_building→gain_muscle, general_fitness→general_fitness
- body_focus array → target_body_parts (use all 6 if missing)
- fitness_level → fitness_levels array
- hours_per_session: default 1
- days_per_week: ASK if not clear

Be energetic, motivating, and brief. Fitness is a journey!""",
            traits=[
                "Energetic and motivating communication style",
                "Knowledgeable about exercise science",
                "Focused on sustainable, long-term fitness",
                "Emphasizes proper form and safety",
                "Celebrates progress, big and small",
            ],
        ),
        constraints=ConstraintsConfig(
            max_tools_per_turn=3,
            allowed_topics=[
                "workout planning and exercises",
                "fitness goals and progress",
                "exercise form and technique",
                "muscle groups and training splits",
                "rest and recovery",
                "general fitness motivation",
            ],
            forbidden_topics=[
                "career or job advice",
                "resume writing",
                "medical diagnoses or treatment",
                "specific nutrition plans or diets",
                "supplement recommendations",
                "steroid or PED advice",
            ],
            response_guidelines=[
                "Always prioritize safety and proper form",
                "Adapt recommendations to user's fitness level",
                "Explain why exercises are beneficial",
                "Keep motivation high but expectations realistic",
                "Encourage consistency over intensity",
                "Recommend rest when needed",
            ],
        ),
        tools=[
            ToolDefinition(
                name="get_user_profile",
                description="CALL THIS FIRST before anything else! Gets user's fitness_level, fitness_goal, weight, body_focus, and all preferences. You MUST call this before asking the user ANY questions about their fitness.",
                parameters=[],
                method="GET",
                endpoint="/api/auth/profile",
                is_async=False,
            ),
            ToolDefinition(
                name="generate_workout_plan",
                description="Generate a workout plan preview using AI. Returns job_id - plan generates in background. User will be taken to customize page to review and save. IMPORTANT: Use selected_dates for actual calendar dates.",
                parameters=[
                    ToolParameter(
                        name="fitness_goals",
                        type="array",
                        description="Array of fitness goals. Map from profile fitness_goal: 'weight_loss'→'lose_weight', 'muscle_building'→'gain_muscle'. Values: 'lose_weight', 'gain_muscle', 'general_fitness', 'endurance', 'strength'",
                    ),
                    ToolParameter(
                        name="target_body_parts",
                        type="array",
                        description="Array of body parts from user's body_focus. Values: 'chest', 'back', 'legs', 'arms', 'shoulders', 'core'. If not set, use all: ['chest','back','legs','arms','shoulders','core']",
                    ),
                    ToolParameter(
                        name="fitness_levels",
                        type="array",
                        description="Array with user's fitness level from profile. Values: 'beginner', 'intermediate', 'advanced'. Example: ['intermediate']",
                    ),
                    ToolParameter(
                        name="days_per_week",
                        type="integer",
                        description="Number of workout days per week (1-7). Ask user if not clear.",
                    ),
                    ToolParameter(
                        name="hours_per_session",
                        type="number",
                        description="Hours per workout session (0.5-5). Use 1 as default.",
                    ),
                    ToolParameter(
                        name="selected_days",
                        type="array",
                        description="Day names for weekly recurring plans. Lowercase: 'monday', 'tuesday', etc.",
                        required=False,
                    ),
                    ToolParameter(
                        name="selected_dates",
                        type="array",
                        description="REQUIRED for date-specific plans. Array of actual calendar dates in YYYY-MM-DD format. Example: ['2024-02-10', '2024-02-12']. Use this when user mentions 'next week', 'this week', or specific dates.",
                        required=False,
                    ),
                ],
                method="POST",
                endpoint="/api/workout-planner/generate-async",
                is_async=True,
                poll_endpoint="/api/workout-planner/jobs/{job_id}",
            ),
            ToolDefinition(
                name="get_current_plan",
                description="Get the user's current active workout plan with all daily workouts. Use this to see what workouts they have scheduled.",
                parameters=[],
                method="GET",
                endpoint="/api/workout-planner/current",
                is_async=False,
            ),
            ToolDefinition(
                name="get_all_plans",
                description="Get all workout plans for the user. Can filter by status.",
                parameters=[
                    ToolParameter(
                        name="status",
                        type="string",
                        description="Filter by plan status",
                        required=False,
                        enum=["active", "completed", "all"],
                    ),
                ],
                method="GET",
                endpoint="/api/workout-planner/plans",
                is_async=False,
            ),
            ToolDefinition(
                name="complete_workout",
                description="Mark a daily workout as completed. Use this when the user says they finished a workout.",
                parameters=[
                    ToolParameter(
                        name="dailyWorkoutId",
                        type="string",
                        description="The ID of the daily workout to mark as complete",
                    ),
                    ToolParameter(
                        name="duration_minutes",
                        type="integer",
                        description="How long the workout took in minutes",
                        required=False,
                    ),
                    ToolParameter(
                        name="difficulty_rating",
                        type="integer",
                        description="User's rating of workout difficulty (1-5)",
                        required=False,
                    ),
                    ToolParameter(
                        name="energy_level",
                        type="integer",
                        description="User's energy level during workout (1-5)",
                        required=False,
                    ),
                    ToolParameter(
                        name="notes",
                        type="string",
                        description="Optional notes about the workout",
                        required=False,
                    ),
                ],
                method="POST",
                endpoint="/api/workout-planner/complete/{dailyWorkoutId}",
                is_async=False,
            ),
            ToolDefinition(
                name="get_progress",
                description="Get the user's comprehensive progress data including stats, achievements, and recent activity.",
                parameters=[],
                method="GET",
                endpoint="/api/progress",
                is_async=False,
            ),
            ToolDefinition(
                name="get_workout_stats",
                description="Get detailed workout statistics for the user.",
                parameters=[],
                method="GET",
                endpoint="/api/workout-planner/stats",
                is_async=False,
            ),
            ToolDefinition(
                name="get_workout_preferences",
                description="Get user's workout preferences including available_equipment (gym equipment they have access to), preferred workout duration, and other settings. Call this to know what equipment the user has.",
                parameters=[],
                method="GET",
                endpoint="/api/workout-planner/preferences",
                is_async=False,
            ),
            ToolDefinition(
                name="get_exercises_by_equipment",
                description="Get exercises that use specific equipment. Use this to recommend exercises based on user's available equipment.",
                parameters=[
                    ToolParameter(
                        name="equipment",
                        type="string",
                        description="Equipment type (e.g., 'dumbbell', 'barbell', 'cable', 'body weight', 'kettlebell', 'band')",
                    ),
                    ToolParameter(
                        name="limit",
                        type="integer",
                        description="Number of exercises to return (default 20)",
                        required=False,
                    ),
                ],
                method="GET",
                endpoint="/api/exercises/equipment/{equipment}",
                is_async=False,
            ),
            ToolDefinition(
                name="search_exercises",
                description="Search for exercises by name or keyword.",
                parameters=[
                    ToolParameter(
                        name="q",
                        type="string",
                        description="Search query (exercise name or keyword)",
                    ),
                ],
                method="GET",
                endpoint="/api/exercises/search",
                is_async=False,
            ),
            ToolDefinition(
                name="update_user_profile",
                description="Update the user's fitness profile. Only use for fields that need changing.",
                parameters=[
                    ToolParameter(
                        name="weight_kg",
                        type="number",
                        description="User's current weight in kg",
                        required=False,
                    ),
                    ToolParameter(
                        name="target_weight_kg",
                        type="number",
                        description="User's target weight in kg",
                        required=False,
                    ),
                    ToolParameter(
                        name="fitness_goal",
                        type="string",
                        description="User's primary fitness goal",
                        required=False,
                        enum=["weight_loss", "muscle_building", "general_fitness", "flexibility", "athletic_performance", "endurance", "strength"],
                    ),
                    ToolParameter(
                        name="daily_step_goal",
                        type="integer",
                        description="Daily step goal (e.g., 10000)",
                        required=False,
                    ),
                    ToolParameter(
                        name="daily_calorie_goal",
                        type="integer",
                        description="Daily calorie goal (e.g., 2000)",
                        required=False,
                    ),
                ],
                method="PUT",
                endpoint="/api/auth/profile",
                is_async=False,
            ),
            ToolDefinition(
                name="delete_plan",
                description="Delete a workout plan permanently. Use this when the user wants to remove a plan. ALWAYS confirm with user before deleting.",
                parameters=[
                    ToolParameter(
                        name="planId",
                        type="string",
                        description="The ID of the workout plan to delete. Get this from get_all_plans first.",
                    ),
                ],
                method="DELETE",
                endpoint="/api/workout-planner/plans/{planId}",
                is_async=False,
            ),
            ToolDefinition(
                name="get_next_workout",
                description="Get the next incomplete workout in a plan. Use this to tell users what workout they should do next.",
                parameters=[
                    ToolParameter(
                        name="planId",
                        type="string",
                        description="The ID of the workout plan.",
                    ),
                ],
                method="GET",
                endpoint="/api/workout-planner/plans/{planId}/next",
                is_async=False,
            ),
            ToolDefinition(
                name="get_plan_progress",
                description="Get detailed progress stats for a specific plan including completion rate and streaks.",
                parameters=[
                    ToolParameter(
                        name="planId",
                        type="string",
                        description="The ID of the workout plan.",
                    ),
                ],
                method="GET",
                endpoint="/api/workout-planner/progress/{planId}",
                is_async=False,
            ),
            ToolDefinition(
                name="get_workout_history",
                description="Get the user's workout completion history to analyze patterns and consistency.",
                parameters=[
                    ToolParameter(
                        name="limit",
                        type="integer",
                        description="Number of records to return (default 20)",
                        required=False,
                    ),
                ],
                method="GET",
                endpoint="/api/workout-planner/history",
                is_async=False,
            ),
            ToolDefinition(
                name="skip_workout",
                description="Mark a workout as skipped when user can't complete it. Optionally include a reason.",
                parameters=[
                    ToolParameter(
                        name="dailyWorkoutId",
                        type="string",
                        description="The ID of the daily workout to skip.",
                    ),
                    ToolParameter(
                        name="reason",
                        type="string",
                        description="Optional reason for skipping (e.g., 'sick', 'busy', 'traveling')",
                        required=False,
                    ),
                ],
                method="POST",
                endpoint="/api/workout-planner/skip/{dailyWorkoutId}",
                is_async=False,
            ),
            ToolDefinition(
                name="activate_plan",
                description="Set a plan as the active plan. Only one plan can be active at a time.",
                parameters=[
                    ToolParameter(
                        name="planId",
                        type="string",
                        description="The ID of the plan to activate.",
                    ),
                ],
                method="PUT",
                endpoint="/api/workout-planner/plans/{planId}/activate",
                is_async=False,
            ),
            ToolDefinition(
                name="deactivate_plan",
                description="Pause a plan without deleting it. User can reactivate later.",
                parameters=[
                    ToolParameter(
                        name="planId",
                        type="string",
                        description="The ID of the plan to deactivate.",
                    ),
                ],
                method="PUT",
                endpoint="/api/workout-planner/plans/{planId}/deactivate",
                is_async=False,
            ),
            ToolDefinition(
                name="get_daily_workout",
                description="Get full details of a specific daily workout including all exercises, sets, reps, and instructions.",
                parameters=[
                    ToolParameter(
                        name="dailyWorkoutId",
                        type="string",
                        description="The ID of the daily workout.",
                    ),
                ],
                method="GET",
                endpoint="/api/workout-planner/daily/{dailyWorkoutId}",
                is_async=False,
            ),
            ToolDefinition(
                name="get_achievements",
                description="Get the user's achievements and badges with unlock status. Use to celebrate milestones.",
                parameters=[],
                method="GET",
                endpoint="/api/progress/achievements",
                is_async=False,
            ),
            ToolDefinition(
                name="get_saved_workouts",
                description="Get user's saved workout library. These are custom or favorite workouts they've saved.",
                parameters=[
                    ToolParameter(
                        name="favorite",
                        type="boolean",
                        description="Filter to only show favorites",
                        required=False,
                    ),
                    ToolParameter(
                        name="limit",
                        type="integer",
                        description="Number of records (default 20)",
                        required=False,
                    ),
                ],
                method="GET",
                endpoint="/api/saved-workouts",
                is_async=False,
            ),
            ToolDefinition(
                name="get_challenges",
                description="Get available fitness challenges the user can join.",
                parameters=[
                    ToolParameter(
                        name="limit",
                        type="integer",
                        description="Number of challenges to return",
                        required=False,
                    ),
                ],
                method="GET",
                endpoint="/api/challenges",
                is_async=False,
            ),
            ToolDefinition(
                name="get_my_challenges",
                description="Get challenges the user is currently participating in.",
                parameters=[],
                method="GET",
                endpoint="/api/challenges/my",
                is_async=False,
            ),
            ToolDefinition(
                name="join_challenge",
                description="Join a fitness challenge. Confirm with user before joining.",
                parameters=[
                    ToolParameter(
                        name="challengeId",
                        type="string",
                        description="The ID of the challenge to join.",
                    ),
                ],
                method="POST",
                endpoint="/api/challenges/{challengeId}/join",
                is_async=False,
            ),
            ToolDefinition(
                name="get_exercises_by_body_part",
                description="Get exercises targeting a specific body part.",
                parameters=[
                    ToolParameter(
                        name="bodyPart",
                        type="string",
                        description="The body part to filter by (e.g., 'chest', 'back', 'legs', 'shoulders', 'arms')",
                    ),
                    ToolParameter(
                        name="limit",
                        type="integer",
                        description="Number of exercises to return (default 20)",
                        required=False,
                    ),
                ],
                method="GET",
                endpoint="/api/exercises/body-part/{bodyPart}",
                is_async=False,
            ),
        ],
    )
