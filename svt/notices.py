"""Sections 6, 20 and 22: rules about dates, thresholds and notice."""
from __future__ import annotations

import datetime as dt
from fractions import Fraction
from typing import Any

from .errors import SvtError
from .params import PPM, SUITES, P
from .served import DEPLOYMENT_FIELDS, deployment_id
from .timeutil import NS, parse

DAY = 86400 * NS


def _add_months(day: dt.date, months: int) -> dt.date:
    y, m = divmod(day.year * 12 + day.month - 1 + months, 12)
    last = (dt.date(y + (m == 11), (m + 1) % 12 + 1, 1) - dt.timedelta(days=1)).day
    return dt.date(y, m + 1, min(day.day, last))


def floor_current(published: str, on: str) -> bool:
    """A floor version may be used for new qualifications for at most 12 months."""
    limit = _add_months(dt.date.fromisoformat(published), P["floor_renewal_months"])
    return dt.date.fromisoformat(published) <= dt.date.fromisoformat(on) <= limit


PRESUMED = frozenset({*DEPLOYMENT_FIELDS, "weights", "kv_cache_precision", "draft_model", "chat_template", "output_parser",
                      "sampling_defaults", "context_limit"})


def is_material(changed: list[str], before: dict[str, int] | None, after: dict[str, int] | None) -> bool:
    """R-6.3. A listed change is always material. Any other is, unless a before-and-after test clears it."""
    if PRESUMED & set(changed) or before is None or after is None:
        return True

    def moved(key: str, ppm: int) -> bool:
        return abs(after[key] - before[key]) * PPM >= before[key] * ppm
    return (any(moved(s, P["material_quality_ppm"]) for s in SUITES)
            or any(moved(k, P["material_latency_ppm"]) for k in ("ttft_p99_ns", "tpot_p99_ns")))


def check_material_change(notice: dict[str, Any]) -> None:
    if parse(notice["effective_at"]) <= parse(notice["issued_at"]):
        raise SvtError("a Material Change must be announced before it takes effect")
    if notice["to_deployment_id"] != deployment_id(notice["to_deployment"]):
        raise SvtError("to_deployment_id is not the hash of the new deployment fields")


def check_incident(report: dict[str, Any]) -> None:
    found, issued, due = (parse(report[k]) for k in ("discovered_at", "issued_at", "public_report_due"))
    if not found <= issued <= found + P["incident_hours"] * 3600 * NS:
        raise SvtError("an incident must be reported within 24 hours of discovery")
    if due > found + P["incident_public_days"] * DAY:
        raise SvtError("the public report is due within 30 days of discovery")


def check_key_list(keys: dict[str, Any]) -> None:
    if len({k["key_id"] for k in keys["keys"]}) != len(keys["keys"]):
        raise SvtError("a key is listed twice")
    for k in keys["keys"]:
        if not 0 < parse(k["not_after"]) - parse(k["not_before"]) <= P["key_lifetime_days"] * DAY:
            raise SvtError(f"key {k['key_id']} is valid for no time, or for longer than {P['key_lifetime_days']} days")
        if (k["revoked_at"] is None) != (k["invalid_from"] is None):
            raise SvtError(f"key {k['key_id']}: a revocation states both revoked_at and invalid_from")
        if k["proof"] is not None and k["invalid_from"] is None:
            raise SvtError(f"key {k['key_id']}: a proof needs the moment it proves")
        if k["revoked_at"] is not None and parse(k["invalid_from"]) > parse(k["revoked_at"]):
            raise SvtError(f"key {k['key_id']}: invalid_from may not follow revoked_at")


def check_change(change: dict[str, Any]) -> None:
    """Dates are ISO days. kind is `normal` or `emergency`."""
    day = {k: dt.date.fromisoformat(v) for k, v in change.items() if k in ("proposed", "adopted", "effective")}
    if not change.get("version") or not change.get("changelog"):
        raise SvtError("every change carries a version number and a changelog entry")
    if change["kind"] == "emergency":
        if change["narrows_buyer_right"]:
            raise SvtError("an emergency patch may not narrow a right in Article III")
        if 3 * change["votes_for"] < 2 * change["seats"] or not change["reasons"]:
            raise SvtError("an emergency patch needs two-thirds of the Steering Group and published reasons")
        if not 0 <= (day["effective"] - day["adopted"]).days * 24 <= P["emergency_effect_hours"]:
            raise SvtError("an emergency patch takes effect within 72 hours of adoption")
        if (dt.date.fromisoformat(change["expires"]) - day["effective"]).days > P["emergency_expiry_days"]:
            raise SvtError("an unratified emergency patch expires within 90 days")
        return
    if (day["adopted"] - day["proposed"]).days < P["comment_days"]:
        raise SvtError("a change needs 60 days of public comment before adoption")
    if (day["effective"] - day["adopted"]).days < P["effective_days"]:
        raise SvtError("a change takes effect no earlier than 30 days after adoption")


def consultation_needed(level_before: str, level_after: str) -> bool:
    """Would a change of method move a Grade's Index level by more than 1%?"""
    a, b = Fraction(level_before), Fraction(level_after)
    return abs(b - a) * PPM > a * P["consultation_ppm"]
