"""Pydantic models: LLM structured outputs, computed evidence, and the final brief."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Confidence = Literal["High", "Medium", "Low"]
Outlook = Literal["Favourable", "Competitive", "Hard to fill"]
Dimension = Literal["demand", "compensation", "skills", "employers", "recency"]


# ---------- LLM structured outputs (intermediate) ----------
class ClarityCheck(BaseModel):
    """Is the hiring request specific enough to search for?"""
    is_clear: bool = Field(description="True if role AND location are specific enough to search.")
    questions: list[str] = Field(default_factory=list, description="1-3 targeted questions if NOT clear.")
    assumptions: list[str] = Field(default_factory=list, description="Assumptions made if clear.")


class SearchPlan(BaseModel):
    """What to fetch from the jobs API."""
    country: str = Field(description="Two-letter Adzuna country code, lower-case, e.g. in, us, gb.")
    title_variants: list[str] = Field(description="1-5 job-title search phrases (synonyms/variants).")
    location: str = Field(description="Location string for the API ('' for country-wide).")
    max_days_old: int = Field(default=30, description="Only postings newer than this many days.")
    target_postings: int = Field(default=150, description="How many postings to aim for.")
    rationale: str = Field(default="", description="One sentence on why this plan.")


class BroadenedPlan(BaseModel):
    """A wider search used when too few relevant postings came back."""
    title_variants: list[str] = Field(description="Full list of title variants (keep old, add new).")
    location: str = Field(description="Possibly wider location ('' = country-wide).")
    max_days_old: int
    explanation: str = Field(description="One sentence describing what was broadened.")


class PostingSkills(BaseModel):
    id: str
    skills: list[str] = Field(description="Distinct skills/tools/technologies explicitly requested.")


class SkillBatch(BaseModel):
    results: list[PostingSkills]


class InsightDraft(BaseModel):
    text: str = Field(description="One finding. Use ONLY numbers present in the evidence.")
    dimension: Dimension
    skill: Optional[str] = Field(default=None, description="If about one skill, its exact name from the evidence.")


class BriefDraft(BaseModel):
    summary: str = Field(description="2-3 sentences on the market for this role and location.")
    insights: list[InsightDraft] = Field(description="3-6 findings.")
    suggested_title: str
    lead_skills: list[str] = Field(description="3-6 skills (names from the evidence) to lead the JD with.")
    outlook: Outlook
    outlook_reason: str = Field(description="One line justifying the outlook.")


# ---------- computed evidence (pure Python, no LLM) ----------
class SalaryStats(BaseModel):
    currency: str
    period: str = "annual"
    n_disclosed: int = 0
    disclosure_share: float = 0.0
    median: Optional[float] = None
    p25: Optional[float] = None
    p75: Optional[float] = None
    n_converted: int = 0   # hourly/monthly figures converted to annual
    n_excluded: int = 0    # disclosed but unusable / outlier


class SkillCount(BaseModel):
    skill: str
    n_postings: int
    share: float


class EmployerCount(BaseModel):
    name: str
    n_postings: int


class Stats(BaseModel):
    n_fetched: int = 0
    n_relevant: int = 0
    n_analysed: int = 0
    n_employers: int = 0
    window_days: int = 30
    median_age_days: Optional[float] = None
    share_last_14d: Optional[float] = None
    top_employers: list[EmployerCount] = []
    salary: SalaryStats
    top_skills: list[SkillCount] = []


# ---------- final brief ----------
class Insight(BaseModel):
    text: str
    dimension: Dimension
    confidence: Confidence
    n_postings: int = Field(description="Number of postings the insight rests on.")


class SalaryBand(BaseModel):
    low: float
    high: float
    currency: str
    period: str = "annual"


class Recommendations(BaseModel):
    suggested_title: str
    salary_band: Optional[SalaryBand] = None
    top_skills: list[str]


class HiringOutlook(BaseModel):
    rating: Outlook
    reason: str


class QA(BaseModel):
    question: str
    answer: str


class RunNotes(BaseModel):
    questions_asked: list[QA] = []
    postings_fetched: int = 0
    postings_analysed: int = 0
    retries_used: int = 0
    search_plan: dict = {}
    assumptions: list[str] = []
    warnings: list[str] = []


class MarketBrief(BaseModel):
    role: str
    location: str
    generated_at: str
    summary: str
    insights: list[Insight]
    recommendations: Recommendations
    hiring_outlook: HiringOutlook
    run_notes: RunNotes
    evidence: Stats
