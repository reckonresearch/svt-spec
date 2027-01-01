"""Sections 6, 20 and 22: rules about dates, thresholds and notice."""
from __future__ import annotations

import datetime as dt
from fractions import Fraction
from typing import Any

from .curve import is_ordinary
from .errors import SvtError
from .params import PPM, SUITES, P
from .served import DEPLOYMENT_FIELDS, deployment_id
from .sign import key_id, unb64
from .timeutil import LAST, NS, parse, render

DAY = 86400 * NS


PRESUMED = frozenset({*DEPLOYMENT_FIELDS, "weights", "kv_cache_precision", "draft_model", "chat_template", "output_parser",
                      "sampling_defaults", "context_limit"})


def is_material(changed: list[str], before: dict[str, int] | None, after: dict[str, int] | None) -> bool:
    """R-6.3. A listed change is always material. Any other is, unless a before-and-after test clears it."""
    if (PRESUMED & set(changed) or before is None or after is None
            or min(before["items_per_suite"], after["items_per_suite"]) < P["probe_min_items"]):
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
        if key_id(unb64(k["public_key"])) != k["key_id"]:
            raise SvtError(f"key {k['key_id']}: the ID is not the hash of the public key")
        if not is_ordinary(unb64(k["public_key"])):
            raise SvtError(f"key {k['key_id']} is not an ordinary Ed25519 key: its point is not of prime order")
        if (k["revoked_at"] is None) != (k["invalid_from"] is None):
            raise SvtError(f"key {k['key_id']}: a revocation states both revoked_at and invalid_from")
        if k["proof"] is not None and k["invalid_from"] is None:
            raise SvtError(f"key {k['key_id']}: a proof needs the moment it proves")
        if k["revoked_at"] is not None and parse(k["invalid_from"]) > parse(k["revoked_at"]):
            raise SvtError(f"key {k['key_id']}: invalid_from may not follow revoked_at")


KEY_MEMBERS = ("key_id", "public_key", "owner", "role", "not_before", "not_after", "revoked_at", "invalid_from", "proof")


def read_key(k: Any) -> tuple[dict[str, Any], bool]:
    """R-9.23: what a settlement takes from one entry, and whether it had a fault. SvtError if nothing can be used.

    A fault in an entry must not void what its key signed, or an owner could void its own debts by it. So only
    the members that say whose key this is and when it began are needed.
    """
    if not isinstance(k, dict):
        raise SvtError("a key entry is a JSON object")
    given = {name: k[name] for name in KEY_MEMBERS if name in k}  # a later version may add others

    def moment(name: str) -> int | None:
        try:
            return parse(k.get(name))  # type: ignore[arg-type]
        except (SvtError, TypeError, AttributeError):
            return None

    start, until, public, lost = (moment(n) for n in ("not_before", "not_after", "revoked_at", "invalid_from"))
    if start is None:
        raise SvtError("a key entry states when the key became valid")
    longest = min(start + P["key_lifetime_days"] * DAY, LAST)
    until = longest if until is None or until <= start else min(until, longest)
    proof = given.get("proof")
    if public is None or lost is None or lost > public:  # the published moment alone decides
        lost = proof = None
    good = {**given, "not_after": render(until), "revoked_at": None if public is None else render(public),
            "invalid_from": None if lost is None else render(lost), "proof": proof if isinstance(proof, str) and proof else None}
    return good, good != given or (public is None) != (lost is None)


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
        if not 0 <= (day["effective"] - day["adopted"]).days * 24 <= P["emergency_effect_hours"] - 24:  # a date hides up to a day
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
