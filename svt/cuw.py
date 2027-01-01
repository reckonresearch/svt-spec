"""Sections 11 and 12: the cost of useful work, its interval, curve, margin and transient flag."""
from __future__ import annotations

from fractions import Fraction
from typing import Any

from . import SPEC_VERSION
from .errors import SvtError
from .numbers import fmt, wilson
from .params import MULTIPLIERS, PPM, P
from .provenance import weakest
from .reconcile import Request, charge, evaluate, load_requests, meter_times, within_tolerance
from .schema import validate
from .served import SERVED, classify, ttft_limit
from .timeutil import parse

MODEL_FIELDS = ("model", "version", "precision", "tokenizer")


def cost(spend: Fraction, compliant: int) -> Fraction | None:
    """USD per unit of compliant work. With no compliant work there is no price: None, not zero."""
    return None if compliant == 0 else spend / compliant


def transient(first: Fraction | None, second: Fraction | None, whole: Fraction | None) -> bool:
    """True when the halves differ by more than 10% of the whole, or a half has no price."""
    if first is None or second is None or whole is None:
        return True
    return abs(first - second) * PPM > whole * P["transient_ppm"]


def percentile(values: list[Fraction | None], pct: int) -> Fraction | None:
    """Nearest rank. None stands for a request that never delivered, and sorts last."""
    if not values:
        return None
    ordered = sorted(values, key=lambda v: (v is None, v or 0))
    return ordered[-(-pct * len(ordered) // 100) - 1]


def _ratios(req: Request, times: list[int]) -> dict[str, Fraction | None]:
    """Measured latency over its limit; 1 is exactly at the limit."""
    limits = req.ctx.label["limits"]
    if "window_ns" in limits:
        return {"completion": Fraction(times[-1] - req.received_at, limits["window_ns"]) if times else None}
    out: dict[str, Fraction | None] = {
        "ttft": Fraction(times[0] - req.received_at, ttft_limit(limits, req.record["input_tokens"])) if times else None}
    if len(times) > 1:
        out["tpot"] = Fraction(times[-1] - times[0], (len(times) - 1) * limits["tpot_ns"])
    return out


def _result(reqs: list[tuple[Request, list[str], list[int], Fraction]], fixed: Fraction, mid: int,
            tasks: dict[str, bool] | None) -> dict[str, Any]:
    million = Fraction(PPM)
    spend = sum((s for *_, s in reqs), fixed)
    attempted = sum(len(o) for _, o, _, _ in reqs)
    compliant = sum(o.count(SERVED) for _, o, _, _ in reqs)
    point = cost(spend, compliant)
    interval = None
    if attempted and compliant:
        # Tokens in one request share its fate, so requests, not tokens, are the trials.
        lo, hi = wilson(Fraction(compliant, attempted), len(reqs))
        interval = {"confidence": "95%", "method": "wilson", "trials": len(reqs),
                    "lower": fmt(spend * million / attempted / Fraction(hi)),
                    "upper": fmt(spend * million / attempted / Fraction(lo))}
    curve = []
    for m in MULTIPLIERS:
        n = 0
        for r, out, times, _ in reqs:
            reasoning = (r.record["reasoning"] or {}).get("count", 0)
            n += classify(r.received_at, r.record["input_tokens"], times, len(out), reasoning, r.ctx, m).count(SERVED)
        c = cost(spend, n)
        curve.append({"multiplier": fmt(m), "compliance_rate": fmt(Fraction(n, attempted)) if attempted else None,
                      "cost": fmt(c * million) if c is not None else None})
    halves = []
    for early in (True, False):
        part = [x for x in reqs if (x[0].received_at < mid) is early]
        halves.append(cost(sum((s for *_, s in part), fixed / 2), sum(o.count(SERVED) for _, o, _, _ in part)))
    ratios = [_ratios(r, t) for r, _, t, _ in reqs]
    margin = {}
    for name in ("ttft", "tpot", "completion"):
        seen = [x[name] for x in ratios if name in x]
        if seen:
            for pct in (50, 99):
                v = percentile(seen, pct)
                margin[f"{name}_p{pct}"] = fmt(1 - v) if v is not None else None
    result = {
        "unit": "USD per million Served Tokens", "spend_usd": fmt(spend), "requests": len(reqs),
        "attempted_tokens": attempted, "compliant_tokens": compliant,
        "compliance_rate": fmt(Fraction(compliant, attempted)) if attempted else None,
        "cost": fmt(point * million) if point is not None else None, "interval": interval, "curve": curve,
        "latency_margin": margin,
        "halves": [fmt(h * million) if h is not None else None for h in halves],
        "transient": transient(*halves, point), "compliant_tasks": None, "cost_per_compliant_task_usd": None,
    }
    if tasks is not None:
        done = sum(1 for r, o, _, _ in reqs if o and set(o) == {SERVED} and tasks[r.record["request_id"]])
        per_task = cost(spend, done)
        result |= {"compliant_tasks": done, "cost_per_compliant_task_usd": fmt(per_task)}
    return result


def figure(declaration: dict[str, Any], terms: dict[str, Any], seller_log: list[dict[str, Any]],
           buyer_log: list[dict[str, Any]], probe_log: list[dict[str, Any]], keys: dict[str, Any]) -> dict[str, Any]:
    """Compute a complete cost-of-useful-work figure from the logs and a declaration made beforehand."""
    validate(declaration)
    start, end = parse(terms["period"]["start"]), parse(terms["period"]["end"])
    if parse(declaration["declared_at"]) >= start:
        raise SvtError("the scope must be declared before the window of measurement opens")
    requests, _, _, extra = load_requests(terms, seller_log, buyer_log, probe_log, keys)
    evaluate(requests, extra["timing_bias_ns"])
    totals = [sum(r.outcomes[w].count(SERVED) for r in requests) for w in ("seller", "buyer")]
    basis = "seller" if within_tolerance(*totals) else "meter"
    label = terms["price_label"]
    rows = []
    for r in requests:
        out = r.outcomes[basis]
        served = out.count(SERVED)
        if basis == "seller":
            times = r.seller_times[: r.record["output_tokens"]]
        else:
            times = meter_times(r, extra["timing_bias_ns"])
        paid = charge(r, served, label, r.cached) if declaration["spend_basis"] == "settled" else charge(r, None, label)
        rows.append((r, out, times, paid))
    ids = {r.record["request_id"] for r in requests}
    scopes = declaration["scope"]["groups"]
    listed = [i for g in scopes.values() for i in g]
    if sorted(listed) != sorted(ids):
        raise SvtError("the declared groups must cover every request in the window exactly once")
    tasks = declaration["task_results"]
    if tasks is not None and set(tasks) != ids:
        raise SvtError("task results must cover every request in the window")
    fixed, mid = Fraction(declaration["fixed_spend_usd"]), (start + end) // 2
    attempted = sum(len(o) for _, o, _, _ in rows)

    def group(members: list[str]) -> dict[str, Any]:
        part = [x for x in rows if x[0].record["request_id"] in members]
        # Shared cost follows attempted tokens, so the groups add up to what was paid.
        share = Fraction(sum(len(o) for _, o, _, _ in part), attempted) if attempted else Fraction(0)
        return _result(part, fixed * share, mid, tasks)

    dep = label["deployment"]
    return {
        "type": "svt.cost-of-useful-work-figure", "spec_version": SPEC_VERSION, "issued_at": terms["settled_at"],
        "declared_at": declaration["declared_at"], "scope": declaration["scope"]["name"],
        "workload": declaration["workload"], "model": {f: dep[f] for f in MODEL_FIELDS},
        "placement": {"serving_system": dep["serving_system"], "silicon_class": dep["silicon_class"],
                      "deployment_id": label["deployment_id"]},
        "offered_load": declaration["offered_load"],
        "objective": {"service_class": label["service_class"], "limits": label["limits"]},
        "quality_floor": {"grade": label["grade"], "floor_version": label["floor_version"],
                          "share_tested_ppm": declaration["share_tested_ppm"]},
        "window": terms["period"], "spend_basis": declaration["spend_basis"],
        "results": {"aggregate": _result(rows, fixed, mid, tasks),
                    "by_scope": {name: group(members) for name, members in sorted(scopes.items())}},
        "provenance": weakest(declaration["input_provenance"]),
    }


def same_artifact(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return all(a["model"][f] == b["model"][f] for f in MODEL_FIELDS)


def compare(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    """Rank two figures. Across models the price per Compliant Task governs (Section 12)."""
    for f in (a, b):
        validate(f)
    if a["quality_floor"]["grade"] != b["quality_floor"]["grade"]:
        raise SvtError("Served Tokens of different Grades are not interchangeable; compare within one Grade")
    if a["objective"]["service_class"] != b["objective"]["service_class"]:
        raise SvtError("figures from different Service Classes are not comparable")

    def cheaper(key: str) -> str | None:
        x, y = (f["results"]["aggregate"][key] for f in (a, b))
        if x is None or y is None:
            return None
        fx, fy = Fraction(x), Fraction(y)
        return "tie" if fx == fy else "a" if fx < fy else "b"

    by_token, by_task = cheaper("cost"), cheaper("cost_per_compliant_task_usd")
    same = same_artifact(a, b)
    if not same and by_task is None:
        raise SvtError("different models: a comparison needs the price per Compliant Task on both sides")
    differ = by_task is not None and by_token != by_task
    task_governs = not same or differ  # where the two rankings differ, the task price governs, in one model too
    return {"same_model": same, "cheaper_by_served_token": by_token, "cheaper_by_compliant_task": by_task,
            "rankings_differ": differ, "governing_unit": "compliant_task" if task_governs else "served_token",
            "governing": by_task if task_governs else by_token,
            "provenance": weakest([a["provenance"], b["provenance"]])}
