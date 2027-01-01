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
from .probes import supported_levels, verdict
from .schema import validate
from .served import EXCLUDED, OUTCOMES, SERVED, Context, check_label, classify, expand, input_equivalents_ppm, qualified
from .sign import verify
from .timeutil import parse

MILLION = Fraction(1, PPM)
SIDES = ("seller", "buyer", "meter")


@dataclass
class Request:
    """Everything known about one request after both logs are read."""
    request_id: str
    claimed: int
    gross: Fraction
    received_at: int | None
    record: dict[str, Any] | None = None  # None when the record was excluded
    receipt: dict[str, Any] | None = None
    ctx: Context | None = None
    seller_times: list[int] = field(default_factory=list)
    buyer_times: list[int] = field(default_factory=list)
    cached: int = 0
    slack: int = 0
    bias: int = 0
    probed: bool = False
    loss_shown: bool = False
    outcomes: dict[str, list[str]] = field(default_factory=dict)


@dataclass
class Settlement:
    """The paired requests, and what the period's probes support."""
    requests: list[Request]
    findings: list[dict[str, str]]
    levels: set[str]
    share_tested: Fraction
    notes: list[str]

    def find(self, code: str, request_id: str = "", note: str = "") -> None:
        self.findings.append({"request_id": request_id, "code": code})
        self.notes.append(f"{code} {request_id}: {note}".strip())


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


def bond_required(trailing_90_day_billings: str) -> str:
    share = Fraction(trailing_90_day_billings) * P["bond_share_ppm"] / PPM
    return fmt(max(share, Fraction(P["bond_floor_usd"])))


def charge(rec: dict[str, Any], served: int | None, label: dict[str, Any], cached: int | None = None) -> Fraction:
    """Charge for one request. With served=None, the gross charge its record claims (R-9.8)."""
    claimed = rec["output_tokens"]
    count = claimed if served is None else served
    if count == 0:
        return Fraction(0)  # nothing was delivered, so nothing that accompanies it is billed
    share = Fraction(1) if served is None or claimed == 0 else min(Fraction(1), Fraction(count, claimed))
    units = count + share * input_equivalents_ppm(
        rec["input_tokens"], rec["cached_input_tokens"] if cached is None else cached) * MILLION
    total = units * Fraction(label["price_per_msvt"]) * MILLION
    if rec["reasoning"] is not None and label["reasoning_price_per_million"] is not None:
        total += share * rec["reasoning"]["count"] * Fraction(label["reasoning_price_per_million"]) * MILLION
    return total


def _check_clock(doc: dict[str, Any]) -> None:
    if doc["clock"]["uncertainty_ns"] > P["clock_uncertainty_max_ns"]:
        raise SvtError("declared clock uncertainty is above the limit")


def check_record(rec: dict[str, Any], terms: dict[str, Any], keys: dict[str, Any]) -> None:
    """Raise unless this Seller record may be used in settlement (R-9.1)."""
    validate(rec)
    verify(rec, keys, role="seller", owner=terms["seller_id"])
    label = terms["price_label"]
    for name in ("service_class", "deployment_id"):
        if rec[name] != label[name]:
            raise SvtError(f"record {name} is {rec[name]}, the contract says {label[name]}")
    if rec["cached_input_tokens"] > rec["input_tokens"]:
        raise SvtError("record reports more cached input than input")
    _check_clock(rec)
    times = [parse(rec["received_at"])] + [parse(d["at"]) for d in rec["deliveries"]]
    if times != sorted(times):
        raise SvtError("record timestamps run backwards")
    auth = rec["authorization"]
    if auth is not None:
        for name in ("request_id", "contract_id", "deployment_id", "service_class", "input_tokens"):
            if auth[name] != rec[name]:
                raise SvtError(f"record {name} differs from the Buyer's signed request")


def check_receipt(receipt: dict[str, Any], terms: dict[str, Any], keys: dict[str, Any]) -> None:
    validate(receipt)
    verify(receipt, keys, role="buyer", owner=terms["buyer_id"])
    _check_clock(receipt)
    if receipt["contract_id"] != terms["contract_id"]:
        raise SvtError("countersignature belongs to another contract")
    times = [parse(c["at"]) for c in receipt["receipts"]]
    if times != sorted(times):
        raise SvtError("countersignature timestamps run backwards")


def _authorized(rec: dict[str, Any], terms: dict[str, Any], keys: dict[str, Any]) -> bool:
    if rec["authorization"] is None:
        return False
    try:
        verify(rec["authorization"], keys, role="buyer", owner=terms["buyer_id"])
    except SignatureError:
        return False
    return True


def _by_request(log: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Distinct documents per request ID, in order of digest. Exact copies collapse."""
    out: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for doc in log:
        if not isinstance(doc, dict):
            raise SvtError("a log holds one JSON object per line")
        out[str(doc.get("request_id"))].setdefault(digest(doc), doc)
    return {rid: [docs[d] for d in sorted(docs)] for rid, docs in out.items()}


def _readable_reasoning(doc: dict[str, Any]) -> bool:
    r = doc.get("reasoning")
    return "reasoning" in doc and (r is None or (isinstance(r, dict) and type(r.get("count")) is int and r["count"] >= 0))


def _excluded(rid: str, docs: list[dict[str, Any]], terms: dict[str, Any]) -> Request | None:
    """What unusable records claimed. None when they claim nothing from this contract and period."""
    start, end = parse(terms["period"]["start"]), parse(terms["period"]["end"])
    claimed, gross, at = 0, Fraction(0), None
    kept = False
    for doc in docs:
        if doc.get("contract_id") != terms["contract_id"]:
            continue
        try:
            when = parse(doc["received_at"])
        except (SvtError, KeyError, TypeError):
            when = None
        if when is not None and not start <= when < end:
            continue
        kept, at = True, when if at is None else at
        counts = [doc.get(k) for k in ("output_tokens", "input_tokens", "cached_input_tokens")]
        if all(type(c) is int and c >= 0 for c in counts) and _readable_reasoning(doc):  # else it states no claim
            gross += charge(doc, None, terms["price_label"])
            claimed += doc["output_tokens"]
    return Request(rid, claimed, gross, at) if kept else None


def _windows(terms: dict[str, Any], probe_log: list[dict[str, Any]], keys: dict[str, Any]) -> list[dict[str, Any]]:
    """Probe results for this Deployment, with their verdicts. Other Deployments are ignored."""
    label, out = terms["price_label"], []
    for pr in probe_log:
        validate(pr)
        verify(pr, keys, role="meter", owner=pr["meter"]["operator_id"])
        if pr["deployment_id"] != label["deployment_id"]:
            continue
        same_floor = pr["grade"] == label["grade"] and pr["floor_version"] == label["floor_version"]
        d = pr["delivery"]
        out.append({"start": parse(pr["window"]["start"]), "end": parse(pr["window"]["end"]), "doc": pr,
                    "verdict": verdict(pr) if same_floor else "insufficient",
                    "loss": not within_tolerance(d["tokens_logged"], d["tokens_received"])})
    return out


def _is_qualified(terms: dict[str, Any], windows: list[dict[str, Any]], at: int) -> bool:
    """Registry status, less any entry that a failed window has since suspended (R-2.2, R-6.11)."""
    label = terms["price_label"]
    for entry in terms["registry"]:
        if entry["deployment_id"] == label["deployment_id"] and qualified(entry, label, at) and not any(
                w["verdict"] == "fail" and w["end"] <= at and parse(entry["qualified_from"]) <= w["end"] for w in windows):
            return True
    return False


def load(terms: dict[str, Any], seller_log: list[dict[str, Any]], buyer_log: list[dict[str, Any]],
         probe_log: list[dict[str, Any]], keys: dict[str, Any]) -> Settlement:
    """Steps 1 and 2: validate every document, pair the logs, and apply Section 2 three times."""
    validate(terms)
    validate(keys)
    label = terms["price_label"]
    verify(label, keys, role="seller", owner=terms["seller_id"])
    check_label(label)
    windows = _windows(terms, probe_log, keys)
    start, end = parse(terms["period"]["start"]), parse(terms["period"]["end"])
    sent = sum(w["doc"]["probes_sent"] for w in windows)
    seen = sum(w["doc"]["requests_observed"] for w in windows)
    out = Settlement([], [], set(), Fraction(sent, seen) if seen else Fraction(0), [])
    records, receipts = _by_request(seller_log), _by_request(buyer_log)

    for rid in sorted(records):
        docs, receipt = records[rid], None
        if len(receipts.get(rid, [])) > 1:
            out.find("CONFLICTING_BUYER_RECORDS", rid, "different documents carry this request ID")
        elif rid in receipts:
            receipt = receipts[rid][0]
            try:
                check_receipt(receipt, terms, keys)
            except (SvtError, SignatureError) as exc:
                out.find("COUNTERSIGNATURE_INVALID", rid, str(exc))
                receipt = None
        code = note = ""
        if len(docs) > 1:
            code, note = "CONFLICTING_SELLER_RECORDS", "different documents carry this request ID"
        else:
            try:
                check_record(docs[0], terms, keys)
                if receipt is None and not _authorized(docs[0], terms, keys):
                    code, note = "REQUEST_NOT_AUTHORIZED", "the Buyer signed neither the request nor a receipt"
            except (SvtError, SignatureError) as exc:
                code, note = "SELLER_RECORD_INVALID", str(exc)
        if code:
            req = _excluded(rid, docs, terms)
            if req is not None:
                out.find(code, rid, note)
                out.requests.append(req)
            continue
        rec = docs[0]
        at = parse(rec["received_at"])
        if rec["contract_id"] != terms["contract_id"] or not start <= at < end:
            continue  # belongs to another settlement
        if receipt is not None and receipt["record_digest"] != digest(rec):
            out.find("RECORD_DIGEST_MISMATCH", rid, "the Buyer countersigned a different Seller record")
        near = [w for w in windows if w["start"] <= at < w["end"]]
        own = rec["clock"]["uncertainty_ns"]
        bias = max((w["doc"]["timing_bias_ns"] for w in near), default=0)
        out.requests.append(Request(
            rid, rec["output_tokens"], charge(rec, None, label), at, rec, receipt,
            Context(label, _is_qualified(terms, windows, at), not any(w["verdict"] == "fail" for w in near)),
            expand(rec["deliveries"]), expand(receipt["receipts"]) if receipt else [], rec["cached_input_tokens"],
            P["transit_allowance_ns"] + own + (receipt["clock"]["uncertainty_ns"] if receipt else 0),
            bias if bias > own else 0, bool(near), any(w["loss"] for w in near)))
    for rid in sorted(set(receipts) - set(records)):
        out.find("SELLER_RECORD_MISSING", rid, "the Buyer countersigned a request the Seller did not record")

    usable = [r for r in out.requests if r.record is not None]
    _settle_cache(out, usable, {c["request_id"]: c["cached_input_tokens"] for w in windows for c in w["doc"]["cache_findings"]})
    for r in out.requests:
        for side in SIDES:
            r.outcomes[side] = _count(r, times_for(r, side))
    for r in usable:
        if r.receipt is not None and r.outcomes["buyer"].count(SERVED) != r.outcomes["meter"].count(SERVED):
            out.find("RECEIPT_CONTRADICTS_RECORD", r.request_id, "probes do not bear out the Buyer's receipt")
    if any(not r.probed for r in usable):
        out.find("NO_PROBE_EVIDENCE", "", "some requests arrived outside every probe window")
    covered = bool(usable) and all(r.probed for r in usable)
    out.levels = supported_levels([w["doc"] for w in windows if any(
        w["start"] <= r.received_at < w["end"] for r in usable)] if covered else [], label)
    if usable and label["assurance_level"] not in out.levels:
        out.find("ASSURANCE_NOT_SUPPORTED", "", f"label claims {label['assurance_level']}, evidence supports {sorted(out.levels)}")
    return out


def _settle_cache(out: Settlement, usable: list[Request], truth: dict[str, int]) -> None:
    """Correct cached input where a probe proves misreporting (R-5.5)."""
    proven = False
    for r in usable:
        if r.request_id in truth and truth[r.request_id] != r.cached:
            proven = True
            out.find("CACHE_MISREPORTED", r.request_id, f"record says {r.cached}, a probe shows {truth[r.request_id]}")
            r.cached = min(truth[r.request_id], r.record["input_tokens"])
    for r in usable:
        expected = r.receipt["expected_cached_input_tokens"] if r.receipt else None
        if expected is None or expected <= r.cached or r.request_id in truth:
            continue
        # One proven misreport in the period shifts the burden: the Buyer's count then governs.
        out.find("CACHE_CORRECTED" if proven else "CACHE_DISPUTED", r.request_id,
                 f"record says {r.cached}, the Buyer expected {expected}")
        if proven:
            r.cached = min(expected, r.record["input_tokens"])


def times_for(r: Request, side: str) -> list[int]:
    """Delivery times under one set of evidence: R-9.2, R-9.3 or R-9.6."""
    if r.record is None:
        return []
    logged = r.seller_times[: r.claimed]
    if side == "seller":
        return logged
    # Tokens the Buyer countersigned. Its arrival time speaks only past the transit allowance,
    # and is all there is for a token the Seller did not log.
    received = [got if i >= len(r.seller_times) else max(r.seller_times[i] + r.bias, got - r.slack)
                for i, got in enumerate(r.buyer_times)]
    if side == "buyer" or (r.receipt is not None and (r.loss_shown or not r.probed)):
        return received
    # Probes saw what the Seller logged arrive, so its log stands, corrected by the measured bias.
    # Tokens beyond the claim that the Buyer itself countersigned are added.
    stands = [t + r.bias for t in logged]
    return stands + received[len(stands):]


def _count(r: Request, times: list[int]) -> list[str]:
    if r.record is None:
        return [EXCLUDED] * r.claimed
    reasoning = (r.record["reasoning"] or {}).get("count", 0)
    return classify(r.received_at, r.record["input_tokens"], times, max(r.claimed, len(times)), reasoning, r.ctx)


def governing_side(s: Settlement) -> tuple[str, dict[str, int]]:
    counts = {side: sum(r.outcomes[side].count(SERVED) for r in s.requests) for side in SIDES}
    return ("seller" if within_tolerance(counts["seller"], counts["buyer"]) else "meter"), counts


def owed(r: Request, served: int, label: dict[str, Any]) -> Fraction:
    return Fraction(0) if r.record is None else charge(r.record, served, label, r.cached)


def reconcile(terms: dict[str, Any], seller_log: list[dict[str, Any]], buyer_log: list[dict[str, Any]],
              probe_log: list[dict[str, Any]], keys: dict[str, Any], notes: list[str] | None = None) -> dict[str, Any]:
    """Return the reconciliation report, unsigned. Equal inputs give an equal report.

    `notes`, if given, collects readable explanations. They are not part of the report.
    """
    s = load(terms, seller_log, buyer_log, probe_log, keys)
    label = terms["price_label"]
    basis, counts = governing_side(s)
    bearer = "none"
    if basis == "meter":
        off_s, off_b = abs(counts["seller"] - counts["meter"]), abs(counts["buyer"] - counts["meter"])
        bearer = "seller" if off_s > off_b else "buyer" if off_b > off_s else "split"

    gross = net = refund = extra_due = Fraction(0)
    reasons: Counter[str] = Counter()
    rows = []
    for r in s.requests:
        served = r.outcomes[basis].count(SERVED)
        reasons.update(r.outcomes[basis])
        n = owed(r, served, label)
        gross, net = gross + r.gross, net + n
        # Kept apart per request: an undercharge on one never cancels a refund due on another.
        refund, extra_due = refund + max(Fraction(0), r.gross - n), extra_due + max(Fraction(0), n - r.gross)
        rows.append({"request_id": r.request_id, "claimed": r.claimed, **{w: r.outcomes[w].count(SERVED) for w in SIDES},
                     "governing": served, "net_charge": fmt(n)})
    prepaid, bond = terms["charges_prepaid"], Fraction(terms["bond_balance"])
    draw = min(refund, bond) if prepaid else Fraction(0)
    difference = sum(r.outcomes["seller"].count(SERVED) - r.outcomes["buyer"].count(SERVED)
                     for r in s.requests if r.receipt is not None)
    if one_sided([*terms["prior_differences"], difference]):
        s.find("ONE_SIDED_DIFFERENCES", "", f"{P['predominance_periods']} periods in a row differ in the same direction")
    if notes is not None:
        notes.extend(s.notes)
    return {
        "type": "svt.reconciliation-report", "spec_version": SPEC_VERSION, "issued_at": terms["settled_at"],
        "contract_id": terms["contract_id"], "period": terms["period"],
        "meter": terms["meter"], "service_class": label["service_class"], "grade": label["grade"],
        "assurance_claimed": label["assurance_level"], "assurance_supported": sorted(s.levels),
        "inputs": {"terms": digest(terms), "seller_log": log_digest(seller_log), "buyer_log": log_digest(buyer_log),
                   "probe_log": log_digest(probe_log), "key_list": digest(keys)},
        "counts": {**counts, "governing": counts[basis]}, "countersigned_difference": difference,
        "within_tolerance": basis == "seller", "tolerance_ppm": P["acceptance_tolerance_ppm"], "governing_record": basis,
        "reconstruction_cost_borne_by": bearer, "outcomes": {k: reasons[k] for k in OUTCOMES}, "currency": label["currency"],
        "gross_charge": fmt(gross), "net_charge": fmt(net), "refund": fmt(refund),
        "additional_charge": fmt(extra_due), "refund_from_bond": fmt(draw),
        "refund_unfunded": fmt(refund - draw if prepaid else Fraction(0)),
        "requests": rows, "findings": sorted(s.findings, key=lambda f: (f["request_id"], f["code"])),
    }


def check_settleable(report: dict[str, Any], keys: dict[str, Any], certificates: list[str]) -> None:
    """A report settles a contract only when a certified Meter has signed it."""
    validate(report)
    if report["meter"]["certificate"] not in certificates:
        raise SvtError(f"meter certificate {report['meter']['certificate']} is not on the public register")
    verify(report, keys, role="meter", owner=report["meter"]["operator_id"])
