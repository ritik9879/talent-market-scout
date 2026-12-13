# Talent Market Scout Agent

### AI-Powered Talent Market Intelligence | Human-in-the-Loop Agent

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://talent-market-scout-ritik.streamlit.app/)
![Python](https://img.shields.io/badge/Python-3.14-blue)
![LangGraph](https://img.shields.io/badge/Framework-LangGraph-green)
![Gemini](https://img.shields.io/badge/LLM-Google%20Gemini-blue)
![Tests](https://img.shields.io/badge/Tests-16%20Passed-brightgreen)
![Deployment](https://img.shields.io/badge/Deployment-Streamlit%20Cloud-red)

## 1. Project Overview

Talent Market Scout is an AI-powered, human-in-the-loop recruitment
intelligence agent that transforms natural-language hiring requests
into structured, evidence-backed talent market briefs.

Instead of manually searching multiple job listings, recruiters can
provide a job role and location. The agent retrieves real job postings,
analyses market demand, identifies frequently requested skills,
evaluates compensation evidence, and generates actionable hiring
recommendations.

The system uses LangGraph for agent orchestration, LangChain for
LLM integration and tool calling, Google Gemini for intelligent
analysis, and the Adzuna API for real-world job market data.

The application supports both a command-line interface and a
Streamlit web interface.

## 2. Live Demo

**Live Application:**  
https://talent-market-scout-ritik.streamlit.app/

**GitHub Repository:**  
https://github.com/ritik9879/talent-market-scout

### Try the Application

| Job Role | Location | Currency |
|---|---|---|
| Data Analyst | Bangalore, India | INR |
| Engineer | Texas, USA | USD |

The first request demonstrates the direct execution workflow.

The second request demonstrates the human-in-the-loop clarification
workflow, where the agent pauses to collect additional information.

> Market briefs may take a few minutes to generate because the
> application performs live API requests and multiple LLM operations.

## 3. Problem Statement

Recruiters and hiring managers often face challenges when researching
job markets, including:

- Unstructured and incomplete hiring requirements.
- Time-consuming manual job market research.
- Limited salary transparency.
- Difficulty identifying relevant technical skills.
- Lack of evidence-backed hiring recommendations.
- Inconsistent information across job postings.

Talent Market Scout addresses these challenges through an intelligent
agent that combines automated research, human clarification,
deterministic statistical analysis, and structured reporting.

## 4. Key Features

- Natural-language hiring request processing.
- Human-in-the-loop clarification for ambiguous requests.
- Optional human approval of the search plan.
- Real-world job postings through the Adzuna API.
- LLM-powered tool calling.
- Conditional routing using LangGraph.
- Automatic search broadening when evidence is insufficient.
- Job relevance filtering and deduplication.
- Parallel batch analysis using LangGraph Send.
- Salary normalization and compensation analysis.
- Technical skill extraction and frequency analysis.
- Employer and hiring demand analysis.
- Evidence-based confidence levels.
- Structured JSON and Markdown reports.
- API retry and error-handling mechanisms.
- Deterministic fallback when LLM operations fail.
- Interactive Streamlit web application.

## 5. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application development |
| LangGraph | Agent workflow and state management |
| LangChain | LLM integration and tool calling |
| Google Gemini | Intelligent analysis and narrative generation |
| Adzuna API | Real-world job market data |
| Pydantic | Structured data validation |
| Streamlit | Interactive web interface |
| Pytest | Automated testing |
| JSON | Machine-readable output |
| Markdown | Human-readable market briefs |
| Git and GitHub | Version control |
| Streamlit Community Cloud | Application deployment |

## 6. System Architecture

```mermaid
flowchart TD
    S([START]) --> intake
    intake --> check_clarity

    check_clarity -- "Unclear and rounds < 2" --> clarify["Human clarification - Interrupt 1"]
    clarify -- "Resume with answers" --> check_clarity

    check_clarity -- "Clear or rounds exhausted" --> plan_search

    plan_search -- "Approval required" --> approve_plan["Plan approval - Interrupt 2"]
    plan_search -- "Approval not required" --> fetch_postings
    approve_plan --> fetch_postings

    fetch_postings -- "Relevant < 30 and retries < 2" --> broaden_search
    broaden_search --> fetch_postings

    fetch_postings -- "Enough evidence or retries exhausted" --> analyse_prep

    analyse_prep -- "Send x N parallel batches" --> analyse_batch
    analyse_batch --> aggregate
    analyse_prep -- "No postings" --> aggregate

    aggregate --> write_brief
    write_brief --> E([END])
```

Routing decisions are implemented directly within the graph through:

- `route_after_clarity`
- `route_after_plan`
- `route_after_fetch`
- `fan_out`

The `fan_out` function emits LangGraph `Send` objects to distribute
analysis across parallel batches.

## 7. Agent Workflow

### Step 1: Request Intake

The user provides a hiring request containing a job role, location,
and optional details such as seniority, work arrangement, and currency.

### Step 2: Clarity Check

The LLM evaluates whether the hiring request contains sufficient
information to begin market research.

### Step 3: Human-in-the-Loop Clarification

If the request is ambiguous, the graph pauses using `interrupt()`
and asks relevant clarification questions.

The user provides answers, and the graph resumes from its saved state.

### Step 4: Search Planning

The agent creates a structured search plan containing:

- Target country.
- Job title variants.
- Geographic location.
- Search date window.
- Target number of relevant postings.

The user can optionally review and approve this plan.

### Step 5: Job Data Retrieval

The agent invokes the Adzuna search tool to retrieve real-world
job postings.

Retrieved postings are deduplicated and checked for relevance.

### Step 6: Automatic Search Broadening

If fewer than 30 relevant postings are found, the agent attempts
to broaden its search.

A maximum of two broadening retries prevents uncontrolled loops.

### Step 7: Parallel Analysis

Relevant postings are divided into batches of 40.

LangGraph Send distributes the batches for parallel analysis,
with a configurable maximum of 600 analysed postings.

### Step 8: Statistical Aggregation

Python computes market statistics, including:

- Relevant posting counts.
- Unique employer counts.
- Salary disclosure percentages.
- Median compensation.
- Salary quartiles.
- Skill frequencies.
- Posting freshness.
- Employer concentration.

### Step 9: Market Brief Generation

The agent generates a structured market intelligence report
containing findings, confidence levels, recommendations,
hiring outlook, evidence, and execution notes.

## 8. Human-in-the-Loop Implementation

The application implements two human interaction points.

### Interrupt 1: Request Clarification

For an ambiguous request such as:

    Engineer, Texas

The agent may ask:

1. What type of engineer are you looking to hire?
2. Are you targeting a specific city or the entire state?

Example user responses:

    Software Engineer
    Whole state of Texas

The graph resumes using:

    Command(resume=answers)

The `MemorySaver` checkpointer maintains execution state
for each unique `thread_id`.

The clarification loop is limited to two rounds.
If ambiguity remains, the agent proceeds with documented assumptions.

### Interrupt 2: Search Plan Approval

The optional approval stage allows the user to review the search
plan before the agent retrieves job postings.

The user can approve the plan or provide supported overrides.

This provides greater transparency and control over the research
process.

## 9. Agent State Management

The shared graph state is defined in `talent_scout/state.py`.

| State Field | Purpose |
|---|---|
| `role`, `location`, `details` | Hiring request and optional requirements |
| `require_plan_approval` | Enables optional search plan approval |
| `request_clear` | Indicates whether clarification is required |
| `pending_questions` | Questions awaiting user responses |
| `clarifications` | Stores user answers |
| `clarify_rounds` | Limits clarification attempts |
| `search_plan` | Structured search strategy |
| `postings` | Retrieved and deduplicated job postings |
| `retry_count` | Controls search broadening attempts |
| `fetch_errors` | Records retrieval failures |
| `fatal_error` | Handles unrecoverable failures |
| `batch_results` | Collects parallel analysis results |
| `stats` | Deterministically computed statistics |
| `brief` | Structured final market brief |
| `brief_markdown` | Human-readable report |
| `assumptions`, `notes` | Execution audit trail |

Parallel batch results are collected using an `operator.add` reducer.

## 10. Design Decisions

### Evidence-Backed Intelligence

The LLM generates explanations and recommendations, while Python
computes numerical statistics and confidence levels.

This separation reduces the risk of fabricated numerical findings.

The final report includes an evidence block supporting the
generated insights.

### Tool Calling

The `search_jobs` function is exposed as a LangChain tool using
`content_and_artifact`.

The LLM selects search variants and pages, while the application
enforces country constraints and tool-call limits.

A deterministic retrieval fallback is available if the model
does not make the required tool calls.

### Skill Extraction

Skills are counted once per posting.

Equivalent skill aliases are normalized where supported,
for example:

    Postgres = PostgreSQL

### Salary Analysis

- Predicted Adzuna salaries are excluded.
- Only disclosed compensation is considered.
- Hourly and monthly compensation is annualized using
  documented heuristics.
- Implausible salary values are excluded.
- Salary statistics include the median and quartiles.
- Insufficient salary evidence is explicitly reported.
- Compensation is reported in the source country's native currency.
- No foreign exchange conversion is performed.

### Confidence Scoring

| Confidence | Supporting Postings |
|---|---|
| High | 30 or more |
| Medium | 10–29 |
| Low | Fewer than 10 |

Salary confidence is capped at Medium when fewer than 20%
of postings disclose compensation or when the middle-50%
salary spread exceeds 60% of the median.

Confidence represents evidence coverage under the application's
rules, not a calibrated statistical probability.

### Parallel Processing

The agent analyses postings in batches of 40 using LangGraph Send.

The default maximum is 600 analysed postings, with the freshest
postings retained when the limit is exceeded.

## 11. Error Handling and Reliability

The application includes:

- API retries with backoff for rate limits, server errors,
  and timeouts.
- Missing API key detection.
- Maximum clarification and search retry limits.
- Structured LLM response validation.
- Optional fallback LLM configuration.
- Deterministic job retrieval fallback.
- Keyword-based skill extraction fallback.
- Computed-facts-only reporting when narrative generation fails.
- Execution warnings and documented assumptions.

These mechanisms allow the system to produce useful partial
results when external services are unavailable.

## 12. Actual Sample Results

The following results were generated during real application
sample runs on December 13, 2026.

### Sample 1: Clear Hiring Request

**Input:** Data Analyst, Bangalore, India

| Metric | Result |
|---|---|
| Postings fetched | 170 |
| Relevant postings analysed | 60 |
| Unique employers | 50 |
| Search window | 30 days |
| Postings published within 14 days | 95% |
| Median posting age | 6.7 days |
| Salary disclosures | 2 |
| Salary disclosure rate | 3.3% |
| Observed median annual salary | INR 1,700,000 |
| Search broadening retries | 0 |
| Clarification required | No |
| Hiring outlook | Competitive |

Frequently mentioned skills included Analytics, Business Intelligence,
SQL, Accounting, and Reporting.

The system correctly avoided recommending a salary band because
only two postings disclosed compensation.

Sample outputs:

- [Markdown Brief](samples/01_clear_data_analyst_bangalore/brief.md)
- [JSON Brief](samples/01_clear_data_analyst_bangalore/brief.json)
- [Clarification Record](samples/01_clear_data_analyst_bangalore/questions.json)

### Sample 2: Ambiguous Hiring Request

**Initial Input:** Engineer, Texas

**Clarified Input:** Software Engineer, entire state of Texas, USA

| Metric | Result |
|---|---|
| Postings fetched | 110 |
| Relevant postings analysed | 39 |
| Unique employers | 24 |
| Search window | 30 days |
| Postings published within 14 days | 100% |
| Median posting age | 0.5 days |
| Salary disclosures | 16 |
| Salary disclosure rate | 41% |
| Observed median annual salary | USD 165,100 |
| Middle-50% salary band | USD 145,775–170,488 |
| Search broadening retries | 0 |
| Clarification required | Yes |
| Hiring outlook | Competitive |

Frequently mentioned skills included Generative AI, DevOps,
Machine Learning, Python, and AWS.

The agent successfully paused, collected clarification answers,
resumed execution, and generated the market brief.

Sample outputs:

- [Markdown Brief](samples/02_ambiguous_engineer_texas/brief.md)
- [JSON Brief](samples/02_ambiguous_engineer_texas/brief.json)
- [Clarification Record](samples/02_ambiguous_engineer_texas/questions.json)

> These results represent the postings retrieved during specific
> sample runs, not the entire labour market. Live results may
> change depending on posting availability and search execution.

## 13. Output Structure

Each generated market brief contains:

1. Executive summary.
2. Market insights.
3. Evidence confidence levels.
4. Supporting posting counts.
5. Compensation analysis.
6. Frequently mentioned skills.
7. Hiring recommendations.
8. Hiring outlook.
9. Execution notes and assumptions.
10. Supporting evidence.

Reports are available in JSON and Markdown formats.

The Streamlit application also supports downloading the JSON brief.

## 14. Project Structure

```text
talent-market-scout/
│
├── app.py
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
│
├── docs/
│   ├── WRITEUP.md
│   └── screenshots/
│       ├── 01_home.png
│       ├── 02_clarification.png
│       ├── 03_market_brief.png
│       ├── 04_insights.png
│       └── 05_evidence.png
│
├── scripts/
│   └── run_samples.py
│
├── talent_scout/
│   ├── __init__.py
│   ├── graph.py
│   ├── state.py
│   ├── schemas.py
│   ├── config.py
│   ├── llm.py
│   ├── prompts.py
│   ├── postings.py
│   ├── skills.py
│   ├── salary.py
│   ├── stats.py
│   ├── brief.py
│   ├── render.py
│   ├── runner.py
│   ├── cli.py
│   │
│   └── tools/
│       ├── __init__.py
│       └── adzuna.py
│
├── samples/
│   ├── 01_clear_data_analyst_bangalore/
│   │   ├── brief.json
│   │   ├── brief.md
│   │   └── questions.json
│   │
│   └── 02_ambiguous_engineer_texas/
│       ├── brief.json
│       ├── brief.md
│       └── questions.json
│
└── tests/
    ├── __init__.py
    ├── stubs.py
    └── test_graph.py
```

## 15. Installation and Setup

### Prerequisites

- Python
- Git
- Adzuna API credentials
- API credentials for a supported LLM provider

The application was tested locally using Python 3.14.

### Step 1: Clone the Repository

```bash
git clone https://github.com/ritik9879/talent-market-scout.git
cd talent-market-scout
```

### Step 2: Create a Virtual Environment

macOS or Linux:

```bash
python -m venv .venv
source .venv/bin/activate
```

Windows:

```bash
python -m venv .venv
.venv\Scripts\activate
```

### Step 3: Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

macOS or Linux:

```bash
cp .env.example .env
```

Windows:

```bash
copy .env.example .env
```

Add the required credentials to the `.env` file:

```env
ADZUNA_APP_ID=your_adzuna_app_id
ADZUNA_APP_KEY=your_adzuna_app_key

LLM_PROVIDER=google
LLM_MODEL=gemini-3.8-flash
GOOGLE_API_KEY=your_google_api_key
```

The model shown above was used during the successful sample runs.
Select a compatible model available to your API account if needed.

The application also supports Anthropic and OpenAI providers
through its LLM configuration.

### Obtain API Credentials

- Adzuna: https://developer.adzuna.com/
- Google Gemini: https://aistudio.google.com/apikey
- Anthropic: https://console.anthropic.com/
- OpenAI: https://platform.openai.com/api-keys

Never commit actual API credentials to GitHub.

## 16. Running the Application

### Option 1: Streamlit Web Application

```bash
python -m streamlit run app.py
```

Open the local application:

    http://localhost:8501

### Option 2: Command-Line Interface

Clear request:

```bash
python -m talent_scout.cli "Data Analyst" "Bangalore"
```

Ambiguous request with optional plan approval:

```bash
python -m talent_scout.cli "Engineer" "Texas" --approve-plan
```

Save output to a specific directory:

```bash
python -m talent_scout.cli "Data Analyst" "Bangalore" --out samples/01_clear_data_analyst_bangalore
```

### Option 3: Generate Sample Reports

```bash
python -m scripts.run_samples
```

The script executes both the clear and ambiguous request workflows.

Generated reports and clarification records are saved inside
the `samples/` directory.

## 17. Automated Testing

Run the automated test suite:

```bash
python -m pytest -q
```

### Actual Test Result

```text
................                         [100%]
16 passed in 0.47s
```

| Metric | Result |
|---|---|
| Total tests | 16 |
| Passed | 16 |
| Failed | 0 |
| Test pass rate | 100% |

The automated tests use stub LLM responses and fake HTTP
responses, allowing offline execution without API credentials.

Live sample runs provide additional evidence of external API
integration and human-in-the-loop execution.

## 18. Deployment

The application is deployed using Streamlit Community Cloud.

| Configuration | Value |
|---|---|
| Platform | Streamlit Community Cloud |
| Repository | ritik9879/talent-market-scout |
| Branch | main |
| Entry point | app.py |
| Credentials | Streamlit Secrets |

**Live URL:**

https://talent-market-scout-ritik.streamlit.app/

API credentials should be configured through Streamlit Secrets
rather than committed to the repository.

## 19. Known Limitations

- Adzuna provides approximately 500-character job description
  snippets, which may cause skill extraction to undercount
  requirements appearing later in the full description.

- Relevance filtering uses title-token matching with a 60%
  threshold, which may miss unusual job titles or retain
  loosely related postings.

- Adzuna supports a limited number of countries. Unsupported
  locations currently default to the US with a recorded assumption.

- Salary disclosure varies considerably across markets.

- Salary annualization relies on documented approximations.

- No foreign exchange conversion is implemented.

- Hiring outlook is inferred from demand-side evidence only.
  Candidate availability and supply-side statistics are not included.

- The competitive outlook is a directional indicator, not a
  definitive measurement of hiring difficulty.

- MemorySaver stores state in-process. A server restart can
  remove paused execution state.

- Application response time depends on external API availability,
  LLM latency, and the number of postings analysed.

## 20. Future Improvements

Potential extensions include:

- Persistent checkpoint storage using SQLite or PostgreSQL.
- Additional job market data providers.
- Full job description analysis where permitted.
- Advanced semantic relevance filtering.
- Historical hiring trend analysis.
- Candidate supply and demand comparison.
- Additional visualization and reporting capabilities.
- Improved caching and execution performance.
- Configurable currency conversion.

## 21. Technical Documentation

Additional implementation details and architectural decisions
are available in:

[Technical Write-up](docs/WRITEUP.md)

## 22. Conclusion

Talent Market Scout demonstrates how an agentic AI system can
combine real-world data retrieval, human-in-the-loop interaction,
conditional graph routing, parallel processing, deterministic
statistics, and LLM-generated explanations.

The system prioritizes evidence-backed findings, transparent
assumptions, and graceful failure handling rather than
unsupported market predictions.

The completed application includes a working agent workflow,
two real sample executions, automated tests, structured reports,
technical documentation, and a deployed web interface.

## 23. Application Screenshots

Screenshots captured from the deployed Streamlit application. The clarification screenshot demonstrates the human-in-the-loop pause; the market brief screenshots show a separate Data Analyst run.

### 1. Application Home Page

![Application Home Page](docs/screenshots/01_home.png)

### 2. Human-in-the-Loop Clarification

![Human-in-the-Loop Clarification](docs/screenshots/02_clarification.png)

### 3. Generated Talent Market Brief

![Generated Talent Market Brief](docs/screenshots/03_market_brief.png)

### 4. Insights and Recommendations

![Insights and Recommendations](docs/screenshots/04_insights.png)

### 5. Evidence and JSON Export

![Evidence and JSON Export](docs/screenshots/05_evidence.png)

## 24. Author

**Ritik Raj**

AI/ML and Software Engineering Enthusiast

- GitHub: https://github.com/ritik9879
- LinkedIn: https://www.linkedin.com/in/ritik-raj-b201ab25b/
- Project: https://github.com/ritik9879/talent-market-scout
- Live Demo: https://talent-market-scout-ritik.streamlit.app/

---

Developed as an AI Agent Technical Assessment.

Built with Python, LangGraph, LangChain, Google Gemini,
Adzuna API, and Streamlit.
