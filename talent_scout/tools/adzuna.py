"""The jobs API as a LangChain @tool (Adzuna). The model decides how to call it; we guard the edges.

response_format="content_and_artifact": the *content* is a short summary the model reads, the *artifact*
is the full list of normalised postings, which the graph node collects directly (so raw job data never
has to round-trip through the LLM context).
"""
from __future__ import annotations

import html
import os
import re
import time
from typing import Callable

import requests
from langchain_core.tools import tool

from ..salary import NATIVE_CURRENCY

BASE_URL = "https://api.adzuna.com/v1/api/jobs"
_TRANSIENT = {429, 500, 502, 503, 504}


def _default_http_get(url: str, params: dict):
    return requests.get(url, params=params, timeout=20)


def _clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def _normalize(r: dict) -> dict:
    return {
        "id": str(r.get("id")),
        "title": _clean(r.get("title")),
        "company": _clean((r.get("company") or {}).get("display_name")) or "Unknown",
        "location": _clean((r.get("location") or {}).get("display_name")),
        "salary_min": r.get("salary_min"),
        "salary_max": r.get("salary_max"),
        "salary_predicted": str(r.get("salary_is_predicted", "0")) == "1",
        "description": _clean(r.get("description")),  # Adzuna returns a snippet (~500 chars), not the full JD
        "created": r.get("created"),
        "url": r.get("redirect_url"),
        "contract_time": r.get("contract_time"),
        "category": (r.get("category") or {}).get("label"),
    }


def _get_with_retry(http_get: Callable, url: str, params: dict, sleep: Callable, attempts: int = 3):
    """Returns (json, error_string). Retries 429/5xx/timeouts with exponential backoff."""
    last = "unknown error"
    for i in range(attempts):
        try:
            resp = http_get(url, params)
        except requests.RequestException as e:
            last = f"network error ({type(e).__name__})"
        else:
            if resp.status_code == 200:
                try:
                    return resp.json(), None
                except ValueError:
                    last = "invalid JSON in response"
            elif resp.status_code in _TRANSIENT:
                last = f"HTTP {resp.status_code} (rate limit/server)"
                retry_after = resp.headers.get("Retry-After") if getattr(resp, "headers", None) else None
                if retry_after and retry_after.isdigit():
                    sleep(min(10, int(retry_after)))
                    continue
            else:
                return None, f"HTTP {resp.status_code}: {resp.text[:160]}"
        if i < attempts - 1:
            sleep(min(10, 2**i))
    return None, f"{last} after {attempts} attempts"


def make_search_jobs_tool(http_get: Callable = _default_http_get, sleep: Callable = time.sleep):
    @tool(response_format="content_and_artifact")
    def search_jobs(
        what: str, where: str = "", country: str = "us", page: int = 1, max_days_old: int = 30
    ) -> tuple[str, list[dict]]:
        """Search real, current job postings (Adzuna). Returns up to 50 postings per page.

        Args:
            what: job title / keywords, e.g. "data analyst".
            where: location text, e.g. "Bangalore" or "Texas" ('' for country-wide).
            country: two-letter country code: us, gb, in, au, ca, de, fr, nl, it, es, pl, br, mx, nz, sg, za, at, be, ch.
            page: result page, 1-10 (50 postings per page).
            max_days_old: only postings created within this many days.
        """
        app_id, app_key = os.getenv("ADZUNA_APP_ID"), os.getenv("ADZUNA_APP_KEY")
        if not app_id or not app_key:
            return "CONFIG_ERROR: ADZUNA_APP_ID / ADZUNA_APP_KEY are not set.", []
        country = (country or "").lower()
        if country not in NATIVE_CURRENCY:
            return f"ERROR: unsupported country '{country}'.", []
        page = max(1, min(int(page), 10))
        params = {
            "app_id": app_id, "app_key": app_key, "results_per_page": 50, "what": what,
            "max_days_old": max(1, int(max_days_old)), "sort_by": "date",
            "content-type": "application/json",
        }
        if where:
            params["where"] = where
        data, err = _get_with_retry(http_get, f"{BASE_URL}/{country}/search/{page}", params, sleep)
        if err:
            return f"ERROR: jobs API failed for what='{what}' page={page}: {err}", []
        rows = [_normalize(r) for r in data.get("results", [])]
        total = data.get("count", "?")
        return (
            f"{len(rows)} postings returned for what='{what}' where='{where}' page={page}; "
            f"API reports ~{total} total matches. {'Page is full: more pages may exist.' if len(rows) >= 50 else 'Last page.'}",
            rows,
        )

    return search_jobs


search_jobs = make_search_jobs_tool()
