import pytest
from langgraph.checkpoint.memory import MemorySaver

from talent_scout import runner
from talent_scout.graph import build_graph
from talent_scout.llm import Models
from talent_scout.salary import normalize_salary
from talent_scout.skills import canonical, lexicon_extract
from tests.stubs import StubChat, make_http
from talent_scout.tools.adzuna import make_search_jobs_tool


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    monkeypatch.setenv("ADZUNA_APP_ID", "x")
    monkeypatch.setenv("ADZUNA_APP_KEY", "y")


def graph(http=None, chat=None):
    chat = chat or StubChat()
    tool = make_search_jobs_tool(http or make_http(), sleep=lambda s: None)
    return build_graph(Models(chat, retry_wait=False), tool, MemorySaver()), chat


def test_clear_request_skips_pause():
    g, chat = graph()
    cfg = runner.new_config()
    res = runner.start(g, cfg, "Data Analyst", "Bangalore")
    assert runner.pending_interrupt(g, cfg) is None
    b = res["brief"]
    assert b["run_notes"]["questions_asked"] == []
    assert b["evidence"]["n_relevant"] >= 30
    assert b["hiring_outlook"]["rating"] in {"Favourable", "Competitive", "Hard to fill"}
    assert {i["dimension"] for i in b["insights"]} >= {"demand", "compensation", "skills"}
    assert all(i["confidence"] in {"High", "Medium", "Low"} and i["n_postings"] >= 0 for i in b["insights"])
    # alias merge: "Postgres" must appear once, as PostgreSQL, counted once per posting
    names = {s["skill"]: s["n_postings"] for s in b["evidence"]["top_skills"]}
    assert "PostgreSQL" in names and "Postgres" not in names
    assert names["PostgreSQL"] <= b["evidence"]["n_analysed"]
    assert "## Hiring outlook" in res["brief_markdown"]


def test_ambiguous_request_pauses_and_resumes_same_thread():
    g, chat = graph()
    cfg = runner.new_config()
    runner.start(g, cfg, "Engineer", "Texas")
    pending = runner.pending_interrupt(g, cfg)
    assert pending["type"] == "clarify" and len(pending["questions"]) == 2
    res = runner.resume(g, cfg, ["Data Analyst", "Whole state"])
    assert runner.pending_interrupt(g, cfg) is None
    qa = res["brief"]["run_notes"]["questions_asked"]
    assert [x["answer"] for x in qa] == ["Data Analyst", "Whole state"]


def test_vague_answer_reasks_then_stops_after_max_rounds():
    chat = StubChat(ambiguous_roles=("engineer",))
    g, _ = graph(chat=chat)
    # make the checker always unclear, even after answers
    orig = chat.with_structured_output
    from talent_scout.schemas import ClarityCheck
    from langchain_core.runnables import RunnableLambda

    def always_unclear(schema):
        if schema is ClarityCheck:
            return RunnableLambda(lambda m: ClarityCheck(is_clear=False, questions=["Which one?"]))
        return orig(schema)
    chat.with_structured_output = always_unclear
    cfg = runner.new_config()
    runner.start(g, cfg, "Engineer", "Texas")
    runner.resume(g, cfg, "not sure")
    assert runner.pending_interrupt(g, cfg)["round"] == 2
    res = runner.resume(g, cfg, "anything")
    assert runner.pending_interrupt(g, cfg) is None  # loop guard: proceeds with assumptions
    assert any("ambiguous" in a for a in res["brief"]["run_notes"]["assumptions"])


def test_sparse_results_broaden_twice_then_continue():
    g, _ = graph(http=make_http(n_jobs=8))
    cfg = runner.new_config()
    res = runner.start(g, cfg, "Data Analyst", "Bangalore")
    n = res["brief"]["run_notes"]
    assert n["retries_used"] == 2
    assert any("directional" in w for w in n["warnings"])
    assert all(i["confidence"] == "Low" for i in res["brief"]["insights"] if i["dimension"] == "demand")


def test_api_errors_do_not_crash():
    g, _ = graph(http=make_http(status=503))
    res = runner.start(g, runner.new_config(), "Data Analyst", "Bangalore")
    b = res["brief"]
    assert b["evidence"]["n_relevant"] == 0
    assert b["hiring_outlook"]["reason"].startswith("No postings")
    assert any("jobs API failed" in w for w in b["run_notes"]["warnings"])


def test_missing_api_key_is_reported_not_retried(monkeypatch):
    monkeypatch.delenv("ADZUNA_APP_ID")
    g, chat = graph()
    res = runner.start(g, runner.new_config(), "Data Analyst", "Bangalore")
    assert res["brief"]["run_notes"]["retries_used"] == 0
    assert "CONFIG_ERROR" in res["brief"]["run_notes"]["warnings"][0]


def test_large_result_set_is_batched(monkeypatch):
    import talent_scout.config as C
    monkeypatch.setattr(C, "BATCH_SIZE", 25)
    g, chat = graph(http=make_http(n_jobs=50))
    res = runner.start(g, runner.new_config(), "Data Analyst", "Bangalore")
    assert chat.calls.count("SkillBatch") >= 2
    assert len({b["batch_id"] for b in res["batch_results"]}) >= 2


def test_llm_failures_fall_back_gracefully():
    g, _ = graph(chat=StubChat(fail={"SkillBatch", "BriefDraft", "ClarityCheck", "SearchPlan"}))
    res = runner.start(g, runner.new_config(), "Data Analyst", "Bangalore")
    b = res["brief"]
    assert b["evidence"]["top_skills"]  # lexicon fallback found SQL/Python in descriptions
    assert any("lexicon" in w for w in b["run_notes"]["warnings"])
    assert b["hiring_outlook"]["rating"] == "Competitive"


def test_plan_approval_pause_and_edit():
    g, _ = graph()
    cfg = runner.new_config()
    runner.start(g, cfg, "Data Analyst", "Bangalore", approve_plan=True)
    p = runner.pending_interrupt(g, cfg)
    assert p["type"] == "approve_plan"
    res = runner.resume(g, cfg, {"max_days_old": 14})
    assert res["brief"]["run_notes"]["search_plan"]["max_days_old"] == 14


def test_no_salary_data():
    g, _ = graph(http=make_http(salary=False))
    b = runner.start(g, runner.new_config(), "Data Analyst", "Bangalore")["brief"]
    assert b["recommendations"]["salary_band"] is None
    assert b["evidence"]["salary"]["disclosure_share"] == 0


@pytest.mark.parametrize("lo,hi,cur,expect", [
    (800000, 1200000, "INR", ("ok", 1_000_000)), (30, 40, "USD", ("converted_hourly", 35 * 2080)),
    (50000, 70000, "INR", ("converted_monthly", 60000 * 12)), (0, None, "USD", ("excluded", None)),
    (500, 600, "USD", ("excluded", None))])
def test_salary_normalisation(lo, hi, cur, expect):
    mid, status = normalize_salary(lo, hi, cur)
    assert (status, mid) == expect


def test_skill_merge_and_lexicon():
    assert canonical("Postgres")[0] == canonical("PostgreSQL")[0]
    assert set(lexicon_extract("We use Postgres, Power BI and Python 3.")) >= {"PostgreSQL", "Power BI", "Python"}
