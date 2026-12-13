# Talent Market Scout Agent — Technical Write-up

**Author:** Ritik Raj  
**Assessment:** AI Enablement Intern — Joveo

## 1. Architecture and Design Decisions

The Talent Market Scout Agent is implemented using a LangGraph `StateGraph` with a typed `AgentState`. The workflow includes request intake, clarity assessment, human clarification, search planning, job retrieval, parallel batch analysis, aggregation, and structured brief generation.

Conditional edges control clarification, search broadening, and batch execution. The architecture separates language reasoning from numerical computation: Google Gemini handles interpretation, tool selection, skill extraction, and narrative generation, while Python computes statistics, salary distributions, posting counts, and confidence tags.

This separation improves reliability, traceability, and maintainability. Pydantic schemas provide structured outputs, and the Adzuna API supplies real-world job postings.

## 2. Human-in-the-Loop

When a hiring request is ambiguous, the graph pauses using `interrupt()`. A `MemorySaver` checkpointer preserves the execution state using a unique `thread_id`.

The user's answers are passed through `Command(resume=answers)`, allowing the graph to resume the same workflow. Clarification is limited to two rounds to prevent indefinite loops. An optional second interruption allows users to approve or modify the search plan before job retrieval.

## 3. Real-World Execution Observations

A live application run for **Data Analyst, Bangalore, India**, on 13 December 2026 produced the following results:

- Job postings fetched: 149
- Relevant postings analysed: 50
- Distinct employers: 42
- Postings published within the last 14 days: 92%
- Salary disclosure rate: 2%
- Search broadening retries: 0

The agent identified insufficient salary evidence and avoided recommending an unsupported salary band.

For the ambiguous request **Engineer, Texas**, the application correctly paused and requested clarification about the engineering discipline and geographical scope.

These observations demonstrate direct execution for clear requests and human intervention for ambiguous requests.

## 4. Failure Modes and Limitations

- Short Adzuna description snippets may underestimate skill demand.
- Title-based relevance filtering may exclude unusual job titles or include loosely related positions.
- Limited salary disclosures reduce compensation confidence.
- Salary period normalization relies on documented heuristics.
- Hiring outlook uses demand-side evidence without candidate-supply data.
- `MemorySaver` does not preserve paused workflows across application restarts.

## 5. Future Improvements

With additional development time, I would introduce persistent checkpointing, long-term user preference memory, semantic relevance filtering, multiple job data sources, improved salary normalization, and systematic evaluation against manually validated market briefs.

The primary objective would be to improve evidence coverage and analytical reliability rather than simply increase the number of features.