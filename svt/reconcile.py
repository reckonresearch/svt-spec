"""Section 9: reconcile the Seller's and the Buyer's records, settle the count, compute refunds."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any

from . import SPEC_VERSION
from .canonical import digest
from .errors import SignatureError, SvtError
from .notices import KEY_MEMBERS, check_key_list, read_key
from .numbers import fmt
from .params import PPM, P
from .probes import check_result, sound, supported_levels, verdict
from .schema import validate
from .served import (
    EXCLUDED,
    OUTCOMES,
    SERVED,
    Context,
    check_label,
    classify,
    deployment_id,
    expand,
    input_equivalents_ppm,
    qualified,
)
from .sign import verify
from .timeutil import NS, months_later, parse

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
    stall: int = 0  # further bias of every token after the first
    probed: bool = False
    loss_rate: Fraction = Fraction(0)
    produced: Fraction = Fraction(0)  # output tokens the input is spread over (R-5.4)
    receipt_holds: bool = False  # the reconstruction follows the Buyer's receipt (R-9.8)
    reasoning_ok: bool = True
    tag: str | None = None
    unlogged: int = 0  # tokens countersigned on a request the Seller never recorded
    outcomes: dict[str, list[str]] = field(default_factory=dict)


@dataclass
class Settlement:
    """The paired requests, and what the period's probes support."""
    requests: list[Request]
    findings: list[dict[str, str]]
    levels: set[str]
    share_tested: Fraction
    notes: list[str]
    key_list: dict[str, Any] = field(default_factory=dict)

    def find(self, code: str, request_id: str = "", note: str = "") -> None:
        self.findings.append({"request_id": request_id, "code": code})
        self.notes.append(f"{code} {request_id}: {note}".strip())


def within_tolerance(a: int, b: int, ppm: int | None = None) -> bool:
    """Symmetric in a and b, so excess and deficiency meet the same limit."""
    limit = P["acceptance_tolerance_ppm"] if ppm is None else ppm
    return abs(a - b) * PPM <= limit * max(a, b)


def _digests(log: list[Any]) -> list[tuple[str, dict[str, Any]]]:
    """Each line with its digest. A line that is no JSON object, or has no canonical form, is dropped."""
    out = []
    for doc in log:
        try:
            if isinstance(doc, dict):
                out.append((digest(doc), doc))
        except SvtError:
            continue
    return sorted(out, key=lambda x: x[0])


def log_digest(log: list[dict[str, Any]]) -> str:
    """Digest of a log, so that the order of its lines cannot matter."""
    return digest([d for d, _ in _digests(log)])


def one_sided(periods: list[dict[str, int]]) -> bool:
    """R-9.15: ten periods all on one side, or whose sum exceeds half the tolerance."""
    run = periods[-P["predominance_periods"]:]
    if len(run) < P["predominance_periods"]:
        return False
    d = [x["difference"] for x in run]
    return (all(x > 0 for x in d) or all(x < 0 for x in d)
            or 2 * abs(sum(d)) * PPM > P["acceptance_tolerance_ppm"] * sum(x["seller_count"] for x in run))


def bond_required(trailing_90_day_billings: str) -> str:
    share = Fraction(trailing_90_day_billings) * P["bond_share_ppm"] / PPM
    return fmt(max(share, Fraction(P["bond_floor_usd"])))


def charge(rec: dict[str, Any], served: int | None, label: dict[str, Any], cached: int | None = None,
           reasoning_ok: bool = True, produced: Fraction | None = None) -> Fraction:
    """Charge for one request. With served=None, the gross charge its record claims (R-9.11)."""
    claimed = rec["output_tokens"]
    count = claimed if served is None else served
    if count == 0:
        return Fraction(0)  # nothing was delivered, so nothing that accompanies it is billed
    share = Fraction(1) if served is None or claimed == 0 else min(Fraction(1), count / (produced or Fraction(claimed)))
    broken = served is not None and rec["finished"] == "error"  # the answer never came whole (R-5.4)
    if broken:
        share = Fraction(0)
    known = min(rec["cached_input_tokens"], rec["input_tokens"]) if cached is None else cached
    units = count + share * input_equivalents_ppm(rec["input_tokens"], known) * MILLION
    total = units * Fraction(label["price_per_msvt"]) * MILLION
    if reasoning_ok and rec["reasoning"] is not None and label["reasoning_price_per_million"] is not None:
        total += share * rec["reasoning"]["count"] * Fraction(label["reasoning_price_per_million"]) * MILLION
    return total


def _check_clock(doc: dict[str, Any]) -> None:
    if doc["clock"]["uncertainty_ns"] > P["clock_uncertainty_max_ns"]:
        raise SvtError("declared clock uncertainty is above the limit")


def _check_edition(doc: dict[str, Any], terms: dict[str, Any]) -> None:
    if doc["spec_version"] != terms["price_label"]["spec_version"]:
        raise SvtError("document follows another version of the Specification than the contract")
    if parse(doc["issued_at"]) > parse(terms["settled_at"]):
        raise SvtError("document is dated after the settlement")


def check_record(rec: dict[str, Any], terms: dict[str, Any], keys: dict[str, Any], priced: str) -> None:
    """Raise unless this Seller record may be used in settlement (R-9.1). `priced` is the digest of the label."""
    validate(rec, "svt.token-record")
    verify(rec, keys, role="seller", owner=terms["seller_id"])
    _check_edition(rec, terms)
    label = terms["price_label"]
    for name in ("service_class", "deployment_id"):
        if rec[name] != label[name]:
            raise SvtError(f"record {name} is {rec[name]}, the contract says {label[name]}")
    if rec["cached_input_tokens"] > rec["input_tokens"]:
        raise SvtError("record reports more cached input than input")
    if rec["output_tokens"] < sum(d["tokens"] for d in rec["deliveries"]):
        raise SvtError("record claims fewer tokens than it logged as delivered")
    _check_clock(rec)
    times = [parse(rec["received_at"])] + [parse(d["at"]) for d in rec["deliveries"]]
    if times != sorted(times):
        raise SvtError("record timestamps run backwards")
    if parse(rec["issued_at"]) < times[-1]:  # else a stolen key could date a record before its own traffic
        raise SvtError("record is dated before the last time it holds")
    auth = rec["authorization"]
    if auth is None:
        return  # R-9.1 reports a missing request signature under its own code
    for name in ("request_id", "contract_id", "deployment_id", "service_class", "input_tokens"):
        if auth[name] != rec[name]:
            raise SvtError(f"record {name} differs from the Buyer's signed request")
    if auth["spec_version"] != rec["spec_version"]:
        raise SvtError("the signed request follows another version of the Specification than the record")
    if auth["label_digest"] != priced:
        raise SvtError("the Buyer signed this request under another price label")
    _check_clock(auth)
    slack = P["transit_allowance_ns"] + auth["clock"]["uncertainty_ns"] + rec["clock"]["uncertainty_ns"]
    upload = P["upload_allowance_per_input_token_ns"] * rec["input_tokens"]
    if not -slack <= times[0] - parse(auth["issued_at"]) <= slack + upload:
        raise SvtError("arrival time is too far from the time the Buyer signed the request")


def usable_keys(keys: dict[str, Any], terms: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], int]:
    """R-9.24: the key list as a settlement reads it, the list its digest is taken over, and how many entries had a fault.

    One party's bad entry must not stop another's refund, or void what its own key signed.
    """
    if not isinstance(keys, dict) or not isinstance(keys.get("keys"), list):
        raise SvtError("there is no key list")
    top = {k: keys[k] for k in ("type", "spec_version", "issued_at") if k in keys}  # a later version may add others
    validate({**top, "keys": []}, "svt.key-list")
    if parse(keys["issued_at"]) > parse(terms["settled_at"]):
        raise SvtError("the key list is from after the settlement")
    kept: list[Any] = []
    used: dict[str, tuple[Any, dict[str, Any]]] = {}
    bad = 0
    for k in keys["keys"]:
        try:
            digest({"keys": [k]})  # inside the list, where it is two levels deeper
        except SvtError:
            bad += 1
            continue
        kept.append(k)
        try:
            read, fault = read_key(k)
            validate({**top, "keys": [read]}, "svt.key-list")
            check_key_list({"keys": [{**read, "revoked_at": None, "invalid_from": None, "proof": None}]})
        except SvtError:
            bad += 1
            continue
        first, _ = used.setdefault(read["key_id"], (k, read))  # the first usable entry for a key holds
        bad += fault or any((n in k, k.get(n)) != (n in first, first.get(n)) for n in KEY_MEMBERS)
    return {**top, "keys": [read for _, read in used.values()]}, {**keys, "keys": kept}, bad


def closes_at(terms: dict[str, Any]) -> int:
    """R-9.21: the first moment at which a period may be settled."""
    longest = terms["price_label"]["limits"].get("window_ns", P["interactive_close_s"] * NS)
    return parse(terms["period"]["end"]) + longest + P["transit_allowance_ns"]


def check_receipt(receipt: dict[str, Any], terms: dict[str, Any], keys: dict[str, Any]) -> None:
    validate(receipt, "svt.countersignature")
    verify(receipt, keys, role="buyer", owner=terms["buyer_id"])
    _check_edition(receipt, terms)
    _check_clock(receipt)
    if sum(c["tokens"] for c in receipt["receipts"]) > P["max_output_tokens"]:
        raise SvtError("countersignature holds more tokens than a request may have")
    times = [parse(c["at"]) for c in receipt["receipts"]]
    if times != sorted(times):
        raise SvtError("countersignature timestamps run backwards")
    if times and parse(receipt["issued_at"]) < times[-1]:
        raise SvtError("countersignature is dated before the last time it holds")


def _authorized(rec: dict[str, Any], terms: dict[str, Any], keys: dict[str, Any]) -> bool:
    if rec["authorization"] is None:
        return False
    try:
        verify(rec["authorization"], keys, role="buyer", owner=terms["buyer_id"])
    except SignatureError:
        return False
    return True


def _distinct(log: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Exact copies count once. Order of digest, so the order of lines cannot matter."""
    return list(dict(_digests(log)).values())


def _time(doc: dict[str, Any], name: str) -> int | None:
    try:
        return parse(doc[name])
    except (SvtError, KeyError, TypeError):
        return None


def _by_request(docs: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for doc in docs:
        out[doc["request_id"]].append(doc)
    return out


def _readable_reasoning(doc: dict[str, Any]) -> bool:
    r = doc.get("reasoning")
    return "reasoning" in doc and (r is None or (isinstance(r, dict) and type(r.get("count")) is int and r["count"] >= 0))


def _excluded(rid: str, docs: list[dict[str, Any]], terms: dict[str, Any]) -> Request:
    """What unusable records claimed."""
    claimed, gross = 0, Fraction(0)
    for doc in docs:
        counts = [doc.get(k) for k in ("output_tokens", "input_tokens", "cached_input_tokens")]
        readable = all(type(c) is int and c >= 0 for c in counts) and counts[0] <= P["max_output_tokens"] and _readable_reasoning(doc)
        if readable:  # else it states no claim
            gross += charge(doc, None, terms["price_label"])
            claimed += doc["output_tokens"]
    return Request(rid, claimed, gross, min((t for t in (_time(d, "received_at") for d in docs) if t is not None), default=None))


def _notices(terms: dict[str, Any], notice_log: list[dict[str, Any]], keys: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
    """R-6.4: the usable Material Change notices, and how many others there are.

    The Seller writes these. So none of them may stop a settlement, and one in another version, or with a
    fault in a member that is not read here, still ends its entry.
    """
    good, bad = [], 0
    for n in _distinct(notice_log):
        try:
            if n["type"] != "svt.material-change" or n["seller_id"] != terms["seller_id"] or not isinstance(n["from_deployment_id"], str):
                raise SvtError("not a Material Change notice of this Seller")
            verify(n, keys, role="seller", owner=terms["seller_id"])
            if parse(n["issued_at"]) > parse(terms["settled_at"]):
                raise SvtError("a notice from after the settlement")
            try:
                parse(n["effective_at"])
            except (SvtError, KeyError, TypeError, AttributeError):
                n = {**n, "effective_at": n["issued_at"]}  # a change is admitted and its date is not: it starts at once
            good.append(n)
        except (SvtError, KeyError, TypeError, AttributeError):  # the last three: a member is missing or of the wrong kind
            bad += 1
    return good, bad


def _deployment_ends(terms: dict[str, Any], notices: list[dict[str, Any]], grade: str, floor: str) -> set[int]:
    """When the label's Deployment ended in this Grade and floor version.

    That is at a Material Change, or as an entry ran out that no other entry continues.
    """
    deployment = terms["price_label"]["deployment_id"]
    entries = [(parse(e["qualified_from"]), parse(e["qualified_until"])) for e in terms["registry"]
               if (e["deployment_id"], e["grade"], e["floor_version"]) == (deployment, grade, floor)]
    return ({until for _, until in entries if not any(a <= until < b for a, b in entries)}
            | {parse(n["effective_at"]) for n in notices if n["from_deployment_id"] == deployment})


def _without_reference(pr: dict[str, Any]) -> dict[str, Any]:
    return {**pr, "scores": {k: {**v, "reference_passed": None} for k, v in pr["scores"].items()}}


def _windows(terms: dict[str, Any], probe_log: list[dict[str, Any]], keys: dict[str, Any],
             notices: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int, int]:
    """Probe results on this Seller, with their verdicts. Also how many were of another version, and how many unusable.

    `own` marks those on this Deployment. One Meter's fault must not freeze every refund of a Seller, so a
    faulty result is ignored and reported. It stays in the log, whose digest is in the report.
    """
    label, out, skipped, unusable = terms["price_label"], [], 0, 0

    def open_weights(pr: dict[str, Any]) -> bool | None:
        """What the registry said as the window opened. None when it said nothing."""
        at = parse(pr["window"]["start"])
        said = [e["open_weights"] for e in terms["registry"] if e["deployment_id"] == pr["deployment_id"]
                and parse(e["qualified_from"]) <= at < parse(e["qualified_until"])]
        return any(said) if said else None

    for pr in _distinct(probe_log):
        version = pr.get("spec_version")
        if (pr.get("type") == "svt.probe-result" and isinstance(version, str) and version != label["spec_version"]
                and re.fullmatch(r"(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*)){2}", version, re.ASCII)):
            skipped += 1
            continue  # the Meter publishes each result in the version of every contract it bears on (R-9.25)
        try:
            validate(pr, "svt.probe-result")
            verify(pr, keys, role="meter", owner=pr["meter"]["operator_id"])
            check_result(pr)
            if parse(pr["issued_at"]) > parse(terms["settled_at"]):
                raise SvtError("a probe result was not out when the period was settled")
            if open_weights(pr) and any(x["reference_passed"] is None for x in pr["scores"].values()):
                raise SvtError("a probe result on open weights has no reference score")
        except SvtError:
            unusable += 1
            continue
        if pr["seller_id"] != terms["seller_id"]:
            continue
        opened, closed = parse(pr["window"]["start"]), parse(pr["window"]["end"])
        same_floor = pr["grade"] == label["grade"] and pr["floor_version"] == label["floor_version"]
        judged = _without_reference(pr) if open_weights(pr) is False else pr
        found = verdict(judged) if same_floor else "insufficient"
        own = pr["deployment_id"] == label["deployment_id"]
        until = closed
        if own and found != "fail":  # a pass says nothing for what came after its Deployment. All else stands whole.
            until = min([closed, *(t for t in _deployment_ends(terms, notices, pr["grade"], pr["floor_version"]) if opened < t)])
        logged, got = pr["delivery"]["tokens_logged"], pr["delivery"]["tokens_received"]
        heard = sound(pr)  # only such probes speak for delivery and time
        apart = heard and not within_tolerance(logged, got)
        out.append({"start": opened, "end": closed, "until": until, "doc": judged, "own": own,
                    "heard": heard, "verdict": found,
                    "loss": Fraction(logged - got, logged) if apart and got < logged else Fraction(0),
                    "unlogged": (Fraction(got - logged, logged) if logged else Fraction(1)) if apart and got > logged else Fraction(0)})
    return out, skipped, unusable


def _covers(s: dict[str, Any], at: int) -> bool:
    """Is this suspension in force? One for gaming lasts the Schedule's 12 months, whatever end was published."""
    start = parse(s["from"])
    if s["reason"] == "gaming":
        return start <= at < months_later(start, P["gaming_loss_months"])
    return start <= at and (s["to"] is None or at < parse(s["to"]))


def _is_qualified(terms: dict[str, Any], windows: list[dict[str, Any]], changes: list[int], at: int) -> bool:
    """R-2.2. A registry entry ends at a later failed window of the Seller's Grade, or at a Material Change."""
    label = terms["price_label"]
    bans = [s for e in terms["registry"] if e["grade"] == label["grade"] for s in e["suspensions"]]
    for entry in terms["registry"]:
        if entry["deployment_id"] != label["deployment_id"] or not qualified(entry, label, at):
            continue
        began = parse(entry["qualified_from"])
        # Requalifying lifts a suspension for a failed audit. One for gaming or an unrestored bond runs to its end.
        if any(_covers(s, at)
               and (s["reason"] != "failed_audit" or began <= parse(s["from"])) for s in bans):
            continue
        if (not any(w["verdict"] == "fail" and began <= w["end"] <= at for w in windows)
                and not any(began < t <= at for t in changes)):
            return True
    return False


def _named(doc: dict[str, Any]) -> bool:
    return isinstance(doc.get("request_id"), str) and bool(doc["request_id"])


def _arrived(doc: dict[str, Any]) -> int | None:
    at = _time(doc, "received_at")
    return at if at is not None else _time(doc, "issued_at")  # each record belongs to one period, and only one


Placed = dict[str, list[dict[str, Any]]]


def _place(terms: dict[str, Any], seller_log: list[dict[str, Any]], buyer_log: list[dict[str, Any]]) -> tuple[Placed, Placed, Placed]:
    """What belongs to the contract and the period, by request: all records, those of this period, and its countersignatures."""
    start, end = parse(terms["period"]["start"]), parse(terms["period"]["end"])

    def ours(log: list[dict[str, Any]]) -> Placed:
        return _by_request([d for d in _distinct(log) if d.get("contract_id") == terms["contract_id"] and _named(d)])

    def signed_inside(doc: dict[str, Any]) -> bool:
        t = _time(doc, "issued_at")
        return t is None or start <= t < end

    # A request ID is unique within a contract, so documents conflict across periods too.
    recorded = ours(seller_log)
    records = {rid: part for rid, docs in recorded.items()
               if (part := [d for d in docs if (at := _arrived(d)) is not None and start <= at < end])}
    answered = {rid: docs for rid, docs in ours(buyer_log).items()
                if rid in records or (rid not in recorded and any(signed_inside(d) for d in docs))}
    return recorded, records, answered


def load(terms: dict[str, Any], seller_log: list[dict[str, Any]], buyer_log: list[dict[str, Any]],
         probe_log: list[dict[str, Any]], notice_log: list[dict[str, Any]], keys: dict[str, Any]) -> Settlement:
    """Steps 1 to 3: validate every document, pair the logs, and apply Section 2 three times."""
    validate(terms, "svt.settlement-terms")
    label = terms["price_label"]
    if label["spec_version"] != SPEC_VERSION:
        raise SvtError(f"the contract follows version {label['spec_version']}, and this implementation settles {SPEC_VERSION}")
    keys, listed, bad_keys = usable_keys(keys, terms)
    verify(label, keys, role="seller", owner=terms["seller_id"])
    check_label(label)
    if parse(terms["period"]["start"]) >= parse(terms["period"]["end"]):
        raise SvtError("the period is empty")
    if parse(label["issued_at"]) > parse(terms["period"]["start"]):
        raise SvtError("the label was issued after the period it prices began")
    if parse(terms["settled_at"]) < closes_at(terms):
        raise SvtError("the period was settled before its last request could finish")
    if label["seller_id"] != terms["seller_id"]:
        raise SvtError("the label belongs to another Seller")
    if terms["spec_version"] != label["spec_version"]:
        raise SvtError("svt.settlement-terms follows another version of the Specification than the contract")
    if any(e["seller_id"] != terms["seller_id"] for e in terms["registry"]):
        raise SvtError("the terms hold a registry entry of another Seller")
    if any(s["to"] is not None and parse(s["to"]) <= parse(s["from"]) for e in terms["registry"] for s in e["suspensions"]):
        raise SvtError("a suspension ends no later than it begins")
    longest = P["registry_entry_days"] * 86400 * NS
    if any(not 0 < parse(e["qualified_until"]) - parse(e["qualified_from"]) <= longest for e in terms["registry"]):
        raise SvtError(f"a registry entry lasts for no time, or for longer than {P['registry_entry_days']} days")
    if any(e["deployment_id"] != deployment_id(e["deployment"]) for e in terms["registry"]):
        raise SvtError("a registry entry's identifier is not the hash of its six fields")
    changes, late = [], False
    notices, faulty = _notices(terms, notice_log, keys)
    for notice in notices:
        if notice["from_deployment_id"] == label["deployment_id"]:
            changes.append(parse(notice["effective_at"]))
            late = late or parse(notice["issued_at"]) >= changes[-1]
    windows, skipped, unusable = _windows(terms, probe_log, keys, notices)
    own = [w for w in windows if w["own"]]
    start, end = parse(terms["period"]["start"]), parse(terms["period"]["end"])
    now = [w["doc"] for w in own if w["start"] < end and start < w["end"]]
    sent = sum(d["probes_sent"] for d in now)
    seen = sum(d["requests_observed"] for d in now)
    out = Settlement([], [], set(), Fraction(sent, seen) if seen else Fraction(0), [])
    out.key_list = listed
    if any((d["delivery"]["tokens_received"] - d["delivery"]["tokens_recounted"]) * PPM
           > P["recount_tolerance_ppm"] * d["delivery"]["tokens_recounted"] for d in now):
        out.find("TOKEN_COUNT_INFLATED", "", "the Seller states more tokens than its published tokenizer gives for the same text")
    if bad_keys:
        out.find("KEY_UNUSABLE", "", "the key list holds an entry with a fault, which was used in part or not at all")
    if faulty:
        out.find("MATERIAL_CHANGE_UNUSABLE", "", "the notice log holds a document that cannot be read or was not signed by this Seller")
    if unusable:
        out.find("PROBE_RESULT_UNUSABLE", "", "a line of the probe log is no valid probe result, and was ignored")
    if skipped:
        out.find("PROBE_RESULT_LEFT_OUT", "", "a probe result follows another version of the Specification")
    if late:
        out.find("MATERIAL_CHANGE_LATE", "", "a Material Change was announced after it took effect")

    if any(d.get("contract_id") == terms["contract_id"] and (not _named(d) or _arrived(d) is None) for d in _distinct(seller_log)):
        out.find("LINE_UNPLACED", "", "a line of the Seller's log names this contract, and no request or no time")
    if any(w["verdict"] == "insufficient" and w["doc"]["closed_by"] != "complete" and w["start"] < end and start < w["end"] for w in own):
        out.find("PROBE_WINDOW_UNFINISHED", "", "a probe window ended before its registered items were scored")

    recorded, records, answered = _place(terms, seller_log, buyer_log)
    receipts: dict[str, dict[str, Any]] = {}
    for rid, docs in sorted(answered.items()):
        if len(docs) > 1:
            out.find("CONFLICTING_BUYER_RECORDS", rid, "different documents carry this request ID")
            continue
        try:
            check_receipt(docs[0], terms, keys)
            receipts[rid] = docs[0]
        except (SvtError, SignatureError) as exc:
            out.find("COUNTERSIGNATURE_INVALID", rid, str(exc))

    audits = {a["request_id"] for d in now for a in d["reasoning_audits"]
              if not a["passed"] and a["contract_id"] == terms["contract_id"]}
    priced = digest(label)
    for rid in sorted(records):
        docs, receipt = records[rid], receipts.get(rid)
        code = note = ""
        if len(recorded[rid]) > 1:
            code, note = "CONFLICTING_SELLER_RECORDS", "different documents carry this request ID"
        else:
            try:
                check_record(docs[0], terms, keys, priced)
                if not _authorized(docs[0], terms, keys):
                    code, note = "REQUEST_NOT_AUTHORIZED", "the Buyer did not sign this request"
            except (SvtError, SignatureError) as exc:
                code, note = "SELLER_RECORD_INVALID", str(exc)
        if code:
            out.find(code, rid, note)
            out.requests.append(_excluded(rid, docs, terms))
            continue
        rec = docs[0]
        at = parse(rec["received_at"])
        if receipt is not None and receipt["record_digest"] not in (None, digest(rec)):
            out.find("RECORD_DIGEST_MISMATCH", rid, "the Buyer countersigned a different Seller record")
        near = [w for w in own if w["start"] <= at < w["end"]]
        heard = [w for w in near if w["heard"]]
        bias = max((w["doc"]["timing_bias_ns"] for w in heard), default=0)
        stall = max((w["doc"]["stream_bias_ns"] for w in heard), default=0)
        got = expand(receipt["receipts"]) if receipt else []
        claimed = rec["output_tokens"]
        unlogged = max((w["unlogged"] for w in near), default=Fraction(0))
        most = claimed * (1 + P["loss_credit_factor"] * unlogged)
        if len(got) > claimed:
            out.find("TOKENS_NOT_LOGGED", rid, f"the Buyer countersigned {len(got)} tokens, the record claims {claimed}")
        if rid in audits:
            out.find("REASONING_AUDIT_FAILED", rid, "an opened leaf did not match the signed commitment")
        out.requests.append(Request(
            rid, rec["output_tokens"], charge(rec, None, label), at, rec, receipt,
            Context(label, _is_qualified(terms, windows, changes, at), not any(w["verdict"] == "fail" for w in near)),
            expand(rec["deliveries"]), got, rec["cached_input_tokens"],
            P["transit_allowance_ns"] + rec["clock"]["uncertainty_ns"] + (receipt["clock"]["uncertainty_ns"] if receipt else 0),
            bias if bias > P["bias_floor_ns"] else 0, stall if stall > P["stream_bias_floor_ns"] else 0, bool(heard),
            max((w["loss"] for w in near), default=Fraction(0)),
            produced=max(Fraction(claimed), min(Fraction(len(got)), most)),
            reasoning_ok=rid not in audits, tag=rec["authorization"]["tag"]))
    for rid in sorted(set(receipts) - set(records)):
        out.find("SELLER_RECORD_MISSING", rid, "the Buyer countersigned a request the Seller did not record")
        got = expand(receipts[rid]["receipts"])
        out.requests.append(Request(rid, 0, Fraction(0), got[0] if got else None, unlogged=len(got)))
    out.requests.sort(key=lambda r: r.request_id)

    usable = [r for r in out.requests if r.record is not None]
    _settle_cache(out, usable, now, terms["contract_id"])
    _weigh_receipts(usable)
    for r in out.requests:
        for side in SIDES:
            r.outcomes[side] = _count(r, times_for(r, side))
    for r in usable:
        if r.receipt is not None and r.outcomes["buyer"].count(SERVED) != r.outcomes["meter"].count(SERVED):
            out.find("RECEIPT_CONTRADICTS_RECORD", r.request_id, "probes do not bear out the Buyer's receipt")
    if any(not r.probed for r in usable):
        out.find("NO_PROBE_EVIDENCE", "", "no sound probe window holds some requests")
    graded = [w for w in own if w["verdict"] != "insufficient"]  # a test without a verdict says nothing either way
    covered = bool(usable) and all(any(w["start"] <= r.received_at < w["until"] for w in graded) for r in usable)
    near_any = [w["doc"] for w in graded if any(w["start"] <= r.received_at < w["until"] for r in usable)]
    out.levels = supported_levels(near_any if covered else [], label)
    if usable and label["assurance_level"] not in out.levels:
        out.find("ASSURANCE_NOT_SUPPORTED", "", f"label claims {label['assurance_level']}, evidence supports {sorted(out.levels)}")
    return out


def _accept_up_to(cap: Fraction, asks: list[tuple[int, str]]) -> set[str]:
    """Accept the smallest asks first, by size then request ID, while their sum stays within the cap."""
    total, taken = Fraction(0), set()
    for size, rid in sorted(asks):
        if total + size > cap:
            break
        total += size
        taken.add(rid)
    return taken


def _weigh_receipts(usable: list[Request]) -> None:
    """R-9.8: believe Buyers' receipts as far as the probes' own losses bear them out."""
    asks, cap = [], Fraction(0)
    for r in usable:
        if r.receipt is None:
            continue
        if not r.probed:
            r.receipt_holds = True  # nothing independent shows delivery
        elif r.loss_rate:
            stands, received = (_count(r, t).count(SERVED) for t in (_stands(r), _received(r)))
            cap += min(Fraction(1), P["loss_credit_factor"] * r.loss_rate) * stands
            asks.append((max(0, stands - received), r.request_id))
    taken = _accept_up_to(cap, asks)
    for r in usable:
        r.receipt_holds = r.receipt_holds or r.request_id in taken


def _settle_cache(out: Settlement, usable: list[Request], results: list[dict[str, Any]], contract: str) -> None:
    """Correct cached input where probes prove that records understate it (R-5.5)."""
    # A probe may run under any contract on this Deployment, so findings are named by contract and request.
    found: dict[tuple[str, str], tuple[int, int]] = {}
    for doc in results:
        for c in doc["cache_findings"]:  # two findings on one request: the larger figure holds
            at = (c["contract_id"], c["request_id"])
            found[at] = max(found.get(at, (0, 0)), (c["cached_input_tokens"], c["recorded_cached_input_tokens"]))
    known = sum(fact for fact, _ in found.values())
    understated = sum(max(0, fact - recorded) for fact, recorded in found.values())
    truth = {rid: fact for (c, rid), (fact, _) in found.items() if c == contract}
    for r in usable:
        if r.request_id not in truth:
            continue
        fact = min(truth[r.request_id], r.record["input_tokens"])
        if fact != r.cached:
            out.find("CACHE_MISREPORTED", r.request_id, f"record says {r.cached}, a probe shows {fact}")
            r.cached = fact
    asks, expected_total, disputed = [], 0, {}
    for r in usable:
        expected = r.receipt["expected_cached_input_tokens"] if r.receipt else None
        if r.request_id in truth or expected is None:
            continue
        expected = min(expected, r.record["input_tokens"])
        if expected > r.cached:
            disputed[r.request_id] = (r, expected)
            asks.append((expected - r.cached, r.request_id))
            expected_total += expected
    rate = Fraction(understated, known) if known else Fraction(0)
    taken = _accept_up_to(min(Fraction(1), P["loss_credit_factor"] * rate) * expected_total, asks)
    for rid, (r, expected) in disputed.items():
        out.find("CACHE_CORRECTED" if rid in taken else "CACHE_DISPUTED", rid, f"record says {r.cached}, the Buyer expected {expected}")
        if rid in taken:
            r.cached = expected


def _true(r: Request, i: int) -> int:
    """The Seller's time for token i, from 0, corrected by what the probes measured."""
    return r.seller_times[i] + r.bias + (r.stall if i else 0)


def _received(r: Request) -> list[int]:
    """Tokens the Buyer countersigned. Its arrival time speaks only past the transit allowance,
    and is all there is for a token the Seller did not log."""
    return [got if i >= len(r.seller_times) else max(_true(r, i), got - r.slack)
            for i, got in enumerate(r.buyer_times)]


def _stands(r: Request) -> list[int]:
    """The Seller's log up to its claim, corrected by the measured bias, then what the Buyer signed for beyond it."""
    logged = [_true(r, i) for i in range(min(r.claimed, len(r.seller_times)))]
    return logged + _received(r)[len(logged):]


def times_for(r: Request, side: str) -> list[int]:
    """Delivery times under one set of evidence: R-9.4, R-9.5 or R-9.8."""
    if r.record is None:
        return []
    if side == "seller":
        return r.seller_times[: r.claimed]
    return _received(r) if side == "buyer" or r.receipt_holds else _stands(r)


def _count(r: Request, times: list[int]) -> list[str]:
    if r.record is None:
        return [EXCLUDED] * (r.claimed + r.unlogged)
    reasoning = (r.record["reasoning"] or {}).get("count", 0)
    return classify(r.received_at, r.record["input_tokens"], times, max(r.claimed, len(times)), reasoning, r.ctx)


def governing_side(s: Settlement) -> tuple[str, dict[str, int]]:
    counts = {side: sum(r.outcomes[side].count(SERVED) for r in s.requests) for side in SIDES}
    return ("seller" if within_tolerance(counts["seller"], counts["buyer"]) else "meter"), counts


def owed(r: Request, served: int, label: dict[str, Any]) -> Fraction:
    return Fraction(0) if r.record is None else charge(r.record, served, label, r.cached, r.reasoning_ok, r.produced)


@dataclass
class Totals:
    """Sums over requests, and what the Seller charged."""
    gross: Fraction
    net: Fraction
    refund: Fraction
    extra: Fraction
    charged: Fraction


def totals(s: Settlement, basis: str, terms: dict[str, Any]) -> Totals:
    gross = net = refund = extra = Fraction(0)
    for r in s.requests:
        n = owed(r, r.outcomes[basis].count(SERVED), terms["price_label"])
        gross, net = gross + r.gross, net + n
        # Kept apart per request: an undercharge on one never cancels a refund due on another.
        refund, extra = refund + max(Fraction(0), r.gross - n), extra + max(Fraction(0), n - r.gross)
    # What was charged may differ from what the records claim. The difference is settled too.
    charged = gross if terms["amount_charged"] is None else Fraction(terms["amount_charged"])
    return Totals(gross, net, max(Fraction(0), refund + charged - gross), extra, charged)


def reconcile(terms: dict[str, Any], seller_log: list[dict[str, Any]], buyer_log: list[dict[str, Any]],
              probe_log: list[dict[str, Any]], notice_log: list[dict[str, Any]], keys: dict[str, Any],
              notes: list[str] | None = None) -> dict[str, Any]:
    """Return the reconciliation report, unsigned. Equal inputs give an equal report.

    `notes`, if given, collects readable explanations. They are not part of the report.
    """
    s = load(terms, seller_log, buyer_log, probe_log, notice_log, keys)
    label = terms["price_label"]
    basis, counts = governing_side(s)
    bearer = "none"
    if basis == "meter":
        off_s, off_b = abs(counts["seller"] - counts["meter"]), abs(counts["buyer"] - counts["meter"])
        bearer = "seller" if off_s > off_b else "buyer" if off_b > off_s else "split"

    t = totals(s, basis, terms)
    reasons: Counter[str] = Counter()
    rows = []
    for r in s.requests:
        served = r.outcomes[basis].count(SERVED)
        reasons.update(r.outcomes[basis])
        rows.append({"request_id": r.request_id, "claimed": r.claimed, **{w: r.outcomes[w].count(SERVED) for w in SIDES},
                     "governing": served, "net_charge": fmt(owed(r, served, label))})
    prepaid, bond = terms["charges_prepaid"], Fraction(terms["bond_balance"])
    draw = min(t.refund, bond) if prepaid else Fraction(0)
    signed = [r for r in s.requests if r.receipt is not None]
    both = {side: sum(r.outcomes[side].count(SERVED) for r in signed) for side in ("seller", "buyer")}
    countersigned = {"difference": both["seller"] - both["buyer"], "seller_count": both["seller"]}
    if one_sided([*terms["prior_periods"], countersigned]):
        s.find("ONE_SIDED_DIFFERENCES", "", f"{P['predominance_periods']} periods lean to one side")
    if notes is not None:
        notes.extend(s.notes)
    return {
        "type": "svt.reconciliation-report", "spec_version": SPEC_VERSION, "issued_at": terms["settled_at"],
        "contract_id": terms["contract_id"], "period": terms["period"],
        "meter": terms["meter"], "service_class": label["service_class"], "grade": label["grade"],
        "assurance_claimed": label["assurance_level"], "assurance_supported": sorted(s.levels),
        "inputs": {"terms": digest(terms), "seller_log": log_digest(seller_log), "buyer_log": log_digest(buyer_log),
                   "probe_log": log_digest(probe_log), "notice_log": log_digest(notice_log), "key_list": digest(s.key_list)},
        "counts": {**counts, "governing": counts[basis]}, "countersigned": countersigned,
        "within_tolerance": basis == "seller", "tolerance_ppm": P["acceptance_tolerance_ppm"], "governing_record": basis,
        "reconstruction_cost_borne_by": bearer, "outcomes": {k: reasons[k] for k in OUTCOMES}, "currency": label["currency"],
        "charged": fmt(t.charged), "gross_charge": fmt(t.gross), "net_charge": fmt(t.net), "refund": fmt(t.refund),
        "additional_charge": fmt(t.extra), "refund_from_bond": fmt(draw),
        "refund_unfunded": fmt(t.refund - draw if prepaid else Fraction(0)),
        "requests": rows, "findings": sorted(s.findings, key=lambda f: (f["request_id"], f["code"])),
    }


def check_settleable(report: dict[str, Any], keys: dict[str, Any], certificates: list[str]) -> None:
    """A report settles a contract only when a certified Meter has signed it."""
    validate(report, "svt.reconciliation-report")
    if report["meter"]["certificate"] not in certificates:
        raise SvtError(f"meter certificate {report['meter']['certificate']} is not on the public register")
    verify(report, keys, role="meter", owner=report["meter"]["operator_id"])


def settle_again(first: dict[str, Any], again: dict[str, Any]) -> dict[str, Any]:
    """R-9.22: settle a period a second time. Only records, countersignatures, keys and the date are new."""
    reconcile(**first)  # a first settlement that would be refused was none
    terms, now = first["terms"], parse(again["settled_at"])
    if now <= parse(terms["settled_at"]):
        raise SvtError("a second settlement is later than the first")
    if now > parse(terms["period"]["end"]) + P["settle_days"] * 86400 * NS:
        raise SvtError(f"more than {P['settle_days']} days after its end a period is not settled again")
    _, records, answered = _place(terms, again["seller_log"], again["buyer_log"])
    belongs, fresh = records.keys() | answered.keys(), False
    for log in ("seller_log", "buyer_log"):
        before, after = dict(_digests(first[log])), dict(_digests(again[log]))
        if not before.keys() <= after.keys():
            raise SvtError("a line of the first settlement is missing from the log")
        fresh = fresh or any(d.get("contract_id") == terms["contract_id"] and _named(d) and d["request_id"] in belongs
                             and ((t := _time(d, "issued_at")) is None or t <= now) for h, d in after.items() if h not in before)
    if not fresh:
        raise SvtError("no record or countersignature of this period is new, so the first settlement stands")

    def known(log: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Without lines dated after the first settlement: they were not used then, and the later date must not bring them in."""
        return [d for d in log if not isinstance(d, dict) or (t := _time(d, "issued_at")) is None or t <= parse(terms["settled_at"])]

    now_terms = {**terms, "settled_at": again["settled_at"], "issued_at": again["settled_at"]}
    return reconcile(now_terms, again["seller_log"], again["buyer_log"],
                     known(first["probe_log"]), known(first["notice_log"]), again["keys"])
