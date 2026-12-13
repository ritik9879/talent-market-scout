"""Offline stubs: a fake chat model and a fake Adzuna HTTP layer, so the whole graph runs without keys."""
import json
import re
from datetime import datetime, timedelta, timezone

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.runnables import RunnableLambda

from talent_scout.schemas import (BriefDraft, BroadenedPlan, ClarityCheck, InsightDraft, PostingSkills,
                                  SearchPlan, SkillBatch)


class StubChat:
    def __init__(self, ambiguous_roles=("engineer",), fail=()):
        self.ambiguous_roles, self.fail, self.calls = ambiguous_roles, set(fail), []

    def with_structured_output(self, schema):
        def handler(msgs):
            self.calls.append(schema.__name__)
            if schema.__name__ in self.fail:
                raise RuntimeError("boom")
            payload = msgs[-1].content
            data = json.loads(payload) if payload.startswith("{") else None
            if schema is ClarityCheck:
                vague = data["role"].lower() in self.ambiguous_roles and not data["clarifications_so_far"]
                return ClarityCheck(is_clear=not vague,
                                    questions=["Which kind of engineer?", "Whole state or one city?"] if vague else [],
                                    assumptions=[] if vague else ["Assumed on-site and remote roles both count."])
            if schema is SearchPlan:
                role = data["role"]
                if data["clarifications"]:
                    role = data["clarifications"][0]["answer"]
                return SearchPlan(country="in" if "bangalore" in data["location"].lower() else "us",
                                  title_variants=[role], location=data["location"], target_postings=100)
            if schema is BroadenedPlan:
                p = data["plan"]
                return BroadenedPlan(title_variants=[*p["title_variants"], "analyst"], location="" if data["attempt"] > 1 else p["location"],
                                     max_days_old=p["max_days_old"] * 2, explanation=f"widened (attempt {data['attempt']})")
            if schema is SkillBatch:
                ids = re.findall(r'"id": "([^"]+)"', payload)
                return SkillBatch(results=[PostingSkills(id=i, skills=["Postgres", "SQL", "Python"]) for i in ids])
            if schema is BriefDraft:
                top = data["evidence"]["top_skills"]
                return BriefDraft(
                    summary="Steady demand.", suggested_title="Data Analyst",
                    insights=[InsightDraft(text="SQL is near-universal.", dimension="skills", skill="SQL")],
                    lead_skills=[s["skill"] for s in top[:3]], outlook="Competitive", outlook_reason="Many employers.")
            raise AssertionError(schema)
        return RunnableLambda(handler)

    def bind_tools(self, tools):
        def handler(msgs):
            self.calls.append("tools")
            if "tools" in self.fail:
                raise RuntimeError("tool llm down")
            if any(isinstance(m, ToolMessage) for m in msgs):
                return AIMessage(content="done")
            plan = json.loads(msgs[1].content)["search_plan"]
            calls = [{"name": "search_jobs", "id": f"c{i}", "type": "tool_call",
                      "args": {"what": v, "where": plan["location"], "country": plan["country"]}}
                     for i, v in enumerate(plan["title_variants"])]
            return AIMessage(content="", tool_calls=calls)
        return RunnableLambda(handler)


class FakeResponse:
    def __init__(self, status=200, payload=None, headers=None):
        self.status_code, self._p, self.headers, self.text = status, payload or {}, headers or {}, str(payload)

    def json(self):
        return self._p


def make_http(n_jobs=60, title="Data Analyst", salary=True, status=200, per_variant=True):
    now = datetime.now(timezone.utc)

    def http_get(url, params):
        if status != 200:
            return FakeResponse(status)
        if int(url.rsplit("/", 1)[-1]) > 1:
            return FakeResponse(payload={"results": [], "count": n_jobs})
        what = params["what"]
        base = title if what.lower() in title.lower() else what.title()
        rows = []
        for i in range(min(n_jobs, 50)):
            rows.append({"id": f"{what}-{i}", "title": f"<strong>{base}</strong> {i}", "description": "Need SQL and Python",
                         "company": {"display_name": f"Co{i % 12}"}, "location": {"display_name": "Bangalore"},
                         "created": (now - timedelta(days=i % 20)).isoformat(),
                         "salary_min": 800000 + i * 10000 if salary and i % 2 == 0 else None,
                         "salary_max": 1200000 + i * 10000 if salary and i % 2 == 0 else None,
                         "salary_is_predicted": "0", "redirect_url": "http://x"})
        return FakeResponse(payload={"results": rows, "count": n_jobs})
    return http_get
