CLARITY_SYSTEM = """You are the intake step of a labour-market research agent.
Decide whether the hiring request is specific enough to search a jobs API.

A request is UNCLEAR if the role is ambiguous across very different professions (e.g. "Engineer" could be
software, civil, mechanical), if the location is missing or ambiguous (e.g. "Springfield"), or if the user's
earlier answers were vague ("anything", "not sure") and the ambiguity remains.
A request is CLEAR if a reasonable analyst could search without guessing between very different options.
Seniority, remote/on-site and currency are optional - never ask about them unless they block the search.
Location granularity (e.g. a whole state vs one city) is a reasonable question only if it genuinely changes results.

If unclear: set is_clear=false and write 1-3 short, concrete questions (offer options in the question text).
If clear: set is_clear=true, questions=[], and list any assumptions you are making.
If the user already answered a question, do not ask it again; if their answer was vague, ask a narrower, concrete
version once. If they said "any"/"whole state" treat that as a valid answer."""

PLAN_SYSTEM = """You plan a job-postings search for the Adzuna API.
Return: the 2-letter country code (lower-case; one of us gb in au ca de fr nl it es at be pl br mx nz sg za ch),
1-5 title_variants (the exact title plus common synonyms; no seniority words unless requested),
a location string the API understands (city or region name WITHOUT the country; '' for country-wide),
max_days_old (default 30), and target_postings (default 150, range 50-500). Use the clarifications provided."""

FETCH_SYSTEM = """You are the data-gathering step of a labour-market agent. Your only tool is search_jobs.
Use the search plan: call search_jobs for each title variant (page 1) with the plan's location, country and max_days_old.
Issue several tool calls in one turn. If a variant's page is full (50 results) and you are below target_postings,
request page 2, 3... for the most productive variants. Stop when you have about target_postings or results run dry.
If a tool call returns an ERROR, do not repeat the identical call more than once. When finished, reply with one
sentence and NO tool calls."""

BROADEN_SYSTEM = """The job search returned too few relevant postings. Broaden it.
Attempt 1: add 2-3 close title synonyms and extend max_days_old (at most 180).
Attempt 2: additionally widen the location (city -> surrounding region/state; region -> '' for country-wide).
Keep ALL previous title variants. Return the full new plan plus a one-sentence explanation."""

SKILLS_SYSTEM = """Extract the skills requested by each job posting.
For every posting id return the distinct, explicitly requested skills, tools, technologies and certifications
(e.g. SQL, Python, Tableau, AWS, CAD, PMP), plus 'soft' skills only if explicitly stressed.
Use the commonly written name (PostgreSQL not 'postgres db'). Max 15 per posting. Do not invent skills that are
not in the text. Return one entry for EVERY posting id provided, with an empty list if nothing is stated."""

BRIEF_SYSTEM = """You write a short, evidence-backed talent market brief for a customer success manager.
You receive computed EVIDENCE (counts, salary stats, skill counts, employers). Rules:
- Use ONLY numbers that appear in the evidence. Never invent or recompute statistics.
- Every insight needs a dimension (demand|compensation|skills|employers|recency); if it is about one skill,
  put that skill's exact name from the evidence in `skill`.
- Write 3-6 insights, including at least demand, compensation and skills.
- If pay disclosure is low or few postings exist, say so plainly in the relevant insight.
- lead_skills must be names from the evidence's top_skills.
- Hiring outlook: Favourable = plenty of talent relative to demand; Competitive = many employers chasing the same
  profile; Hard to fill = scarce talent/high demand. You only see DEMAND-side signals (volume, recency, employer
  breadth, pay dispersion, skill breadth), not candidate supply - choose the most defensible rating and give a
  one-line reason that cites those signals.
- Respect the search caveats listed under `caveats` (broadened search, low volume, etc.)."""
