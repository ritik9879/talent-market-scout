"""The Talent Market Scout graph.

intake -> check_clarity --(unclear)--> clarify [interrupt] --> check_clarity
                        --(clear)----> plan_search --(optional)--> approve_plan [interrupt]
                                           --> fetch_postings --(too few)--> broaden_search --> fetch_postings
                                           --> analyse_prep --Send x N--> analyse_batch --> aggregate --> write_brief
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send, interrupt

from . import config as C
from . import prompts as P
from .brief import build_brief
from .llm import Models
from .postings import merge_postings
from .render import to_markdown
from .salary import NATIVE_CURRENCY
from .schemas import (BriefDraft, BroadenedPlan, ClarityCheck, SearchPlan, SkillBatch, Stats, SalaryStats)
from .skills import lexicon_extract
from .state import AgentState
from .stats import compute_stats

_COUNTRY_HINTS = {"india": "in", "bangalore": "in", "bengaluru": "in", "mumbai": "in", "delhi": "in", "hyderabad": "in",
                  "pune": "in", "chennai": "in", "texas": "us", "california": "us", "new york": "us", "usa": "us",
                  "london": "gb", "uk": "gb", "united kingdom": "gb", "sydney": "au", "australia": "au",
                  "toronto": "ca", "canada": "ca", "berlin": "de", "germany": "de", "singapore": "sg"}


def _align_answers(questions: list[str], answer) -> list[str]:
    """Accept str | list | dict from the resume value and align it to the questions."""
    if isinstance(answer, dict):
        out = [str(answer.get(q, "")) for q in questions]
    elif isinstance(answer, (list, tuple)):
        out = [str(a) for a in answer]
    else:
        text = str(answer or "")
        out = [text] if len(questions) == 1 else [ln.strip() for ln in text.splitlines() if ln.strip()]
    out = (out + [""] * len(questions))[: len(questions)]
    return [a.strip() or "(no answer)" for a in out]


def build_graph(models: Models, jobs_tool, checkpointer=None, now_fn=None):
    now_fn = now_fn or (lambda: datetime.now(timezone.utc))

    # ---------------- nodes ----------------
    def intake(state: AgentState):
        return {"role": (state.get("role") or "").strip(), "location": (state.get("location") or "").strip(),
                "details": state.get("details") or {}, "clarify_rounds": 0, "retry_count": 0}

    def check_clarity(state: AgentState):
        payload = {"role": state["role"], "location": state["location"], "details": state.get("details", {}),
                   "clarifications_so_far": state.get("clarifications", [])}
        try:
            res = models.structured(ClarityCheck).invoke(
                [SystemMessage(P.CLARITY_SYSTEM), HumanMessage(json.dumps(payload))])
        except Exception as e:  # never block the run on the intake check
            return {"request_clear": True, "pending_questions": [],
                    "assumptions": [f"Clarity check unavailable ({type(e).__name__}); request used as written."]}
        questions = [q.strip() for q in res.questions if q.strip()][:3]
        clear = res.is_clear or not questions
        out = {"request_clear": clear, "pending_questions": [] if clear else questions}
        if clear and res.assumptions:
            out["assumptions"] = res.assumptions
        return out

    def clarify(state: AgentState):
        # HUMAN-IN-THE-LOOP #1. interrupt() raises on first pass (checkpoint saved, graph pauses); on resume this
        # node re-runs from the top and interrupt() returns the value passed via Command(resume=...). Keep this
        # node side-effect free before the interrupt.
        qs = state["pending_questions"]
        rnd = state.get("clarify_rounds", 0) + 1
        answer = interrupt({"type": "clarify", "round": rnd, "questions": qs})
        answers = _align_answers(qs, answer)
        return {"clarifications": [{"question": q, "answer": a} for q, a in zip(qs, answers)],
                "clarify_rounds": rnd, "pending_questions": []}

    def plan_search(state: AgentState):
        extra: list[str] = []
        if not state.get("request_clear", True):
            extra.append(f"Request stayed ambiguous after {C.MAX_CLARIFY_ROUNDS} clarification rounds; "
                         "proceeded with a best-guess interpretation.")
        payload = {"role": state["role"], "location": state["location"], "details": state.get("details", {}),
                   "clarifications": state.get("clarifications", [])}
        try:
            plan = models.structured(SearchPlan).invoke([SystemMessage(P.PLAN_SYSTEM), HumanMessage(json.dumps(payload))])
        except Exception as e:
            loc = state["location"].lower()
            country = next((c for k, c in _COUNTRY_HINTS.items() if k in loc), "us")
            plan = SearchPlan(country=country, title_variants=[state["role"]], location=state["location"])
            extra.append(f"Search planning failed ({type(e).__name__}); used a default plan.")
        plan.country = plan.country.lower().strip()
        if plan.country not in NATIVE_CURRENCY:
            extra.append(f"Unsupported country '{plan.country}'; defaulted to 'us'.")
            plan.country = "us"
        plan.title_variants = list(dict.fromkeys(v.strip() for v in plan.title_variants if v.strip()))[:5] or [state["role"]]
        plan.max_days_old = min(180, max(7, plan.max_days_old))
        plan.target_postings = min(500, max(50, plan.target_postings))
        native, wanted = NATIVE_CURRENCY[plan.country], (state.get("details", {}).get("currency") or "").upper()
        if wanted and wanted != native:
            extra.append(f"Requested currency {wanted}, but the data source reports {native}; no FX conversion applied.")
        return {"search_plan": plan.model_dump(), "assumptions": extra}

    def approve_plan(state: AgentState):
        # HUMAN-IN-THE-LOOP #2 (optional). Resume with True/{} to approve, or a dict of SearchPlan overrides.
        decision = interrupt({"type": "approve_plan", "plan": state["search_plan"]})
        if isinstance(decision, dict) and decision:
            try:
                new = SearchPlan(**{**state["search_plan"], **decision})
                return {"search_plan": new.model_dump(), "assumptions": ["Search plan was edited by the user."]}
            except Exception as e:
                return {"notes": [f"Plan edit rejected ({e.__class__.__name__}); original plan kept."]}
        return {}

    def fetch_postings(state: AgentState):
        plan = SearchPlan(**state["search_plan"])
        collected: list[dict] = []
        errors: list[str] = []
        fatal: dict = {}
        budget = {"calls": 0}

        def run(call: dict) -> ToolMessage:
            args = {**call.get("args", {}), "country": plan.country}  # guardrail: model can't wander off-country
            args.setdefault("max_days_old", plan.max_days_old)
            budget["calls"] += 1
            try:
                tm = jobs_tool.invoke({**call, "args": args})
            except Exception as e:
                errors.append(f"Tool call crashed: {type(e).__name__}: {e}")
                return ToolMessage(content=f"ERROR: {e}", tool_call_id=call["id"], name=call["name"])
            collected.extend(getattr(tm, "artifact", None) or [])
            text = str(tm.content)
            if text.startswith("CONFIG_ERROR"):
                fatal["msg"] = text
            elif text.startswith("ERROR"):
                errors.append(text)
            return tm

        llm = models.with_tools([jobs_tool])
        msgs = [SystemMessage(P.FETCH_SYSTEM), HumanMessage(json.dumps(
            {"search_plan": plan.model_dump(), "postings_already_collected": len(state.get("postings", []))}))]
        for _ in range(C.MAX_TOOL_ROUNDS):
            try:
                ai = llm.invoke(msgs)
            except Exception as e:
                errors.append(f"Tool-calling LLM failed ({type(e).__name__}).")
                break
            msgs.append(ai)
            if not ai.tool_calls:
                break
            for call in ai.tool_calls:
                if budget["calls"] >= C.MAX_TOOL_CALLS_PER_FETCH:
                    msgs.append(ToolMessage(content="skipped: tool-call budget reached", tool_call_id=call["id"]))
                else:
                    msgs.append(run(call))
            if fatal or len(collected) >= plan.target_postings:
                break
        if budget["calls"] == 0 and not fatal:  # model never used the tool: deterministic fallback
            errors.append("Model made no tool calls; used deterministic fetch fallback.")
            for i, v in enumerate(plan.title_variants):
                run({"name": "search_jobs", "id": f"fallback-{i}", "type": "tool_call",
                     "args": {"what": v, "where": plan.location, "page": 1}})

        merged = merge_postings(state.get("postings", []), collected, plan.title_variants)
        out = {"postings": merged, "fetch_errors": errors}
        if fatal:
            out["fatal_error"] = fatal["msg"]
        return out

    def broaden_search(state: AgentState):
        attempt = state.get("retry_count", 0) + 1
        plan = SearchPlan(**state["search_plan"])
        try:
            b = models.structured(BroadenedPlan).invoke([SystemMessage(P.BROADEN_SYSTEM), HumanMessage(json.dumps(
                {"attempt": attempt, "plan": plan.model_dump(), "role": state["role"]}))])
            plan.title_variants = list(dict.fromkeys([*plan.title_variants, *b.title_variants]))[:8]
            plan.location, plan.max_days_old, note = b.location, min(180, max(b.max_days_old, plan.max_days_old)), b.explanation
        except Exception:
            plan.max_days_old = min(180, plan.max_days_old * 2)
            note = f"Extended date window to {plan.max_days_old} days (LLM broadening unavailable)."
        return {"search_plan": plan.model_dump(), "retry_count": attempt,
                "assumptions": [f"Broadened search (attempt {attempt}): {note}"]}

    def _selected(state: AgentState) -> list[dict]:
        rel = [p for p in state.get("postings", []) if p.get("relevant")]
        rel.sort(key=lambda p: p.get("created") or "", reverse=True)  # keep the freshest if we must cap
        return rel[: C.MAX_ANALYSED]

    def analyse_prep(state: AgentState):
        sel = _selected(state)
        n_rel = sum(1 for p in state.get("postings", []) if p.get("relevant"))
        notes = []
        if n_rel > len(sel):
            notes.append(f"{n_rel} relevant postings exceeded the cap; analysed the {len(sel)} most recent.")
        return {"notes": notes}

    def analyse_batch(payload: dict):
        batch, bid = payload["postings"], payload["batch_id"]
        by_id = {}
        source = "llm"
        try:
            res = models.structured(SkillBatch).invoke(
                [SystemMessage(P.SKILLS_SYSTEM), HumanMessage(json.dumps(batch))])
            by_id = {r.id: r.skills for r in res.results}
        except Exception:
            source = "lexicon_fallback"
        results = []
        for p in batch:  # anything the LLM skipped/failed gets the deterministic lexicon
            skills = by_id.get(p["id"])
            if skills is None:
                skills = lexicon_extract(f"{p['title']} {p['description']}")
            results.append({"id": p["id"], "skills": skills})
        return {"batch_results": [{"batch_id": bid, "source": source, "results": results}]}

    def aggregate(state: AgentState):
        plan = state.get("search_plan", {})
        currency = NATIVE_CURRENCY.get(plan.get("country", "us"), "USD")
        analysed = _selected(state)
        stats = compute_stats(state.get("postings", []), analysed, state.get("batch_results", []), currency,
                              plan.get("max_days_old", 30), now_fn())
        notes = [f"Batch {b['batch_id']} failed in the LLM; used keyword-lexicon skill extraction."
                 for b in state.get("batch_results", []) if b.get("source") == "lexicon_fallback"]
        return {"stats": stats.model_dump(), "notes": notes}

    def write_brief(state: AgentState):
        stats = Stats(**state["stats"]) if state.get("stats") else Stats(salary=SalaryStats(currency="USD"))
        draft = None
        if stats.n_relevant > 0:
            caveats = []
            if state.get("retry_count"):
                caveats.append(f"Search was broadened {state['retry_count']} time(s).")
            if stats.n_relevant < C.MIN_RELEVANT:
                caveats.append("Low posting volume: treat conclusions as directional.")
            payload = {"role": state["role"], "location": state["location"],
                       "clarifications": state.get("clarifications", []), "caveats": caveats,
                       "evidence": stats.model_dump()}
            try:
                draft = models.structured(BriefDraft).invoke(
                    [SystemMessage(P.BRIEF_SYSTEM), HumanMessage(json.dumps(payload))])
            except Exception as e:
                state = {**state, "notes": [*state.get("notes", []), f"Brief narrative failed ({type(e).__name__}); computed facts only."]}
        brief = build_brief(state, stats, draft, now_fn().isoformat(timespec="seconds"))
        return {"brief": brief.model_dump(), "brief_markdown": to_markdown(brief)}

    # ---------------- routing (conditional edges) ----------------
    def route_after_clarity(state: AgentState) -> str:
        if not state.get("request_clear", True) and state.get("clarify_rounds", 0) < C.MAX_CLARIFY_ROUNDS:
            return "clarify"
        return "plan_search"

    def route_after_plan(state: AgentState) -> str:
        return "approve_plan" if state.get("require_plan_approval") else "fetch_postings"

    def route_after_fetch(state: AgentState) -> str:
        n_rel = sum(1 for p in state.get("postings", []) if p.get("relevant"))
        if (n_rel < C.MIN_RELEVANT and state.get("retry_count", 0) < C.MAX_RETRIES and not state.get("fatal_error")):
            return "broaden_search"
        return "analyse_prep"

    def fan_out(state: AgentState):
        sel = _selected(state)
        if not sel:
            return ["aggregate"]
        compact = [{"id": p["id"], "title": p["title"], "company": p["company"],
                    "description": p["description"][: C.DESC_CHARS]} for p in sel]
        return [Send("analyse_batch", {"batch_id": i // C.BATCH_SIZE, "postings": compact[i:i + C.BATCH_SIZE]})
                for i in range(0, len(compact), C.BATCH_SIZE)]

    # ---------------- wiring ----------------
    g = StateGraph(AgentState)
    for name, fn in [("intake", intake), ("check_clarity", check_clarity), ("clarify", clarify),
                     ("plan_search", plan_search), ("approve_plan", approve_plan), ("fetch_postings", fetch_postings),
                     ("broaden_search", broaden_search), ("analyse_prep", analyse_prep),
                     ("analyse_batch", analyse_batch), ("aggregate", aggregate), ("write_brief", write_brief)]:
        g.add_node(name, fn)
    g.add_edge(START, "intake")
    g.add_edge("intake", "check_clarity")
    g.add_conditional_edges("check_clarity", route_after_clarity, ["clarify", "plan_search"])
    g.add_edge("clarify", "check_clarity")  # resume -> re-check (handles vague answers)
    g.add_conditional_edges("plan_search", route_after_plan, ["approve_plan", "fetch_postings"])
    g.add_edge("approve_plan", "fetch_postings")
    g.add_conditional_edges("fetch_postings", route_after_fetch, ["broaden_search", "analyse_prep"])
    g.add_edge("broaden_search", "fetch_postings")
    g.add_conditional_edges("analyse_prep", fan_out, ["analyse_batch", "aggregate"])
    g.add_edge("analyse_batch", "aggregate")
    g.add_edge("aggregate", "write_brief")
    g.add_edge("write_brief", END)
    return g.compile(checkpointer=checkpointer or MemorySaver())


def default_graph():
    from .llm import default_models
    from .tools import search_jobs
    return build_graph(default_models(), search_jobs)
