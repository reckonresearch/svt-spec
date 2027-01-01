"""Sections 7, 15 and 16: reference tokens, capacity yield, and goodput."""
from __future__ import annotations

import unicodedata
from fractions import Fraction
from typing import Any

from .errors import SvtError
from .numbers import fmt
from .params import BAND_DIVISORS, PPM, P
from .served import class_ceilings


def tokens_per_task(suites: list[dict[str, int]]) -> str:
    """R-12.5: served output tokens per Compliant Task, as the plain mean over the panel's suites."""
    if not suites or any(s["compliant_tasks"] < 1 for s in suites):
        raise SvtError("every suite needs at least one Compliant Task")
    return fmt(sum((Fraction(s["served_tokens"], s["compliant_tasks"]) for s in suites), Fraction(0)) / len(suites))


def reference_tokens(text: str, band: str) -> Fraction:
    """SVT-RT1: UTF-8 bytes of the NFC text over the band's divisor. Text must be public or a probe's."""
    if band not in BAND_DIVISORS:
        raise SvtError(f"unknown language band {band!r}; expected one of {sorted(BAND_DIVISORS)}")
    return len(unicodedata.normalize("NFC", text).encode("utf-8")) / BAND_DIVISORS[band]


def tokenizer_factor(pairs: list[tuple[str, int]], band: str) -> Fraction:
    """Reference tokens per raw token for one tokenizer and band, over a published text corpus."""
    raw = sum(n for _, n in pairs)
    if raw <= 0:
        raise SvtError("the corpus must hold at least one raw token")
    return sum((reference_tokens(t, band) for t, _ in pairs), Fraction(0)) / raw


def capacity_yield(served_tokens: int, seconds: int, units: int, accelerators_per_unit: int) -> dict[str, str]:
    """Served Tokens per rented unit-hour and per accelerator-hour.

    A unit is whatever the listing rents. An accelerator is one processor package as its maker
    sells it, so a wafer-scale system is a unit with one.
    """
    if min(seconds, units, accelerators_per_unit) <= 0:
        raise SvtError("yield needs a positive duration, number of units and accelerators per unit")
    per_unit = Fraction(served_tokens * 3600, seconds * units)
    return {"per_unit_hour": fmt(per_unit), "per_accelerator_hour": fmt(per_unit / accelerators_per_unit)}


def rating_valid(rating: dict[str, Any]) -> bool:
    """Every panel model at every shape, all measured at the ceilings of its class (R-15.1), with yields that agree (R-15.3)."""
    scores = rating["scores"]
    for x in scores:
        # Both yields are rounded from the exact count, so they may disagree by one in the last place.
        exact = Fraction(x["served_tokens_per_unit_hour"]) / rating["accelerators_per_unit"]
        if abs(Fraction(x["served_tokens_per_accelerator_hour"]) - exact) > Fraction(1, PPM):
            return False
        if x["assurance_level"] not in (None, "A0") and x["quality_evidence"] is None:
            return False
    if rating["service_class"] not in ("interactive", "batch") or rating["limits"] != class_ceilings(rating["service_class"]):
        return False
    want = {(m["model"], s["shape"]) for m in P["rating_panel"] for s in P["rating_shapes"]}
    return {(x["model"], x["shape"]) for x in scores} == want and len(scores) == len(want)


def goodput(loads: list[dict[str, int]], seconds: int, attainment_ppm: int | None = None) -> dict[str, Any]:
    """DistServe-style goodput: the highest request rate at which enough requests met both limits.

    Each load is {requests, compliant_requests, served_tokens} over `seconds`, one per offered rate.
    """
    goal = P["goodput_attainment_ppm"] if attainment_ppm is None else attainment_ppm
    if seconds <= 0 or not loads:
        raise SvtError("goodput needs at least one offered load and a positive duration")
    ok = [x for x in loads if x["requests"] and x["compliant_requests"] * PPM >= goal * x["requests"]]
    if not ok:
        return {"goodput_requests_per_s": fmt(Fraction(0)), "served_tokens_per_s": fmt(Fraction(0)),
                "served_tokens_per_request": None, "attainment_goal": fmt(Fraction(goal, PPM))}
    best = max(ok, key=lambda x: (x["requests"], x["served_tokens"]))
    return {"goodput_requests_per_s": fmt(Fraction(best["requests"], seconds)),
            "served_tokens_per_s": fmt(Fraction(best["served_tokens"], seconds)),
            "served_tokens_per_request": fmt(Fraction(best["served_tokens"], best["requests"])),
            "attainment_goal": fmt(Fraction(goal, PPM))}


def from_availability(measure: str) -> None:
    """Uptime, runtime and replica availability carry no output, so no conversion can exist."""
    raise SvtError(f"{measure} has no conversion to Served Tokens: it measures no output. "
                   "Supply an output rate measured under the same limits")
