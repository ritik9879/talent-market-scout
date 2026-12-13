# Talent Market Scout: write-up (draft, update with your real sample-run observations)

## Architecture
A LangGraph `StateGraph` over a typed `AgentState`. Nodes: intake, check_clarity, clarify, plan_search, approve_plan,
fetch_postings, broaden_search, analyse_prep, analyse_batch, aggregate, write_brief. The routing decisions (clarify vs skip,
enough postings vs broaden, fan-out to batches) are conditional edges, not hidden inside prompts. State holds only what later
nodes need; list fields written by parallel or looping nodes use `operator.add` reducers.
The key split: **LLMs do language work** (clarity check, search planning, tool selection, skill extraction, narrative) and
**code does arithmetic** (counts, quantiles, disclosure share, confidence tags). That is what makes each number traceable.

## Human-in-the-loop
`clarify` calls `interrupt()`; the `MemorySaver` checkpoint is keyed by `thread_id`. The caller sends
`Command(resume=answers)` on the same thread; the node re-executes and `interrupt()` returns the answers, which are appended
to `clarifications`. An edge returns to `check_clarity`, so vague answers are re-asked (max 2 rounds) before proceeding with a
recorded assumption. An optional second pause lets the user approve/edit the search plan.

## Failure modes (be honest: edit after your own runs)
* Adzuna snippets are short, so skills are under-counted; shares are relative to what the snippet shows.
* Title-token relevance can admit loosely related titles or miss unusual ones.
* Hourly/monthly salary conversion is heuristic; ambiguous values are excluded, not guessed.
* Hiring outlook reflects demand signals only; with no supply data, "Hard to fill" vs "Competitive" is a judgement call.
* A small LLM can still pick poor title variants; broadening mitigates but does not eliminate this.
* `MemorySaver` loses paused runs on restart.

## What's next
Persistent checkpointer and a LangGraph `Store` for user preferences (currency, seniority); LLM-based relevance scoring on
borderline titles; fetching full job descriptions; multi-source jobs data; an eval set comparing briefs to hand-built ones;
FX conversion with a dated rate source; streaming progress in the UI.
