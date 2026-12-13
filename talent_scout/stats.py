"""All numbers in the brief are computed here, in plain Python, from the fetched postings."""
from __future__ import annotations

import statistics
from collections import Counter
from datetime import datetime, timezone

from .schemas import EmployerCount, SalaryStats, SkillCount, Stats
from .salary import normalize_salary
from .skills import canonical


def _age_days(created: str | None, now: datetime) -> float | None:
    if not created:
        return None
    try:
        dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return max(0.0, (now - dt).total_seconds() / 86400)


def compute_salary(relevant: list[dict], currency: str) -> SalaryStats:
    mids, converted, excluded = [], 0, 0
    for p in relevant:
        has_pay = p.get("salary_min") or p.get("salary_max")
        if not has_pay or p.get("salary_predicted"):  # Adzuna's *predicted* salaries are not disclosures
            continue
        mid, status = normalize_salary(p.get("salary_min"), p.get("salary_max"), currency)
        if mid is None:
            excluded += 1
            continue
        converted += status.startswith("converted")
        mids.append(mid)
    if len(mids) >= 5:  # drop absurd outliers (e.g. data-entry errors) relative to the median
        med = statistics.median(mids)
        kept = [m for m in mids if m <= 10 * med and m >= med / 10]
        excluded += len(mids) - len(kept)
        mids = kept
    n = len(mids)
    s = SalaryStats(
        currency=currency, n_disclosed=n, n_converted=converted, n_excluded=excluded,
        disclosure_share=round(n / len(relevant), 3) if relevant else 0.0,
    )
    if n:
        s.median = round(statistics.median(mids))
    if n >= 4:
        q = statistics.quantiles(mids, n=4, method="inclusive")
        s.p25, s.p75 = round(q[0]), round(q[2])
    return s


def compute_stats(
    all_postings: list[dict], analysed: list[dict], batch_results: list[dict],
    currency: str, window_days: int, now: datetime,
) -> Stats:
    relevant_all = [p for p in all_postings if p.get("relevant")]

    # --- demand / recency / employers ---
    ages = [a for a in (_age_days(p.get("created"), now) for p in analysed) if a is not None]
    employers: dict[str, Counter] = {}
    for p in analysed:
        name = (p.get("company") or "Unknown").strip()
        if name.lower() != "unknown":
            employers.setdefault(name.lower(), Counter())[name] += 1
    emp_rows = sorted(
        ((sum(c.values()), c.most_common(1)[0][0]) for c in employers.values()), key=lambda x: (-x[0], x[1])
    )

    # --- skills: counted ONCE per posting, aliases merged ---
    analysed_ids = {p["id"] for p in analysed}
    per_posting: dict[str, set[str]] = {}
    display: dict[str, Counter] = {}
    for batch in batch_results:
        for r in batch.get("results", []):
            if r["id"] not in analysed_ids:
                continue
            keys = per_posting.setdefault(r["id"], set())
            for raw in r.get("skills", []):
                key, name = canonical(raw)
                if key:
                    keys.add(key)
                    display.setdefault(key, Counter())[name] += 1
    counts = Counter(k for ks in per_posting.values() for k in ks)
    n_an = len(per_posting)
    skills = [
        SkillCount(skill=display[k].most_common(1)[0][0], n_postings=n, share=round(n / n_an, 3))
        for k, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:20]
    ]

    return Stats(
        n_fetched=len(all_postings),
        n_relevant=len(relevant_all),
        n_analysed=n_an or len(analysed),
        n_employers=len(employers),
        window_days=window_days,
        median_age_days=round(statistics.median(ages), 1) if ages else None,
        share_last_14d=round(sum(a <= 14 for a in ages) / len(ages), 3) if ages else None,
        top_employers=[EmployerCount(name=n, n_postings=c) for c, n in emp_rows[:10]],
        salary=compute_salary(analysed, currency),
        top_skills=skills,
    )
