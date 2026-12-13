"""Thin helpers shared by the CLI and the Streamlit UI for the pause/resume protocol."""
from __future__ import annotations

import uuid

from langgraph.types import Command


def new_config() -> dict:
    return {"configurable": {"thread_id": str(uuid.uuid4())}}


def start(graph, config: dict, role: str, location: str, details: dict | None = None, approve_plan: bool = False):
    return graph.invoke({"role": role, "location": location, "details": details or {},
                         "require_plan_approval": approve_plan}, config)


def resume(graph, config: dict, value):
    return graph.invoke(Command(resume=value), config)


def pending_interrupt(graph, config: dict) -> dict | None:
    """The payload of the active interrupt (None if the run finished). Works from the checkpoint, so it also
    survives a page reload as long as the checkpointer and thread_id are kept."""
    snap = graph.get_state(config)
    for task in snap.tasks:
        if task.interrupts:
            return task.interrupts[0].value
    return None
