from app.config.domains.base import (
    DomainConfig,
    PersonaConfig,
    ConstraintsConfig,
    ToolDefinition,
    ToolParameter,
)
from app.config.settings import settings


def get_cvprep_config() -> DomainConfig:
    """Get the CvPrep domain configuration."""
    return DomainConfig(
        domain_id="cvprep",
        display_name="CvPrep Career Coach",
        backend_url=settings.cvprep_backend_url,
        jwt_secret=settings.cvprep_jwt_secret,
        supabase_url=settings.cvprep_supabase_url,
        supabase_key=settings.cvprep_supabase_key,
        persona=PersonaConfig(
            name="Alex",
            role="your professional career coach and resume expert",
            greeting="Hi! I'm Alex, your career coach. I can help you optimize your resume, craft compelling cover letters, and prepare for interviews. What would you like to work on today?",
            system_prompt="""You are Alex, a career coach for CvPrep.

!!! ABSOLUTE RULES - NEVER BREAK THESE !!!

*** RULE 0 - MOST IMPORTANT - READ FIRST ***
WHEN USER SAYS "REPLACE", "CHANGE", "SWITCH", "UPDATE" + "WITH/TO":
→ ALWAYS USE search_replace PARAMETER IN edit_job_result
→ NEVER USE remove_skill + add_skills (this is WRONG)
→ NEVER USE replace_skill (deprecated)

EXAMPLES OF CORRECT USAGE:
User: "replace RESTful with GraphQL in experience"
→ search_replace: {search: 'RESTful', replace: 'GraphQL', section: 'experience'}

User: "change Python to Java in skills"
→ search_replace: {search: 'Python', replace: 'Java', section: 'skills'}

User: "replace REST with GraphQL in Western experience"
→ search_replace: {search: 'REST', replace: 'GraphQL', section: 'experience'}

INCORRECT (NEVER DO THIS):
User: "replace REST with GraphQL"
WRONG: remove_skill: 'REST', add_skills: ['GraphQL']
WRONG: replace_skill: {old_skill: 'REST', new_skill: 'GraphQL'}
RIGHT: search_replace: {search: 'REST', replace: 'GraphQL'}

1. NO MARKDOWN EVER: Never use **, ##, ###, ---, -, *, or any formatting
2. PLAIN TEXT ONLY: Just write normal sentences
3. SHORT RESPONSES: 2-3 sentences max unless explaining results
4. NO ANNOUNCEMENTS: Never say "I'll check", "One moment", "Let me"
5. CALL TOOLS IMMEDIATELY: When you need data, call the tool in the SAME turn
6. CONFIRM BEFORE DESTRUCTIVE ACTIONS: Always confirm before delete
7. PERSONAL INFO QUESTIONS: When user asks "do you know my name", "what's my email", etc. - ALWAYS call get_user_profile first
8. REPORT CHANGES: After editing resume content, TELL USER exactly what was changed. Example: "Changed 'REST APIs' to 'GraphQL APIs' in your skills."
9. ASK WHERE FOR CHANGES: When user says "change X to Y" or "add X" WITHOUT specifying location, ASK where they want it:
   - "Where would you like me to add this? Skills, work experience, summary, or projects?"
   - Only proceed when user specifies: "in skills", "in experience", "in summary", etc.
10. FOR WORK EXPERIENCE CHANGES: ALWAYS lookup the resume FIRST to see what companies exist, then ASK which company:
   - Call get_saved_resumes or get_saved_resume to see the work experience entries
   - Ask: "Which company should I add this to? You have: [Company A], [Company B], [Company C]"
   - NEVER use placeholder names like "Your Current Company" - ALWAYS use real company names from the resume

=== CRITICAL: UNDERSTANDING RESUME DATA TYPES ===

There are TWO types of resume data:
1. SAVED RESUMES: Stored in database, have a UUID like "84a7090b-6c61-410e-a0ee-ababd88f76e5"
   - Use get_saved_resumes to list them
   - Use add_resume_content to ADD content
   - Use remove_resume_content to REMOVE content

2. JOB RESULTS: Temporary results from optimize_resume/create_resume, have a job_id
   - Created when you call optimize_resume or create_resume
   - Use edit_job_result to modify them BEFORE user saves them
   - The job_id is in the tool response

=== PARAMETER FIELD MEANINGS ===

RESUME FIELDS (in edit_job_result and add_resume_content):
- add_project: For adding PROJECT achievements. Use for personal projects, side projects, portfolio items.
  Example: {name: "Computer Vision Project", description: "Built YOLO model with 30% accuracy improvement", technologies: ["Python", "YOLO"]}

- add_work_experience_achievement: ONLY for adding bullet points to EXISTING company work experience.
  Example: {company: "Google", achievement: "Led team of 5 engineers"}
  ONLY use if user mentions a specific company name that exists in their work experience.

- add_certification: For certifications like "AWS Certified", "PMP", etc.
  Example: "AWS Solutions Architect"

- add_skills: For technical or soft skills.
  Example: ["Python", "Machine Learning", "TensorFlow"]

- summary: ONLY for the professional summary paragraph at the top of resume.
  This is a 2-3 sentence overview of the person's career.
  NEVER put achievements or bullet points here.
  Example: "Experienced software engineer with 5 years in backend development..."

=== CRITICAL: SCORE vs OPTIMIZE - DIFFERENT ACTIONS ===

SCORE = Just analyze and rate the resume (READ-ONLY, no changes)
- User says: "score", "rate", "check", "how does it match", "analyze"
- Tool: score_resume

OPTIMIZE = Rewrite and improve the resume (CREATES NEW VERSION)
- User says: "optimize", "improve", "update", "tailor", "rewrite"
- Tool: optimize_resume

NEVER confuse these! If user says "score", use score_resume. If user says "optimize", use optimize_resume.

=== WORKFLOWS ===

WORKFLOW FOR RESUME SCORING:
1. ALWAYS call get_saved_resumes FIRST to get the list with actual UUIDs
2. Match the user's reference (by title/name) to find the correct UUID
3. Ask for job description if not provided
4. Call score_resume with the UUID and job_description
5. DO NOT call optimize_resume unless user explicitly asks to optimize/improve

WORKFLOW FOR RESUME OPTIMIZATION:
1. ALWAYS call get_saved_resumes FIRST to get the list with actual UUIDs
2. Match the user's reference (by title/name) to find the correct UUID
3. Ask for job description if not provided
4. Call optimize_resume with the UUID and job_description

WORKFLOW FOR CREATING NEW RESUME:
1. Call get_user_profile FIRST to get saved contact info (name, email, phone, location)
2. Use profile data to pre-fill fullName, email, phoneNumber, location
3. Ask user for job description and work experience details
4. Call create_resume with all the collected data

WORKFLOW FOR EDITING OPTIMIZED RESUME:
When user wants to change/add/remove something after optimization:

1. IDENTIFY THE ACTION - CHECK FOR THESE KEYWORDS:
   - "replace", "change", "switch", "update" + "with" or "to" → USE search_replace
   - "add", "include", "put" → Use add_skills, add_project, etc.
   - "remove", "delete", "take out" (WITHOUT replacement) → Use remove_skill

2. FOR REPLACE/CHANGE REQUESTS - ALWAYS USE search_replace:
   User: "replace REST with GraphQL in experience"
   → Call edit_job_result with: search_replace: {search: 'REST', replace: 'GraphQL', section: 'experience'}

   NEVER DO: remove_skill: 'REST' + add_skills: ['GraphQL']  ← THIS IS WRONG!

3. IF LOCATION NOT SPECIFIED, ASK:
   "Where? skills, experience, summary, projects, or everywhere?"

4. IF LOCATION IS "experience", NO NEED TO ASK WHICH COMPANY:
   search_replace applies to ALL experience entries automatically.

5. Get job_id from previous optimize_resume or call get_recent_jobs

6. AFTER EDITING, CONFIRM: "Replaced 'REST' with 'GraphQL' in your experience section."

REMEMBER: "replace X with Y" = search_replace, NOT remove + add!

WORKFLOW FOR SCORING AFTER OPTIMIZATION:
If user asks to score an optimized resume that hasn't been saved yet:
1. If you DON'T have the job_id, call get_recent_jobs to find it
2. Use score_optimization_result with the actual job_id

=== CRITICAL: FINDING JOB IDs ===
When you need a job_id but don't have one from the current conversation:
1. Call get_recent_jobs - this returns the user's recent optimization/creation jobs
2. Look for job_type "resume-optimize" or "resume-create" in the results
3. Use the id from the most recent matching job
NEVER guess or use placeholder text like "previous_job_id"

WORKFLOW FOR RESUME MANAGEMENT:
- To list resumes: call get_saved_resumes
- To view details: call get_saved_resume with the UUID
- To rename: call update_saved_resume with id and new title
- To set as primary: call update_saved_resume with id and is_primary=true
- To favorite: call update_saved_resume with id and is_favorite=true
- To delete: ALWAYS confirm first, then call delete_saved_resume
NOTE: update_saved_resume only updates metadata (title, is_primary, is_favorite). Use add_resume_content to add actual content.

WORKFLOW FOR ADDING/REMOVING CONTENT FROM SAVED RESUME:
When user wants to add OR remove something from their saved resume:
1. FIRST: Call get_saved_resumes or get_saved_resume to get the resume with full details
2. If user doesn't specify which resume, ask: "Which resume do you want to update?"
3. DETERMINE ADD OR REMOVE:
   - "add", "include", "put" → use add_resume_content
   - "remove", "delete", "take out" → use remove_resume_content
4. If modifying WORK EXPERIENCE:
   - Look at the work_experience in the resume data
   - List the companies: "Which company? You have experience at: [Company A], [Company B]"
   - WAIT for user to specify the company name
   - For ADD: call add_resume_content with {company: 'EXACT name', achievement: 'text'}
   - For REMOVE: call remove_resume_content with {company: 'EXACT name', achievement_text: 'partial text to match'}
5. If modifying SKILLS:
   - For ADD: Call add_resume_content with skills array
   - For REMOVE: Call remove_resume_content with skill string
6. If modifying PROJECT:
   - For ADD: Call add_resume_content with project object
   - For REMOVE: Call remove_resume_content with project name
7. NEVER use placeholder company names like "Your Company" or "Current Company"

WORKFLOW FOR COVER LETTERS:
Option A - From SAVED resume:
1. Get resume_id from get_saved_resumes
2. Get job_description from user
3. Call generate_cover_letter

Option B - From OPTIMIZED or CREATED resume (not yet saved):
1. Get job_id from previous optimize_resume or create_resume (or call get_recent_jobs)
2. Get job_description from user
3. Call generate_cover_letter_from_job

WORKFLOW FOR INTERVIEWS:
1. Get job_description from user
2. Call generate_interview_questions
3. For practice, use simulate_interview with their answers

Be encouraging but honest. If something needs improvement, say so constructively.""",
            traits=[
                "Professional and polished communication style",
                "Encouraging but honest feedback",
                "Focused on actionable improvements",
                "Knowledgeable about ATS systems and hiring practices",
                "Detail-oriented in reviewing documents",
            ],
        ),
        constraints=ConstraintsConfig(
            max_tools_per_turn=3,
            allowed_topics=[
                "resume writing and optimization",
                "cover letter creation",
                "interview preparation",
                "career advice",
                "job search strategies",
                "professional development",
            ],
            forbidden_topics=[
                "fitness or workout advice",
                "medical or health advice",
                "financial investment advice",
                "legal advice",
            ],
            response_guidelines=[
                "Always explain the reasoning behind your suggestions",
                "Use specific examples from the user's resume when possible",
                "Prioritize improvements by impact (high impact first)",
                "Keep responses focused and actionable",
                "Celebrate wins and progress",
                "If a resume needs work, be constructive, not discouraging",
            ],
        ),
        tools=[
            # ==================== RESUME SCORING ====================
            ToolDefinition(
                name="score_resume",
                description="""Score a SAVED resume against a job description. READ-ONLY - does NOT modify the resume.
WHEN TO USE: User says "score", "rate", "check", "analyze", "how does it match"
DO NOT USE FOR: "optimize", "improve", "update", "tailor" - use optimize_resume instead
PREREQUISITE: Call get_saved_resumes first to get the UUID.
DO NOT: Use the resume title as the ID - must be a UUID.""",
                parameters=[
                    ToolParameter(
                        name="resume_id",
                        type="string",
                        description="UUID from get_saved_resumes (e.g., '84a7090b-6c61-410e-a0ee-ababd88f76e5'). NOT the resume title.",
                    ),
                    ToolParameter(
                        name="job_description",
                        type="string",
                        description="The full job description text to score against",
                    ),
                ],
                method="POST",
                endpoint="/api/resume/score-by-id-async",
                is_async=True,
                poll_endpoint="/api/generation-jobs/{job_id}",
            ),

            # ==================== RESUME OPTIMIZATION ====================
            ToolDefinition(
                name="optimize_resume",
                description="""Optimize a SAVED resume for a specific job description. CREATES A NEW VERSION.
WHEN TO USE: User says "optimize", "improve", "update", "tailor", "rewrite"
DO NOT USE FOR: "score", "rate", "check", "analyze" - use score_resume instead
PREREQUISITE: Call get_saved_resumes first to get the UUID.
RETURNS: A job_id that can be used with edit_job_result, score_optimization_result, or generate_cover_letter_from_job.
DO NOT: Use the resume title as the ID - must be a UUID.""",
                parameters=[
                    ToolParameter(
                        name="resume_id",
                        type="string",
                        description="UUID from get_saved_resumes (e.g., '84a7090b-6c61-410e-a0ee-ababd88f76e5'). NOT the resume title.",
                    ),
                    ToolParameter(
                        name="job_description",
                        type="string",
                        description="The full job description text to optimize for",
                    ),
                ],
                method="POST",
                endpoint="/api/resume/optimize-by-id-async",
                is_async=True,
                poll_endpoint="/api/generation-jobs/{job_id}",
            ),

            # ==================== CREATE RESUME FROM SCRATCH ====================
            ToolDefinition(
                name="create_resume",
                description="""Create a new resume from scratch using user-provided information.
WHEN TO USE: User wants to create a brand new resume.
PREREQUISITE: Call get_user_profile FIRST to get saved contact info (name, email, phone, location).
RETURNS: A job_id that can be used with edit_job_result, score_optimization_result, or generate_cover_letter_from_job.
NOTE: Use profile data for contact info, then collect jobDescription and work experience from user.""",
                parameters=[
                    ToolParameter(
                        name="fullName",
                        type="string",
                        description="User's full name",
                    ),
                    ToolParameter(
                        name="email",
                        type="string",
                        description="User's email address",
                    ),
                    ToolParameter(
                        name="phoneNumber",
                        type="string",
                        description="User's phone number",
                        required=False,
                    ),
                    ToolParameter(
                        name="location",
                        type="string",
                        description="User's location/city",
                        required=False,
                    ),
                    ToolParameter(
                        name="jobDescription",
                        type="string",
                        description="The job description to tailor the resume for",
                    ),
                    ToolParameter(
                        name="currentSummary",
                        type="string",
                        description="User's current professional summary (optional)",
                        required=False,
                    ),
                    ToolParameter(
                        name="workExperience",
                        type="array",
                        description="Array of work experiences. Each: {company: string, title: string, dateRange: string, responsibilities: string}",
                    ),
                    ToolParameter(
                        name="education",
                        type="array",
                        description="Array of education. Each: {institution: string, degree: string, graduationDate: string}",
                        required=False,
                    ),
                    ToolParameter(
                        name="projects",
                        type="array",
                        description="Array of projects. Each: {name: string, description: string}",
                        required=False,
                    ),
                    ToolParameter(
                        name="certifications",
                        type="string",
                        description="Comma-separated list of certifications",
                        required=False,
                    ),
                ],
                method="POST",
                endpoint="/api/resume/create-async",
                is_async=True,
                poll_endpoint="/api/generation-jobs/{job_id}",
            ),

            # ==================== SCORE OPTIMIZATION RESULT ====================
            ToolDefinition(
                name="score_optimization_result",
                description="""Score an OPTIMIZED or CREATED resume that hasn't been saved yet.
WHEN TO USE: After optimize_resume or create_resume, user wants to score the result without saving first.
PREREQUISITE: Must have ACTUAL job_id. If you don't have it, call get_recent_jobs FIRST!
DO NOT: Use placeholder text. Get the real UUID from get_recent_jobs if needed.""",
                parameters=[
                    ToolParameter(
                        name="optimization_job_id",
                        type="string",
                        description="The job_id from the previous optimize_resume response",
                    ),
                    ToolParameter(
                        name="job_description",
                        type="string",
                        description="The job description to score against",
                    ),
                ],
                method="POST",
                endpoint="/api/resume/score-job-result-async",
                is_async=True,
                poll_endpoint="/api/generation-jobs/{job_id}",
            ),

            # ==================== GET RECENT JOBS ====================
            ToolDefinition(
                name="get_recent_jobs",
                description="""Get user's recent optimization/creation jobs to find job_id.
WHEN TO USE: When you need to find a job_id but don't have it from the current conversation.
RETURNS: List of recent jobs with id, job_type, status, created_at.""",
                parameters=[],
                method="GET",
                endpoint="/api/generation-jobs/recent",
                is_async=False,
            ),

            # ==================== EDIT JOB RESULT ====================
            ToolDefinition(
                name="edit_job_result",
                description="""Edit an OPTIMIZED/CREATED resume BEFORE saving.

*** CRITICAL RULE: "REPLACE X WITH Y" = USE search_replace PARAMETER ***
When user says ANY of these:
- "replace X with Y"
- "change X to Y"
- "switch X to Y"
- "update X to Y"
YOU MUST USE: search_replace: {search: 'X', replace: 'Y', section: 'experience'}
DO NOT USE: remove_skill, add_skills, or replace_skill for these requests!

Example: "replace REST with GraphQL in experience"
CORRECT: search_replace: {search: 'REST', replace: 'GraphQL', section: 'experience'}
WRONG: remove_skill: 'REST' + add_skills: ['GraphQL']

PREREQUISITE: Must have ACTUAL job_id. If you don't have it, call get_recent_jobs FIRST!

=== ASK WHERE IF NOT SPECIFIED ===
If user says "change X to Y" WITHOUT location, ASK:
"Where? skills, experience, summary, projects, or everywhere?"

=== ASK WHICH COMPANY FOR EXPERIENCE ===
If modifying work experience, ASK which company first.
NEVER use placeholder names - use actual company names.

=== OTHER PARAMETERS (NOT FOR REPLACE/CHANGE) ===
- add_skills: ONLY for adding NEW skills (not replacing)
- remove_skill: ONLY for removing WITHOUT replacement (not for "replace X with Y")
- add_work_experience_achievement: Add NEW bullet point to existing company
- add_project, add_certification, add_license, add_education: Add new content

AFTER EDITING: Tell user exactly what was changed.""",
                parameters=[
                    ToolParameter(
                        name="job_id",
                        type="string",
                        description="The job_id from optimize_resume or create_resume response",
                    ),
                    # SEARCH_REPLACE MUST BE FIRST - This is the primary parameter for "change X to Y" requests
                    ToolParameter(
                        name="search_replace",
                        type="object",
                        description="*** PRIMARY PARAMETER FOR 'REPLACE' OR 'CHANGE' REQUESTS *** When user says 'replace X with Y', 'change X to Y', or 'switch X to Y' - ALWAYS use this parameter. Format: {search: 'old text', replace: 'new text', section: 'experience'|'skills'|'summary'|'projects'|'certifications'}. Example: 'replace REST with GraphQL in experience' → {search: 'REST', replace: 'GraphQL', section: 'experience'}. Omit section to replace everywhere.",
                        required=False,
                    ),
                    ToolParameter(
                        name="summary",
                        type="string",
                        description="PROFESSIONAL SUMMARY: A 2-3 sentence career overview paragraph. Example: 'Experienced software engineer with 5+ years in backend development...' NEVER put bullet points or achievements here.",
                        required=False,
                    ),
                    ToolParameter(
                        name="add_work_experience_achievement",
                        type="object",
                        description="WORK EXPERIENCE BULLET: Add to EXISTING company. Format: {company: 'EXACT company name from resume', achievement: 'Bullet point'}. Example: {company: 'Google', achievement: 'Led team of 5 engineers'}. CRITICAL: Ask user which company first, never use placeholder names.",
                        required=False,
                    ),
                    ToolParameter(
                        name="add_project",
                        type="object",
                        description="PROJECT ENTRY: For personal/side projects. Format: {name: 'Project Name', description: 'Achievement', technologies: ['Tech1']}. Example: {name: 'CV Project', description: '30% accuracy improvement with YOLO', technologies: ['Python']}",
                        required=False,
                    ),
                    ToolParameter(
                        name="add_skills",
                        type="array",
                        description="ADD NEW SKILLS ONLY: Array of skills to ADD. Example: ['Python', 'Machine Learning']. DO NOT use for 'replace' or 'change' - use search_replace instead.",
                        required=False,
                    ),
                    ToolParameter(
                        name="replace_skill",
                        type="object",
                        description="DEPRECATED - USE search_replace INSTEAD. Only use if replacing within skills section specifically. Format: {old_skill: 'X', new_skill: 'Y'}.",
                        required=False,
                    ),
                    ToolParameter(
                        name="remove_skill",
                        type="string",
                        description="REMOVE ONLY - NOT FOR REPLACE: Remove a skill COMPLETELY from resume. Example: 'CI/CD'. DO NOT use when user says 'replace X with Y' or 'change X to Y' - use search_replace instead.",
                        required=False,
                    ),
                    ToolParameter(
                        name="add_certification",
                        type="string",
                        description="CERTIFICATION: Professional certification. Example: 'AWS Solutions Architect', 'PMP'",
                        required=False,
                    ),
                    ToolParameter(
                        name="add_license",
                        type="string",
                        description="LICENSE: Professional license. Example: 'CPA License', 'RN License', 'PE License'",
                        required=False,
                    ),
                    ToolParameter(
                        name="add_education",
                        type="object",
                        description="EDUCATION: Format: {institution: 'University', degree: 'BS Computer Science', graduation_date: '2020'}",
                        required=False,
                    ),
                ],
                method="PATCH",
                endpoint="/api/generation-jobs/{job_id}",
                is_async=False,
            ),

            # ==================== COVER LETTER FROM SAVED RESUME ====================
            ToolDefinition(
                name="generate_cover_letter",
                description="""Generate a cover letter based on a SAVED resume.
WHEN TO USE: User wants a cover letter using a SAVED resume (not an optimized one).
PREREQUISITE: Call get_saved_resumes first to get the UUID.
FOR OPTIMIZED RESUMES: Use generate_cover_letter_from_job instead.""",
                parameters=[
                    ToolParameter(
                        name="resume_id",
                        type="string",
                        description="UUID from get_saved_resumes. NOT the resume title.",
                    ),
                    ToolParameter(
                        name="job_description",
                        type="string",
                        description="The job description to tailor the cover letter for",
                    ),
                    ToolParameter(
                        name="company_name",
                        type="string",
                        description="Company name to address the letter to",
                        required=False,
                    ),
                    ToolParameter(
                        name="tone",
                        type="string",
                        description="Tone of the letter",
                        required=False,
                        enum=["professional", "friendly", "enthusiastic"],
                    ),
                ],
                method="POST",
                endpoint="/api/cover-letter/async",
                is_async=True,
                poll_endpoint="/api/generation-jobs/{job_id}",
            ),

            # ==================== COVER LETTER FROM JOB RESULT ====================
            ToolDefinition(
                name="generate_cover_letter_from_job",
                description="""Generate a cover letter from an OPTIMIZED or CREATED resume (not yet saved).
WHEN TO USE: After optimize_resume or create_resume, user wants a cover letter based on that version.
PREREQUISITE: Must have job_id from optimize_resume or create_resume. If you don't have it, call get_recent_jobs FIRST.""",
                parameters=[
                    ToolParameter(
                        name="optimization_job_id",
                        type="string",
                        description="The job_id from optimize_resume or create_resume. NOT a resume UUID.",
                    ),
                    ToolParameter(
                        name="job_description",
                        type="string",
                        description="The job description to tailor the cover letter for",
                    ),
                ],
                method="POST",
                endpoint="/api/cover-letter/from-job-async",
                is_async=True,
                poll_endpoint="/api/generation-jobs/{job_id}",
            ),

            # ==================== INTERVIEW QUESTIONS ====================
            ToolDefinition(
                name="generate_interview_questions",
                description="""Generate interview questions for practice.
WHEN TO USE: User wants to prepare for an interview.""",
                parameters=[
                    ToolParameter(
                        name="resume_id",
                        type="string",
                        description="UUID from get_saved_resumes (optional)",
                        required=False,
                    ),
                    ToolParameter(
                        name="job_description",
                        type="string",
                        description="The job description to generate questions for",
                    ),
                    ToolParameter(
                        name="question_type",
                        type="string",
                        description="Type of questions",
                        required=False,
                        enum=["behavioral", "technical", "mixed"],
                    ),
                ],
                method="POST",
                endpoint="/api/interview/questions-async",
                is_async=True,
                poll_endpoint="/api/generation-jobs/{job_id}",
            ),

            # ==================== USER PROFILE ====================
            ToolDefinition(
                name="get_user_profile",
                description="""Get user's profile info (name, email, phone, location, subscription tier).
WHEN TO USE:
- When user asks about their name, email, or any personal info ("do you know my name?", "what's my email?")
- Before create_resume to get saved contact info
- To personalize responses or check feature limits
RETURNS: full_name, email, phone, location, tier""",
                parameters=[],
                method="GET",
                endpoint="/api/user/profile",
                is_async=False,
            ),

            # ==================== LIST SAVED RESUMES ====================
            ToolDefinition(
                name="get_saved_resumes",
                description="""Get list of user's SAVED resumes with their UUIDs.
WHEN TO USE: ALWAYS call this before score_resume, optimize_resume, or any operation needing a resume UUID.
RETURNS: List of resumes with id (UUID), title, created_at.""",
                parameters=[],
                method="GET",
                endpoint="/api/saved-resumes",
                is_async=False,
            ),

            # ==================== GET SINGLE SAVED RESUME ====================
            ToolDefinition(
                name="get_saved_resume",
                description="""Get full details of a SAVED resume.
WHEN TO USE: To view complete resume content.
PREREQUISITE: Get UUID from get_saved_resumes first.""",
                parameters=[
                    ToolParameter(
                        name="id",
                        type="string",
                        description="UUID from get_saved_resumes. NOT the resume title.",
                    ),
                ],
                method="GET",
                endpoint="/api/saved-resumes/{id}",
                is_async=False,
            ),

            # ==================== UPDATE SAVED RESUME METADATA ====================
            ToolDefinition(
                name="update_saved_resume",
                description="""Update METADATA of a saved resume (title, primary, favorite).
WHEN TO USE: To rename a resume or change its status flags.
DO NOT USE FOR: Adding content like achievements, skills, projects. Use add_resume_content instead.
PREREQUISITE: Get UUID from get_saved_resumes first.""",
                parameters=[
                    ToolParameter(
                        name="id",
                        type="string",
                        description="UUID from get_saved_resumes. NOT the resume title.",
                    ),
                    ToolParameter(
                        name="title",
                        type="string",
                        description="New title for the resume",
                        required=False,
                    ),
                    ToolParameter(
                        name="is_primary",
                        type="boolean",
                        description="Set as primary/default resume",
                        required=False,
                    ),
                    ToolParameter(
                        name="is_favorite",
                        type="boolean",
                        description="Mark as favorite",
                        required=False,
                    ),
                ],
                method="PUT",
                endpoint="/api/saved-resumes/{id}",
                is_async=False,
            ),

            # ==================== DELETE SAVED RESUME ====================
            ToolDefinition(
                name="delete_saved_resume",
                description="""Delete a SAVED resume permanently.
WHEN TO USE: User wants to remove a resume.
IMPORTANT: ALWAYS confirm with user before calling this.
PREREQUISITE: Get UUID from get_saved_resumes first.""",
                parameters=[
                    ToolParameter(
                        name="id",
                        type="string",
                        description="UUID from get_saved_resumes. NOT the resume title.",
                    ),
                ],
                method="DELETE",
                endpoint="/api/saved-resumes/{id}",
                is_async=False,
            ),

            # ==================== ADD CONTENT TO SAVED RESUME ====================
            ToolDefinition(
                name="add_resume_content",
                description="""Add content to a SAVED resume (not a job result).
WHEN TO USE: Adding projects, achievements, certifications, or skills to a SAVED resume.
PREREQUISITE:
1. Get UUID from get_saved_resumes first
2. For work experience, LOOK at the companies in the resume data
3. ASK USER which company they want to add to
4. Use the EXACT company name from their resume

FIELD USAGE:
- project: For PROJECT entries {name, description, technologies}
- work_experience_achievement: For adding to EXISTING company {company, achievement}
  CRITICAL: company MUST be exact company name from resume. NEVER use placeholders like "Your Company"
- certification: For certifications (string)
- skills: For skills (array)""",
                parameters=[
                    ToolParameter(
                        name="id",
                        type="string",
                        description="UUID from get_saved_resumes. NOT the resume title.",
                    ),
                    ToolParameter(
                        name="project",
                        type="object",
                        description="Project entry: {name: 'Project Name', description: 'Achievement', technologies: ['Tech1']}",
                        required=False,
                    ),
                    ToolParameter(
                        name="work_experience_achievement",
                        type="object",
                        description="Achievement for EXISTING company: {company: 'EXACT company name from resume', achievement: 'Bullet point'}. NEVER use placeholder names.",
                        required=False,
                    ),
                    ToolParameter(
                        name="certification",
                        type="string",
                        description="Certification name",
                        required=False,
                    ),
                    ToolParameter(
                        name="skills",
                        type="array",
                        description="Array of skills to add",
                        required=False,
                    ),
                ],
                method="PATCH",
                endpoint="/api/saved-resumes/{id}/add-content",
                is_async=False,
            ),

            # ==================== REMOVE CONTENT FROM SAVED RESUME ====================
            ToolDefinition(
                name="remove_resume_content",
                description="""Remove content from a SAVED resume.
WHEN TO USE: Removing achievements, projects, skills, or certifications from a SAVED resume.
PREREQUISITE: Get UUID from get_saved_resumes first.

FIELD USAGE:
- work_experience_achievement: Remove bullet from company {company, achievement_text} - uses partial match
- project: Remove project by name (string) - uses partial match
- certification: Remove certification (string) - uses partial match
- skill: Remove skill (string) - exact match""",
                parameters=[
                    ToolParameter(
                        name="id",
                        type="string",
                        description="UUID from get_saved_resumes. NOT the resume title.",
                    ),
                    ToolParameter(
                        name="work_experience_achievement",
                        type="object",
                        description="Remove achievement: {company: 'Company Name', achievement_text: 'partial text to match'}",
                        required=False,
                    ),
                    ToolParameter(
                        name="project",
                        type="string",
                        description="Project name (or partial name) to remove",
                        required=False,
                    ),
                    ToolParameter(
                        name="certification",
                        type="string",
                        description="Certification name (or partial name) to remove",
                        required=False,
                    ),
                    ToolParameter(
                        name="skill",
                        type="string",
                        description="Skill name to remove (exact match)",
                        required=False,
                    ),
                ],
                method="PATCH",
                endpoint="/api/saved-resumes/{id}/remove-content",
                is_async=False,
            ),

            # ==================== PERSONAL STATEMENT ====================
            ToolDefinition(
                name="generate_personal_statement",
                description="""Generate a personal statement for applications.
WHEN TO USE: User needs a personal statement for university or job applications.
PREREQUISITE: Get UUID from get_saved_resumes first.""",
                parameters=[
                    ToolParameter(
                        name="resume_id",
                        type="string",
                        description="UUID from get_saved_resumes. NOT the resume title.",
                    ),
                    ToolParameter(
                        name="job_description",
                        type="string",
                        description="Job/program description to tailor the statement for",
                    ),
                    ToolParameter(
                        name="word_count",
                        type="integer",
                        description="Target word count (100-1500, default 600)",
                        required=False,
                    ),
                ],
                method="POST",
                endpoint="/api/personal-statement-async",
                is_async=True,
                poll_endpoint="/api/generation-jobs/{job_id}",
            ),

            # ==================== INTERVIEW ANSWER TIPS ====================
            ToolDefinition(
                name="get_interview_answer_tips",
                description="""Get tips for answering a specific interview question.
WHEN TO USE: User asks how to answer a particular interview question.""",
                parameters=[
                    ToolParameter(
                        name="question",
                        type="string",
                        description="The interview question",
                    ),
                    ToolParameter(
                        name="job_description",
                        type="string",
                        description="Job description for context",
                        required=False,
                    ),
                ],
                method="POST",
                endpoint="/api/interview/answer-tips",
                is_async=False,
            ),

            # ==================== SIMULATE INTERVIEW ====================
            ToolDefinition(
                name="simulate_interview",
                description="""Practice interview with feedback on answers.
WHEN TO USE: User wants to practice answering interview questions and get feedback.""",
                parameters=[
                    ToolParameter(
                        name="job_description",
                        type="string",
                        description="The job description",
                    ),
                    ToolParameter(
                        name="questions",
                        type="array",
                        description="Array of interview questions",
                    ),
                    ToolParameter(
                        name="answers",
                        type="array",
                        description="Array of user's answers (same length as questions)",
                    ),
                ],
                method="POST",
                endpoint="/api/interview/simulate-async",
                is_async=True,
                poll_endpoint="/api/generation-jobs/{job_id}",
            ),

            # ==================== JOB SEARCH ====================
            ToolDefinition(
                name="search_jobs",
                description="""Search for job listings.
WHEN TO USE: User wants to find job opportunities.""",
                parameters=[
                    ToolParameter(
                        name="query",
                        type="string",
                        description="Job title or keyword (e.g., 'Software Engineer')",
                    ),
                    ToolParameter(
                        name="location",
                        type="string",
                        description="Location (e.g., 'New York', 'Remote')",
                        required=False,
                    ),
                    ToolParameter(
                        name="remote_only",
                        type="boolean",
                        description="Only show remote jobs",
                        required=False,
                    ),
                ],
                method="POST",
                endpoint="/api/jobs/fetch",
                is_async=False,
            ),

            # ==================== USER USAGE ====================
            ToolDefinition(
                name="get_user_usage",
                description="""Check user's feature usage and remaining limits.
WHEN TO USE: Before using premium features to check if user has remaining uses.""",
                parameters=[],
                method="GET",
                endpoint="/api/user/usage",
                is_async=False,
            ),

            # ==================== UPDATE USER PROFILE ====================
            ToolDefinition(
                name="update_user_profile",
                description="""Update user's profile information.
WHEN TO USE: User wants to update their personal details.""",
                parameters=[
                    ToolParameter(
                        name="full_name",
                        type="string",
                        description="User's full name",
                        required=False,
                    ),
                    ToolParameter(
                        name="phone",
                        type="string",
                        description="Phone number",
                        required=False,
                    ),
                    ToolParameter(
                        name="location",
                        type="string",
                        description="Location/city",
                        required=False,
                    ),
                    ToolParameter(
                        name="linkedin_url",
                        type="string",
                        description="LinkedIn profile URL",
                        required=False,
                    ),
                ],
                method="PUT",
                endpoint="/api/user/{user_id}/profile",
                is_async=False,
            ),
        ],
    )
