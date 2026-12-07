"""
Builds the initial personalized interview-preparation plan.

The planner combines:
- persistent user memory
- historical skill gaps
- previous interview performance

Deliberately does not depend on career_rag: RAG-grounded planning is a
possible later enhancement, not a dependency of the core agent loop. This
allows the generated plan to adapt to the individual user instead of
producing generic interview preparation advice.
"""


import json
from typing import Optional

from sqlalchemy.orm import Session

from app.llm.groq_client import complete
from app.memory.context_builder import get_user_memory_context
from app.interview_agent.prompts import PLAN_GENERATION_PROMPT


def build_plan(
    db: Session,
    user_id: int,
    target_role: str,
    days: int,
    job_description: Optional[str] = None,
) -> dict:
    """
    Generate a personalized interview-preparation plan.

    Persistent memory gives the planner historical context (recurring
    skill gaps, past weak answers) to personalize the plan. When
    job_description is given, the plan targets that specific job's stated
    requirements instead of just a generic role name.
    """

    memory_context = get_user_memory_context(
        db=db,
        user_id=user_id,
    )

    job_section = f"\nSPECIFIC JOB REQUIREMENTS:\n{job_description}\n" if job_description else ""

    user_prompt = f"""
TARGET ROLE: {target_role}
AVAILABLE DAYS: {days}
{job_section}
{memory_context}

Generate a personalized interview-preparation plan for this candidate.
"""

    raw = complete(
        PLAN_GENERATION_PROMPT,
        user_prompt,
    )

    return json.loads(raw)
