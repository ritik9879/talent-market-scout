"""Dedupe + relevance flagging for fetched postings (deterministic, no LLM)."""
from __future__ import annotations

import math
import re

_STOP = {"the", "and", "of", "for", "a", "an", "in", "at", "to", "with", "sr", "jr", "senior", "junior", "lead", "principal"}


def _tokens(text: str) -> set[str]:
    toks = re.findall(r"[a-z0-9+#.]+", (text or "").lower())
    return {t[:-1] if len(t) > 3 and t.endswith("s") else t for t in toks if t not in _STOP}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def is_relevant(title: str, variants: list[str]) -> bool:
    """A posting is relevant if its title contains >=60% of the tokens of at least one title variant."""
    t = _tokens(title)
    for v in variants:
        vt = _tokens(v)
        if vt and len(vt & t) >= math.ceil(0.6 * len(vt)):
            return True
    return False


def merge_postings(existing: list[dict], new: list[dict], variants: list[str]) -> list[dict]:
    """Dedupe by API id AND by (title, company, location) - the same job is often syndicated under new ids."""
    seen_ids, seen_keys, out = set(), set(), []
    for p in [*existing, *new]:
        key = (_norm(p.get("title")), _norm(p.get("company")), _norm(p.get("location")))
        if p.get("id") in seen_ids or key in seen_keys:
            continue
        seen_ids.add(p.get("id"))
        seen_keys.add(key)
        out.append({**p, "relevant": is_relevant(p.get("title", ""), variants)})
    return out
