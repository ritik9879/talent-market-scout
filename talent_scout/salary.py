"""Salary normalisation: one currency, one period (annual), with explicit exclusion of garbage."""
from __future__ import annotations

# Adzuna reports salaries in the local currency of the country endpoint. We do NOT do FX conversion
# (no trustworthy rate source in scope) - we report in the native currency and say so in the brief.
NATIVE_CURRENCY = {
    "us": "USD", "gb": "GBP", "in": "INR", "au": "AUD", "ca": "CAD", "de": "EUR", "fr": "EUR",
    "nl": "EUR", "it": "EUR", "es": "EUR", "at": "EUR", "be": "EUR", "pl": "PLN", "br": "BRL",
    "mx": "MXN", "nz": "NZD", "sg": "SGD", "za": "ZAR", "ch": "CHF",
}

HOURS_PER_YEAR = 2080
# Smallest plausible ANNUAL salary and largest plausible HOURLY rate, per currency.
_ANNUAL_FLOOR = {"INR": 100_000, "MXN": 60_000, "BRL": 10_000, "PLN": 15_000, "ZAR": 50_000}
_HOURLY_CEIL = {"INR": 2_500, "MXN": 1_500, "BRL": 400, "PLN": 400, "ZAR": 1_500}
_DEFAULT_FLOOR, _DEFAULT_CEIL = 10_000, 250


def normalize_salary(lo, hi, currency: str) -> tuple[float | None, str]:
    """Return (annual_midpoint, status). status: ok | converted_hourly | converted_monthly | excluded."""
    vals = [float(v) for v in (lo, hi) if v not in (None, 0, "0") and float(v) > 0]
    if not vals:
        return None, "excluded"
    mid = sum(vals) / len(vals)
    floor = _ANNUAL_FLOOR.get(currency, _DEFAULT_FLOOR)
    ceil = _HOURLY_CEIL.get(currency, _DEFAULT_CEIL)
    if mid >= floor:
        return mid, "ok"
    if mid <= ceil:                      # looks like an hourly rate
        return mid * HOURS_PER_YEAR, "converted_hourly"
    if mid * 12 >= floor:                # looks like a monthly figure
        return mid * 12, "converted_monthly"
    return None, "excluded"              # ambiguous / inconsistent: drop rather than guess
