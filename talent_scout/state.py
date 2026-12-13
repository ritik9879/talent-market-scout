"""Typed graph state. Reducers (operator.add) are used only where several nodes/branches append."""
from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class AgentState(TypedDict, total=False):
    # --- input ---
    role: str                       # e.g. "Data Analyst"
    location: str                   # e.g. "Bangalore"
    details: dict[str, Any]         # optional: seniority, work_mode, currency
    require_plan_approval: bool     # enables the 2nd human pause (approve/edit search plan)

    # --- clarification loop ---
    request_clear: bool                                   # set by check_clarity, read by router
    pending_questions: list[str]                          # questions shown to the user at the pause
    clarifications: Annotated[list[dict], operator.add]   # [{"question","answer"}], grows across rounds
    clarify_rounds: int                                   # loop guard

    # --- search & fetch ---
    search_plan: dict[str, Any]     # SearchPlan.model_dump()
    postings: list[dict[str, Any]]  # deduped, each flagged "relevant"; replaced (merged) on each fetch
    retry_count: int                # how many times we broadened (max 2)
    fetch_errors: Annotated[list[str], operator.add]
    fatal_error: str                # e.g. missing API key: retrying is pointless

    # --- analysis (fan-out/fan-in via Send) ---
    batch_results: Annotated[list[dict], operator.add]  # one entry per parallel batch
    stats: dict[str, Any]           # Stats.model_dump(), computed in Python

    # --- output & audit trail ---
    brief: dict[str, Any]           # MarketBrief.model_dump()
    brief_markdown: str
    assumptions: Annotated[list[str], operator.add]
    notes: Annotated[list[str], operator.add]  # warnings / trace lines surfaced in run notes
