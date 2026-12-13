"""Assemble the final MarketBrief. The LLM supplies prose; code supplies every number and every confidence tag."""
from __future__ import annotations

from . import config as C
from .schemas import (BriefDraft, HiringOutlook, Insight, InsightDraft, MarketBrief, QA, Recommendations,
                      RunNotes, SalaryBand, Stats)


def confidence_for(dimension: str, n: int, stats: Stats) -> str:
    """High >= CONF_HIGH_N postings, Medium >= CONF_MED_N, else Low. Pay evidence is capped at Medium when
    disclosure is low or the spread is wide (mixed evidence)."""
    level = "High" if n >= C.CONF_HIGH_N else "Medium" if n >= C.CONF_MED_N else "Low"
    if dimension == "compensation" and level == "High":
        s = stats.salary
        spread = (s.p75 - s.p25) / s.median if s.median and s.p25 is not None and s.p75 is not None else 1
        if spread > C.SALARY_MAX_SPREAD or s.disclosure_share < C.SALARY_MIN_DISCLOSURE:
            level = "Medium"
    return level


def _n_for(ins: InsightDraft, stats: Stats) -> int:
    if ins.dimension == "compensation":
        return stats.salary.n_disclosed
    if ins.dimension == "skills" and ins.skill:
        for s in stats.top_skills:
            if s.skill.lower() == ins.skill.lower():
                return s.n_postings
        return 0
    return stats.n_analysed


def fact_insights(stats: Stats) -> dict[str, InsightDraft]:
    s = stats.salary
    demand = InsightDraft(
        dimension="demand",
        text=f"{stats.n_relevant} relevant postings in the last {stats.window_days} days across "
             f"{stats.n_employers} employers ({stats.n_analysed} analysed).")
    if s.n_disclosed and s.median:
        band = f", middle 50% {s.p25:,.0f}-{s.p75:,.0f}" if s.p25 is not None else ""
        comp = InsightDraft(
            dimension="compensation",
            text=f"{s.disclosure_share:.0%} of postings disclose pay ({s.n_disclosed}); median "
                 f"{s.currency} {s.median:,.0f}/year{band}.")
    else:
        comp = InsightDraft(dimension="compensation", text="No usable salary data was disclosed in the postings.")
    top = ", ".join(f"{k.skill} ({k.n_postings})" for k in stats.top_skills[:3]) or "no skills extracted"
    skills = InsightDraft(dimension="skills", text=f"Most requested skills: {top}.")
    return {"demand": demand, "compensation": comp, "skills": skills}


def build_brief(state: dict, stats: Stats, draft: BriefDraft | None, now_iso: str) -> MarketBrief:
    role, location = state.get("role", ""), state.get("location", "")
    plan = state.get("search_plan", {})
    facts = fact_insights(stats)

    drafts: list[InsightDraft] = list(draft.insights) if draft else []
    for dim, ins in facts.items():  # guarantee the three mandatory dimensions exist
        if not any(d.dimension == dim for d in drafts):
            drafts.append(ins)
    insights = [
        Insight(text=d.text, dimension=d.dimension, n_postings=(n := _n_for(d, stats)),
                confidence=confidence_for(d.dimension, n, stats))
        for d in drafts
    ]

    known = {s.skill.lower(): s.skill for s in stats.top_skills}
    lead = [known[s.lower()] for s in (draft.lead_skills if draft else []) if s.lower() in known][:6]
    if len(lead) < 3:
        lead += [s.skill for s in stats.top_skills if s.skill not in lead][: 6 - len(lead)]

    sal = stats.salary
    band = SalaryBand(low=sal.p25, high=sal.p75, currency=sal.currency) if sal.p25 is not None else None

    if draft:
        summary, outlook = draft.summary, HiringOutlook(rating=draft.outlook, reason=draft.outlook_reason)
        title = draft.suggested_title or role
    else:
        summary = (f"{stats.n_relevant} relevant postings were found for {role} in {location}; "
                   f"narrative generation was unavailable so only computed facts are shown.")
        reason = ("No postings found, so this default rating is not evidence-based."
                  if stats.n_relevant == 0 else "LLM unavailable; default rating, not evidence-based.")
        outlook, title = HiringOutlook(rating="Competitive", reason=reason), role

    retries = state.get("retry_count", 0)
    warnings = list(state.get("notes", [])) + list(dict.fromkeys(state.get("fetch_errors", [])))
    if state.get("fatal_error"):
        warnings.insert(0, state["fatal_error"])
    if stats.n_relevant < C.MIN_RELEVANT:
        warnings.append(f"Only {stats.n_relevant} relevant postings (target {C.MIN_RELEVANT}) after {retries} "
                        f"broadening attempt(s); findings are directional.")
    if stats.salary.n_excluded:
        warnings.append(f"{stats.salary.n_excluded} disclosed salaries were excluded as inconsistent/outliers.")
    if stats.salary.n_converted:
        warnings.append(f"{stats.salary.n_converted} hourly/monthly salaries were converted to annual (heuristic).")
    assumptions = list(dict.fromkeys(state.get("assumptions", [])))
    assumptions.append("Hiring outlook is inferred from demand-side signals only; no candidate-supply data was used.")

    notes = RunNotes(
        questions_asked=[QA(**qa) for qa in state.get("clarifications", [])],
        postings_fetched=stats.n_fetched, postings_analysed=stats.n_analysed, retries_used=retries,
        search_plan=plan, assumptions=assumptions, warnings=warnings)

    return MarketBrief(
        role=role, location=location, generated_at=now_iso, summary=summary, insights=insights,
        recommendations=Recommendations(suggested_title=title, salary_band=band, top_skills=lead),
        hiring_outlook=outlook, run_notes=notes, evidence=stats)
