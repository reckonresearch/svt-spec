"""Section 9: reconcile the Seller's and the Buyer's records, settle the count, compute refunds."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any

from . import SPEC_VERSION
from .canonical import digest
from .errors import SignatureError, SvtError
from .numbers import fmt
from .params import PPM, P
from .probes import floor_verdict
from .schema import validate
from .served import OUTCOMES, SERVED, Context, check_label, classify, expand, input_equivalents_ppm, qualified
from .sign import verify
from .timeutil import parse

MILLION = Fraction(1, PPM)


@dataclass
class Request:
    """Everything known about one request after both logs are read."""
    record: dict[str, Any]
    receipt: dict[str, Any] | None
    ctx: Context
    received_at: int
    seller_times: list[int]
    buyer_times: list[int]
    authorized: bool
    cached: int
    uncertainty: int = 0
    outcomes: dict[str, list[str]] = field(default_factory=dict)


def within_tolerance(a: int, b: int, ppm: int | None = None) -> bool:
    """Symmetric in a and b, so excess and deficiency meet the same limit."""
    limit = P["acceptance_tolerance_ppm"] if ppm is None else ppm
    return abs(a - b) * PPM <= limit * max(a, b)


def log_digest(log: list[dict[str, Any]]) -> str:
    """Digest of a log as a set of documents, so the order of its lines cannot matter."""
    return digest(sorted(digest(d) for d in log))


def one_sided(differences: list[int]) -> bool:
    """True when the latest run of differences all fall on the same side."""
    run = differences[-P["predominance_periods"]:]
    return len(run) == P["predominance_periods"] and (all(d > 0 for d in run) or all(d < 0 for d in run))


def bond_required(trailing_90_day_billings_usd: str) -> str:
    share = Fraction(trailing_90_day_billings_usd) * P["bond_share_ppm"] / PPM
    return fmt(max(share, Fraction(P["bond_floor_usd"])))


def check_record(rec: dict[str, Any], terms: dict[str, Any], keys: dict[str, Any]) -> None:
    """Raise unless this Seller record may be used in settlement."""
    validate(rec)
    verify(rec, keys, role="seller", owner=terms["seller_id"])
    label = terms["price_label"]
    for name, want in (("contract_id", terms["contract_id"]), ("service_class", label["service_class"]),
                       ("deployment_id", label["deployment_id"])):
        if rec[name] != want:
            raise SvtError(f"record {name} is {rec[name]}, the contract says {want}")
    if rec["cached_input_tokens"] > rec["input_tokens"]:
        raise SvtError("record reports more cached input than input")
    if rec["clock"]["uncertainty_ns"] > P["clock_uncertainty_max_ns"]:
        raise SvtError("declared clock uncertainty is above the limit")
    times = [parse(rec["received_at"])] + [parse(d["at"]) for d in rec["deliveries"]]
    if times != sorted(times):
        raise SvtError("record timestamps run backwards")
    auth = rec["authorization"]
    if auth is not None:
        for name in ("request_id", "contract_id", "deployment_id", "service_class", "input_tokens"):
            if auth[name] != rec[name]:
                raise SvtError(f"record {name} differs from the Buyer's signed request")


def _unique(log: list[dict[str, Any]], findings: list[dict[str, str]], who: str,
            ) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """One document per request. An exact repeat is dropped; different ones void each other.

    Returns the usable documents by request ID, and the voided ones.
    """
    variants: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for doc in log:
        if not isinstance(doc, dict):
            raise SvtError("a log holds one JSON object per line")
        variants[str(doc.get("request_id"))].setdefault(digest(doc), doc)
    voided: list[dict[str, Any]] = []
    for rid, docs in variants.items():
        if len(docs) > 1:
            findings.append({"request_id": rid, "code": f"CONFLICTING_{who}_RECORDS",
                             "detail": f"{len(docs)} different documents carry this request ID"})
            voided.extend(docs.values())
    return {rid: next(iter(d.values())) for rid, d in variants.items() if len(d) == 1}, voided


def _late_receipts(req: Request) -> list[int]:
    """Delivery times as the Buyer's evidence supports them (Section 9, step 4).

    For each token the Buyer received: the Seller's timestamp, unless the token reached the Buyer
    more than the transit allowance later, in which case receipt minus the allowance. A token the
    Seller did not log takes the Buyer's receipt time.
    """
    slack = P["transit_allowance_ns"] + req.uncertainty
    out = []
    for i, got in enumerate(req.buyer_times):
        sent = req.seller_times[i] if i < len(req.seller_times) else None
        out.append(got if sent is None else max(sent, got - slack))
    return out


def _count(req: Request, times: list[int]) -> list[str]:
    total = max(req.record["output_tokens"], len(times))
    reasoning = (req.record["reasoning"] or {}).get("count", 0)
    return classify(req.received_at, req.record["input_tokens"], times, total, reasoning, req.ctx)


def load_requests(terms: dict[str, Any], seller_log: list[dict[str, Any]], buyer_log: list[dict[str, Any]],
                  probe_log: list[dict[str, Any]], keys: dict[str, Any],
                  ) -> tuple[list[Request], list[dict[str, str]], list[dict[str, Any]], dict[str, int]]:
    """Validate every document and pair the two logs by request.

    Returns the usable requests in order of request ID, the findings, the Seller records that
    could not be used, and the timing bias each Deployment's probes measured.
    """
    validate(terms)
    validate(keys)
    label = terms["price_label"]
    verify(label, keys, role="seller", owner=terms["seller_id"])
    check_label(label)
    entry = next((e for e in terms["registry"] if e["deployment_id"] == label["deployment_id"]), None)
    start, end = parse(terms["period"]["start"]), parse(terms["period"]["end"])

    failed_windows, cache_truth, bias = [], {}, 0
    for pr in probe_log:
        validate(pr)
        verify(pr, keys, role="meter")
        if pr["deployment_id"] != label["deployment_id"] or pr["grade"] != label["grade"]:
            continue
        if floor_verdict(pr["grade"], pr["scores"]) == "fail":
            failed_windows.append((parse(pr["window"]["start"]), parse(pr["window"]["end"])))
        cache_truth.update({c["request_id"]: c["cached_input_tokens"] for c in pr["cache_findings"]})
        bias = max(bias, pr["timing_bias_ns"])

    findings: list[dict[str, str]] = []
    records, unusable = _unique(seller_log, findings, "SELLER")
    receipts, _ = _unique(buyer_log, findings, "BUYER")
    voided = {str(d.get("request_id")) for d in unusable}
    requests: list[Request] = []
    for rid in sorted(records):
        rec = records[rid]
        try:
            check_record(rec, terms, keys)
        except (SvtError, SignatureError) as exc:
            findings.append({"request_id": rid, "code": "SELLER_RECORD_INVALID", "detail": str(exc)})
            unusable.append(rec)
            continue
        at = parse(rec["received_at"])
        if not start <= at < end:
            findings.append({"request_id": rid, "code": "OUTSIDE_PERIOD", "detail": "arrived outside the period"})
            continue
        receipt = receipts.get(rid)
        if receipt is not None:
            try:
                validate(receipt)
                verify(receipt, keys, role="buyer", owner=terms["buyer_id"])
                if receipt["contract_id"] != terms["contract_id"]:
                    raise SvtError("countersignature belongs to another contract")
                if [parse(c["at"]) for c in receipt["receipts"]] != sorted(parse(c["at"]) for c in receipt["receipts"]):
                    raise SvtError("countersignature timestamps run backwards")
            except (SvtError, SignatureError) as exc:
                findings.append({"request_id": rid, "code": "COUNTERSIGNATURE_INVALID", "detail": str(exc)})
                receipt = None
            else:
                if receipt["record_digest"] != digest(rec):
                    findings.append({"request_id": rid, "code": "RECORD_DIGEST_MISMATCH",
                                     "detail": "the Buyer countersigned a different Seller record"})
        auth = rec["authorization"]
        authorized = False
        if auth is not None:
            try:
                verify(auth, keys, role="buyer", owner=terms["buyer_id"])
                authorized = True
            except SignatureError as exc:
                findings.append({"request_id": rid, "code": "AUTHORIZATION_INVALID", "detail": str(exc)})
        ctx = Context(label=label, qualified=qualified(entry, label, at),
                      above_floor=not any(a <= at < b for a, b in failed_windows))
        requests.append(Request(
            record=rec, receipt=receipt, ctx=ctx, received_at=at, seller_times=expand(rec["deliveries"]),
            buyer_times=expand(receipt["receipts"]) if receipt else [], authorized=authorized,
            cached=rec["cached_input_tokens"],
            uncertainty=rec["clock"]["uncertainty_ns"] + (receipt["clock"]["uncertainty_ns"] if receipt else 0)))
    for rid in sorted(set(receipts) - set(records) - voided):
        findings.append({"request_id": rid, "code": "SELLER_RECORD_MISSING",
                         "detail": "the Buyer countersigned a request the Seller did not record"})
    _settle_cache(requests, cache_truth, findings)
    return requests, findings, unusable, {"timing_bias_ns": bias}


def _settle_cache(requests: list[Request], truth: dict[str, int], findings: list[dict[str, str]]) -> None:
    """Correct cached input where a probe proves misreporting (Section 5)."""
    proven = False
    for req in requests:
        rid = req.record["request_id"]
        if rid in truth and truth[rid] != req.cached:
            proven = True
            findings.append({"request_id": rid, "code": "CACHE_MISREPORTED",
                             "detail": f"record says {req.cached} cached input tokens, a probe shows {truth[rid]}"})
            req.cached = min(truth[rid], req.record["input_tokens"])
    for req in requests:
        expected = req.receipt["expected_cached_input_tokens"] if req.receipt else None
        if expected is None or expected <= req.cached or req.record["request_id"] in truth:
            continue
        # One proven misreport in the period shifts the burden: the Buyer's count then governs.
        findings.append({"request_id": req.record["request_id"],
                         "code": "CACHE_CORRECTED" if proven else "CACHE_DISPUTED",
                         "detail": f"record says {req.cached} cached input tokens, the Buyer expected {expected}"})
        if proven:
            req.cached = min(expected, req.record["input_tokens"])


def meter_times(req: Request, timing_bias_ns: int) -> list[int]:
    """The Meter's reconstruction of when each token was delivered (Section 9, step 6)."""
    if req.receipt is not None:
        times = _late_receipts(req)
    else:  # no countersignature: the Buyer's signed request shows that the request was real
        times = req.seller_times[: req.record["output_tokens"]] if req.authorized else []
    # A bias beyond the declared uncertainty, measured by probes, is added to every delivery.
    shift = timing_bias_ns if timing_bias_ns > req.record["clock"]["uncertainty_ns"] else 0
    return [t + shift for t in times]


def evaluate(requests: list[Request], timing_bias_ns: int) -> None:
    """Fill in the three counts: the Seller's, the Buyer's and the Meter's reconstruction."""
    for req in requests:
        sent = req.seller_times[: req.record["output_tokens"]]
        req.outcomes["seller"] = _count(req, sent)
        req.outcomes["buyer"] = _count(req, _late_receipts(req))
        req.outcomes["meter"] = _count(req, meter_times(req, timing_bias_ns))


def charge(req: Request | dict[str, Any], served: int | None, label: dict[str, Any],
           cached: int | None = None) -> Fraction:
    """USD for one request. With served=None, the charge as the Seller's record claims it."""
    rec = req.record if isinstance(req, Request) else req
    claimed = rec["output_tokens"]
    count = claimed if served is None else served
    if claimed == 0 and count == 0:
        return Fraction(0)  # nothing was delivered, so nothing that accompanies it is billed
    share = Fraction(1) if served is None or claimed == 0 else min(Fraction(1), Fraction(count, claimed))
    units = count + share * input_equivalents_ppm(
        rec["input_tokens"], rec["cached_input_tokens"] if cached is None else cached) * MILLION
    usd = units * Fraction(label["price_usd_per_msvt"]) * MILLION
    if rec["reasoning"] is not None and label["reasoning_price_usd_per_million"] is not None:
        usd += share * rec["reasoning"]["count"] * Fraction(label["reasoning_price_usd_per_million"]) * MILLION
    return usd


def reconcile(terms: dict[str, Any], seller_log: list[dict[str, Any]], buyer_log: list[dict[str, Any]],
              probe_log: list[dict[str, Any]], keys: dict[str, Any]) -> dict[str, Any]:
    """Return the reconciliation report, unsigned. Equal inputs give an equal report."""
    requests, findings, unusable, extra = load_requests(terms, seller_log, buyer_log, probe_log, keys)
    evaluate(requests, extra["timing_bias_ns"])
    label = terms["price_label"]
    counts = {who: sum(r.outcomes[who].count(SERVED) for r in requests) for who in ("seller", "buyer", "meter")}
    within = within_tolerance(counts["seller"], counts["buyer"])
    basis = "seller" if within else "meter"

    bearer = "none"
    if not within:
        off_s, off_b = abs(counts["seller"] - counts["meter"]), abs(counts["buyer"] - counts["meter"])
        bearer = "seller" if off_s > off_b else "buyer" if off_b > off_s else "split"

    gross = net = refund = extra_due = Fraction(0)
    reasons: Counter[str] = Counter()
    rows = []
    for r in requests:
        out = r.outcomes[basis]
        served = out.count(SERVED)
        reasons.update(out)
        g, n = charge(r, None, label), charge(r, served, label, r.cached)
        gross, net = gross + g, net + n
        # Kept apart per request: an undercharge on one never cancels a refund due on another.
        refund, extra_due = refund + max(Fraction(0), g - n), extra_due + max(Fraction(0), n - g)
        rows.append({"request_id": r.record["request_id"], "claimed": r.record["output_tokens"],
                     **{w: r.outcomes[w].count(SERVED) for w in ("seller", "buyer", "meter")},
                     "governing": served, "net_usd": fmt(n)})
    for rec in unusable:  # billed by the Seller, unusable in settlement: refunded in full
        try:
            if rec["contract_id"] != terms["contract_id"]:
                continue  # billed elsewhere, if at all
            claim = charge(rec, None, label)
        except (KeyError, TypeError):
            continue  # too malformed to state a claim
        gross, refund = gross + claim, refund + claim
    prepaid, bond = terms["charges_prepaid"], Fraction(terms["bond_balance_usd"])
    draw = min(refund, bond) if prepaid else Fraction(0)
    difference = counts["seller"] - counts["buyer"]
    if one_sided([*terms["prior_differences"], difference]):
        findings.append({"request_id": "", "code": "ONE_SIDED_DIFFERENCES",
                         "detail": f"{P['predominance_periods']} periods in a row differ in the same direction"})
    grouped = defaultdict(int, reasons)
    return {
        "type": "svt.reconciliation-report", "spec_version": SPEC_VERSION, "issued_at": terms["settled_at"],
        "contract_id": terms["contract_id"], "period": terms["period"],
        "meter": terms["meter"], "service_class": label["service_class"], "grade": label["grade"],
        "assurance_level": label["assurance_level"],
        "inputs": {"terms": digest(terms), "seller_log": log_digest(seller_log), "buyer_log": log_digest(buyer_log),
                   "probe_log": log_digest(probe_log), "key_list": digest(keys)},
        "counts": {**counts, "governing": counts[basis]},
        "within_tolerance": within, "tolerance_ppm": P["acceptance_tolerance_ppm"], "governing_record": basis,
        "reconstruction_cost_borne_by": bearer,
        "outcomes": {k: grouped[k] for k in OUTCOMES},
        "gross_charge_usd": fmt(gross), "net_charge_usd": fmt(net), "refund_usd": fmt(refund),
        "additional_charge_usd": fmt(extra_due), "refund_from_bond_usd": fmt(draw),
        "refund_unfunded_usd": fmt(refund - draw if prepaid else Fraction(0)),
        "requests": rows,
        "findings": sorted(findings, key=lambda f: (f["request_id"], f["code"], f["detail"])),
    }


def check_settleable(report: dict[str, Any], keys: dict[str, Any], certificates: list[str]) -> None:
    """A report settles a contract only when a certified Meter has signed it."""
    validate(report)
    if report["meter"]["certificate"] not in certificates:
        raise SvtError(f"meter certificate {report['meter']['certificate']} is not on the public register")
    verify(report, keys, role="meter", owner=report["meter"]["operator_id"])
