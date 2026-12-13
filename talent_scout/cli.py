"""CLI: python -m talent_scout.cli "Data Analyst" "Bangalore" [--approve-plan] [--out samples/data_analyst_bangalore]"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import runner


def run(graph, role, location, details=None, approve_plan=False, answers=None, ask=input, out_dir=None, echo=print):
    """Drive the graph to completion, answering each pause from `answers` (scripted) or `ask` (interactive)."""
    cfg = runner.new_config()
    result = runner.start(graph, cfg, role, location, details, approve_plan)
    scripted = list(answers or [])
    while (pending := runner.pending_interrupt(graph, cfg)) is not None:
        if pending["type"] == "clarify":
            echo(f"\n[?] I need a bit more detail (round {pending['round']}):")
            qs = pending["questions"]
            if scripted:
                reply = [scripted.pop(0) for _ in qs if scripted]
                for q, a in zip(qs, reply):
                    echo(f"  - {q}\n    > {a}")
            else:
                reply = [ask(f"  - {q}\n    > ") for q in qs]
            result = runner.resume(graph, cfg, reply)
        else:  # approve_plan
            echo("\n[?] Proposed search plan:\n" + json.dumps(pending["plan"], indent=2))
            raw = scripted.pop(0) if scripted else ask("Press Enter to approve, or paste JSON overrides: ")
            result = runner.resume(graph, cfg, json.loads(raw) if raw.strip().startswith("{") else True)
    if out_dir:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "brief.json").write_text(json.dumps(result["brief"], indent=2))
        (out / "brief.md").write_text(result["brief_markdown"])
        (out / "questions.json").write_text(json.dumps(result["brief"]["run_notes"]["questions_asked"], indent=2))
    return result


def main():
    ap = argparse.ArgumentParser(description="Talent Market Scout agent")
    ap.add_argument("role")
    ap.add_argument("location")
    ap.add_argument("--seniority")
    ap.add_argument("--work-mode", choices=["remote", "on-site", "hybrid"])
    ap.add_argument("--currency")
    ap.add_argument("--approve-plan", action="store_true", help="second pause: review/edit the search plan")
    ap.add_argument("--answer", action="append", help="scripted answer to a clarifying question (repeatable)")
    ap.add_argument("--out", help="folder to save brief.json / brief.md / questions.json")
    a = ap.parse_args()
    from .graph import default_graph
    details = {k: v for k, v in {"seniority": a.seniority, "work_mode": a.work_mode, "currency": a.currency}.items() if v}
    res = run(default_graph(), a.role, a.location, details, a.approve_plan, a.answer, out_dir=a.out)
    print("\n" + res["brief_markdown"])


if __name__ == "__main__":
    main()
