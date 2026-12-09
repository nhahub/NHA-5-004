"""Cover letter generation ONLY (orchestrated via LangGraph + @tool)."""
import json
import logging
from typing import TypedDict

import requests
from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, field_validator
from app.config import settings
from app.llm.client import complete
from app.tailoring.prompts import (
    CRITIQUE_SYSTEM_PROMPT,
    DRAFT_SYSTEM_PROMPT,
    RESEARCH_COMPANY_SYSTEM_PROMPT,
)

logger = logging.getLogger(__name__)



class CoverLetterCritique(BaseModel):
    model_config = ConfigDict(extra="forbid")

    score: int
    issues: list[str]
    unsupported_claims: list[str]

    @field_validator("score")
    @classmethod
    def validate_score(cls, score: int) -> int:
        if not 1 <= score <= 10:
            raise ValueError("Score must be from 1 to 10.")
        return score

def _web_search(query: str, n: int = 4) -> list[dict]:
    r = requests.post(
        "https://api.tavily.com/search",
        json={
            "api_key": settings.tavily_api_key,
            "query": query,
            "max_results": n,
            "search_depth": "basic",
        },
        timeout=15,
    )
    r.raise_for_status()
    return r.json().get("results", [])


def research_company(company: str, job_title: str) -> str:
    """Search the web, then have the LLM distill only what the results support."""


    try:
        results = _web_search(f"{company} company overview products mission")
        results += _web_search(f"{company} recent news announcements 2026", n=3)
        if not results:
            return ""

        sources = "\n\n".join(
            f"[{i}] {r['title']} ({r['url']})\n{r['content'][:800]}"
            for i, r in enumerate(results, 1)
        )
        user_prompt =(f"Company: {company}\nCandidate role: {job_title}\n\nSOURCES:\n{sources}\n\n"
                "Write a brief of at most 200 words: what the company does, recent "
                "news/launches, mission/values, and anything relevant to this role. "
                "Cite source numbers like [2] after each fact.")
        return complete(RESEARCH_COMPANY_SYSTEM_PROMPT,user_prompt,
            max_tokens=1500,
        ).replace("UNRELIABLE", "")
    except requests.RequestException:
        logger.warning("Company research web search failed for %s", company, exc_info=True)
        return ""

def draft_cover_letter(summary, job_title, company, job_description,
                       company_brief, bullets, previous=None, feedback=None) -> str:
    user_prompt = (
        f"Role: {job_title} at {company}\n\nJob description:\n{job_description}\n\n"
        f"Company brief:\n{company_brief or '(none available)'}\n\n"
        f"Candidate summary:\n{summary}\n\nCandidate achievements:\n"
        + "\n".join(f"- {b}" for b in bullets)
    )
    if previous and feedback:
        user_prompt += (
            f"\n\nPrevious draft:\n{previous}\n\n"
            f"Reviewer feedback to address:\n{json.dumps(feedback['issues'], indent=2)}\n"
            "Rewrite the letter fixing these issues."
        )
    return complete(DRAFT_SYSTEM_PROMPT, user_prompt, max_tokens=1500)


def critique_cover_letter(letter, job_title, company, job_description,
                          company_brief, summary, bullets) -> dict:
    user_prompt = (
            f"Evaluate this cover letter for {job_title} at {company}.\n\n"
            f"LETTER:\n{letter}\n\nJOB DESCRIPTION:\n{job_description}\n\n"
            f"COMPANY BRIEF:\n{company_brief or '(none)'}\n\n"
            f"CANDIDATE FACTS:\n{summary}\n" + "\n".join(f"- {b}" for b in bullets) +
            "\n\nScore 1-10 overall on: fit to requirements, specificity, accurate use "
            "of company facts, no claims unsupported by candidate facts, no cliches, "
            "length/tone.\n"
            'Return JSON: {"score": <int>, "issues": [<specific actionable strings>], '
            '"unsupported_claims": [<strings>]}'
        )
    raw = complete(
        CRITIQUE_SYSTEM_PROMPT,
        user_prompt,
        max_tokens=1500,
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "cover_letter_critique",
                "strict": True,
                "schema": CoverLetterCritique.model_json_schema(),
            },
        },
    )
    critique = CoverLetterCritique.model_validate_json(raw)

    return {
        "score": critique.score,
        "issues": critique.issues + [
            f"Remove or fix unsupported claim: {claim}"
            for claim in critique.unsupported_claims
        ],
    }


@tool
def research_company_tool(company: str, job_title: str) -> str:
    """Search the web for company overview and recent news, then summarize into a brief."""
    return research_company(company, job_title)


@tool
def draft_cover_letter_tool(
    summary: str,
    job_title: str,
    company: str,
    job_description: str,
    company_brief: str,
    bullets: list[str],
    previous: str | None = None,
    feedback: dict | None = None,
) -> str:
    """Draft a tailored cover letter, optionally revising a previous draft using critique feedback."""
    return draft_cover_letter(
        summary, job_title, company, job_description,
        company_brief, bullets, previous=previous, feedback=feedback,
    )


@tool
def critique_cover_letter_tool(
    letter: str,
    job_title: str,
    company: str,
    job_description: str,
    company_brief: str,
    summary: str,
    bullets: list[str],
) -> dict:
    """Evaluate a cover letter draft and return a score (1-10) and actionable issues."""
    return critique_cover_letter(
        letter, job_title, company, job_description,
        company_brief, summary, bullets,
    )


TOOLS = [research_company_tool, draft_cover_letter_tool, critique_cover_letter_tool]


class CoverLetterState(TypedDict):
    summary: str
    job_title: str
    company: str
    job_description: str
    bullets: list[str]
    max_revisions: int
    pass_score: int
    brief: str
    letter: str
    critique: dict | None
    revision: int


def _research_node(state: CoverLetterState) -> dict:
    brief = research_company_tool.invoke({
        "company": state["company"],
        "job_title": state["job_title"],
    })
    return {"brief": brief}


def _draft_node(state: CoverLetterState) -> dict:
    is_revision = state.get("critique") is not None
    letter = draft_cover_letter_tool.invoke({
        "summary": state["summary"],
        "job_title": state["job_title"],
        "company": state["company"],
        "job_description": state["job_description"],
        "company_brief": state["brief"],
        "bullets": state["bullets"],
        "previous": state["letter"] if is_revision else None,
        "feedback": state["critique"] if is_revision else None,
    })
    return {
        "letter": letter,
        "revision": state["revision"] + (1 if is_revision else 0),
    }


def _critique_node(state: CoverLetterState) -> dict:
    critique = critique_cover_letter_tool.invoke({
        "letter": state["letter"],
        "job_title": state["job_title"],
        "company": state["company"],
        "job_description": state["job_description"],
        "company_brief": state["brief"],
        "summary": state["summary"],
        "bullets": state["bullets"],
    })
    return {"critique": critique}


def _after_draft(state: CoverLetterState) -> str:
    if state["revision"] >= state["max_revisions"]:
        return "done"
    return "critique"


def _after_critique(state: CoverLetterState) -> str:
    critique = state["critique"] or {}
    if critique.get("score", 0) >= state["pass_score"] and not critique.get("issues"):
        return "done"
    return "revise"


def _build_cover_letter_graph():
    graph = StateGraph(CoverLetterState)
    graph.add_node("research", _research_node)
    graph.add_node("draft", _draft_node)
    graph.add_node("critique", _critique_node)

    graph.add_edge(START, "research")
    graph.add_edge("research", "draft")
    graph.add_conditional_edges(
        "draft",
        _after_draft,
        {"critique": "critique", "done": END},
    )
    graph.add_conditional_edges(
        "critique",
        _after_critique,
        {"revise": "draft", "done": END},
    )
    return graph.compile()


cover_letter_graph = _build_cover_letter_graph()


def generate_cover_letter_with_critique(summary, job_title, company,
                                        job_description, bullets, max_revisions=3, pass_score=8):
    result = cover_letter_graph.invoke({
        "summary": summary,
        "job_title": job_title,
        "company": company,
        "job_description": job_description,
        "bullets": bullets,
        "max_revisions": max_revisions,
        "pass_score": pass_score,
        "brief": "",
        "letter": "",
        "critique": None,
        "revision": 0,
    })
    return result["letter"], result["brief"]
