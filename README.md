# Talent Market Scout Agent

A human-in-the-loop **LangGraph** agent that turns a hiring request ("Data Analyst, Bangalore") into an
evidence-backed talent market brief: open jobs, pay, in-demand skills and hiring difficulty.
It asks the user clarifying questions when the request is ambiguous, pulls real postings from the
[Adzuna](https://developer.adzuna.com/) API via tool calling, analyses them in parallel batches and
emits a structured brief as JSON and Markdown.

## Graph

```mermaid
flowchart TD
  S([START]) --> intake --> check_clarity
  check_clarity -- unclear & rounds < 2 --> clarify["clarify  (interrupt #1)"]
  clarify -- resume --> check_clarity
  check_clarity -- clear / rounds exhausted --> plan_search
  plan_search -- require_plan_approval --> approve_plan["approve_plan  (interrupt #2, optional)"]
  plan_search --> fetch_postings
  approve_plan --> fetch_postings
  fetch_postings -- relevant < 30 & retries < 2 --> broaden_search --> fetch_postings
  fetch_postings -- enough, or retries used up --> analyse_prep
  analyse_prep -- "Send x N batches" --> analyse_batch --> aggregate
  analyse_prep -- no postings --> aggregate
  aggregate --> write_brief --> E([END])
```

**Routing decisions live in the graph** (conditional edges): `route_after_clarity`, `route_after_plan`,
`route_after_fetch`, and the `fan_out` function that emits `Send` objects.

### State (`talent_scout/state.py`)
| Field | Purpose |
|---|---|
| `role`, `location`, `details` | the request (details = seniority / work_mode / currency) |
| `require_plan_approval` | turns on the second pause |
| `request_clear`, `pending_questions`, `clarifications`, `clarify_rounds` | clarification loop + loop guard |
| `search_plan` | `SearchPlan` (country, title variants, location, date window, target) |
| `postings` | deduped postings, each flagged `relevant` |
| `retry_count`, `fetch_errors`, `fatal_error` | broaden-and-retry loop, API failures, missing-key short-circuit |
| `batch_results` | `operator.add` reducer: collects parallel `analyse_batch` outputs |
| `stats` | all numbers, computed in Python (`Stats`) |
| `brief`, `brief_markdown` | final output |
| `assumptions`, `notes` | audit trail surfaced in the brief's run notes |

## Human-in-the-loop
* `clarify` calls `interrupt({"questions": [...]})`. The checkpointer (`MemorySaver`) stores state per `thread_id`;
  `Command(resume=answers)` resumes the same thread, re-runs the node, and `interrupt()` returns the answers.
* After resuming, the graph goes back to `check_clarity`, so vague answers are re-asked (max 2 rounds), then the
  agent proceeds and records the assumption.
* Optional 2nd pause (`--approve-plan` / UI checkbox): approve the search plan or resume with a dict of overrides.

## Design choices worth knowing
* **LLM writes prose, code computes numbers.** Counts, salary quantiles, disclosure share, skill counts and
  every confidence tag come from `stats.py` / `brief.py`. The brief also embeds the raw `evidence` block, so every
  figure traces back to the fetched postings.
* **Skills counted once per posting**, with aliases merged (`Postgres` = `PostgreSQL`) in `skills.py`.
* **Salary:** Adzuna *predicted* salaries are excluded (not disclosures). Hourly and monthly figures are converted to
  annual with documented heuristics (`salary.py`); implausible values are excluded and counted. Everything is reported
  in the country's native currency; **no FX conversion** (the brief says so if you asked for another currency).
* **Confidence thresholds** (`config.py`): High >= 30 postings, Medium 10-29, Low < 10. Pay evidence is capped at Medium
  if < 20% of postings disclose pay or the middle-50% spread exceeds 60% of the median.
* **Tool calling:** `search_jobs` is a `@tool` (`content_and_artifact`) bound to the model. The model chooses variants and
  pages; the node guards the country, caps tool calls, and falls back to a deterministic fetch if the model makes none.
* **Failure handling:** API retries with backoff on 429/5xx/timeouts; missing key reported without retry loops;
  structured calls retry then switch to an optional fallback model; a failed skills batch falls back to a keyword lexicon;
  a failed brief narrative falls back to computed facts only.
* **Batching:** postings are always analysed in batches of 40 (`BATCH_SIZE`) run in parallel with `Send`; >200 postings simply
  means more batches. Hard cap of 600 analysed postings (freshest kept).

## Setup
```bash
git clone <your-repo-url> && cd talent-market-scout
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # add ADZUNA_APP_ID / ADZUNA_APP_KEY and one LLM key
```

## Run
```bash
# CLI (prompts you at the pause)
python -m talent_scout.cli "Data Analyst" "Bangalore" --out samples/01_clear_data_analyst_bangalore
python -m talent_scout.cli "Engineer" "Texas" --approve-plan

# Web UI
streamlit run app.py

# Regenerate the two required sample runs
python scripts/run_samples.py

# Tests (offline, no keys needed; stub LLM + fake HTTP)
pytest -q
```

## Layout
```
talent_scout/  graph.py (nodes+edges) state.py schemas.py brief.py stats.py salary.py skills.py
               postings.py prompts.py llm.py render.py runner.py cli.py tools/adzuna.py
app.py  scripts/run_samples.py  tests/  samples/  docs/WRITEUP.md
```

## Known limitations
* Adzuna returns a ~500-character description **snippet**, so skill extraction under-counts skills that appear later in the JD.
* Relevance filtering is title-token matching (>= 60% of a variant's tokens); it can miss unusual titles and keep loose matches.
* Only ~19 countries are supported by Adzuna; unsupported locations default to `us` with a recorded assumption.
* Many postings omit pay and Adzuna salaries skew toward employers that disclose; salary heuristics for hourly/monthly are approximate.
* The outlook rating uses demand-side signals only (no candidate-supply data), which the brief states.
* `MemorySaver` is in-process: a server restart loses paused runs (swap in `SqliteSaver`/`PostgresSaver` for durability).
