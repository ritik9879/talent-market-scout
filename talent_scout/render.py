from __future__ import annotations

from .schemas import MarketBrief


def to_markdown(b: MarketBrief) -> str:
    r, n, ev = b.recommendations, b.run_notes, b.evidence
    L = [f"# Talent Market Brief: {b.role}, {b.location}", f"_Generated {b.generated_at}_", "",
         "## Summary", b.summary, "", "## Insights", "| Finding | Confidence | Postings |", "|---|---|---|"]
    L += [f"| {i.text} | {i.confidence} | {i.n_postings} |" for i in b.insights]
    L += ["", "## Recommendations", f"- **Suggested title:** {r.suggested_title}"]
    if r.salary_band:
        s = r.salary_band
        L.append(f"- **Salary band (middle 50%):** {s.currency} {s.low:,.0f} - {s.high:,.0f} per {s.period.replace('annual', 'year')}")
    else:
        L.append("- **Salary band:** not enough disclosed pay to recommend one")
    L += [f"- **Lead the job description with:** {', '.join(r.top_skills) or 'n/a'}", "",
          "## Hiring outlook", f"**{b.hiring_outlook.rating}**: {b.hiring_outlook.reason}", "", "## Run notes",
          f"- Postings fetched: {n.postings_fetched}; analysed: {n.postings_analysed}; broadening retries: {n.retries_used}"]
    if n.questions_asked:
        L.append("- Questions asked and answers:")
        L += [f"  - {q.question} -> {q.answer}" for q in n.questions_asked]
    else:
        L.append("- Questions asked: none (request was clear)")
    if n.assumptions:
        L.append("- Assumptions:")
        L += [f"  - {a}" for a in n.assumptions]
    if n.warnings:
        L.append("- Warnings:")
        L += [f"  - {w}" for w in n.warnings]
    L += ["", "## Evidence", f"Top employers: {', '.join(f'{e.name} ({e.n_postings})' for e in ev.top_employers[:5]) or 'n/a'}",
          "", "Top skills (postings mentioning each, counted once per posting): "
          + (", ".join(f"{s.skill} {s.n_postings} ({s.share:.0%})" for s in ev.top_skills[:10]) or "n/a")]
    return "\n".join(L) + "\n"
