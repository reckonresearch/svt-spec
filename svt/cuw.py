"""Sections 11 and 12: the cost of useful work, its interval, curve, margin and transient flag."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from . import SPEC_VERSION
from .canonical import digest
from .errors import SvtError
from .numbers import fmt, wilson
from .params import MULTIPLIERS, PPM, P
from .provenance import weakest
from .reconcile import Request, governing_side, load, owed, times_for, totals, usable_keys
from .schema import validate
from .served import SERVED, classify, ttft_limit
from .sign import verify
from .timeutil import parse

OTHER = "other"  # requests whose signed tag the declaration does not name
MODEL_FIELDS = ("model", "version", "precision", "tokenizer")


@dataclass
class Row:
    """One request as the figure sees it."""
    req: Request
    outcomes: list[str]
    times: list[int]
    early: bool
    good: bool  # the output was acceptable, or no task results were given


def cost(spend: Fraction, compliant: int | Fraction) -> Fraction | None:
    """Spend per unit of compliant work. With no compliant work there is no price: None, not zero."""
    return None if compliant == 0 else spend / compliant


def transient(first: Fraction | None, second: Fraction | None, whole: Fraction | None) -> bool:
    """True when the halves differ by more than 10% of the whole, or a half has no price."""
    if first is None or second is None or whole is None:
        return True
    return abs(first - second) * PPM > whole * P["transient_ppm"]


def percentile(values: list[Fraction | None], pct: int) -> Fraction | None:
    """Nearest rank. None stands for a request that never delivered, and sorts last."""
    ordered = sorted(values, key=lambda v: (v is None, v or 0))
    return ordered[-(-pct * len(ordered) // 100) - 1]


def _ratios(row: Row) -> dict[str, Fraction | None]:
    """Measured latency over its limit; 1 is exactly at the limit."""
    r, times = row.req, row.times
    if not times:
        return {"first": None, "tpot": None}
    limits = r.ctx.label["limits"]
    if "window_ns" in limits:
        return {"first": Fraction(times[-1] - r.received_at, limits["window_ns"])}
    out: dict[str, Fraction | None] = {
        "first": Fraction(times[0] - r.received_at, ttft_limit(limits, r.record["input_tokens"]))}
    if len(times) > 1:
        out["tpot"] = Fraction(times[-1] - times[0], (len(times) - 1) * limits["tpot_ns"])
    return out


def _outcomes(row: Row, scale: Fraction) -> list[str]:
    r = row.req
    if r.record is None or scale == 1:
        return row.outcomes
    reasoning = (r.record["reasoning"] or {}).get("count", 0)
    return classify(r.received_at, r.record["input_tokens"], row.times, len(row.outcomes), reasoning, r.ctx, scale)


def _result(rows: list[Row], fixed: Fraction, basis: str, label: dict[str, Any], with_tasks: bool,
            discount: Fraction) -> dict[str, Any]:
    def spend(part: list[Row], outs: list[list[str]]) -> Fraction:
        """Spend tied to requests. On the settled basis it follows what was served."""
        if basis == "billed":
            return discount * sum((x.req.gross for x in part), Fraction(0))
        return discount * sum((owed(x.req, o.count(SERVED), label) for x, o in zip(part, outs, strict=True)), Fraction(0))

    def block(unit: str, factor: int, attempt: Callable[[Row], int], work: Callable[[Row, list[str]], int]) -> dict[str, Any]:
        outs = [x.outcomes for x in rows]
        weights = [attempt(x) for x in rows]
        attempted, compliant = sum(weights), sum(work(x, o) for x, o in zip(rows, outs, strict=True))
        moving = spend(rows, outs)
        total = fixed + moving
        point = cost(total, compliant)
        interval = None
        if compliant:
            # Tokens in one request share its fate, so requests are the trials. Unequal requests
            # carry less information than equal ones: (sum w)^2 / sum w^2 is their effective number.
            share = Fraction(compliant, attempted)
            trials = Fraction(attempted**2, sum(w * w for w in weights))

            def at(p: Fraction) -> Fraction:
                scaled = moving * p / share if basis == "settled" else moving
                return (fixed + scaled) / (attempted * p) * factor
            lo, hi = (Fraction(b) for b in wilson(share, trials))
            interval = {"confidence": "95%", "method": "wilson", "trials": fmt(trials), "lower": fmt(at(hi)), "upper": fmt(at(lo))}
        curve = []
        for m in MULTIPLIERS:
            scaled = [_outcomes(x, m) for x in rows]
            n = sum(work(x, o) for x, o in zip(rows, scaled, strict=True))
            c = cost(fixed + spend(rows, scaled), n)
            curve.append({"multiplier": fmt(m), "compliance_rate": fmt(Fraction(n, attempted)) if attempted else None,
                          "cost": fmt(c * factor) if c is not None else None})
        halves = []
        for early in (True, False):
            part = [x for x in rows if x.early is early]
            o = [x.outcomes for x in part]
            # A fee for holding capacity ready accrues with time, so each half carries half of it.
            halves.append(cost(fixed / 2 + spend(part, o), sum(work(x, y) for x, y in zip(part, o, strict=True))))
        return {"unit": unit, "attempted": attempted, "compliant": compliant,
                "compliance_rate": fmt(Fraction(compliant, attempted)) if attempted else None,
                "cost": fmt(point * factor) if point is not None else None, "interval": interval, "curve": curve,
                "halves": [fmt(h * factor) if h is not None else None for h in halves], "transient": transient(*halves, point)}

    margin: dict[str, str | None] = {}
    ratios = [_ratios(x) for x in rows]
    interactive = label["service_class"] == "interactive"
    for key, name in (("first", "ttft"), ("tpot", "tpot")) if interactive else (("first", "completion"),):
        seen = [x[key] for x in ratios if key in x]
        for pct in P["margin_percentiles"] if seen else ():
            v = percentile(seen, pct)
            margin[f"{name}_p{pct}"] = fmt(1 - v) if v is not None else None
    tokens = block("million Served Tokens", PPM, lambda x: len(x.outcomes), lambda _, o: o.count(SERVED))
    tasks = block("Compliant Task", 1, lambda _: 1, lambda x, o: int(x.good and bool(o) and set(o) == {SERVED})) if with_tasks else None
    return {"spend": fmt(fixed + spend(rows, [x.outcomes for x in rows])), "requests": len(rows), "latency_margin": margin,
            "per_served_token": tokens, "per_compliant_task": tasks}


def _signed_by_party(doc: dict[str, Any], keys: dict[str, Any], parties: set[tuple[str, str]]) -> None:
    """The Seller, the Buyer or the Meter of this settlement may sign. No one else on the key list may."""
    verify(doc, keys)
    signer = next(k for k in keys["keys"] if k["key_id"] == doc["signature"]["key_id"])
    if (signer["owner"], signer["role"]) not in parties:
        raise SvtError("signed by a key of no party to this settlement")


def figure(declaration: dict[str, Any], terms: dict[str, Any], seller_log: list[dict[str, Any]],
           buyer_log: list[dict[str, Any]], probe_log: list[dict[str, Any]], notice_log: list[dict[str, Any]], keys: dict[str, Any],
           task_results: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compute a complete cost-of-useful-work figure from the logs and a declaration made beforehand."""
    validate(declaration, "svt.figure-declaration")
    validate(terms, "svt.settlement-terms")
    usable, _, _ = usable_keys(keys, terms)
    if task_results is not None:
        validate(task_results, "svt.task-results")
    parties = {(terms["seller_id"], "seller"), (terms["buyer_id"], "buyer"), (terms["meter"]["operator_id"], "meter")}
    _signed_by_party(declaration, usable, parties)
    start, end = parse(terms["period"]["start"]), parse(terms["period"]["end"])
    if parse(declaration["issued_at"]) >= start:
        raise SvtError("the scope must be declared before the window of measurement opens")
    if declaration["contract_id"] != terms["contract_id"]:
        raise SvtError("the declaration belongs to another contract")
    if any(d is not None and d["spec_version"] != terms["price_label"]["spec_version"] for d in (declaration, task_results)):
        raise SvtError("the declaration or the task results follow another version of the Specification than the contract")
    s = load(terms, seller_log, buyer_log, probe_log, notice_log, keys)
    if not s.requests:
        raise SvtError("no request fell in the window, so there is no figure")
    side, _ = governing_side(s)
    label, mid = terms["price_label"], (start + end) // 2
    tasks = None
    if task_results is not None:
        _signed_by_party(task_results, usable, parties)
        tasks = task_results["results"]
        if parse(task_results["issued_at"]) < end:
            raise SvtError("task results were signed before the window closed")
        if task_results["contract_id"] != terms["contract_id"] or set(tasks) != {r.request_id for r in s.requests}:
            raise SvtError("task results must cover every request in the window, and no other")
    rows = [Row(r, r.outcomes[side], times_for(r, side), r.received_at is None or r.received_at < mid,
                tasks is None or tasks[r.request_id]) for r in s.requests]
    fixed, basis = Fraction(declaration["fixed_spend"]), declaration["spend_basis"]
    if Fraction(label["reservation_fee"]) and not fixed:
        raise SvtError("the label has a reservation fee, and the declaration leaves it out of the spend")
    discount = Fraction(1)
    t = totals(s, side, terms)
    spread = fixed
    if basis == "billed":
        spread += max(Fraction(0), t.charged - t.gross)
        paid, due = t.charged, t.gross
    else:
        paid, due = t.charged - t.refund + t.extra, t.net
    if paid < due:
        discount = paid / due  # every request shares the discount in proportion
    groups: dict[str, list[Row]] = defaultdict(list)
    for x in rows:
        groups[x.req.tag if x.req.tag in declaration["groups"] else OTHER].append(x)
    # Shared cost follows attempted tokens, or requests if none was attempted, so the groups add up to what was paid.
    by_tokens = any(x.outcomes for x in rows)
    weigh = {name: sum(len(x.outcomes) if by_tokens else 1 for x in part) for name, part in groups.items()}
    total = sum(weigh.values())

    dep = label["deployment"]
    return {
        "type": "svt.cost-of-useful-work-figure", "spec_version": SPEC_VERSION, "issued_at": terms["settled_at"],
        "declaration": digest(declaration), "declared_at": declaration["issued_at"], "scope": declaration["scope"],
        "workload": declaration["workload"], "model": {f: dep[f] for f in MODEL_FIELDS},
        "placement": {"serving_system": dep["serving_system"], "silicon_class": dep["silicon_class"],
                      "deployment_id": label["deployment_id"]},
        "offered_load": declaration["offered_load"],
        "objective": {"service_class": label["service_class"], "limits": label["limits"]},
        "quality_floor": {"grade": label["grade"], "floor_version": label["floor_version"], "share_tested": fmt(s.share_tested),
                          "assurance_claimed": label["assurance_level"], "assurance_supported": sorted(s.levels)},
        "window": terms["period"], "spend_basis": basis, "currency": label["currency"],
        "fixed_spend": fmt(fixed), "reservation_fee": label["reservation_fee"], "reservation": label["reservation"],
        "results": {"aggregate": _result(rows, spread, basis, label, tasks is not None, discount),
                    "by_scope": {name: _result(part, spread * Fraction(weigh[name], total), basis, label, tasks is not None, discount)
                                 for name, part in sorted(groups.items())}},
        "provenance": weakest([*declaration["input_provenance"], "configured"]),
    }


def compare(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    """Rank two figures of like kind. Where the two prices disagree, the task price governs (Section 12)."""
    for f in (a, b):
        validate(f, "svt.cost-of-useful-work-figure")
        if f["spec_version"] != SPEC_VERSION:
            raise SvtError(f"a figure follows version {f['spec_version']}, and this implementation compares {SPEC_VERSION}")
    for name, get in (("Grade and floor version", lambda f: (f["quality_floor"]["grade"], f["quality_floor"]["floor_version"])),
                      ("Service Class and limits", lambda f: f["objective"]), ("workload", lambda f: f["workload"]),
                      ("offered load", lambda f: f["offered_load"]), ("spend basis", lambda f: f["spend_basis"]),
                      ("currency", lambda f: f["currency"])):
        if get(a) != get(b):
            raise SvtError(f"figures with a different {name} are not comparable")

    shared = set(a["quality_floor"]["assurance_supported"]) & set(b["quality_floor"]["assurance_supported"])
    level = max(shared)
    if level == "A0" and any(len(f["quality_floor"]["assurance_supported"]) > 1 for f in (a, b)):
        raise SvtError("one figure's quality was probed and the other's was only declared: they have no Assurance Level in common above A0")

    def cheaper(key: str) -> str | None:
        x, y = (f["results"]["aggregate"][key] for f in (a, b))
        if x is None or y is None or x["cost"] is None or y["cost"] is None:
            return None
        fx, fy = Fraction(x["cost"]), Fraction(y["cost"])
        return "tie" if fx == fy else "a" if fx < fy else "b"

    by_token, by_task = cheaper("per_served_token"), cheaper("per_compliant_task")
    same = a["model"] == b["model"]
    if not same and by_task is None:
        raise SvtError("different models: a comparison needs the price per Compliant Task on both sides")
    differ = by_task is not None and by_token != by_task
    task_governs = not same or differ  # where the two rankings differ, the task price governs, in one model too
    return {"same_model": same, "assurance_level": level, "cheaper_by_served_token": by_token, "cheaper_by_compliant_task": by_task,
            "rankings_differ": differ, "governing_unit": "compliant_task" if task_governs else "served_token",
            "governing": by_task if task_governs else by_token,
            "provenance": weakest([a["provenance"], b["provenance"]])}
