"""Build vectors/ and examples/ from scenarios written here.

Expected results are literals, worked out by hand or by a second method, never copied from the
implementation's output. Signatures use test keys derived from public names: they protect nothing.

Run: python scripts/build_vectors.py
"""
from __future__ import annotations

import base64
import copy
import hashlib
import itertools
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

from svt.canonical import digest  # noqa: E402
from svt.conform import rules  # noqa: E402
from svt.paramlog import append  # noqa: E402
from svt.params import P  # noqa: E402
from svt.served import deployment_id  # noqa: E402
from svt.sign import b64, key_id, public_bytes, sign  # noqa: E402
from svt.timeutil import parse, render  # noqa: E402

V = "1.0.0"
MS = 1_000_000
DAY0, DAY1 = "2027-01-12T00:00:00.000000000Z", "2027-01-13T00:00:00.000000000Z"
NOON = "2027-01-12T12:00:00.000000000Z"
SETTLED = "2027-01-15T00:00:00.000000000Z"
OUT: dict[int, list[dict[str, Any]]] = {}


def private(name: str) -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(hashlib.sha256(f"svt-test-key-{name}".encode()).digest())


KEYS = {n: private(n) for n in ("seller-a", "buyer-b", "meter-m", "stranger")}


def key_entry(name: str, role: str, **over: Any) -> dict[str, Any]:
    pub = public_bytes(KEYS[name])
    return {"key_id": key_id(pub), "public_key": b64(pub), "owner": name, "role": role,
            "not_before": "2027-01-01T00:00:00.000000000Z", "not_after": "2028-01-01T00:00:00.000000000Z",
            "revoked_at": None, "invalid_from": None, "proof": None, **over}


def key_list(**over: dict[str, Any]) -> dict[str, Any]:
    roles = {"seller-a": "seller", "buyer-b": "buyer", "meter-m": "meter"}
    return {"type": "svt.key-list", "spec_version": V, "issued_at": DAY0,
            "keys": [key_entry(n, r, **over.get(n.replace("-", "_"), {})) for n, r in roles.items()]}


DEP = {"model": "example-70b", "version": "2026-11", "precision": "fp8", "tokenizer": "example-tok-1",
       "serving_system": "example-serve 1.4", "silicon_class": "accelerator-class-x"}
DID = deployment_id(DEP)
LIMITS = {"ttft_base_ns": 1000 * MS, "ttft_per_input_token_ns": 100_000, "tpot_ns": 50 * MS}
METER = {"operator_id": "meter-m", "certificate": "REFERENCE-UNCERTIFIED"}


def label(**over: Any) -> dict[str, Any]:
    doc = {"type": "svt.price-label", "spec_version": V, "issued_at": "2027-01-05T00:00:00.000000000Z",
           "offer_id": "offer-1", "seller_id": "seller-a", "deployment_id": DID, "deployment": DEP,
           "service_class": "interactive", "limits": LIMITS, "grade": "G2", "floor_version": "2027.1",
           "assurance_level": "A1", "currency": "USD", "price_per_msvt": "20.000000", "reservation_fee": "0.000000", "reservation": None,
           "open_weights": True, "weights_sha256": "ab" * 32,
           "reasoning_price_per_million": "10.000000", "input_weights": P["input_weights"],
           "cache_policy": {"minimum_prefix_tokens": 1024, "lifetime_s": 300}, "fallback_index": None,
           "plain_language": "You pay $20 for each million tokens that arrive on time and at grade G2. Late or "
                             "low-quality tokens are free.", **over}
    return sign(doc, KEYS["seller-a"])


def resign(doc: dict[str, Any], **over: Any) -> dict[str, Any]:
    """The same document with some members changed, signed again by the same test key."""
    who = next(k for k in KEYS.values() if key_id(public_bytes(k)) == doc["signature"]["key_id"])
    return sign({**{k: v for k, v in doc.items() if k != "signature"}, **over}, who)


PRICED = digest(label())


def registry(**over: Any) -> dict[str, Any]:
    return {"seller_id": "seller-a", "deployment_id": DID, "deployment": DEP, "grade": "G2", "floor_version": "2027.1", "open_weights": True,
            "qualified_from": "2027-01-05T00:00:00.000000000Z", "qualified_until": "2028-01-05T00:00:00.000000000Z",
            "suspensions": [], **over}


def terms(lab: dict[str, Any] | None = None, **over: Any) -> dict[str, Any]:
    return {"type": "svt.settlement-terms", "spec_version": V, "issued_at": SETTLED, "contract_id": "contract-1",
            "seller_id": "seller-a", "buyer_id": "buyer-b", "period": {"start": DAY0, "end": DAY1},
            "settled_at": SETTLED, "meter": METER, "price_label": lab or label(), "registry": [registry()],
            "charges_prepaid": True, "amount_charged": None, "bond_balance": "10000.000000", "prior_periods": [], **over}


def at(base: str, ms: float) -> str:
    return render(parse(base) + round(ms * MS))


def chunks(base: str, parts: list[tuple[float, int]]) -> list[dict[str, Any]]:
    return [{"at": at(base, ms), "tokens": n} for ms, n in parts]


def request(rid: str, sent: list[tuple[float, int]], *, got: list[tuple[float, int]] | str | None = "same",
            claimed: int | None = None, base: str = "2027-01-12T06:00:00.000000000Z", tokens_in: int = 1000,
            cached: int = 0, expected: int | None = None, reasoning: int = 0, authorized: bool = True,
            uncertainty: int = MS, auth_uncertainty: int = MS, signer: str = "seller-a", cls: str = "interactive", dep: str = DID,
            retry_of: str | None = None, transit_ms: float = 40, tag: str | None = None, finished: str = "stop", signed_ms: float = -20,
            ) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """A signed Seller record, and the countersignature unless got is None."""
    common = {"spec_version": V, "request_id": rid, "contract_id": "contract-1"}
    auth = sign({"type": "svt.request-authorization", "issued_at": at(base, signed_ms),
                 "clock": {"source": "NTP", "uncertainty_ns": auth_uncertainty}, "tag": tag, **common, "deployment_id": dep,
                 "label_digest": PRICED, "service_class": cls, "input_tokens": tokens_in, "language_band": "english"}, KEYS["buyer-b"]) if authorized else None
    root = hashlib.sha256(f"reasoning-{rid}".encode()).hexdigest()
    rec = sign({"type": "svt.token-record", "issued_at": at(base, max([60_000, *(ms for ms, _ in sent)])), **common, "deployment_id": dep,
                "service_class": cls, "received_at": base, "clock": {"source": "PTP", "uncertainty_ns": uncertainty},
                "input_tokens": tokens_in, "cached_input_tokens": cached,
                "output_tokens": sum(n for _, n in sent) if claimed is None else claimed,
                "deliveries": chunks(base, sent), "finished": finished,
                "reasoning": {"count": reasoning, "method": "svt-coin-1", "embedding_model": "example-embed-1", "root": root} if reasoning else None,
                "retry_of": retry_of, "authorization": auth}, KEYS[signer])
    if got is None:
        return rec, None
    parts = [(ms + transit_ms, n) for ms, n in sent] if got == "same" else got
    return rec, sign({"type": "svt.countersignature", "issued_at": at(base, max([90_000, *(ms for ms, _ in parts)])), **common,
                      "record_digest": digest(rec), "receipts": chunks(base, parts),
                      "clock": {"source": "NTP", "uncertainty_ns": MS},
                      "expected_cached_input_tokens": expected}, KEYS["buyer-b"])


def accepted(rec: dict[str, Any], receipt: dict[str, Any] | None, now: str) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """The same traffic, requested under another label."""
    if rec["authorization"] is None or rec["authorization"]["label_digest"] != PRICED:
        return rec, receipt
    new = resign(rec, authorization=resign(rec["authorization"], label_digest=now))
    if receipt and receipt["record_digest"] == digest(rec):
        receipt = resign(receipt, record_digest=digest(new))
    return new, receipt


def bundle(*pairs: tuple[dict[str, Any], dict[str, Any] | None], probes: list[dict[str, Any]] | None = None,
           keys: dict[str, Any] | None = None, **over: Any) -> dict[str, Any]:
    if over.get("lab") and (now := digest(over["lab"])) != PRICED:
        pairs = tuple(accepted(rec, receipt, now) for rec, receipt in pairs)
    notices = over.pop("material_changes", [])
    return {"terms": terms(**over), "notice_log": notices, "seller_log": [r for r, _ in pairs],
            "buyer_log": [b for _, b in pairs if b is not None], "probe_log": [probe()] if probes is None else probes, "keys": keys or key_list()}


def probe(passed: tuple[int, int, int] = (700, 500, 900), **over: Any) -> dict[str, Any]:
    doc = {"type": "svt.probe-result", "spec_version": V, "issued_at": SETTLED, "meter": METER, "seller_id": "seller-a", "deployment_id": DID,
           "grade": "G2", "floor_version": "2027.1", "probe_set_version": "2027.1-a",
           "window": {"start": DAY0, "end": DAY1}, "probes_sent": 3000, "requests_observed": 200000, "provenance": "measured",
           "scores": {s: {"tested": 1000, "passed": n, "reference_passed": n} for s, n in zip(("mmlu_pro", "gpqa_diamond", "ifeval"), passed, strict=True)},
           "cache_findings": [], "reasoning_audits": [], "timing_bias_ns": 0, "stream_bias_ns": 0, "delivery": delivered(100000, 100000),
           "blind_test": {"correct": 1000, "samples": 2000}, "integrity": None, "preregistration": "https://example.org/prereg/1", "schedule_digest": "cd" * 32, "closed_by": "complete", "reference_runs": 4, "blind_control": {"correct": 2000, "samples": 2000}, **over}
    doc.setdefault("items_registered", max(1000, *(s["tested"] for s in doc["scores"].values())))
    return sign(doc, KEYS["meter-m"])


def delivered(logged: int, received: int, recounted: int | None = None) -> dict[str, int]:
    return {"tokens_logged": logged, "tokens_received": received, "tokens_recounted": received if recounted is None else recounted}


def loss(percent: int) -> dict[str, int]:
    """Probes lost this share of what the Seller logged."""
    return delivered(100000, 1000 * (100 - percent))


def finding(rid: str, true: int, stated: int, contract: str = "contract-1") -> dict[str, Any]:
    return {"contract_id": contract, "request_id": rid, "cached_input_tokens": true, "recorded_cached_input_tokens": stated}


def letters(n: int) -> str:
    """a to z, then aa to az, and so on."""
    return (letters(n // 26 - 1) if n > 25 else "") + chr(97 + n % 26)


def add(rule: str, title: str, op: str, inp: Any, expect: Any, *also: str) -> None:
    sec = int(rule[2:].split(".")[0])
    items = OUT.setdefault(sec, [])
    n = sum(v["rules"][0] == rule for v in items)
    items.append({"id": f"V-{rule[2:]}-{letters(n)}", "title": title, "rules": [rule, *also], "op": op,
                  "input": inp, "expect": expect})


def refuse(message: str) -> dict[str, Any]:
    return {"error": True, "reference_message": message}


# An unusable probe result counts as none. Alone, it leaves the period without probes, and the logs decide.
IGNORED = {"counts": {"governing": 100}, "codes": ["ASSURANCE_NOT_SUPPORTED", "NO_PROBE_EVIDENCE", "PROBE_RESULT_UNUSABLE"]}
BESIDE = {"counts": {"governing": 100}, "codes": ["PROBE_RESULT_UNUSABLE"]}  # a good result stands beside it
GOOD = [(500, 1), (540, 99)]  # first token at 500 ms, the other 99 together 40 ms later
T = "2027-01-12T06:00:00.000000000Z"


def tok(sent: list[tuple[float, int]], claimed: int | None = None, **over: Any) -> dict[str, Any]:
    return {"received_at": T, "input_tokens": 1000, "deliveries": chunks(T, sent),
            "claimed": sum(n for _, n in sent) if claimed is None else claimed, "reasoning_count": 0,
            "service_class": "interactive", "limits": LIMITS, "qualified": True, "above_floor": True, **over}


# ------------------------------------------------------------------ Section 2
def s2() -> None:
    ok = ["SERVED"] * 3
    add("R-2.1", "A token that passes all four tests is served", "classify", tok([(500, 1), (540, 2)]), ok)
    add("R-2.1", "Order: unqualified is reported before late", "classify", tok([(5000, 2)], qualified=False, above_floor=False),
        ["UNQUALIFIED_DEPLOYMENT"] * 2)
    add("R-2.1", "Order: below the floor is reported before late", "classify", tok([(5000, 2)], above_floor=False),
        ["BELOW_GRADE_FLOOR"] * 2)
    add("R-2.1", "Order: a late first token is reported before an undelivered one", "classify", tok([(5000, 2)], 3),
        ["LATE_FIRST_TOKEN"] * 3)
    zero = {"counts": {"seller": 0, "buyer": 0, "governing": 0}, "net_charge": "0.000000"}
    add("R-2.2", "Unqualified deployment: not in the registry", "reconcile", bundle(request("r1", GOOD), registry=[]),
        {**zero, "outcomes": {"UNQUALIFIED_DEPLOYMENT": 100, "SERVED": 0}}, "R-6.2")
    add("R-2.2", "Unqualified deployment: qualification had expired", "reconcile",
        bundle(request("r1", GOOD), registry=[registry(qualified_until=T)]), {**zero, "outcomes": {"UNQUALIFIED_DEPLOYMENT": 100}})
    # 597 of 1,000 on MMLU-Pro has an upper bound of 0.629499, below the 0.63 threshold of G2.
    add("R-2.3", "Below the floor: every token in a failed probe window", "reconcile",
        bundle(request("r1", GOOD), probes=[probe((597, 500, 900))]), {**zero, "outcomes": {"BELOW_GRADE_FLOOR": 100}})
    bad = probe((597, 500, 900), window={"start": "2027-01-12T05:00:00.000000000Z", "end": NOON})
    trio = [request(f"r{i}", GOOD, base=f"2027-01-12T{h:02d}:00:00.000000000Z") for i, h in ((1, 4), (2, 6), (3, 12), (4, 18))]
    add("R-2.3", "Before, inside and after a failed window: served, below the floor, suspended", "reconcile", bundle(*trio, probes=[bad]),
        {"counts": {"governing": 100}, "outcomes": {"SERVED": 100, "BELOW_GRADE_FLOOR": 100, "UNQUALIFIED_DEPLOYMENT": 200}}, "R-6.11")
    add("R-2.3", "Requalified at 15:00: tokens count again from then", "reconcile",
        bundle(*trio, probes=[bad], registry=[registry(), registry(qualified_from="2027-01-12T15:00:00.000000000Z")]),
        {"counts": {"governing": 200}, "outcomes": {"UNQUALIFIED_DEPLOYMENT": 100}}, "R-6.11")
    add("R-2.4", "Limits: one slow token among good ones fails alone", "classify", tok([(500, 1), (551, 1), (600, 1)]),
        ["SERVED", "SLOW_TOKEN", "SERVED"])
    add("R-2.5", "Undelivered: claimed but never sent", "classify", tok([(500, 1), (540, 1)], 4),
        ["SERVED", "SERVED", "UNDELIVERED", "UNDELIVERED"])
    add("R-2.5", "Reasoning tokens billed as served: two of three missing tokens are explained by the commitment",
        "classify", tok([(500, 1)], 4, reasoning_count=2),
        ["SERVED", "REASONING_BILLED_AS_SERVED", "REASONING_BILLED_AS_SERVED", "UNDELIVERED"], "R-4.1")
    # Input 1,000 x 0.17 = 170 equivalents. Claimed: (100 + 170) x $20/M = $0.005400. Late: nothing owed.
    add("R-2.6", "A late response is refunded in full, input included", "reconcile", bundle(request("r1", [(1101, 100)])),
        {"gross_charge": "0.005400", "net_charge": "0.000000", "refund": "0.005400",
         "outcomes": {"LATE_FIRST_TOKEN": 100}})
    # Limit: 1,000 ms + 1,000 tokens x 0.1 ms = 1,100 ms.
    add("R-2.7", "Exactly at the limit counts", "classify", tok([(1100, 1)]), ["SERVED"])
    late = tok([(1100, 1)])
    late["deliveries"][0]["at"] = render(parse(late["deliveries"][0]["at"]) + 1)
    add("R-2.7", "One nanosecond past the limit does not", "classify", late, ["LATE_FIRST_TOKEN"])
    add("R-2.7", "A declared uncertainty of 10 ms does not rescue a token 1 ms late", "reconcile",
        bundle(request("r1", [(1101, 10)], uncertainty=10 * MS)), {"outcomes": {"LATE_FIRST_TOKEN": 10}})


# ------------------------------------------------------------------ Section 3
def s3() -> None:
    add("R-3.1", "A label at the class ceilings is accepted", "check_label",
        label(limits={"ttft_base_ns": 2000 * MS, "ttft_per_input_token_ns": 425_000, "tpot_ns": 200 * MS}), "ok")
    add("R-3.1", "A label looser than its class is refused", "check_label", label(limits={**LIMITS, "tpot_ns": 200 * MS + 1}),
        refuse("looser than the class ceiling"))
    add("R-3.1", "A label on a floor version nobody defined is refused", "check_label", label(floor_version="2031.1"), refuse("floor version"), "R-6.8")
    add("R-3.1", "A first-token limit that ignores prompt length is refused", "check_label", label(limits={**LIMITS, "ttft_per_input_token_ns": 0}),
        refuse("must grow with declared prompt length"))
    add("R-3.1", "An interactive label without its limits is refused", "check_label", label(limits={"window_ns": 1}),
        refuse("declares exactly"))
    add("R-3.2", "A late first token fails every token of the request", "classify", tok([(1101, 1), (1102, 2)]),
        ["LATE_FIRST_TOKEN"] * 3)
    add("R-3.2", "The limit grows with declared input: 1,101 ms is in time for 1,010 tokens", "classify",
        tok([(1101, 1), (1102, 2)], input_tokens=1010), ["SERVED"] * 3)
    add("R-3.3", "Slow token: due 50 ms after the first, sent after 51 ms", "classify", tok([(500, 1), (551, 1)]),
        ["SERVED", "SLOW_TOKEN"])
    add("R-3.3", "Grouped delivery is on time when each token meets its own due time", "classify",
        tok([(500, 4), (650, 4), (800, 4)]), ["SERVED"] * 12)
    add("R-3.3", "After a stall only the overdue tokens fail", "classify", tok([(500, 1), (750, 6)]),
        ["SERVED", "SLOW_TOKEN", "SLOW_TOKEN", "SLOW_TOKEN", "SLOW_TOKEN", "SERVED", "SERVED"])
    # 100 ms over 3 intervals of 50 ms = 0.666667 of the limit in aggregate, yet token 2 is late.
    add("R-3.4", "Aggregate TPOT is inside the limit while token 2 is still slow", "cuw",
        {"bundle": bundle(request("r1", [(500, 1), (600, 3)], tokens_in=0)), "declaration": declaration()},
        {"results": {"aggregate": {"per_served_token": {"compliant": 3}, "latency_margin": {"tpot_p50": "0.333333"}}}})
    window = {"service_class": "batch", "limits": {"window_ns": 3_600_000 * MS}}
    add("R-3.5", "Batch: in the window, then one millisecond past it", "classify",
        tok([(3_600_000, 1), (3_600_001, 1)], **window), ["SERVED", "OUTSIDE_COMPLETION_WINDOW"])
    add("R-3.5", "Asynchronous: no limit on the first token", "classify",
        tok([(3_000_000, 2)], service_class="asynchronous", limits={"window_ns": 3_600_000 * MS}), ["SERVED"] * 2)
    rec = request("r1", GOOD)[0]
    add("R-3.6", "Millisecond timestamps are refused", "validate", {**rec, "received_at": "2027-01-12T06:00:00.000Z"},
        refuse("received_at"))
    add("R-3.6", "A zone offset is refused", "validate", {**rec, "received_at": "2027-01-12T06:00:00.000000000+00:00"},
        refuse("received_at"))
    add("R-3.6", "Second 60 is refused", "validate", {**rec, "received_at": "2027-01-12T06:00:60.000000000Z"},
        refuse("received_at"))
    add("R-3.6", "February 30 is refused", "validate", {**rec, "received_at": "2027-02-30T06:00:00.000000000Z"}, refuse("received_at"))
    add("R-3.6", "A line feed after the Z is refused", "validate", {**rec, "received_at": T + "\n"}, refuse("received_at"))
    add("R-3.6", "The same holds inside a label that the terms carry", "reconcile",
        bundle(request("r1", GOOD), lab=label(price_per_msvt="20.000000\n")), refuse("price_per_msvt"), "R-1.3")
    add("R-3.6", "A notice for another Deployment with such a date changes nothing here", "reconcile",
        bundle(request("r1", GOOD), material_changes=[change_notice(from_deployment_id="dep:" + "0" * 64, effective_at="2027-02-30T00:00:00.000000000Z")]),
        {"counts": {"governing": 100}, "codes": []}, "R-1.3")
    add("R-3.8", "A clock uncertain by more than 10 ms cannot be used", "reconcile",
        bundle(request("r1", GOOD, uncertainty=10 * MS + 1)),
        {"counts": {"governing": 0}, "refund": "0.005400", "codes": ["SELLER_RECORD_INVALID"]})
    add("R-3.8", "The same limit holds for the Buyer's signed request", "reconcile", bundle(request("r1", GOOD, auth_uncertainty=10 * MS + 1)),
        {"counts": {"governing": 0}, "codes": ["SELLER_RECORD_INVALID"]})
    add("R-3.9", "A print names one service class", "validate", {**index_print(), "service_class": ["interactive", "batch"]},
        refuse("service_class"))


# ------------------------------------------------------------------ Sections 4 and 5
def s4() -> None:
    add("R-4.1", "Ten committed reasoning tokens are billed apart and not counted", "reconcile",
        bundle(request("r1", GOOD, tokens_in=0, reasoning=10)),
        # 100 x $20/M + 10 x $10/M = $0.002100
        {"counts": {"governing": 100}, "net_charge": "0.002100"}, "R-4.2")
    add("R-4.2", "No price on the label: reasoning tokens are free", "reconcile",
        bundle(request("r1", GOOD, tokens_in=0, reasoning=10), lab=label(reasoning_price_per_million=None)),
        {"net_charge": "0.002000"})
    tokens = [{"salt": f"{i:02x}" * 16, "fingerprint": hashlib.sha256(f"token-{i}".encode()).hexdigest()} for i in range(5)]
    rows = [t["fingerprint"] for t in tokens]

    def h(*parts: bytes) -> bytes:  # a second construction of the tree, written out by hand
        return hashlib.sha256(b"".join(parts)).digest()
    lf = [h(b"\0", i.to_bytes(8, "big"), bytes.fromhex(t["salt"]), bytes.fromhex(t["fingerprint"])) for i, t in enumerate(tokens)]
    n01, n23 = h(b"\1", lf[0], lf[1]), h(b"\1", lf[2], lf[3])
    n0123 = h(b"\1", n01, n23)
    root = h(b"\2", (5).to_bytes(8, "big"), h(b"\1", n0123, lf[4])).hex()
    add("R-4.3", "Root and opening path for five tokens, unpaired leaf last", "reasoning", {"tokens": tokens, "open": 4, "embedding_rows": rows},
        {"root": root, "path": [None, None, n0123.hex()], "opens": True})
    add("R-4.5", "An opening fails when the claimed count is inflated", "reasoning", {"tokens": tokens, "open": 2, "embedding_rows": rows},
        {"root": root, "opens": True, "opens_with_wrong_count": False})
    add("R-4.5", "A leaf that is no row of the embedding table fails", "reasoning", {"tokens": tokens, "open": 2, "embedding_rows": rows[:2]},
        {"root": root, "opens": False})
    audit = [probe(reasoning_audits=[{"contract_id": "contract-1", "request_id": "r1", "leaves_opened": 10, "passed": False}])]
    add("R-4.5", "A failed audit strikes the reasoning charge of that request", "reconcile",
        bundle(request("r1", GOOD, tokens_in=0, reasoning=10), request("r2", GOOD, tokens_in=0, reasoning=10), probes=audit),
        {"net_charge": "0.004100", "refund": "0.000100", "codes": ["REASONING_AUDIT_FAILED"]})
    other = [probe(reasoning_audits=[{"contract_id": "contract-9", "request_id": "r1", "leaves_opened": 10, "passed": False}])]
    add("R-4.5", "A failed audit under another contract leaves a namesake alone", "reconcile",
        bundle(request("r1", GOOD, tokens_in=0, reasoning=10), probes=other), {"net_charge": "0.002100", "codes": []})


def s5() -> None:
    rec = request("r1", GOOD)[0]
    add("R-5.1", "A record without a cached-input count is refused", "validate",
        {k: v for k, v in rec.items() if k != "cached_input_tokens"}, refuse("cached_input_tokens"))
    # 800 x 0.17 + 200 x 0.017 = 139.4
    add("R-5.2", "Cached and uncached input in band C1", "input_equivalents", {"input_tokens": 1000, "cached": 200}, "139.400000")
    add("R-5.2", "200,000 tokens is still band C1", "input_equivalents", {"input_tokens": 200000, "cached": 0}, "34000.000000")
    # 200,001 x 0.34 = 68,000.34: the band is set by the whole request.
    add("R-5.2", "One more token moves the whole request to band C2", "input_equivalents", {"input_tokens": 200001, "cached": 0},
        "68000.340000")
    own = copy.deepcopy(P["input_weights"])
    own[0]["input_ppm"] = 200000
    add("R-5.3", "A label with its own weights is refused", "check_label", label(input_weights=own), refuse("no venue sets its own"))
    # Half the tokens served: (50 + 0.5 x 170) x $20/M = $0.002700
    add("R-5.4", "Input is charged in the share of output that was served", "reconcile",
        bundle(request("r1", [*GOOD[:1], (540, 49)], claimed=100)),
        {"counts": {"governing": 50}, "gross_charge": "0.005400", "net_charge": "0.002700", "refund": "0.002700"})
    # Ten of 20 tokens were late and left out of the log. Probes received 20,000 and the Seller logged 10,000: rate 1, so up to 3 times the claim.
    # Served 10 of 20 produced: (10 + 0.5 x 170) x $20/M = $0.001900, and 20 - 10 late tokens stay unserved.
    hidden = request("r1", [(500, 10)], got=[(540, 10), (9540, 10)])
    under = delivered(10000, 20000)
    add("R-5.4", "Late tokens left out of the log still dilute the input, when probes show the habit", "reconcile", bundle(hidden, probes=[probe(delivery=under)]),
        {"counts": {"seller": 10, "buyer": 10}, "net_charge": "0.001900", "codes": ["TOKENS_NOT_LOGGED"]})
    add("R-5.4", "With honest probes the gap is reported and changes nothing", "reconcile", bundle(hidden),
        {"net_charge": "0.003600", "codes": ["TOKENS_NOT_LOGGED"]})
    # Rate 0.1: produced is at most 10 x 1.2 = 12. (10 + 170 x 10/12) x $20/M = $0.003033.
    both_ = [probe(delivery=under, probe_set_version="a"), probe(probe_set_version="b")]
    add("R-5.4", "In overlapping windows the larger unlogged rate counts", "reconcile", bundle(hidden, probes=both_), {"net_charge": "0.001900"})
    add("R-5.4", "The correction stops at twice the rate the probes saw", "reconcile",
        bundle(hidden, probes=[probe(delivery=delivered(10000, 11000))]), {"net_charge": "0.003033"})
    # Ten tokens, then the stream broke: 10 x $20/M is owed, and neither the 1,000 input nor the 500 reasoning tokens.
    add("R-5.4", "A broken answer carries no input or reasoning charge", "reconcile",
        bundle(request("r1", [(500, 10)], reasoning=500, finished="error")), {"gross_charge": "0.008600", "net_charge": "0.000200", "refund": "0.008400"})
    add("R-5.4", "An answer the Buyer stopped is charged as usual", "reconcile",
        bundle(request("r1", [(500, 10)], finished="cancelled")), {"net_charge": "0.003600", "refund": "0.000000"})
    add("R-5.4", "Reasoning with no answer carries no charge", "reconcile",
        bundle(request("r1", [], got=[], reasoning=500)), {"gross_charge": "0.000000", "net_charge": "0.000000"})
    pair = (request("p1", GOOD, tokens_in=2000), request("r2", GOOD, tokens_in=2000, expected=1000))
    # Claimed per request: 100 + 2,000 x 0.17 = 440. Owed for p1, 2,000 cached: 100 + 34 = 134.
    # Owed for r2, 1,000 cached: 100 + 170 + 17 = 287. Refund (880 - 421) x $20/M = $0.009180.
    found = [probe(cache_findings=[finding("p1", 2000, 0)])]
    add("R-5.5", "Cache misreported: a probe proves it, and the Buyer's figure is credited elsewhere", "reconcile",
        bundle(*pair, probes=found),
        {"counts": {"governing": 200}, "gross_charge": "0.017600", "net_charge": "0.008420", "refund": "0.009180",
         "codes": ["CACHE_MISREPORTED", "CACHE_CORRECTED"]})
    add("R-5.5", "With no proof the difference is reported and changes nothing", "reconcile", bundle(*pair),
        {"refund": "0.000000", "codes": ["CACHE_DISPUTED"]})
    # The record left out 200 of 2,000: 10%, so the limit is 20% of the 3,000 expected, or 600. Disputes of 400, 1,100 and 1,500: only 400 fits.
    three = (request("p1", GOOD, tokens_in=2000, cached=1800), request("a", GOOD, tokens_in=2000, expected=400),
             request("b", GOOD, tokens_in=2000, expected=1100), request("c", GOOD, tokens_in=2000, expected=1500))
    found = [probe(cache_findings=[finding("p1", 2000, 1800)])]
    add("R-5.5", "Credit stops at twice the understated share, smallest dispute first", "reconcile", bundle(*three, probes=found),
        {"codes": ["CACHE_CORRECTED", "CACHE_DISPUTED", "CACHE_DISPUTED", "CACHE_MISREPORTED"]})
    two = [probe(cache_findings=[finding("p1", n, 0)], probe_set_version=f"2027.1-{n}") for n in (500, 2000)]
    # 100 + 34 = 134 units x $20/M.
    add("R-5.5", "Of two findings on one request the larger holds", "reconcile", bundle(pair[0], probes=two), {"net_charge": "0.002680"})
    # The probe ran under contract-9. Its p1 is another request, and its record left out everything.
    away = [probe(cache_findings=[finding("p1", 2000, 0, "contract-9")])]
    add("R-5.5", "A finding under another contract counts toward the share and corrects no namesake", "reconcile", bundle(*pair, probes=away),
        {"codes": ["CACHE_CORRECTED"], "requests": [{"request_id": "p1", "net_charge": "0.008800"}, {"request_id": "r2", "net_charge": "0.005740"}]})
    over = (request("p1", GOOD, tokens_in=2000, cached=2000), request("r2", GOOD, tokens_in=2000, expected=1000))
    add("R-5.5", "A record that overstates cached input proves nothing for the Buyer", "reconcile",
        bundle(*over, probes=[probe(cache_findings=[finding("p1", 1000, 2000)])]),
        {"codes": ["CACHE_MISREPORTED", "CACHE_DISPUTED"]})
    rec, cs = request("r1", GOOD)
    inflated = sign({k: v for k, v in {**rec, "input_tokens": 9000}.items() if k != "signature"}, KEYS["seller-a"])
    add("R-5.6", "A record that inflates the input the Buyer signed cannot be used", "reconcile", bundle((inflated, cs)),
        {"counts": {"governing": 0}, "net_charge": "0.000000", "outcomes": {"RECORD_EXCLUDED": 100}, "codes": ["SELLER_RECORD_INVALID"]})


# ------------------------------------------------------------------ Sections 6 and 7
def s6() -> None:
    text = json.dumps(DEP, sort_keys=True, separators=(",", ":"))  # all-ASCII values: same as RFC 8785
    add("R-6.1", "The identifier is the hash of six fields", "deployment_id", DEP, "dep:" + hashlib.sha256(text.encode()).hexdigest())
    add("R-6.1", "A missing field is refused", "deployment_id", {k: v for k, v in DEP.items() if k != "precision"}, refuse("precision"))
    fp4 = {**DEP, "precision": "fp4"}
    add("R-6.2", "A change of precision makes a new deployment, and the old qualification does not cover it", "reconcile",
        bundle(request("r1", GOOD, dep=deployment_id(fp4)), lab=label(deployment=fp4, deployment_id=deployment_id(fp4))),
        {"outcomes": {"UNQUALIFIED_DEPLOYMENT": 100}})
    base = {"mmlu_pro": 700000, "gpqa_diamond": 500000, "ifeval": 900000, "ttft_p99_ns": 1000 * MS, "tpot_p99_ns": 40 * MS, "items_per_suite": 1000}
    add("R-6.3", "A 1% move in one suite is material", "material", {"changed": ["scheduler"], "before": base, "after": {**base, "gpqa_diamond": 505000}}, True)
    add("R-6.3", "Latency 5% faster is material too", "material", {"changed": ["scheduler"], "before": base, "after": {**base, "tpot_p99_ns": 38 * MS}}, True)
    add("R-6.3", "Smaller moves are not", "material",
        {"changed": ["scheduler"], "before": base, "after": {**base, "gpqa_diamond": 504999, "tpot_p99_ns": 41 * MS}}, False)
    add("R-6.3", "A test on too few items clears nothing", "material",
        {"changed": ["scheduler"], "before": base, "after": {**base, "items_per_suite": 999}}, True)
    add("R-6.3", "A new chat template is material whatever the test shows", "material",
        {"changed": ["chat_template"], "before": base, "after": base}, True)
    add("R-6.3", "An unlisted change nobody measured is material", "material", {"changed": ["scheduler"], "before": None, "after": None}, True)
    add("R-6.4", "Announced a day ahead", "material_change", change_notice(), "ok")
    add("R-6.4", "Announced as it takes effect", "material_change", change_notice(effective_at=DAY0), refuse("before it takes effect"))
    same = change_notice(to_deployment=DEP, to_deployment_id=DID, changed=["chat_template"], effective_at=NOON)
    both = (request("r1", GOOD), request("r2", GOOD, base=NOON))
    add("R-6.4", "A new chat template keeps the identifier and ends the old qualification", "reconcile", bundle(*both, material_changes=[same]),
        {"counts": {"governing": 100}, "outcomes": {"UNQUALIFIED_DEPLOYMENT": 100}}, "R-2.2")
    add("R-6.4", "An entry that starts when the change does is a new qualification", "reconcile",
        bundle(*both, material_changes=[same], registry=[registry(), registry(qualified_from=NOON)]), {"counts": {"governing": 200}}, "R-2.2")
    add("R-6.4", "A late notice ends the entry all the same and is reported", "reconcile",
        bundle(*both, material_changes=[change_notice(to_deployment=DEP, to_deployment_id=DID, changed=["chat_template"], issued_at=NOON, effective_at=NOON)]),
        {"counts": {"governing": 100}, "codes": ["ASSURANCE_NOT_SUPPORTED", "MATERIAL_CHANGE_LATE"]})
    lab = label()
    bare = {k: v for k, v in lab.items() if k != "signature"}
    add("R-6.5", "A label that hides its silicon is refused", "validate",
        sign({**bare, "deployment": {k: v for k, v in DEP.items() if k != "silicon_class"}}, KEYS["seller-a"]), refuse("silicon_class"))

    def q(a: int, b: int, c: int, ref: tuple[int, int, int] | None = None) -> dict[str, Any]:
        refs = ref or (a, b, c)
        return {"grade": "G2", "scores": {k: {"tested": 1000, "passed": n, "reference_passed": m} for k, n, m in zip(
            ("mmlu_pro", "gpqa_diamond", "ifeval"), (a, b, c), refs, strict=True)}}
    add("R-6.6", "Meets G2 on every suite and matches its reference", "qualification", q(664, 480, 875), True)
    add("R-6.6", "One item short of a threshold", "qualification", q(664, 480, 789), False)
    # 760 of 1,000 has an upper bound of 0.787527. The reference scored 800, and 99% of it is 0.792.
    add("R-6.6", "Clears the 63% threshold, provably worse than its own reference", "qualification", q(760, 480, 875, (800, 480, 875)), False)
    add("R-6.6", "A gap to the reference that chance explains does not disqualify", "qualification", q(790, 480, 875, (800, 480, 875)), True)
    a, b = fig("30.000000"), fig("20.000000")
    b["quality_floor"]["grade"] = "G1"
    add("R-6.7", "Figures from two grades are not ranked", "compare", {"a": a, "b": b}, refuse("different Grade"))
    add("R-6.8", "Twelve months after publication the floor still serves", "floor_current", {"published": "2027-01-05", "on": "2028-01-05"}, True)
    add("R-6.8", "A day later it does not", "floor_current", {"published": "2027-01-05", "on": "2028-01-06"}, False)
    add("R-6.8", "It still serves to requalify for a contract that names it", "floor_current",
        {"published": "2027-01-05", "on": "2028-02-01", "existing_contract": True}, True, "R-6.9")
    add("R-6.8", "A label issued more than 12 months after its floor was published is refused", "check_label",
        label(issued_at="2028-01-06T00:00:00.000000000Z"), refuse("12 months"))
    for day, good in (("2027-01-05T00:00:00.000000000Z", True), ("2027-01-04T23:59:59.999999999Z", False), ("2028-01-05T23:59:59.999999999Z", True)):
        add("R-6.8", f"A label issued at {day}", "check_label", label(issued_at=day), "ok" if good else refuse("12 months"))
    add("R-6.9", "A registry entry under another floor version does not qualify", "reconcile",
        bundle(request("r1", GOOD), registry=[registry(floor_version="2028.1")]), {"outcomes": {"UNQUALIFIED_DEPLOYMENT": 100}})
    sibling = deployment_id({**DEP, "precision": "fp4"})
    early = {"start": DAY0, "end": "2027-01-12T05:00:00.000000000Z"}
    fell = probe((597, 500, 900), deployment_id=sibling, window=early)
    add("R-6.11", "A failed Deployment suspends the Seller's others in the Grade", "reconcile", bundle(request("r1", GOOD), probes=[fell, probe()]),
        {"outcomes": {"UNQUALIFIED_DEPLOYMENT": 100}})
    add("R-6.11", "Another Seller's failure does not", "reconcile",
        bundle(request("r1", GOOD), probes=[probe((597, 500, 900), seller_id="seller-z", window=early), probe()]), {"counts": {"governing": 100}})
    add("R-6.11", "An entry that starts exactly when the failed window ends does not lift it", "reconcile",
        bundle(request("r1", GOOD), probes=[fell, probe()], registry=[registry(qualified_from=early["end"])]), {"outcomes": {"UNQUALIFIED_DEPLOYMENT": 100}})
    fp4 = {**DEP, "precision": "fp4"}
    open_ban = registry(deployment=fp4, deployment_id=sibling, suspensions=[{"from": early["end"], "to": None, "reason": "failed_audit"}])
    add("R-6.11", "A suspension published on one Deployment covers the Seller's others in the Grade", "reconcile",
        bundle(request("r1", GOOD), registry=[registry(), open_ban]), {"outcomes": {"UNQUALIFIED_DEPLOYMENT": 100}})
    add("R-6.11", "A suspension that starts as the entry does covers it", "reconcile",
        bundle(request("r1", GOOD), registry=[registry(), {**open_ban, "suspensions": [{"from": "2027-01-05T00:00:00.000000000Z", "to": None, "reason": "failed_audit"}]}]),
        {"outcomes": {"UNQUALIFIED_DEPLOYMENT": 100}})
    add("R-6.11", "A later entry lifts it for its own Deployment", "reconcile",
        bundle(request("r1", GOOD), registry=[registry(), open_ban, registry(qualified_from="2027-01-12T05:30:00.000000000Z")]), {"counts": {"governing": 100}})
    for cause in ("gaming", "bond"):
        ban = {"from": early["end"], "to": "2028-01-12T05:00:00.000000000Z", "reason": cause}
        add("R-6.11", f"A new entry does not lift a suspension for {cause}", "reconcile",
            bundle(request("r1", GOOD), registry=[registry(suspensions=[ban]), registry(qualified_from="2027-01-12T05:30:00.000000000Z")]),
            {"outcomes": {"UNQUALIFIED_DEPLOYMENT": 100}}, "R-10.10" if cause == "gaming" else "R-9.14")
    pause = {"from": "2027-01-12T05:00:00.000000000Z", "to": "2027-01-12T07:00:00.000000000Z", "reason": "failed_audit"}
    add("R-6.11", "A published suspension voids the tokens served during it", "reconcile",
        bundle(request("r1", GOOD), request("r2", GOOD, base=NOON), registry=[registry(suspensions=[pause])]),
        {"counts": {"governing": 100}, "outcomes": {"UNQUALIFIED_DEPLOYMENT": 100, "SERVED": 100}})


def s7() -> None:
    add("R-7.1", "Twelve English letters are three reference tokens", "reference_tokens", {"text": "abcdefghijkl", "band": "english"}, "3.000000")
    add("R-7.1", "An unknown band is refused", "reference_tokens", {"text": "abc", "band": "klingon"}, refuse("unknown language band"))
    # Four characters of three bytes each: 12 / 3.05 = 3.934426
    add("R-7.2", "Chinese text uses the Chinese divisor", "reference_tokens", {"text": "\u4eba\u4eba\u751f\u800c", "band": "chinese"}, "3.934426")
    add("R-7.2", "Text is normalized first: e plus a combining accent counts as one letter", "reference_tokens",
        {"text": "e\u0301" * 2, "band": "english"}, "1.000000")
    # (12 + 8) / 4 = 5 reference tokens over 4 + 4 raw tokens.
    add("R-7.3", "A factor from a published corpus converts live counts", "tokenizer_factor",
        {"band": "english", "corpus": [{"text": "abcdefghijkl", "raw_tokens": 4}, {"text": "abcdefgh", "raw_tokens": 4}]}, "0.625000")


# ------------------------------------------------------------------ Section 8
def s8() -> None:
    # Input and output from RFC 8785, Section 3.2.2 and 3.2.3, and number cases from its Appendix B.
    add("R-8.1", "Key order, escapes and numbers of the RFC 8785 example", "canonicalize",
        {"json": '{"numbers":[333333333.33333329,1E30,4.50,2e-3,0.000000000000000000000000001],'
                 '"string":"\\u20ac$\\u000F\\u000aA\'\\u0042\\u0022\\u005c\\\\\\"\\/","literals":[null,true,false]}'},
        {"canonical": '{"literals":[null,true,false],"numbers":[333333333.3333333,1e+30,4.5,0.002,1e-27],'
                      '"string":"\u20ac$\\u000f\\nA\'B\\"\\\\\\\\\\"/"}'})
    add("R-8.1", "Keys sort by UTF-16 code unit, not by code point", "canonicalize",
        {"json": '{"\\ufb33":1,"\\ud83d\\ude00":2,"\\u20ac":3,"1":4}'},
        {"canonical": '{"1":4,"\u20ac":3,"\U0001f600":2,"\ufb33":1}'})
    add("R-8.1", "An integer above 2^53 - 1 is refused", "canonicalize", {"json": '{"n":9007199254740992}'}, refuse("exceeds 2^53 - 1"))
    add("R-8.1", "10, 10.0 and 1e1 are one integer", "canonicalize", {"json": '{"a":10,"b":10.0,"c":1e1}'}, {"canonical": '{"a":10,"b":10,"c":10}'})
    for levels in (64, 65):
        add("R-8.1", f"{levels} levels of nesting", "canonicalize", {"json": "[" * levels + "]" * levels},
            {"canonical": "[" * levels + "]" * levels} if levels == 64 else refuse("64 levels"))
    rec, cs = request("r1", GOOD)
    add("R-8.2", "A good signature verifies", "verify_signature", {"document": rec, "key_list": key_list(), "role": "seller"}, "ok")
    add("R-8.2", "Changing one count breaks it", "verify_signature",
        {"document": {**rec, "output_tokens": 101}, "key_list": key_list(), "role": "seller"}, refuse("does not match"))
    sig = rec["signature"]["value"]
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    respelled = {**rec, "signature": {**rec["signature"], "value": sig[:-1] + alphabet[alphabet.index(sig[-1]) + 1]}}
    add("R-8.2", "Another spelling of the same signature bytes is invalid", "verify_signature",
        {"document": respelled, "key_list": key_list(), "role": "seller"}, refuse("canonical unpadded"))
    add("R-8.2", "A Buyer's key cannot sign for a Seller", "verify_signature", {"document": cs, "key_list": key_list(), "role": "seller"},
        refuse("belongs to a buyer"))
    add("R-8.3", "A request the Seller did not record is reported and not billed", "reconcile", bundle((rec, None), (rec, cs), request("r2", GOOD)) | {
        "seller_log": [rec]}, {"counts": {"governing": 100}, "outcomes": {"RECORD_EXCLUDED": 100}, "codes": ["SELLER_RECORD_MISSING"],
         "requests": [{"request_id": "r1", "governing": 100}, {"request_id": "r2", "claimed": 0, "governing": 0, "net_charge": "0.000000"}]})
    add("R-8.4", "A record with an output field is refused", "validate", {**rec, "output": "hello"}, refuse("output"))
    add("R-8.4", "A record with a hash of the output is refused", "validate", {**rec, "output_sha256": "0" * 64}, refuse("output_sha256"))
    fake = request("r1", GOOD, got=None, authorized=False)
    add("R-8.5", "An invented request, signed by no Buyer, is worth nothing", "reconcile", bundle(fake),
        {"counts": {"seller": 0, "buyer": 0, "meter": 0, "governing": 0}, "refund": "0.005400", "codes": ["REQUEST_NOT_AUTHORIZED"]})
    padded = [request(f"r{i}", [(500, 1), (540, 4999)]) for i in (1, 2)]
    add("R-8.5", "It is worth nothing even when it would fit inside the tolerance", "reconcile",
        bundle(*padded, request("r3", [(500, 10)], got=None, authorized=False)),
        {"counts": {"governing": 10000}, "within_tolerance": True, "codes": ["REQUEST_NOT_AUTHORIZED"]}, "R-9.1")
    add("R-8.5", "A receipt does not stand in for a signed request", "reconcile", bundle(request("r1", GOOD, authorized=False)),
        {"counts": {"governing": 0}, "refund": "0.005400", "codes": ["REQUEST_NOT_AUTHORIZED"]}, "R-9.1")
    # After the signature: 1,000 ms + 1 ms + 1 ms + 1,000 tokens x 0.01 ms = 1,012 ms. Before it: 1,002 ms.
    for ms, good, title in ((-1012, True, "Signed 1,012 ms before arrival: in time"), (-1013, False, "Signed 1,013 ms before the recorded arrival: not used"),
                            (1002, True, "Signed 1,002 ms after the recorded arrival: in time"), (1003, False, "Signed 1,003 ms after it: not used")):
        add("R-8.5", title, "reconcile", bundle(request("r1", GOOD, signed_ms=ms)),
            {"counts": {"governing": 100 if good else 0}, "codes": [] if good else ["SELLER_RECORD_INVALID"]}, "R-9.1")
    unsent = sign({**{k: v for k, v in cs.items() if k != "signature"}, "record_digest": None}, KEYS["buyer-b"])
    add("R-8.5", "A Buyer that was never sent the record says so, and nothing is amiss", "reconcile", bundle((rec, unsent)), {"counts": {"governing": 100}, "codes": []})
    wrong = sign({**{k: v for k, v in cs.items() if k != "signature"}, "record_digest": "0" * 64}, KEYS["buyer-b"])
    add("R-8.5", "A countersignature over a different record is reported", "reconcile", bundle((rec, wrong)),
        {"codes": ["RECORD_DIGEST_MISMATCH"]})
    lab = label()
    add("R-8.7", "A complete label validates", "validate", lab, "ok")
    for field in ("reasoning_price_per_million", "assurance_level"):
        add("R-8.7", f"A label without {field} is refused", "validate", {k: v for k, v in lab.items() if k != field}, refuse(field))
    add("R-8.8", "A price in another currency is accepted", "validate", label(currency="EUR"), "ok")
    add("R-8.8", "A price per GPU-hour is refused", "validate", {**lab, "price_usd_per_gpu_hour": "2.000000"}, refuse("price_usd_per_gpu_hour"))
    add("R-8.8", "A label without its reservation fee is refused", "validate", {k: v for k, v in lab.items() if k != "reservation_fee"},
        refuse("reservation_fee"))
    add("R-8.9", "A label without plain language is refused", "validate", {k: v for k, v in lab.items() if k != "plain_language"},
        refuse("plain_language"))
    add("R-8.8", "A reservation fee states its period and capacity", "validate",
        label(reservation_fee="1000.000000", reservation={"period": "month", "capacity": "20 concurrent streams"}), "ok")
    add("R-8.8", "A reservation fee without a capacity is refused", "validate", label(reservation_fee="1000.000000", reservation={"period": "month"}), refuse("reservation"))
    n = change_notice()
    add("R-8.10", "A complete notice validates", "validate", n, "ok")
    add("R-8.10", "A notice without an effective date is refused", "validate", {k: v for k, v in n.items() if k != "effective_at"},
        refuse("effective_at"))
    i = incident()
    add("R-8.11", "A complete incident report validates", "validate", i, "ok")
    add("R-8.11", "A report that names nothing affected is refused", "validate", {**i, "affects": []}, refuse("affects"))
    add("R-8.12", "An exact copy counts once", "reconcile", {**(b := bundle((rec, cs))), "seller_log": b["seller_log"] * 2},
        {"counts": {"governing": 100}, "codes": []})
    other = request("r1", [(500, 1), (540, 199)])[0]
    # Both versions were billed: (100 + 170) + (200 + 170) = 640 units x $20/M = $0.012800.
    add("R-8.12", "Two different records with one ID void each other", "reconcile", {**b, "seller_log": [rec, other]},
        {"counts": {"governing": 0}, "refund": "0.012800", "codes": ["CONFLICTING_SELLER_RECORDS"]})
    reused = request("r1", [(500, 1), (540, 199)], base=DAY1)[0]
    add("R-8.12", "One ID billed in two periods is a conflict, and this period refunds its part", "reconcile", {**b, "seller_log": [rec, reused]},
        {"counts": {"governing": 0}, "refund": "0.005400", "codes": ["CONFLICTING_SELLER_RECORDS"]})
    add("R-8.12", "An exact copy of a probe result counts once", "reconcile", bundle((rec, cs), probes=[probe(), probe()]),
        {"counts": {"governing": 100}, "assurance_supported": ["A0", "A1"]})
    empty = request("r1", GOOD, got=[])[1]
    add("R-8.12", "Two different countersignatures with one ID are both treated as absent", "reconcile", {**b, "buyer_log": [cs, empty]},
        {"counts": {"buyer": 0, "governing": 100}, "codes": ["CONFLICTING_BUYER_RECORDS"]})


# ------------------------------------------------------------------ Section 9
def s9() -> None:
    def big(received: int, claimed: int = 2000, **over: Any) -> dict[str, Any]:
        return bundle(request("r1", [(500, 1), (540, claimed - 1)], got=[(540, 1), (580, received - 1)]), **over)
    lossy = [probe(delivery=loss(1))]
    add("R-9.1", "A record signed by a stranger is refunded in full", "reconcile", bundle(request("r1", GOOD, signer="stranger")),
        {"counts": {"governing": 0}, "gross_charge": "0.005400", "refund": "0.005400", "codes": ["SELLER_RECORD_INVALID"]})
    add("R-9.1", "More cached input than input cannot be used, and its charge is refunded", "reconcile", bundle(request("r1", GOOD, cached=1001)),
        # 100 + 1,000 x 0.017 = 117 units x $20/M
        {"counts": {"governing": 0}, "refund": "0.002340", "codes": ["SELLER_RECORD_INVALID"]})
    add("R-9.1", "Times that run backwards cannot be used", "reconcile", bundle(request("r1", [(540, 1), (500, 99)], got=[(580, 100)])),
        {"counts": {"governing": 0}, "codes": ["SELLER_RECORD_INVALID"]})
    rec, cs = request("r1", GOOD)
    add("R-9.2", "Lines that are no documents are dropped and do not stop the settlement", "reconcile",
        {**(b := bundle((rec, cs))), "seller_log": ["not a document", rec, {**rec, "output_tokens": 2**53}], "buyer_log": [[1], cs]},
        {"counts": {"governing": 100}, "codes": [], "inputs": {"seller_log": digest([digest(rec)]), "buyer_log": digest([digest(cs)])}}, "R-8.1")
    deep: Any = 1
    for _ in range(600):
        deep = {"x": deep}
    add("R-9.2", "A line nested too deep is dropped, as is one that holds only a number", "reconcile", {**b, "buyer_log": [cs, deep, 5]},
        {"counts": {"governing": 100}, "inputs": {"buyer_log": digest([digest(cs)])}}, "R-8.1")
    add("R-9.2", "A line of the probe log that is no document is left out", "reconcile",
        {**b, "probe_log": [probe(), {**probe(), "timing_bias_ns": 2**53}]}, {"counts": {"governing": 100}, "codes": []}, "R-9.23")
    add("R-9.1", "A countersignature with an unknown type is invalid, not fatal", "reconcile", {**b, "buyer_log": [{**cs, "type": []}]},
        {"counts": {"governing": 100, "buyer": 0}, "codes": ["COUNTERSIGNATURE_INVALID"]})
    add("R-9.1", "One with no readable time and no record stays in, and is invalid", "reconcile",
        {**b, "seller_log": [], "buyer_log": [{k: v for k, v in cs.items() if k != "issued_at"}]}, {"codes": ["COUNTERSIGNATURE_INVALID"], "requests": []})
    add("R-9.1", "A claim above 1,000,000 tokens is no claim", "reconcile", bundle(request("r1", GOOD, claimed=1_000_001)),
        {"gross_charge": "0.000000", "codes": ["SELLER_RECORD_INVALID"], "requests": [{"claimed": 0}]}, "R-1.3")
    add("R-9.1", "Terms with an empty period stop the settlement", "reconcile", bundle((rec, cs), period={"start": DAY1, "end": DAY0}), refuse("period is empty"))
    other = request("r1", GOOD, base="2027-01-13T00:00:00.000000000Z")
    add("R-9.2", "A request from another period is left for that period", "reconcile", bundle(other), {"gross_charge": "0.000000", "requests": [], "codes": []})
    add("R-9.2", "An unusable record from another period is left there too", "reconcile",
        bundle(request("r1", GOOD, base="2027-01-13T00:00:00.000000000Z", signer="stranger")), {"gross_charge": "0.000000", "requests": [], "codes": []})
    add("R-9.1", "A claim below the Seller's own log cannot be used", "reconcile", bundle(request("r1", GOOD, claimed=99)),
        {"counts": {"governing": 0}, "codes": ["SELLER_RECORD_INVALID"]})
    add("R-9.4", "The Seller's count rests on the Seller's times alone", "reconcile", bundle(request("r1", GOOD, got=[(540, 1), (580, 49)])),
        {"counts": {"seller": 100, "buyer": 50}})
    # Sent at 900 ms, received at 3,000 ms. Evidence supports 3,000 - 1,000 - 1 - 1 = 1,998 ms, past the 1,100 ms limit.
    slow = request("r1", [(900, 100)], got=[(3000, 100)])
    add("R-9.5", "A late arrival lowers the Buyer's count", "reconcile", bundle(slow), {"counts": {"seller": 100, "buyer": 0}})
    # 900 ms + 1,002 ms of allowance = 1,902 ms: nothing is held against the Seller.
    add("R-9.5", "An arrival inside the allowance leaves the Seller's time alone", "reconcile",
        bundle(request("r1", [(900, 100)], got=[(1902, 100)])), {"counts": {"seller": 100, "buyer": 100}})
    # 500 ms logged + 700 ms of bias = 1,200 ms, past 1,100. The Buyer saw nothing odd: 700 ms is inside the allowance.
    add("R-9.5", "Backdating inside the allowance is caught by the bias that probes measured", "reconcile",
        bundle(request("r1", GOOD), probes=[probe(timing_bias_ns=700 * MS)]),
        {"counts": {"seller": 100, "buyer": 0, "meter": 0, "governing": 0}, "outcomes": {"LATE_FIRST_TOKEN": 100}, "refund": "0.005400"}, "R-9.8")
    edge = request("r1", [(1100, 100)], uncertainty=5 * MS)
    add("R-9.3", "A bias of 1 ms is not applied", "reconcile", bundle(edge, probes=[probe(timing_bias_ns=MS)]), {"counts": {"governing": 100}})
    add("R-9.5", "One nanosecond more is, whatever uncertainty the record declares", "reconcile",
        bundle(edge, probes=[probe(timing_bias_ns=MS + 1)]), {"outcomes": {"LATE_FIRST_TOKEN": 100}})
    # Logged: first token at 500 ms, 99 more at 540. Received: the rest 60 s later. Probes saw 60 s as well.
    stalled = request("r1", GOOD, got=[(540, 1), (60_580, 99)])
    add("R-9.5", "Late tokens after a prompt first one, to Buyer and probes alike, are not billed", "reconcile",
        bundle(stalled, probes=[probe(stream_bias_ns=60_000 * MS)]),
        {"counts": {"seller": 100, "buyer": 1, "meter": 1, "governing": 1}, "outcomes": {"SLOW_TOKEN": 99}, "reconstruction_cost_borne_by": "seller"}, "R-9.8")
    # Ten tokens logged 50 ms apart, exactly on schedule. The stall is inside the transit allowance, and only probes see it.
    even = request("r1", [(500 + 50 * i, 1) for i in range(10)])
    add("R-9.3", "A stream bias of 100 ms is not applied", "reconcile", bundle(even, probes=[probe(stream_bias_ns=100 * MS)]), {"counts": {"governing": 10}})
    add("R-9.3", "One nanosecond more is, and the first token keeps its time", "reconcile", bundle(even, probes=[probe(stream_bias_ns=100 * MS + 1)]),
        {"counts": {"governing": 1}, "outcomes": {"SLOW_TOKEN": 9}})
    two = [probe(timing_bias_ns=700 * MS, probe_set_version="a"), probe(probe_set_version="b")]
    add("R-9.3", "In overlapping windows the larger bias counts", "reconcile", bundle(request("r1", GOOD), probes=two), {"counts": {"governing": 0}})
    add("R-9.3", "A bias applies only to requests inside its own window", "reconcile",
        bundle(request("r1", GOOD), request("r2", GOOD, base=NOON), probes=[
            probe(timing_bias_ns=700 * MS, window={"start": DAY0, "end": NOON}), probe(window={"start": NOON, "end": DAY1})]),
        {"counts": {"governing": 100}})
    add("R-9.6", "Excess of 2 in 2,000 is exactly 0.1%: the Seller's count governs", "reconcile", big(1998, probes=lossy),
        {"counts": {"seller": 2000, "buyer": 1998, "governing": 2000}, "within_tolerance": True, "governing_record": "seller",
         "reconstruction_cost_borne_by": "none", "refund": "0.000000"})
    add("R-9.6", "Deficiency of 2 in 2,000 is treated the same way", "reconcile", big(2000, 1998),
        {"counts": {"seller": 1998, "buyer": 2000, "governing": 1998}, "within_tolerance": True, "additional_charge": "0.000000"})
    # Owed: 1,997 + 170 x 1,997/2,000 = 2,166.745 units x $20/M = $0.0433349. Charged 2,170 units = $0.043400.
    add("R-9.7", "Excess of 3 in 2,000, and probes lost 1%: the Buyer's receipt is credited", "reconcile", big(1997, probes=lossy),
        {"counts": {"seller": 2000, "buyer": 1997, "meter": 1997, "governing": 1997}, "within_tolerance": False,
         "governing_record": "meter", "reconstruction_cost_borne_by": "seller", "gross_charge": "0.043400",
         "net_charge": "0.043335", "refund": "0.000065"})
    # Deficiency: 10 more tokens than the Seller claimed, each $20/M, so $0.000200 more is owed.
    add("R-9.7", "Deficiency of 10 in 2,000: the Buyer owes for what it signed for", "reconcile", big(2000, 1990),
        {"counts": {"seller": 1990, "buyer": 2000, "meter": 2000, "governing": 2000}, "reconstruction_cost_borne_by": "seller",
         "refund": "0.000000", "additional_charge": "0.000200"})
    add("R-9.8", "A Buyer that signs an empty receipt, while every probe token arrived, still pays", "reconcile", bundle(request("r1", GOOD, got=[])),
        {"counts": {"seller": 100, "buyer": 0, "meter": 100, "governing": 100}, "reconstruction_cost_borne_by": "buyer", "refund": "0.000000",
         "codes": ["RECEIPT_CONTRADICTS_RECORD"]})
    add("R-9.8", "The same for a false late arrival, when probes show no bias", "reconcile", bundle(slow),
        {"counts": {"buyer": 0, "meter": 100, "governing": 100}, "codes": ["RECEIPT_CONTRADICTS_RECORD"]})
    add("R-9.8", "With no probe to judge by, the Seller has not shown delivery", "reconcile", bundle(request("r1", GOOD, got=[]), probes=[]),
        {"counts": {"seller": 100, "buyer": 0, "meter": 0, "governing": 0}, "codes": ["ASSURANCE_NOT_SUPPORTED", "NO_PROBE_EVIDENCE"]})
    denied = request("r1", GOOD, got=[])
    for title, bad in (("too few", {"requests_observed": 300_001}), ("easy to pick out", {"blind_test": {"correct": 2000, "samples": 2000}}), ("silent", {"delivery": delivered(0, 0)})):
        add("R-9.8", f"Probes that are {title} do not speak against the Buyer", "reconcile", bundle(denied, probes=[probe(**bad)]),
            {"counts": {"meter": 0, "governing": 0}, "findings": [{"code": "ASSURANCE_NOT_SUPPORTED"}, {"code": "NO_PROBE_EVIDENCE"}]}, "R-10.1" if title == "too few" else "R-10.4")
    for n, codes in ((99010, []), (99009, ["TOKEN_COUNT_INFLATED"])):  # 100,000 stated: 1% of 99,010 is 990.1, of 99,009 is 990.09
        add("R-9.8", f"100,000 tokens stated and {n:,} recounted", "reconcile",
            bundle(request("r1", GOOD), probes=[probe(delivery=delivered(100000, 100000, n))]), {"counts": {"governing": 100}, "codes": codes})
    add("R-9.8", "No countersignature, but the Buyer signed the request: the Seller's times stand", "reconcile",
        bundle(request("r1", GOOD, got=None)),
        {"counts": {"seller": 100, "buyer": 0, "meter": 100, "governing": 100}, "reconstruction_cost_borne_by": "buyer", "refund": "0.000000"})
    # Three receipts for 100 tokens each, short by 1, 4 and 100. Probes lost 2%, so the limit is 4% of 300 = 12: 1 and 4 fit.
    short = [request(f"r{i}", GOOD, got=[(540, 1), (580, 99 - n)] if n < 100 else []) for i, n in ((1, 100), (2, 4), (3, 1))]
    add("R-9.9", "Credit stops at twice the loss the probes saw, smallest shortfall first", "reconcile", bundle(*short, probes=[probe(delivery=loss(2))]),
        {"counts": {"seller": 300, "buyer": 195, "meter": 295, "governing": 295}, "codes": ["RECEIPT_CONTRADICTS_RECORD"],
         "requests": [{"request_id": "r1", "meter": 100}, {"request_id": "r2", "meter": 96}, {"request_id": "r3", "meter": 99}]})
    # 4% of 100 tokens: a shortfall of exactly 4 is credited.
    add("R-9.9", "An ask equal to the limit is credited", "reconcile", bundle(short[1], probes=[probe(delivery=loss(2))]), {"counts": {"meter": 96, "governing": 96}})
    add("R-9.8", "Probes that received more than was logged show no loss", "reconcile",
        bundle(short[1], probes=[probe(delivery=delivered(90000, 100000))]), {"counts": {"governing": 100}})
    halves = [probe(delivery=loss(n), window=w) for n, w in ((2, {"start": DAY0, "end": NOON}), (0, {"start": "2027-01-12T05:00:00.000000000Z", "end": DAY1}))]
    add("R-9.8", "In overlapping windows the larger loss rate counts", "reconcile", bundle(short[1], probes=halves), {"counts": {"governing": 96}})
    # r1: the Seller claims 100 more than arrived. r2: the Buyer withholds its receipt for 100. Truth 200; both are 100 off.
    add("R-9.10", "Both counts equally far from the truth: the cost is split", "reconcile",
        bundle(request("r1", [(500, 1), (540, 199)], got=[(540, 1), (580, 99)]), request("r2", GOOD, got=None), probes=[probe(delivery=loss(30))]),
        {"counts": {"seller": 300, "buyer": 100, "meter": 200}, "reconstruction_cost_borne_by": "split"})
    # r1: 100 claimed, 50 received -> refund 2,700 of 5,400 micro-dollars. r2: 100 claimed, 200 received -> 100 more at $20/M.
    add("R-9.11", "An undercharge on one request does not reduce the refund on another", "reconcile",
        bundle(request("r1", GOOD, got=[(540, 1), (580, 49)]), request("r2", GOOD, got=[(540, 1), (580, 199)]), probes=[probe(delivery=loss(30))]),
        {"counts": {"seller": 200, "buyer": 250, "governing": 250}, "refund": "0.002700", "additional_charge": "0.002000"})
    # Two requests claim 270 units, $0.005400, each. The invoice says $0.012000, so $0.001200 has no record behind it.
    add("R-9.11", "What was charged beyond the records is refunded", "reconcile",
        bundle(request("r1", GOOD), request("r2", GOOD), amount_charged="0.012000"), {"charged": "0.012000", "net_charge": "0.010800", "refund": "0.001200"})
    add("R-9.11", "A discount on the invoice is not refunded again", "reconcile",
        bundle(request("r1", [(1101, 100)]), amount_charged="0.005000"), {"gross_charge": "0.005400", "refund": "0.005000"})
    rec, cs = request("r1", [(1101, 100)])
    broken = sign({k: v for k, v in {**rec, "output_tokens": "100"}.items() if k != "signature"}, KEYS["seller-a"])
    add("R-9.11", "A Seller cannot keep a payment by breaking its own record", "reconcile", bundle((broken, cs), amount_charged="0.005400"),
        {"gross_charge": "0.000000", "refund": "0.005400", "codes": ["SELLER_RECORD_INVALID"]}, "R-9.1")
    late = request("r1", [(1101, 100)])
    add("R-9.12", "The refund comes from the bond", "reconcile", bundle(late), {"refund_from_bond": "0.005400", "refund_unfunded": "0.000000"})
    add("R-9.12", "The Seller owes what the bond cannot cover", "reconcile", bundle(late, bond_balance="0.001000"),
        {"refund": "0.005400", "refund_from_bond": "0.001000", "refund_unfunded": "0.004400"})
    add("R-9.12", "Nothing paid yet: the invoice is corrected and the bond is not drawn", "reconcile", bundle(late, charges_prepaid=False),
        {"refund": "0.005400", "net_charge": "0.000000", "refund_from_bond": "0.000000", "refund_unfunded": "0.000000"})
    add("R-9.13", "10% of billings above the floor", "bond", {"trailing_90_day_billings": "250000.000000"}, "25000.000000")
    add("R-9.13", "The floor for a small Seller", "bond", {"trailing_90_day_billings": "40000.000000"}, "10000.000000")
    def past(*d: int, count: int = 2000) -> list[dict[str, int]]:
        return [{"difference": x, "seller_count": count} for x in d]
    add("R-9.15", "Ten periods on one side are reported", "reconcile", big(1999, prior_periods=past(*[1] * 9, count=10**6), probes=lossy),
        {"within_tolerance": True, "counts": {"governing": 2000}, "countersigned": {"difference": 1, "seller_count": 2000},
         "codes": ["ONE_SIDED_DIFFERENCES"]})
    # Sum 9 of 20,000 is 0.045%, inside the half tolerance of 0.05%.
    add("R-9.15", "One even period breaks the run while the sum stays small", "reconcile", big(1999, prior_periods=past(*[1] * 8, 0), probes=lossy),
        {"codes": []})
    # Sum 2 x 8 - 1 + 1 = 16 of 20,000 is 0.08%.
    add("R-9.15", "A token the other way does not hide a lean above half the tolerance", "reconcile",
        big(1999, prior_periods=past(*[2] * 8, -1), probes=lossy), {"codes": ["ONE_SIDED_DIFFERENCES"]})
    add("R-9.15", "Nine periods are too few", "reconcile", big(1998, prior_periods=past(*[2] * 8), probes=lossy), {"codes": []})
    add("R-9.15", "Receipts the Buyer never sent do not count toward a run", "reconcile",
        bundle(request("r1", GOOD, got=None), prior_periods=past(*[1] * 9, count=10**6)), {"countersigned": {"difference": 0, "seller_count": 0}, "codes": []})
    add("R-9.17", "A certified and signed report may settle", "settleable", settle_report("CERT-0001"), "ok")
    add("R-9.17", "An altered report may not", "settleable", (r := settle_report("CERT-0001")) | {"report": {**r["report"], "refund": "0.000001"}},
        refuse("does not match"))
    week = {"start": "2027-01-04T00:00:00.000000000Z", "end": "2027-01-05T00:00:00.000000000Z"}
    past_find = probe(window=week, cache_findings=[finding("x", 2000, 0, "contract-9")])
    add("R-9.20", "Cache findings of an earlier window say nothing about this period", "reconcile",
        bundle(request("r1", GOOD, expected=1000), probes=[probe(), past_find]), {"refund": "0.000000", "codes": ["CACHE_DISPUTED"]}, "R-5.5")
    add("R-9.20", "A result issued after the settlement is not used", "reconcile",
        bundle(request("r1", GOOD), probes=[probe(issued_at="2027-01-15T00:00:00.000000001Z")]), IGNORED)
    # Interactive: one hour and the 1 s transit allowance after the period ends.
    add("R-9.21", "Settled the moment the period closes", "reconcile", bundle(request("r1", GOOD), settled_at="2027-01-13T01:00:01.000000000Z", probes=[
        probe(issued_at=DAY1)]), {"counts": {"governing": 100}})
    add("R-9.21", "Settled a nanosecond before it closes: refused", "reconcile", bundle(request("r1", GOOD), settled_at="2027-01-13T01:00:00.999999999Z", probes=[
        probe(issued_at=DAY1)]), refuse("before its last request"))
    day = label(service_class="batch", limits={"window_ns": 86_400_000 * MS})
    # Arrives at 23:00 and is answered ten hours later, on the next day.
    night = request("r1", [(36_000_000, 100)], base="2027-01-12T23:00:00.000000000Z", cls="batch")
    add("R-9.21", "Batch work that ends the next day belongs to the day it arrived", "reconcile", bundle(night, lab=day),
        {"counts": {"seller": 100, "buyer": 100, "governing": 100}, "net_charge": "0.005400", "refund": "0.000000", "codes": []}, "R-3.5")
    add("R-9.21", "Settling that day before the batch window has run out is refused", "reconcile",
        bundle(night, lab=day, settled_at="2027-01-14T00:00:00.999999999Z", probes=[probe(issued_at=DAY1)]), refuse("before its last request"))
    hours = label(service_class="asynchronous", limits={"window_ns": 3_600_000 * MS})
    # Due in one hour. 60 tokens in time, 40 a second late: 60 + 0.6 x 170 = 162 units x $20/M.
    later = request("r1", [(3_500_000, 60), (3_601_000, 40)], cls="asynchronous")
    add("R-9.21", "Asynchronous: the part outside the window is refunded", "reconcile", bundle(later, lab=hours),
        {"counts": {"governing": 60}, "outcomes": {"OUTSIDE_COMPLETION_WINDOW": 40}, "net_charge": "0.003240", "refund": "0.002160"}, "R-3.5")
    add("R-9.18", "A tie rounds to the even digit, down here", "round", {"numerator": 5, "denominator": 2_000_000}, "0.000002")
    add("R-9.18", "A tie rounds to the even digit, up here", "round", {"numerator": 7, "denominator": 2_000_000}, "0.000004")


# ------------------------------------------------------------------ Section 10
def s10() -> None:
    add("R-10.1", "1 probe in 100 meets the rate", "probe_rate", {"probes": 10, "requests": 1000}, True)
    add("R-10.1", "9 in 1,000 does not", "probe_rate", {"probes": 9, "requests": 1000}, False)
    # Upper Wilson bounds: 1,030 of 2,000 -> 0.536853; 1,070 of 2,000 -> 0.556771.
    add("R-10.4", "A classifier near chance: the probe set may be used", "blind_test", {"correct": 1030, "samples": 2000},
        {"accuracy": "0.515000", "upper_95": "0.536853", "indistinguishable": True})
    add("R-10.4", "A classifier that does better: it may not", "blind_test", {"correct": 1070, "samples": 2000},
        {"upper_95": "0.556771", "indistinguishable": False})
    add("R-10.4", "Too few samples are refused", "blind_test", {"correct": 500, "samples": 1999}, refuse("needs 2000 samples"))

    def sc(a: int, b: int, c: int, n: int = 1000, ref: int | None = None, **over: Any) -> dict[str, Any]:
        names = ("mmlu_pro", "gpqa_diamond", "ifeval")
        got = {k: {"tested": n, "passed": v, "reference_passed": v} for k, v in zip(names, (a, b, c), strict=True)}
        if ref is not None:
            got["mmlu_pro"]["reference_passed"] = ref
        return probe(scores=got, **over)
    add("R-10.6", "597 of 1,000 has an upper bound of 0.629499, below 63%", "floor_verdict", sc(597, 500, 900), "fail")
    add("R-10.6", "598 of 1,000 has an upper bound of 0.630481: not proven below", "floor_verdict", sc(598, 500, 900), "pass")
    # 760 of 1,000: upper bound 0.787527, against 99% of the 800 the reference passed.
    add("R-10.6", "Far above the Grade's threshold, and provably below its own reference", "floor_verdict", sc(760, 500, 900, ref=800), "fail")
    add("R-10.1", "Too few probes do not excuse a failing score", "floor_verdict", sc(500, 500, 900, probes_sent=1999), "fail")
    add("R-10.1", "They cannot give a pass", "floor_verdict", sc(700, 500, 900, probes_sent=1999), "insufficient")
    add("R-10.4", "Nor does a set that a classifier could pick out", "floor_verdict",
        sc(500, 500, 900, blind_test={"correct": 1070, "samples": 2000}), "fail")
    add("R-10.4", "Such a set cannot give a pass", "floor_verdict", sc(700, 500, 900, blind_test={"correct": 1070, "samples": 2000}), "insufficient")
    # 610 of 1,040 sent: upper bound below 63%. Dropping the 40 that broke off would give 610 of 1,000 and a pass.
    broke = sc(700, 500, 900)["scores"]
    broke = {k: {**v, "tested": 1040} for k, v in broke.items()}
    broke["mmlu_pro"] = {"tested": 1040, "passed": 610, "reference_passed": 610}
    add("R-10.8", "Items that were not answered count as not passed", "floor_verdict", probe(scores=broke), "fail")
    one_short = sc(0, 0, 0)["scores"]
    one_short["ifeval"] = {"tested": 999, "passed": 900, "reference_passed": 900}
    add("R-10.8", "One suite short of items is enough for no verdict", "floor_verdict", probe(scores=one_short), "insufficient")
    add("R-10.8", "999 items give no verdict, however bad", "floor_verdict", sc(0, 0, 0, 999), "insufficient")
    # 824/867 against 780/867: gap 0.050750, pooled share 0.925029, standard error 0.012648, z = 4.012392
    same = {"reference_probe": [824, 867], "reference_control": [824, 867]}
    flagged = {"probe": [824, 867], "control": [780, 867], **same}
    clean = {"probe": [824, 867], "control": [824, 867], **same}
    hard = {**flagged, "reference_control": [780, 867]}
    add("R-10.9", "A gap of 5 points at the minimum sample is flagged", "gaming", {"runs": [flagged]},
        {"runs": [{"z": "4.012392", "valid": True, "flagged": True}], "finding": False})
    add("R-10.9", "No gap gives z = 0", "gaming", {"runs": [clean]}, {"runs": [{"z": "0.000000", "flagged": False}]})
    add("R-10.9", "An arm below 867 items is refused", "gaming", {"runs": [{**flagged, "probe": [824, 866]}]}, refuse("867 items"))
    add("R-10.9", "Where the reference shows the same gap, the wrapping did it", "gaming", {"runs": [hard, hard]},
        {"runs": [{"valid": False, "flagged": False}] * 2, "finding": False})
    add("R-10.9", "A reference run on fewer items is refused", "gaming", {"runs": [{**flagged, "reference_probe": [10, 10], "reference_control": [8, 10]}]}, refuse("every item"))
    add("R-10.9", "An arm that passed more than it holds is refused", "gaming", {"runs": [{**flagged, "probe": [868, 867]}]}, refuse("cannot pass more"))
    add("R-10.10", "Two flagged runs in a row are a finding", "gaming", {"runs": [flagged, flagged]}, {"finding": True})
    add("R-10.10", "A clean run between them resets the count", "gaming", {"runs": [flagged, clean, flagged]}, {"finding": False})
    add("R-10.10", "A clean run after them does not undo the finding", "gaming", {"runs": [flagged, flagged, clean]}, {"finding": True})
    add("R-10.10", "A run that was not valid is left out", "gaming", {"runs": [flagged, hard, flagged]}, {"finding": True})
    lab = label()
    add("R-10.12", "A label with an unknown level is refused", "validate", {**lab, "assurance_level": "A4"}, refuse("assurance_level"))
    vc = {"kind": "verifiable-computation", "method": "example-method", "samples": 300, "failures": 0}
    at_ = {"kind": "attestation", "weights_sha256": "ab" * 32, "report_sha256": "cd" * 32}

    def claim(level: str, results: list[dict[str, Any]], integrity: bool = False, **over: Any) -> dict[str, Any]:
        return {"claim": level, "verified_integrity": integrity, "label": label(**over), "probe_results": results}
    add("R-10.13", "Good probes support A1", "assurance", claim("A1", [probe()]), {"supported": ["A0", "A1"], "allowed": True})
    add("R-10.13", "They do not support A2", "assurance", claim("A2", [probe()]), {"allowed": False})
    add("R-10.13", "Too few items support only A0", "assurance", claim("A1", [sc(700, 500, 900, 999)]), {"supported": ["A0"], "allowed": False}, "R-10.8")
    add("R-10.13", "300 outputs checked with no failure support A2", "assurance", claim("A2", [probe(integrity=vc)]), {"supported": ["A0", "A1", "A2"], "allowed": True})
    add("R-10.13", "One failure does not", "assurance", claim("A2", [probe(integrity={**vc, "failures": 1})]), {"supported": ["A0", "A1"]})
    add("R-10.13", "A2 needs its checks in every window", "assurance", claim("A2", [probe(integrity=vc), probe()]), {"supported": ["A0", "A1"]})
    add("R-10.13", "So does A3", "assurance", claim("A3", [probe(integrity=at_), probe()]), {"supported": ["A0", "A1"]})
    add("R-10.13", "299 checked outputs are too few", "assurance", claim("A2", [probe(integrity={**vc, "samples": 299})]), {"supported": ["A0", "A1"]})
    add("R-10.13", "Closed weights reach A3 by attestation, and not A2", "assurance", claim("A3", [probe(integrity=at_)], open_weights=False),
        {"supported": ["A0", "A1", "A3"], "allowed": True})
    add("R-10.13", "An attested hash that is not the published one supports nothing", "assurance",
        claim("A3", [probe(integrity={**at_, "weights_sha256": "ee" * 32})]), {"supported": ["A0", "A1"], "allowed": False}, "R-10.15")
    add("R-10.13", "A report says when a label claims more than its probes support", "reconcile", bundle(request("r1", GOOD), lab=label(assurance_level="A2")),
        {"assurance_claimed": "A2", "assurance_supported": ["A0", "A1"], "codes": ["ASSURANCE_NOT_SUPPORTED"]})
    small = probe(requests_observed=1_000_000, window={"start": DAY0, "end": NOON})
    add("R-10.13", "A window with too few probes for a verdict does not undo one that passed", "reconcile",
        bundle(request("r1", GOOD), probes=[probe(), small]), {"assurance_supported": ["A0", "A1"], "codes": []})
    add("R-10.13", "By itself it supports nothing", "reconcile", bundle(request("r1", GOOD), probes=[small]), {"assurance_supported": ["A0"]})
    add("R-10.13", "A failed window does, beside one that passed", "reconcile",
        bundle(request("r1", GOOD), probes=[probe(), probe((597, 500, 900), window={"start": DAY0, "end": NOON})]),
        {"assurance_supported": ["A0"], "outcomes": {"BELOW_GRADE_FLOOR": 100}})
    add("R-10.6", "A window that tested another Grade neither supports nor blocks this one", "reconcile",
        bundle(request("r1", GOOD), probes=[probe(), probe(grade="G3")]), {"counts": {"governing": 100}, "assurance_supported": ["A0", "A1"]}, "R-10.13")
    add("R-10.6", "A result in which a part exceeds its whole stops the settlement", "reconcile",
        bundle(request("r1", GOOD), probes=[probe((1001, 500, 900))]), IGNORED)
    add("R-10.13", "More failures than samples is impossible", "reconcile",
        bundle(request("r1", GOOD), probes=[probe(integrity={**vc, "failures": 301})]), IGNORED)
    add("R-10.14", "Verified integrity cannot rest on A1", "assurance", claim("A1", [probe()], True), {"allowed": False})
    add("R-10.14", "It can rest on A2", "assurance", claim("A2", [probe(integrity=vc)], True), {"allowed": True})


# ------------------------------------------------------------------ Sections 11 and 12
def declaration(*groups: str, **over: Any) -> dict[str, Any]:
    return sign({"type": "svt.figure-declaration", "spec_version": V, "issued_at": "2027-01-11T00:00:00.000000000Z",
                 "contract_id": "contract-1", "scope": "all traffic on contract-1", "groups": list(groups),
                 "workload": "synthetic chat, 100 output tokens", "offered_load": "4 requests in 24 hours", "spend_basis": "billed",
                 "fixed_spend": "0.000000", "input_provenance": ["simulated"], **over}, KEYS["buyer-b"])


def task_results(**results: bool) -> dict[str, Any]:
    return sign({"type": "svt.task-results", "spec_version": V, "issued_at": SETTLED, "contract_id": "contract-1",
                 "task_panel": "G2 suites, floor version 2027.1", "results": results}, KEYS["buyer-b"])


def s11() -> None:
    quick = [(400, 1), (440, 99)]
    early, late_half = "2027-01-12T06:00:00.000000000Z", "2027-01-12T18:00:00.000000000Z"
    four = bundle(request("r1", quick, tokens_in=0, base=early, tag="chat"), request("r2", quick, tokens_in=0, base=early, tag="search"),
                  request("r3", quick, tokens_in=0, base=late_half, tag="chat"),
                  request("r4", [(1200, 1), (1240, 99)], tokens_in=0, base=late_half, retry_of="r3", tag="search"))
    decl = declaration("chat", "search", fixed_spend="0.001000")
    x = {"bundle": four, "declaration": decl}
    # Spend: 400 tokens x $20/M + $0.001 = $0.009. Compliant: 300. Cost: $30 per million.
    add("R-11.1", "Failed and retried requests and fixed fees are all in the spend", "cuw", x,
        {"results": {"aggregate": {"spend": "0.009000", "per_served_token": {"attempted": 400, "compliant": 300, "cost": "30.000000"}}}})
    add("R-11.1", "On the settled basis only what was owed is spent", "cuw", {"bundle": four, "declaration": declaration("chat", "search", fixed_spend="0.001000", spend_basis="settled")},
        {"results": {"aggregate": {"spend": "0.007000", "per_served_token": {"cost": "23.333333"}}}})
    # Two of 100 tokens each; one record is unusable. Billed: $0.004 for 100 compliant of 200 attempted.
    half = bundle(request("r1", quick, tokens_in=0), request("r2", quick, tokens_in=0, signer="stranger"))
    add("R-11.1", "A billed request whose record was excluded stays in the spend and in the attempts", "cuw",
        {"bundle": half, "declaration": declaration()},
        {"results": {"aggregate": {"spend": "0.004000", "per_served_token": {"attempted": 200, "compliant": 100, "cost": "40.000000"}}}})
    fee = label(reservation_fee="1000.000000", reservation={"period": "month", "capacity": "20 concurrent streams"})
    add("R-11.1", "A figure that leaves out the label's reservation fee is refused", "cuw",
        {"bundle": {**four, "terms": terms(fee)}, "declaration": declaration()}, refuse("reservation fee"))
    # Records claim $0.008. The invoice says $0.009.
    add("R-11.1", "On the billed basis an invoice above the records is spend", "cuw",
        {"bundle": {**four, "terms": terms(amount_charged="0.009000")}, "declaration": declaration()}, {"results": {"aggregate": {"spend": "0.009000"}}})
    none = {"bundle": bundle(request("r1", [(1200, 100)], tokens_in=0)), "declaration": declaration()}
    add("R-11.2", "Nothing compliant: no price, and the figure says so", "cuw", none,
        {"results": {"aggregate": {"per_served_token": {"compliant": 0, "cost": None, "interval": None, "transient": True}}}})
    # Each group attempted 200 of 400 tokens, so each carries half the fixed fee.
    add("R-11.3", "Groups add up to the aggregate", "cuw", x,
        {"results": {"by_scope": {"chat": {"spend": "0.004500", "per_served_token": {"compliant": 200, "cost": "22.500000"}},
                                  "search": {"spend": "0.004500", "per_served_token": {"compliant": 100, "cost": "45.000000"}}}}})
    add("R-11.3", "A scope declared after the window opened is refused", "cuw", {"bundle": four, "declaration": declaration("chat", issued_at=DAY0)},
        refuse("before the window"))
    # Only "chat" is declared, so the two requests tagged "search" fall to "other".
    add("R-11.3", "A tag that was not declared is reported under other", "cuw",
        {"bundle": four, "declaration": declaration("chat", "idle", fixed_spend="0.001000")},
        {"results": {"by_scope": {"chat": {"requests": 2}, "other": {"requests": 2, "spend": "0.004500"}}}})
    add("R-11.3", "An unsigned change to the declaration is refused", "cuw", {"bundle": four, "declaration": {**decl, "scope": "the good half"}},
        refuse("does not match"))
    # Two empty requests share a $0.001 fee one each: no token was attempted, so requests carry it.
    empty = bundle(request("r1", [], got=[], tokens_in=0, tag="chat"), request("r2", [], got=[], tokens_in=0))
    add("R-11.3", "With nothing attempted, shared spend follows requests", "cuw",
        {"bundle": empty, "declaration": declaration("chat", fixed_spend="0.001000")},
        {"results": {"aggregate": {"spend": "0.001000"}, "by_scope": {"chat": {"spend": "0.000500"}, "other": {"spend": "0.000500"}}}})
    signed_out = sign({k: v for k, v in decl.items() if k != "signature"}, KEYS["stranger"])
    outsider = {**key_list(), "keys": [*key_list()["keys"], key_entry("stranger", "buyer")]}
    add("R-11.3", "A declaration signed by no party to the contract is refused", "cuw",
        {"bundle": {**four, "keys": outsider}, "declaration": signed_out}, refuse("no party"))
    # 7 requests of 100 input and 34 output tokens at $3.333333 per million, all served. Each: 51 units. At p = 1 the lower bound is the cost itself:
    # 51 x 3.333333 / 34 = 4.9999995, a tie that rounds to the even 5.000000.
    tie = bundle(*(request(f"r{i}", [(500, 34)], tokens_in=100) for i in range(7)), lab=label(price_per_msvt="3.333333"))
    add("R-11.3", "With no request there is no figure", "cuw", {"bundle": bundle(), "declaration": declaration()}, refuse("no request"))
    add("R-11.3", "Task results that leave out a request are refused", "cuw",
        {"bundle": four, "declaration": decl, "task_results": task_results(r1=True, r2=True, r3=True)}, refuse("every request"))
    # p = 3/4 over 4 requests: Wilson 0.300642 to 0.954413. $22.50 per attempted million over each bound.
    add("R-11.5", "The interval uses requests, not tokens, as trials", "cuw", x,
        {"results": {"aggregate": {"per_served_token": {"compliance_rate": "0.750000", "interval": {
            "confidence": "95%", "method": "wilson", "trials": "4.000000", "lower": "23.574706", "upper": "74.839882"}}}}})
    # Lengths 100 and 300: (400)^2 / (100^2 + 300^2) = 1.6 effective requests.
    uneven = bundle(request("r1", quick, tokens_in=0), request("r2", [(400, 1), (440, 299)], tokens_in=0))
    add("R-11.5", "Unequal requests carry less information than their number", "cuw",
        {"bundle": uneven, "declaration": declaration()},
        {"results": {"aggregate": {"per_served_token": {"interval": {"trials": "1.600000"}}}}})
    add("R-11.5", "When every token was served the lower bound is exact", "cuw", {"bundle": tie, "declaration": declaration()},
        {"results": {"aggregate": {"per_served_token": {"cost": "5.000000", "interval": {"lower": "5.000000"}}}}})
    # Settled with no fixed fee: the Buyer pays $20 per million served at any compliance rate.
    plain = {"bundle": four, "declaration": declaration("chat", "search", spend_basis="settled")}
    add("R-11.5", "On the settled basis spend moves with compliance, so a pure token price has no spread", "cuw", plain,
        {"results": {"aggregate": {"per_served_token": {"cost": "20.000000", "interval": {"lower": "20.000000", "upper": "20.000000"}, "curve": [
            {"cost": "20.000000"}, {"cost": "20.000000"}, {"cost": "20.000000"}, {"cost": "20.000000"}, {"cost": "20.000000"}]}}}}, "R-11.6")
    # At 0.5x and 0.75x token 2 is due after 25 and 37.5 ms and came after 40: 3 x 99 = 297. At 1.5x r4 is in time.
    add("R-11.6", "The curve from half to twice the limit", "cuw", x, {"results": {"aggregate": {"per_served_token": {"curve": [
        {"multiplier": "0.500000", "compliance_rate": "0.742500", "cost": "30.303030"},
        {"multiplier": "0.750000", "compliance_rate": "0.742500", "cost": "30.303030"},
        {"multiplier": "1.000000", "compliance_rate": "0.750000", "cost": "30.000000"},
        {"multiplier": "1.500000", "compliance_rate": "1.000000", "cost": "22.500000"},
        {"multiplier": "2.000000", "compliance_rate": "1.000000", "cost": "22.500000"}]}}}})
    # TTFT over its 1,000 ms limit: 0.4, 0.4, 0.4, 1.2. TPOT: 40 ms over 99 x 50 ms.
    add("R-11.7", "Margins at the median and the 99th percentile", "cuw", x, {"results": {"aggregate": {"latency_margin": {
        "ttft_p50": "0.600000", "ttft_p99": "-0.200000", "tpot_p50": "0.991919", "tpot_p99": "0.991919"}}}})
    gone = bundle(request("r1", quick, tokens_in=0), request("r2", [], got=[], claimed=5, tokens_in=0))
    add("R-11.7", "A request that delivered nothing ranks last and has no margin", "cuw",
        {"bundle": gone, "declaration": declaration()},
        {"results": {"aggregate": {"latency_margin": {"ttft_p50": "0.600000", "ttft_p99": None, "tpot_p50": "0.991919", "tpot_p99": None}}}})
    # Last token at 36,000 s of a 86,400 s window: margin 1 - 0.416667. Cost: 270 units x $20/M over 100 tokens = $54. One request, so a half has no cost.
    day = label(service_class="batch", limits={"window_ns": 86_400_000 * MS})
    add("R-11.7", "Batch: one margin, for completion", "cuw",
        {"bundle": bundle(request("r1", [(36_000_000, 100)], cls="batch"), lab=day), "declaration": declaration()},
        {"results": {"aggregate": {"latency_margin": {"completion_p50": "0.583333", "completion_p99": "0.583333"},
                                   "per_served_token": {"cost": "54.000000", "transient": True}}}})
    # r2 delivered one token, so it has no rate. Only r1 is ranked for TPOT.
    single = bundle(request("r1", quick, tokens_in=0), request("r2", [(400, 1)], tokens_in=0))
    add("R-11.7", "A request of one token has no TPOT and is left out of it", "cuw", {"bundle": single, "declaration": declaration()},
        {"results": {"aggregate": {"latency_margin": {"ttft_p99": "0.600000", "tpot_p50": "0.991919", "tpot_p99": "0.991919"}}}})
    add("R-11.8", "Transient: halves cost $22.50 and $45.00", "cuw", x,
        {"results": {"aggregate": {"per_served_token": {"halves": ["22.500000", "45.000000"], "transient": True}}}})

    def halves(n: int) -> dict[str, Any]:
        """100 served tokens of 100 early; n of 100 late."""
        b = bundle(request("r1", quick, tokens_in=0, base=early),
                   request("r2", [(400, 1), (440, n - 1)], claimed=100, tokens_in=0, base=late_half))
        return {"bundle": b, "declaration": declaration()}
    # 91 late: halves 20 and 21.978022, whole 4,000/191 = 20.942408; 1.978 < 2.094.
    add("R-11.8", "Halves 9.4% apart are steady", "cuw", halves(91),
        {"results": {"aggregate": {"per_served_token": {"halves": ["20.000000", "21.978022"], "transient": False}}}})
    # 90 late: halves 20 and 22.222222, whole 4,000/190 = 21.052632; 2.222 > 2.105.
    add("R-11.8", "A request that arrives at the midpoint is in the second half", "cuw",
        {"bundle": bundle(request("r1", quick, tokens_in=0, base=early), request("r2", quick, tokens_in=0, base=NOON)), "declaration": declaration()},
        {"results": {"aggregate": {"per_served_token": {"halves": ["20.000000", "20.000000"]}}}})
    add("R-11.8", "One nanosecond sooner it is in the first", "cuw",
        {"bundle": bundle(request("r1", quick, tokens_in=0, base=early), request("r2", quick, tokens_in=0, base="2027-01-12T11:59:59.999999999Z")), "declaration": declaration()},
        {"results": {"aggregate": {"per_served_token": {"halves": ["20.000000", None], "transient": True}}}})
    add("R-11.8", "Halves 10.6% apart are transient", "cuw", halves(90),
        {"results": {"aggregate": {"per_served_token": {"halves": ["20.000000", "22.222222"], "transient": True}}}})
    f = fig("30.000000")
    add("R-11.9", "A complete figure validates", "validate", f, "ok")
    for field in ("workload", "model", "placement", "offered_load", "objective", "quality_floor", "window", "declaration", "declared_at"):
        add("R-11.9", f"A figure without {field} is refused", "validate", {k: v for k, v in f.items() if k != field}, refuse(field))
    for field in ("latency_margin", "interval", "curve", "halves", "transient"):
        g = copy.deepcopy(f)
        part = g["results"]["aggregate"]
        del (part if field in part else part["per_served_token"])[field]
        add("R-11.9", f"A result without {field} is refused", "validate", g, refuse(field))
    old = probe(probes_sent=5000, requests_observed=10000, window={"start": "2027-01-01T00:00:00.000000000Z", "end": DAY0})
    add("R-11.9", "Probes of another period do not count toward the share tested", "cuw",
        {"bundle": {**four, "probe_log": [probe(), old]}, "declaration": declaration()}, {"quality_floor": {"share_tested": "0.015000"}})
    # Gross: 10 + 170 = 180 and 10 + 17,000 = 17,010 units, $0.343800. Charged $0.017190, one twentieth, so each request bears a twentieth.
    cheap = bundle(request("r1", [(500, 10)], tag="a"), request("r2", [(500, 10)], tokens_in=100_000), amount_charged="0.017190")
    add("R-11.1", "An invoice below the records scales every request alike", "cuw", {"bundle": cheap, "declaration": declaration("a")},
        {"results": {"aggregate": {"spend": "0.017190"}, "by_scope": {"a": {"spend": "0.000180"}, "other": {"spend": "0.017010"}}}})
    # Owed and claimed $0.0054 each for r1 and r2, half of it charged.
    half_off = bundle(request("r1", GOOD), request("r2", GOOD), amount_charged="0.005400")
    add("R-11.1", "On the settled basis too, a discount is not spend", "cuw", {"bundle": half_off, "declaration": declaration(spend_basis="settled")},
        {"results": {"aggregate": {"spend": "0.005400", "per_served_token": {"cost": "27.000000"}}}})
    # r1 is late: $0.0054 refundable. Charged $0.0081 of $0.0108: refund $0.0027, so $0.0054 was paid, which is what is owed.
    part = bundle(request("r1", [(1101, 100)]), request("r2", GOOD), amount_charged="0.008100")
    add("R-11.1", "A refund that restores the owed amount leaves nothing to scale", "cuw", {"bundle": part, "declaration": declaration(spend_basis="settled")},
        {"results": {"aggregate": {"spend": "0.005400"}}})
    short = copy.deepcopy(f)
    short["results"]["aggregate"]["per_served_token"]["curve"].pop()
    add("R-11.9", "A curve of four objectives is refused", "validate", short, refuse("curve"), "R-11.6")


def fig(cost: str, task: str | None = None, **model: str) -> dict[str, Any]:
    """A complete figure with the prices under test. The other values only have to be well formed."""
    def block(unit: str, price: str, attempted: int, compliant: int) -> dict[str, Any]:
        return {"unit": unit, "attempted": attempted, "compliant": compliant, "compliance_rate": "0.750000", "cost": price,
                "interval": {"confidence": "95%", "method": "wilson", "trials": "4.000000", "lower": "0.000001", "upper": "99.000000"},
                "curve": [{"multiplier": m, "compliance_rate": "0.750000", "cost": price}
                          for m in ("0.500000", "0.750000", "1.000000", "1.500000", "2.000000")],
                "halves": [price, price], "transient": False}
    r = {"spend": "0.009000", "requests": 4, "latency_margin": {"ttft_p50": "0.600000"},
         "per_served_token": block("million Served Tokens", cost, 400, 300),
         "per_compliant_task": None if task is None else block("Compliant Task", task, 4, 3)}
    return {"type": "svt.cost-of-useful-work-figure", "spec_version": V, "issued_at": SETTLED, "declaration": "ab" * 32,
            "declared_at": "2027-01-11T00:00:00.000000000Z", "scope": "all traffic", "workload": "synthetic chat", "model": {**{f: DEP[f] for f in ("model", "version", "precision", "tokenizer")}, **model},
            "placement": {"serving_system": DEP["serving_system"], "silicon_class": DEP["silicon_class"], "deployment_id": DID},
            "offered_load": "4 requests in 24 hours", "objective": {"service_class": "interactive", "limits": LIMITS},
            "quality_floor": {"grade": "G2", "floor_version": "2027.1", "share_tested": "0.010000", "assurance_claimed": "A1", "assurance_supported": ["A0", "A1"]}, "window": {"start": DAY0, "end": DAY1},
            "spend_basis": "billed", "currency": "USD", "fixed_spend": "0.000000", "reservation_fee": "0.000000", "reservation": None, "results": {"aggregate": r, "by_scope": {"all": copy.deepcopy(r)}}, "provenance": "measured"}


def s12() -> None:
    add("R-12.1", "One model on two placements: Served Tokens decide", "compare", {"a": fig("30.000000"), "b": fig("25.000000")},
        {"same_model": True, "governing_unit": "served_token", "governing": "b"})
    add("R-12.1", "Two models without task prices are refused", "compare", {"a": fig("30.000000"), "b": fig("25.000000", model="other-32b")},
        refuse("needs the price per Compliant Task"))
    add("R-12.1", "A change of precision alone is another artifact", "compare", {"a": fig("30.000000"), "b": fig("25.000000", precision="fp4")},
        refuse("needs the price per Compliant Task"))
    settled = {**fig("25.000000"), "spend_basis": "settled"}
    add("R-12.1", "A billed cost and a settled cost are not comparable", "compare", {"a": fig("30.000000"), "b": settled}, refuse("spend basis"))
    b = bundle(request("r1", GOOD, tokens_in=0), request("r2", GOOD, tokens_in=0), request("r3", [(500, 1), (551, 1), (560, 98)], tokens_in=0))
    # Three requests at $0.002 each. r1 passes; r2 is on time and wrong; r3 is right with one slow token. One task for $0.006.
    add("R-12.2", "A task needs both an acceptable answer and every token served", "cuw",
        {"bundle": b, "declaration": declaration(), "task_results": task_results(r1=True, r2=False, r3=True)},
        {"results": {"aggregate": {"per_served_token": {"compliant": 299}, "per_compliant_task": {
            "attempted": 3, "compliant": 1, "cost": "0.006000", "interval": {"trials": "3.000000"}}}}})
    # 30,000/60 = 500, 12,000/10 = 1,200, 7,000/70 = 100: the mean is 600.
    suites = [{"served_tokens": 30000, "compliant_tasks": 60}, {"served_tokens": 12000, "compliant_tasks": 10}, {"served_tokens": 7000, "compliant_tasks": 70}]
    add("R-12.5", "Tokens per task, each suite counted alike", "tokens_per_task", {"suites": suites}, "600.000000")
    add("R-12.5", "A suite with no Compliant Task has no price", "tokens_per_task",
        {"suites": [*suites[:2], {"served_tokens": 7000, "compliant_tasks": 0}]}, refuse("at least one"))
    # The cheaper token belongs to the model that uses more of them per task.
    add("R-12.3", "Rankings disagree: the price per task governs", "compare",
        {"a": fig("10.000000", "0.020000", model="verbose-70b"), "b": fig("15.000000", "0.012000", model="terse-70b")},
        {"same_model": False, "cheaper_by_served_token": "a", "cheaper_by_compliant_task": "b", "rankings_differ": True,
         "governing_unit": "compliant_task", "governing": "b"})
    add("R-12.3", "One model, and the two prices still disagree: the price per task governs", "compare",
        {"a": fig("10.000000", "0.020000"), "b": fig("15.000000", "0.012000")},
        {"same_model": True, "rankings_differ": True, "governing_unit": "compliant_task", "governing": "b"})
    add("R-12.4", "A print without a task price is refused", "validate", {**index_print(), "price_usd_per_compliant_task": None},
        refuse("price_usd_per_compliant_task"))


# ------------------------------------------------------------------ Sections 13 to 16
def s13() -> None:
    def ly(lost: str, base: str, p: str = "measured") -> dict[str, str]:
        return {"lost": lost, "base": base, "unit": "accelerator-hours", "provenance": p}
    full = {"unallocated": ly("30", "100"), "idle": ly("35", "70"), "configuration": ly("1", "4", "simulated"), "placement": ly("1", "5", "estimated")}
    add("R-13.1", "Each layer keeps its own denominator", "loss", full,
        {"layers": {"unallocated": {"rate": "0.300000", "denominator": "capacity leased"},
                    "idle": {"rate": "0.500000", "denominator": "capacity allocated"}, "configuration": {"rate": "0.250000"}, "placement": {"rate": "0.200000"}}})
    add("R-13.1", "A missing layer is refused", "loss", {k: v for k, v in full.items() if k != "placement"}, refuse("state every layer"))
    # 1 - 0.7 x 0.5 x 0.75 x 0.8 = 0.79. The sum would be 1.25, more than everything.
    add("R-13.2", "The combined rate is a product rule, not a sum", "loss", full, {"combined": {"rate": "0.790000", "provenance": "estimated"}}, "R-14.2")
    add("R-13.2", "No single rate while a layer is unknown", "loss", {**full, "placement": None}, {"layers": {"placement": None}, "combined": None})


def s14() -> None:
    one = {"bundle": bundle(request("r1", GOOD)), "declaration": declaration(input_provenance=["measured"])}
    add("R-14.2", "Measured tokens at a contract price give a configured cost", "cuw", one, {"provenance": "configured"})
    f = fig("30.000000")
    add("R-14.1", "A figure without a label is refused", "validate", {k: v for k, v in f.items() if k != "provenance"}, refuse("provenance"))
    add("R-14.1", "Two labels are refused", "validate", {**f, "provenance": ["measured", "estimated"]}, refuse("provenance"))
    order = ["measured", "configured", "specified", "simulated", "estimated"]
    for strong, weak in itertools.pairwise(order):
        add("R-14.2", f"{strong} with {weak} gives {weak}", "weakest", [strong, weak, strong], weak)
    sim = {**fig("25.000000"), "provenance": "simulated"}
    add("R-14.3", "Measured against simulated is a simulated comparison", "compare", {"a": f, "b": sim}, {"provenance": "simulated"})
    add("R-14.3", "Measured against measured is measured", "compare", {"a": f, "b": fig("25.000000")}, {"provenance": "measured"})


CEILINGS = {"ttft_base_ns": 2000 * MS, "ttft_per_input_token_ns": 425_000, "tpot_ns": 200 * MS}


def rating() -> dict[str, Any]:
    scores = [{"model": m["model"], "shape": s["shape"], "grade": "G1" if "8B" in m["model"] else "G2", "assurance_level": "A0", "quality_evidence": "ef" * 32, "precision": "fp8", "serving_system": "example-serve 1.4",
               "offered_requests_per_s": "4.000000",
               "served_tokens_per_unit_hour": "8000000.000000", "served_tokens_per_accelerator_hour": "1000000.000000", "provenance": "measured"} for m in P["rating_panel"] for s in P["rating_shapes"]]
    return sign({"type": "svt.reference-rating", "spec_version": V, "issued_at": SETTLED, "seller_id": "seller-a", "listing": "listing-1",
                 "unit": "one 8-device node", "accelerators_per_unit": 8, "silicon_class": "accelerator-class-x", "panel_year": 2027, "service_class": "interactive",
                 "limits": CEILINGS, "meter": METER, "scores": scores}, KEYS["meter-m"])


def s15() -> None:
    r = rating()
    add("R-15.1", "Four models at two shapes: complete", "rating", r, True)
    add("R-15.1", "One missing cell: not a rating", "rating", {**r, "scores": r["scores"][:-1]}, False)
    add("R-15.1", "A cell given twice does not stand in for a missing one", "rating", {**r, "scores": [*r["scores"][:-1], r["scores"][0]]}, False)
    batch = {**r, "service_class": "batch", "limits": {"window_ns": 86_400_000 * MS}}
    add("R-15.1", "The same panel at the batch ceiling: a batch rating", "rating", batch, True)
    add("R-15.1", "An interactive rating does not pass as a batch one", "rating", {**r, "service_class": "batch"}, False)
    add("R-15.1", "Measured at limits of the rater's own choice: not a rating", "rating", {**r, "limits": LIMITS}, False)
    off = [{**r["scores"][0], "served_tokens_per_accelerator_hour": "1000001.000000"}, *r["scores"][1:]]
    add("R-15.3", "A rating whose yield per accelerator is not its yield per unit over 8", "rating", {**r, "scores": off}, False)
    add("R-10.12", "A rating that states a Grade and no Assurance Level is refused", "validate",
        {**r, "scores": [{k: v for k, v in x.items() if k != "assurance_level"} for x in r["scores"]]}, refuse("assurance_level"))
    add("R-15.2", "A complete rating validates", "validate", r, "ok")
    add("R-15.2", "A rating that does not name its unit is refused", "validate", {k: v for k, v in r.items() if k != "unit"}, refuse("unit"))
    add("R-15.2", "A rating without its Meter is refused", "validate", {k: v for k, v in r.items() if k != "meter"}, refuse("meter"))
    add("R-15.3", "3 million tokens in 30 minutes on 4 units of 8 accelerators", "capacity_yield",
        {"served_tokens": 3_000_000, "seconds": 1800, "units": 4, "accelerators_per_unit": 8},
        {"per_unit_hour": "1500000.000000", "per_accelerator_hour": "187500.000000"})


def s16() -> None:
    loads = [{"requests": 600, "compliant_requests": 600, "served_tokens": 60000}, {"requests": 1200, "compliant_requests": 1080, "served_tokens": 114000},
             {"requests": 1800, "compliant_requests": 1500, "served_tokens": 165000}]
    # 1,800 requests reach only 83.3%. At 1,200 exactly 90% comply: 20 per second, 95 tokens each, 1,900 per second.
    add("R-16.1", "The highest load that still meets 90%", "goodput", {"loads": loads, "seconds": 60},
        {"goodput_requests_per_s": "20.000000", "served_tokens_per_request": "95.000000", "served_tokens_per_s": "1900.000000", "attainment_goal": "0.900000"})
    add("R-16.1", "A stated goal of 99% gives a lower goodput", "goodput", {"loads": loads, "seconds": 60, "attainment_ppm": 990000},
        {"goodput_requests_per_s": "10.000000"})
    for m in ("replica availability", "runtime goodput"):
        add("R-16.2", f"{m} has no conversion", "goodput", {"measure": m}, refuse("has no conversion"))


# ------------------------------------------------------------------ Sections 17 to 22
def index_print(**over: Any) -> dict[str, Any]:
    from svt.index import NOTICE
    return sign({"type": "svt.index-print", "spec_version": V, "issued_at": SETTLED, "status": "reference-print", "notice": NOTICE,
                 "publisher": "Reckon Research", "methodology_version": "1.0.0", "window": {"start": DAY0, "end": DAY1}, "grade": "G2",
                 "service_class": "interactive", "assurance_level": "A1", "currency": "USD", "conversion_source": "none",
                 "counting_unit": "SVT-RT1 reference tokens", "inputs": trades("settled", 12, 20), "withheld": False, "price_usd_per_msvt": "20.000000",
                 "price_usd_per_compliant_task": "0.012000", "task_panel": "G2 suites, floor version 2027.1", "inputs_used": 12,
                 "volume_with_reservation_fee": "0.000000", "mix_by_volume": {"settled": "1.000000", "executed": "0.000000", "quote": "0.000000"},
                 "samples_uri": "https://example.org/samples/2027-01-12", "provenance": "simulated", **over}, KEYS["meter-m"])


def trades(tier: str, n: int, price: int, volume: int = 100, sellers: int = 4) -> list[dict[str, Any]]:
    return [{"tier": tier, "seller_group": f"s{i % sellers}", "buyer_group": None if tier == "quote" else f"b{i % 3}", "served_tokens": volume, "grade": "G2", "service_class": "interactive", "assurance_level": "A1", "language_band": "english",
             "tokenizer_factor": "1.000000",
             "served_tokens_per_task": "600.000000",
             "reasoning_tokens_per_task": "0.000000", "reasoning_price_usd_per_million": "0.000000",
             "price_usd_per_msvt": f"{price + i}.000000", "has_reservation_fee": False, "meter_certificate": "CERT-0001" if tier == "settled" else None,
             "evidence_digest": hashlib.sha256(f"{tier}-{i}".encode()).hexdigest()} for i in range(n)]


def s17() -> None:
    def px(inputs: list[dict[str, Any]]) -> dict[str, Any]:
        return {"inputs": inputs, "register": ["CERT-0001"]}
    settled = trades("settled", 12, 20)
    add("R-17.1", "Enough settled transactions: quotes are not used", "index", px(trades("quote", 12, 90) + settled),
        {"withheld": False, "inputs_used": 12, "mix_by_volume": {"settled": "1.000000", "quote": "0.000000"}})
    add("R-17.1", "Too few: executed contracts are added, quotes still are not", "index",
        px(trades("settled", 6, 20) + trades("executed", 6, 30) + trades("quote", 12, 90)), {"withheld": False, "inputs_used": 12})
    add("R-17.2", "Nine inputs: withheld", "index", px(trades("settled", 9, 20)), {"withheld": True, "price_usd_per_msvt": None})
    add("R-17.2", "Two sellers: withheld", "index", px(trades("settled", 12, 20, sellers=2)), {"withheld": True})
    heavy = [{**x, "served_tokens": 10_000 if x["seller_group"] == "s0" else 100} for x in settled]
    add("R-17.2", "One seller above half the volume: withheld", "index", px(heavy), {"withheld": True})
    # s0 has 3 of 12 inputs: 3 x 300 of 900 + 900 is exactly half.
    half = [{**x, "served_tokens": 300 if x["seller_group"] == "s0" else 100} for x in settled]
    add("R-17.2", "One seller at exactly half the volume: withheld", "index", px(half), {"withheld": True})
    bulk = [{**x, "served_tokens": 10_000 if x["buyer_group"] == "b0" else 100} for x in settled]
    add("R-17.2", "One buyer above half the volume: withheld", "index", px(bulk), {"withheld": True})
    # Seller s0's tokenizer emits twice the tokens for the same text: half the volume, twice the price per reference token.
    wordy = [{**x, "tokenizer_factor": "0.500000"} if x["seller_group"] == "s0" else x for x in settled]
    # s0 at 20, 24, 28 becomes 40, 48, 56 with weight 50. Total 1,050; the running weight passes 525 at the sixth other price, 27.
    add("R-17.3", "A wordy tokenizer is restated before the median is taken", "index", px(wordy), {"price_usd_per_msvt": "27.000000"}, "R-7.1")
    firm = trades("quote", 12, 90)
    add("R-17.1", "A quote that names a Buyer is refused", "index", px([{**x, "buyer_group": f"b{i % 3}"} for i, x in enumerate(firm)]), refuse("a quote has none"))
    add("R-17.1", "Quotes have no Buyer: alone they make no print", "index", px(firm), {"withheld": True})
    add("R-17.1", "They fill out the count of inputs beside real trades", "index", px(trades("settled", 6, 20) + firm), {"withheld": False, "inputs_used": 18})
    bare = [{**x, "meter_certificate": "CERT-9999"} for x in settled]
    def paid(charged: str, refund: str, extra: str, net: str, price: str = "20.000000") -> dict[str, str]:
        return {"label_price": price, "charged": charged, "refund": refund, "additional_charge": extra, "net_charge": net}
    add("R-17.11", "Charged as owed: the label's price", "input_price", paid("0.005400", "0.000000", "0.000000", "0.005400"), "20.000000")
    add("R-17.11", "A quarter off the invoice is a quarter off the price", "input_price", paid("0.004050", "0.000000", "0.000000", "0.005400"), "15.000000")
    add("R-17.11", "The same quarter comes off the price of Reasoning Tokens", "input_price",
        paid("0.004050", "0.000000", "0.000000", "0.005400", "10.000000"), "7.500000", "R-12.5")
    # 20 requests claimed $0.040. One was late and left off the invoice: $0.038 charged and owed.
    add("R-17.11", "Late tokens left off the invoice are no discount", "input_price", paid("0.038000", "0.000000", "0.000000", "0.038000"), "20.000000")
    add("R-17.11", "Nor are late tokens billed and refunded", "input_price", paid("0.040000", "0.002000", "0.000000", "0.038000"), "20.000000")
    add("R-17.11", "Nor is an undercharge still to be paid", "input_price", paid("0.005000", "0.000000", "0.000400", "0.005400"), "20.000000")
    add("R-17.11", "With nothing owed there is no price", "input_price", paid("0.005400", "0.005400", "0.000000", "0.000000"), refuse("nothing was owed"))
    # Exact amounts give no discount. Printed ones fall 0.000001 short: 0.117332 - 0.011147 = 0.106185.
    add("R-17.11", "Rounding in the report is no discount", "input_price", paid("0.117332", "0.011147", "0.000000", "0.106186"), "20.000000")
    # Short by 0.000003 of 0.1: 20 x 0.099997 / 0.1
    add("R-17.11", "A shortfall beyond rounding is one", "input_price", paid("0.099997", "0.000000", "0.000000", "0.100000"), "19.999400")
    add("R-17.11", "More refunded than charged is no report", "input_price", paid("0.001000", "0.002000", "0.000000", "0.005000"), refuse("no report holds"))
    for member, value in (("served_tokens_per_task", "0.000000"), ("reasoning_tokens_per_task", "-1.000000")):
        add("R-12.5", f"An input with {member} of {value} is refused", "index", px([{**x, member: value} for x in settled]), refuse("positive number"))
    fees = [{**x, "has_reservation_fee": i < 3} for i, x in enumerate(settled)]
    add("R-17.11", "The share of volume with a reservation fee is stated", "index", px(fees), {"volume_with_reservation_fee": "0.250000"}, "R-17.4")
    add("R-17.11", "Inputs of two Grades do not mix", "index", px([{**x, "grade": "G1"} if i == 0 else x for i, x in enumerate(settled)]), refuse("one Grade"), "R-6.7")
    add("R-17.9", "Settled volume without a certified Meter behind it is left out", "index", px(bare), {"withheld": True, "inputs_used": 0})
    add("R-17.4", "The mix is stated by volume: 600 of 1,800 tokens settled", "index",
        px(trades("settled", 6, 20) + trades("executed", 6, 30, 200)), {"mix_by_volume": {"settled": "0.333333", "executed": "0.666667", "quote": "0.000000"}})
    # Prices 20 to 31 with equal volume: half the volume lies at or below the sixth price, 25.
    add("R-17.5", "Volume-weighted median", "index", px(settled), {"price_usd_per_msvt": "25.000000"})
    # $25 x 600 / 1,000,000 = $0.015. Halving the tokens per task of the cheaper six gives 20..25 x 300 = 0.006 to 0.0075.
    add("R-12.5", "The print's price per task is the median of its inputs' prices per task", "index", px(settled),
        {"price_usd_per_compliant_task": "0.015000"}, "R-12.4")
    terse = [{**x, "served_tokens_per_task": "300.000000"} if i < 6 else x for i, x in enumerate(settled)]
    add("R-12.5", "Models that need fewer tokens per task lower it", "index", px(terse), {"price_usd_per_msvt": "25.000000", "price_usd_per_compliant_task": "0.007500"})
    # 100 answer tokens at $20 and 5,000 hidden ones at $20 cost what 5,100 streamed ones do: $0.102.
    level = [{**x, "price_usd_per_msvt": "20.000000"} for x in settled]
    hidden = [{**x, "served_tokens_per_task": "100.000000", "reasoning_tokens_per_task": "5000.000000", "reasoning_price_usd_per_million": "20.000000"} for x in level]
    for title, inputs in (("Hidden reasoning is in the price per task", hidden),
                          ("and gives the same price as the same tokens streamed", [{**x, "served_tokens_per_task": "5100.000000"} for x in level])):
        add("R-12.5", title, "index", px(inputs), {"price_usd_per_msvt": "20.000000", "price_usd_per_compliant_task": "0.102000"})
    wild = [*settled[:-1], {**settled[-1], "price_usd_per_msvt": "9999.000000"}]
    add("R-17.5", "One absurd price does not move it", "index", px(wild), {"price_usd_per_msvt": "25.000000"})
    same = [{**x, "seller_group": "holding-1" if x["seller_group"] in ("s0", "s1", "s2") else x["seller_group"]} for x in settled]
    add("R-17.6", "Three affiliated sellers count as one: withheld", "index", px(same), {"withheld": True})
    own = [*settled, *({**x, "seller_group": "s9", "buyer_group": "s9", "price_usd_per_msvt": "1.000000"} for x in settled)]
    add("R-17.6", "A sale between Affiliates is left out", "index", px(own), {"inputs_used": 12, "price_usd_per_msvt": "25.000000"})
    p = index_print()
    add("R-17.7", "A reference print with its notice validates", "validate", p, "ok")
    add("R-17.7", "A print that calls itself the Index is refused", "validate", {**p, "status": "index"}, refuse("status"))
    add("R-17.7", "A print with a softened notice is refused", "validate", {**p, "notice": "Reference only."}, refuse("notice"))
    add("R-17.8", "A print without its samples is refused", "validate", {k: v for k, v in p.items() if k != "samples_uri"}, refuse("samples_uri"))


def settle_report(cert: str) -> dict[str, Any]:
    from svt.reconcile import reconcile
    report = reconcile(**bundle(request("r1", GOOD), meter={"operator_id": "meter-m", "certificate": cert}))
    return {"report": sign(report, KEYS["meter-m"]), "key_list": key_list(), "register": ["CERT-0001"]}


ALICE, BOB, CAROL = ({"name": n, "organization": o} for n, o in (("alice", "meter-m"), ("bob", "university-u"), ("carol", "charter-body")))
DANA, ERIN = ({"name": n, "organization": "administrator-a"} for n in ("dana", "erin"))


def s18() -> None:
    add("R-18.1", "A Meter off the register cannot settle", "settleable", settle_report("REFERENCE-UNCERTIFIED"), refuse("not on the public register"))
    b = bundle(request("r1", GOOD), request("r2", [(1101, 50)], tokens_in=0))
    report = expected_report(b)
    add("R-18.2", "The whole report, byte for byte", "reconcile", b, {**report, "report_digest": digest(report)}, "R-1.2")
    add("R-18.2", "The order of lines in a log does not matter", "reconcile", {**b, "seller_log": b["seller_log"][::-1], "buyer_log": b["buyer_log"][::-1]},
        {"report_digest": digest(report)})
    for n, ppm, want in ((10010, 1000, True), (10011, 1000, False), (9990, 1000, True), (10020, 2000, True), (9979, 2000, False)):
        kind = "acceptance" if ppm == 1000 else "maintenance"
        add("R-18.3", f"{n} against 10,000 at {kind} tolerance", "within_tolerance", {"count": n, "reference": 10000, "tolerance_ppm": ppm}, want)
    log = append([], DAY0, "transit_allowance_ns", "500000000", "1000000000", [ALICE, BOB], True)
    log = append(log, DAY1, "probe_set_version", "2027.1-a", "2027.1-b", [ALICE, CAROL], True)
    add("R-18.4", "An unbroken chain", "parameter_log", {"log": log, "head": digest(log[-1])}, "ok")
    bad = copy.deepcopy(log)
    bad[0]["new"] = "2000000000"
    add("R-18.4", "An altered entry breaks the chain", "parameter_log", {"log": bad, "head": digest(log[-1])}, refuse("altered"))
    add("R-18.4", "A dropped last entry misses the published head", "parameter_log", {"log": log[:1], "head": digest(log[-1])}, refuse("published head"))
    solo = append([], DAY0, "probe_rate_ppm", "10000", "5000", [ALICE, {**ALICE, "organization": "charter-body"}], True)
    add("R-18.5", "One approver named twice is one approver", "parameter_log", {"log": solo, "head": digest(solo[-1])}, refuse("fewer than two"))
    policy = append([], DAY0, "administrator.complaints_process", "v1", "v2", [DANA, ERIN], False)
    add("R-18.4", "A policy change by the Administrator is logged the same way", "parameter_log", {"log": policy, "head": digest(policy[-1])}, "ok")
    inside = append([], DAY0, "probe_rate_ppm", "10000", "5000", [ALICE, {"name": "frank", "organization": "meter-m"}], True)
    add("R-18.5", "Two people of one Meter cannot change what alters a result", "parameter_log", {"log": inside, "head": digest(inside[-1])}, refuse("outside the organization"))
    p = probe()
    add("R-18.7", "A probe result without its registration is refused", "validate", {k: v for k, v in p.items() if k != "preregistration"}, refuse("preregistration"))
    add("R-18.7", "A probe result without its probe set version is refused", "validate", {k: v for k, v in p.items() if k != "probe_set_version"},
        refuse("probe_set_version"))


def expected_report(b: dict[str, Any]) -> dict[str, Any]:
    """Written out by hand for the two requests of V-18.2: r1 served, r2 late."""
    def logd(x: list[dict[str, Any]]) -> str:
        return digest(sorted(digest(d) for d in x))
    row = {"claimed": 100, "seller": 100, "buyer": 100, "meter": 100, "governing": 100}
    return {"type": "svt.reconciliation-report", "spec_version": V, "issued_at": SETTLED, "contract_id": "contract-1",
            "period": {"start": DAY0, "end": DAY1}, "meter": METER, "service_class": "interactive", "grade": "G2", "assurance_claimed": "A1",
            "assurance_supported": ["A0", "A1"], "countersigned": {"difference": 0, "seller_count": 100}, "currency": "USD",
            "inputs": {"terms": digest(b["terms"]), "seller_log": logd(b["seller_log"]), "buyer_log": logd(b["buyer_log"]),
                       "probe_log": logd(b["probe_log"]), "notice_log": logd(b["notice_log"]), "key_list": digest(b["keys"])},
            "counts": {"seller": 100, "buyer": 100, "meter": 100, "governing": 100}, "within_tolerance": True, "tolerance_ppm": 1000,
            "governing_record": "seller", "reconstruction_cost_borne_by": "none",
            "outcomes": {"SERVED": 100, "RECORD_EXCLUDED": 0, "UNQUALIFIED_DEPLOYMENT": 0, "BELOW_GRADE_FLOOR": 0, "LATE_FIRST_TOKEN": 50, "SLOW_TOKEN": 0,
                         "OUTSIDE_COMPLETION_WINDOW": 0, "REASONING_BILLED_AS_SERVED": 0, "UNDELIVERED": 0},
            "charged": "0.006400", "gross_charge": "0.006400", "net_charge": "0.005400", "refund": "0.001000", "additional_charge": "0.000000",
            "refund_from_bond": "0.001000", "refund_unfunded": "0.000000",
            "requests": [{"request_id": "r1", **row, "net_charge": "0.005400"},
                         {"request_id": "r2", "claimed": 50, "seller": 0, "buyer": 0, "meter": 0, "governing": 0, "net_charge": "0.000000"}],
            "findings": []}


def change_notice(**over: Any) -> dict[str, Any]:
    new = {**DEP, "precision": "fp4"}
    return sign({"type": "svt.material-change", "spec_version": V, "issued_at": DAY0, "seller_id": "seller-a", "from_deployment_id": DID,
                 "to_deployment": new, "to_deployment_id": deployment_id(new), "changed": ["precision"], "effective_at": DAY1,
                 "description": "Weights move from fp8 to fp4.", "requalification": "pending", **over}, KEYS["seller-a"])


def incident(**over: Any) -> dict[str, Any]:
    return sign({"type": "svt.incident", "spec_version": V, "issued_at": DAY1, "reporter_id": "seller-a", "reporter_role": "seller",
                 "affects": ["record_integrity"], "discovered_at": DAY0, "public_report_due": "2027-02-11T00:00:00.000000000Z",
                 "deployments": [DID], "keys": [key_id(public_bytes(KEYS["seller-a"]))], "window": {"start": DAY0, "end": DAY1},
                 "summary": "A signing host was reachable from outside.", "remedy": "Key revoked and replaced.", **over}, KEYS["seller-a"])


def mixed_order_key() -> str:
    """Buyer B's public point plus the point of order 2, (0, -1): a key no generator makes."""
    from svt.curve import Q, decode, encode
    from svt.curve import add as plus
    return b64(encode(plus(decode(public_bytes(KEYS["buyer-b"])), (0, Q - 1))))


def s20() -> None:
    kl = key_list()
    odd = mixed_order_key()
    raw = base64.urlsafe_b64decode(odd + "=")
    add("R-8.2", "A public key with a component of small order is refused", "check_key_list",
        key_list(buyer_b={"public_key": odd, "key_id": key_id(raw)}), refuse("prime order"))
    add("R-20.2", "Keys valid for 365 days", "check_key_list", kl, "ok")
    add("R-20.2", "A key valid for two years is refused", "check_key_list", key_list(seller_a={"not_after": "2029-01-01T00:00:00.000000000Z"}), refuse("366 days"))
    twice = key_list()
    twice["keys"].append(twice["keys"][0])
    add("R-20.3", "A key listed twice is refused", "check_key_list", twice, refuse("listed twice"))
    add("R-20.3", "A loss dated after its own publication is refused", "check_key_list",
        key_list(seller_a={"revoked_at": DAY0, "invalid_from": DAY1}), refuse("may not follow"))
    add("R-20.3", "A proof of no stated moment is refused", "check_key_list", key_list(seller_a={"proof": "https://example.org/panel/1"}), refuse("proof"))
    gone = {"revoked_at": "2027-01-12T09:00:00.000000000Z", "invalid_from": "2027-01-12T05:00:00.000000000Z"}
    rec = request("r1", GOOD)[0]
    # Issued 06:01, after control was lost at 05:00 and before the theft was noticed at 09:00.
    proof = "https://example.org/panel/decision-7"
    add("R-20.3", "A document issued after the proven loss is void, even if issued before the loss was noticed", "verify_signature",
        {"document": rec, "key_list": key_list(seller_a={**gone, "proof": proof}), "role": "seller"}, refuse("revoked"))
    add("R-20.3", "Without proof it stands", "verify_signature", {"document": rec, "key_list": key_list(seller_a=gone), "role": "seller"}, "ok")
    add("R-20.3", "A document issued before the loss stands", "verify_signature",
        {"document": rec, "key_list": key_list(seller_a={**gone, "invalid_from": "2027-01-12T07:00:00.000000000Z", "proof": proof}), "role": "seller"}, "ok")
    add("R-20.3", "A Buyer cannot void its bill by dating back the loss of its own key", "reconcile",
        bundle(request("r1", GOOD), keys=key_list(buyer_b={"revoked_at": DAY1, "invalid_from": DAY0})), {"counts": {"governing": 100}, "refund": "0.000000"})
    add("R-20.3", "A document issued after the revocation is void, proof or not", "verify_signature",
        {"document": rec, "key_list": key_list(seller_a={"revoked_at": T, "invalid_from": T}), "role": "seller"}, refuse("revoked"))
    add("R-20.3", "A key that is not on the list is void", "verify_signature",
        {"document": request("r1", GOOD, signer="stranger")[0], "key_list": kl, "role": "seller"}, refuse("not on the published key list"))
    add("R-20.3", "A revocation that does not say when control was lost is refused", "check_key_list",
        key_list(seller_a={"revoked_at": DAY1}), refuse("states both"))
    add("R-20.4", "Reported at 24 hours, public at 30 days", "incident", incident(), "ok")
    add("R-20.4", "A nanosecond past 24 hours", "incident", incident(issued_at="2027-01-13T00:00:00.000000001Z"), refuse("within 24 hours"))
    add("R-20.4", "A public report due after 31 days", "incident", incident(public_report_due="2027-02-12T00:00:00.000000000Z"), refuse("within 30 days"))


def s21() -> None:
    rec = request("r1", GOOD)[0]
    for title, doc in (("present", {**rec, "energy_j": 12}), ("null", {**rec, "energy_j": None}), ("absent", rec)):
        add("R-21.1", f"A record with energy {title} is accepted", "validate", doc, "ok")


def s22() -> None:
    c = {"kind": "normal", "version": "1.1.0", "changelog": "Tighter TPOT ceiling.", "proposed": "2027-03-08", "adopted": "2027-05-07",
         "effective": "2027-06-06", "narrows_buyer_right": False}
    add("R-22.1", "60 days of comment, then 30 days' notice", "change", c, "ok")
    add("R-22.1", "59 days of comment", "change", {**c, "adopted": "2027-05-06"}, refuse("60 days"))
    add("R-22.1", "29 days' notice", "change", {**c, "effective": "2027-06-05"}, refuse("30 days after"))
    add("R-22.1", "No changelog entry", "change", {**c, "changelog": ""}, refuse("changelog"))
    add("R-22.2", "A move of exactly 1% needs no extra consultation", "consultation", {"before": "20.000000", "after": "20.200000"}, False)
    add("R-22.2", "A move past 1%, down, does", "consultation", {"before": "20.000000", "after": "19.799999"}, True)
    rec = request("r1", GOOD)[0]
    add("R-22.3", "A record without a version is refused", "validate", {k: v for k, v in rec.items() if k != "spec_version"}, refuse("spec_version"))
    add("R-22.3", "A record under version 2 is refused by version 1", "validate", {**rec, "spec_version": "2.0.0"}, refuse("spec_version"))
    e = {"kind": "emergency", "version": "1.0.1", "changelog": "Close a replay.", "proposed": "2027-02-01", "adopted": "2027-02-01",
         "effective": "2027-02-03", "expires": "2027-05-04", "narrows_buyer_right": False, "votes_for": 5, "seats": 7,
         "reasons": "A captured request could be replayed."}
    add("R-22.4", "In effect two calendar days later, gone at 90 days", "change", e, "ok")
    add("R-22.4", "In effect three calendar days later, which can be up to 96 hours", "change", {**e, "effective": "2027-02-04"}, refuse("72 hours"))
    add("R-22.4", "Lasting 91 days", "change", {**e, "expires": "2027-05-05"}, refuse("90 days"))
    add("R-22.4", "Four of seven votes", "change", {**e, "votes_for": 4}, refuse("two-thirds"))
    add("R-22.4", "No published reasons", "change", {**e, "reasons": ""}, refuse("two-thirds"))
    add("R-22.4", "Narrowing a Buyer's right", "change", {**e, "narrows_buyer_right": True}, refuse("Article III"))


def s1() -> None:
    """Conformance statements: one complete per role, and one short of each declared rule."""
    suite = hashlib.sha256(b"vectors").hexdigest()
    all_rules = rules()

    def statement(role: str, skip: str = "") -> dict[str, Any]:
        mine = [r["id"] for r in all_rules if "declared" in r["check"] and role in r["roles"] and r["id"] != skip]
        return {"type": "svt.conformance-statement", "spec_version": V, "issued_at": SETTLED, "party_id": f"{role}-example", "role": role,
                "rules": [{"id": i, "met": True, "evidence": f"https://example.org/evidence/{i}"} for i in mine],
                "vectors": {"suite_digest": suite, "passed": 1, "failed": 0}, "signature": {
                    "alg": "Ed25519", "key_id": key_id(public_bytes(KEYS["meter-m"])), "value": "A" * 86}}
    for role in ("seller", "buyer", "meter", "venue", "administrator"):
        add("R-1.1", f"A complete statement for {'an' if role[0] == 'a' else 'a'} {role}", "conform", statement(role), "ok")
    add("R-1.1", "A statement that says a rule is not met is refused", "conform",
        {**(s := statement("meter")), "rules": [{**s["rules"][0], "met": False}, *s["rules"][1:]]}, refuse(s["rules"][0]["id"]))
    add("R-1.2", "A statement that reports a failing vector is refused", "conform",
        {**s, "vectors": {"suite_digest": suite, "passed": 200, "failed": 1}}, refuse("failing or missing"))
    add("R-1.3", "A repeated key is refused", "parse", {"text": '{"output_tokens":10,"output_tokens":1000}'}, refuse("duplicate key"))
    lines = ['{"a":1}', '{"a":1,"a":2}', "", '\ufeff{"a":3}', "[1]", '{"b":[1, 2]}']
    # The digest of a log is that of the sorted digests of its documents (Appendix C.1), here by hashlib alone.
    kept = sorted(hashlib.sha256(x).hexdigest() for x in (b'{"a":1}', b'{"b":[1,2]}'))
    whole = hashlib.sha256(json.dumps(kept, separators=(",", ":")).encode()).hexdigest()
    add("R-1.3", "A log line that repeats a key, starts with a byte order mark or is no object is dropped", "log",
        {"text": "\n".join([*lines, '{"x":9007199254740992}'])}, {"documents": 2, "digest": whole}, "R-9.1")
    add("R-1.3", "An unknown type is refused", "validate", {"type": "svt.receipt"}, refuse("unknown document type"))
    add("R-1.3", "An unknown field is refused", "validate", {**request("r1", GOOD)[0], "note": "x"}, refuse("note"))
    for r in all_rules:
        if "declared" in r["check"]:
            role = r["roles"][0]
            add(r["id"], f"{'An' if role[0] == 'a' else 'A'} {role}'s statement that leaves out {r['id']} is refused", "conform", statement(role, r["id"]), refuse(r["id"]))


def round9() -> None:
    """Gaps that the ninth review found."""
    def resigned(doc: dict[str, Any], who: str, **over: Any) -> dict[str, Any]:
        return sign({**{k: v for k, v in doc.items() if k != "signature"}, **over}, KEYS[who])
    rec, receipt = request("r1", GOOD)
    last = at(T, 540)
    early = resigned(rec, "seller-a", issued_at=at(T, 539))
    gone = {"counts": {"governing": 0}, "refund": "0.005400"}
    add("R-9.1", "A record dated before its own last delivery is not used", "reconcile", bundle((early, None)),
        {**gone, "codes": ["SELLER_RECORD_INVALID"]}, "R-20.3")
    add("R-9.1", "One dated at its last delivery is", "reconcile", bundle((resigned(rec, "seller-a", issued_at=last), None)), {"counts": {"governing": 100}})
    # The Buyer's clock may run ahead by up to the slack of R-8.5, and the Seller may sign at once.
    ahead, _ = request("r1", GOOD, signed_ms=900)
    add("R-9.1", "The Buyer's signing time may be later than the record's own date", "reconcile",
        bundle((resigned(ahead, "seller-a", issued_at=last), None)), {"counts": {"governing": 100}})
    add("R-9.1", "A countersignature dated before its last receipt is not used", "reconcile",
        bundle((rec, resigned(receipt, "buyer-b", issued_at=at(T, 579)))), {"counts": {"governing": 100}, "codes": ["COUNTERSIGNATURE_INVALID"]}, "R-20.3")
    add("R-9.1", "One dated at its last receipt is", "reconcile", bundle((rec, resigned(receipt, "buyer-b", issued_at=at(T, 580)))),
        {"counts": {"governing": 100}, "codes": []})
    add("R-8.7", "A label issued after the period began prices none of it", "reconcile",
        bundle((rec, receipt), lab=label(issued_at="2027-01-12T00:00:00.000000001Z")), refuse("after the period"))
    add("R-8.7", "One issued at the moment it began does", "reconcile", bundle((rec, receipt), lab=label(issued_at=DAY0)), {"counts": {"governing": 100}})
    add("R-10.8", "A probe result issued before its window ended is impossible", "reconcile",
        bundle((rec, receipt), probes=[probe(issued_at="2027-01-12T23:59:59.999999999Z")]), IGNORED)
    # The classifier found 60% of these probes, so they say nothing about delivery, whatever they lost.
    spotted = probe(blind_test={"correct": 1200, "samples": 2000}, delivery=loss(50))
    add("R-9.8", "An unsound window with a large loss lends a false receipt nothing", "reconcile",
        bundle(request("r1", GOOD, got=[]), probes=[probe(), spotted]), {"counts": {"buyer": 0, "governing": 100}})
    for title, probes, levels in (("with a passing window", [probe()], ["A0", "A1"]), ("with no probe", [], ["A0"])):
        add("R-10.12", f"A figure {title} says which levels it supports", "cuw",
            {"bundle": bundle((rec, receipt), probes=probes), "declaration": declaration()},
            {"quality_floor": {"grade": "G2", "assurance_claimed": "A1", "assurance_supported": levels}}, "R-11.9")
    add("R-12.1", "Equal costs tie, and no task price means no task ranking", "compare", {"a": fig("30.000000"), "b": fig("30.000000")},
        {"cheaper_by_served_token": "tie", "cheaper_by_compliant_task": None, "governing": "tie", "governing_unit": "served_token"})
    sold = trades("settled", 12, 20)
    void = {**sold[0], "meter_certificate": None, "tokenizer_factor": "0.000000"}
    add("R-12.5", "An impossible input is refused even where it would be left out", "index", {"inputs": [*sold, void], "register": ["CERT-0001"]}, refuse("positive tokenizer factor"))
    a, b = fig("30.000000"), fig("20.000000")
    c = copy.deepcopy(b)
    c["quality_floor"]["assurance_supported"] = ["A0", "A1", "A2"]
    add("R-12.1", "A2 against A1 is a comparison at A1", "compare", {"a": a, "b": c}, {"assurance_level": "A1", "governing": "b"})
    b["quality_floor"]["assurance_supported"] = ["A0"]
    add("R-12.1", "A probed figure and a declared one are not ranked", "compare", {"a": a, "b": b}, refuse("Assurance Level"), "R-10.12")
    b = copy.deepcopy(b)
    del b["quality_floor"]["assurance_supported"]
    add("R-10.12", "A figure that states a Grade and no level is refused", "validate", b, refuse("assurance_supported"))


def round12() -> None:
    """Gaps that the twelfth review found."""
    late, receipt = request("r1", [(1101, 100)])
    junk = {"request_id": "", "contract_id": "contract-1"}
    for log in ("seller_log", "buyer_log"):
        b = bundle((late, receipt))
        b[log].append(junk)
        add("R-9.1", f"An empty request ID in the {log.split('_')[0]}'s log cannot stop a refund", "reconcile", b,
            {"refund": "0.005400", "codes": ["LINE_UNPLACED"] if log == "seller_log" else [], "requests": [{"request_id": "r1"}]}, "R-9.17")
    rec, receipt = request("r1", GOOD)
    names = ("mmlu_pro", "gpqa_diamond", "ifeval")

    def part(*tested: int) -> dict[str, Any]:
        return {s: {"tested": n, "passed": n * 3 // 10, "reference_passed": n * 9 // 10} for s, n in zip(names, tested, strict=True)}
    month = {"start": "2026-12-13T00:00:00.000000000Z", "end": DAY1}
    cut = {"scores": part(1100, 1100, 1099), "items_registered": 1100, "probes_sent": 3300}
    add("R-10.8", "One suite one item short of its registered count: no verdict", "floor_verdict", probe(closed_by="time", window=month, **cut), "insufficient")
    add("R-10.2", "One suite scored one item more than registered", "reconcile",
        bundle((rec, receipt), probes=[probe(scores=part(1100, 1100, 1101), items_registered=1100, probes_sent=3301)]), IGNORED, "R-9.23")
    add("R-10.1", "A result from a window stopped early is not used", "reconcile", bundle((rec, receipt), probes=[probe(**cut)]), IGNORED)
    add("R-10.1", "nor can it say that the time was up", "reconcile", bundle((rec, receipt), probes=[probe(closed_by="time", **cut)]), IGNORED)
    add("R-10.1", "After 31 days it is accepted, and says nothing", "reconcile", bundle((rec, receipt), probes=[probe(closed_by="time", window=month, **cut)]),
        {"counts": {"governing": 100}, "assurance_supported": ["A0"], "codes": ["ASSURANCE_NOT_SUPPORTED", "PROBE_WINDOW_UNFINISHED"]})
    ended = probe(closed_by="deployment_ended", window={"start": DAY0, "end": NOON}, **cut)
    add("R-10.1", "A window cut short for a Deployment that did not end gives no verdict, and says so", "reconcile", bundle((rec, receipt), probes=[ended]), {"counts": {"governing": 100}, "assurance_supported": ["A0"], "codes": ["ASSURANCE_NOT_SUPPORTED", "PROBE_WINDOW_UNFINISHED"]})
    gone = change_notice(effective_at=NOON, issued_at="2027-01-11T00:00:00.000000000Z")
    add("R-10.1", "With a notice for that moment it is accepted, and fails no token", "reconcile", bundle((rec, receipt), probes=[ended], material_changes=[gone]),
        {"counts": {"governing": 100}})
    add("R-10.1", "and with a registry entry that ended then", "reconcile",
        bundle((rec, receipt), probes=[ended], registry=[registry(qualified_until=NOON)]), {"counts": {"governing": 100}})
    b = bundle((rec, receipt))
    b["terms"]["spec_version"] = "1.7.0"
    add("R-9.23", "Terms of another version than the label", "reconcile", b, refuse("another version"))
    add("R-9.25", "A failed result of another version is left out", "reconcile", bundle((rec, receipt), probes=[probe(), probe((597, 500, 900), spec_version="1.7.0")]),
        {"counts": {"governing": 100}, "assurance_supported": ["A0", "A1"]})
    long = registry(qualified_until="2028-01-06T00:00:00.000000001Z")
    add("R-9.23", "A registry entry of 366 days and a nanosecond", "reconcile", bundle((rec, receipt), registry=[long]), refuse("366 days"))
    add("R-9.23", "One of 366 days", "reconcile", bundle((rec, receipt), registry=[registry(qualified_until="2028-01-06T00:00:00.000000000Z")]), {"counts": {"governing": 100}})


def round13() -> None:
    """Gaps that the thirteenth review found."""
    late, receipt = request("r1", [(1101, 100)])
    usual = {k: v for k, v in receipt.items() if k not in ("signature", "request_id")}
    wrong = sign({**usual, "request_id": "r2"}, KEYS["seller-a"])
    b = bundle((late, receipt))
    b["seller_log"].append(wrong)
    add("R-9.1", "A signed countersignature in the Seller's log is a bad record, and the rest settles", "reconcile", b,
        {"refund": "0.005400", "codes": ["SELLER_RECORD_INVALID"]}, "R-1.3")
    other = resign(request("r2", GOOD)[0])
    b = bundle((late, receipt))
    b["buyer_log"].append(sign({**{k: v for k, v in other.items() if k != "signature"}, "issued_at": NOON}, KEYS["buyer-b"]))
    add("R-9.1", "A signed token record in the Buyer's log is a bad countersignature, and the rest settles", "reconcile", b,
        {"refund": "0.005400", "codes": ["COUNTERSIGNATURE_INVALID"]}, "R-1.3")
    rec, receipt = request("r1", GOOD)
    for title, line in (("An empty object", {}), ("A version that is none", {**probe(), "spec_version": "banana"}), ("A result without a version", {k: v for k, v in probe().items() if k != "spec_version"}),
                        ("A label signed by the Meter", sign({k: v for k, v in label().items() if k != "signature"}, KEYS["meter-m"]))):
        add("R-9.25", f"{title} in the probe log is ignored and reported", "reconcile", {**bundle((rec, receipt)), "probe_log": [probe(), line]}, BESIDE, "R-9.20")
    early = "2027-01-11T00:00:00.000000000Z"
    notice = change_notice(effective_at=NOON, issued_at=early)
    evening = "2027-01-12T18:00:00.000000000Z"
    after, paper = request("r2", GOOD, base=evening)
    back = registry(qualified_from=NOON)
    ran_on = {"material_changes": [notice], "registry": [registry(), back]}
    add("R-10.1", "A passing window that ran past a Material Change supports nothing after it", "reconcile", bundle((rec, receipt), (after, paper), probes=[probe()], **ran_on),
        {"assurance_supported": ["A0"], "counts": {"governing": 200}})
    later = registry(qualified_from="2027-01-12T12:00:00.000000001Z")
    add("R-10.1", "A failing one fails all it covers", "reconcile", bundle((rec, receipt), (after, paper), probes=[probe((597, 500, 900))],
        material_changes=[notice], registry=[registry(), later]), {"outcomes": {"BELOW_GRADE_FLOOR": 200, "SERVED": 0}})
    add("R-10.1", "The same at the end of the last registry entry", "reconcile", bundle((rec, receipt), registry=[registry(qualified_until=NOON)]),
        {"assurance_supported": ["A0", "A1"], "counts": {"governing": 100}})
    cut = {"scores": {s: {"tested": 1099, "passed": 0, "reference_passed": 900} for s in ("mmlu_pro", "gpqa_diamond", "ifeval")}, "items_registered": 1100,
           "probes_sent": 3300, "closed_by": "deployment_ended", "window": {"start": DAY0, "end": NOON}}
    add("R-10.1", "A window cut short as one of two overlapping entries ends", "reconcile",
        bundle((rec, receipt), probes=[probe(**cut)], registry=[registry(), registry(qualified_until=NOON)]), {"counts": {"governing": 100}, "assurance_supported": ["A0"], "codes": ["ASSURANCE_NOT_SUPPORTED", "PROBE_WINDOW_UNFINISHED"]})
    add("R-10.1", "A late notice, and a window cut short", "reconcile",
        bundle((rec, receipt), probes=[probe(**cut)], material_changes=[change_notice(effective_at=NOON, issued_at=NOON)]), {"counts": {"governing": 100}, "assurance_supported": ["A0"], "codes": ["ASSURANCE_NOT_SUPPORTED", "MATERIAL_CHANGE_LATE", "PROBE_WINDOW_UNFINISHED"]})
    add("R-10.1", "A window that ended with its Deployment is reported as unfinished", "reconcile", bundle((rec, receipt), probes=[probe(**cut)], material_changes=[notice]),
        {"counts": {"governing": 100}, "codes": ["ASSURANCE_NOT_SUPPORTED", "PROBE_WINDOW_UNFINISHED"]})
    add("R-9.23", "A notice of another version ends the entry all the same", "reconcile", bundle((rec, receipt), material_changes=[change_notice(spec_version="1.9.0", effective_at=T)]),
        {"counts": {"governing": 0}, "outcomes": {"UNQUALIFIED_DEPLOYMENT": 100}}, "R-6.4")
    add("R-9.23", "A notice dated after the settlement is ignored and reported", "reconcile",
        bundle((rec, receipt), material_changes=[change_notice(issued_at="2027-01-15T00:00:00.000000001Z", effective_at=T)]),
        {"counts": {"governing": 100}, "codes": ["MATERIAL_CHANGE_UNUSABLE"]}, "R-6.4")
    for name, docs in (("declaration", {"declaration": resign(declaration(), spec_version="1.9.0")}),
                       ("task result", {"declaration": declaration(), "task_results": resign(task_results(r1=True), spec_version="1.9.0")})):
        add("R-11.3", f"A {name} of another version is refused", "cuw", {"bundle": bundle((rec, receipt)), **docs}, refuse("another version"))
    add("R-12.1", "A figure of another version is not compared", "compare", {"a": fig("30.000000"), "b": {**fig("20.000000"), "spec_version": "1.9.0"}}, refuse("follows version"))
    for right, n, want in ((1900, 2000, "pass"), (1899, 2000, "insufficient"), (1999, 1999, "insufficient")):
        add("R-10.16", f"The classifier finds marked probes {right} times in {n}", "floor_verdict", probe(blind_control={"correct": right, "samples": n}), want)
    add("R-10.16", "A control right more often than it was asked", "reconcile", bundle((rec, receipt), probes=[probe(blind_control={"correct": 2001, "samples": 2000})]), IGNORED)
    add("R-10.6", "Three reference runs are too few", "validate", probe(reference_runs=3), refuse("reference_runs"))
    blank = {s: {"tested": 1000, "passed": n, "reference_passed": None} for s, n in (("mmlu_pro", 640), ("gpqa_diamond", 460), ("ifeval", 800))}
    add("R-10.6", "Closed weights: the threshold alone", "floor_verdict", probe(scores=blank), "pass")
    add("R-9.25", "Open weights without a reference score", "reconcile", bundle((rec, receipt), probes=[probe(scores=blank)]), IGNORED)
    add("R-10.6", "Closed weights reach A1 on the threshold", "reconcile", bundle((rec, receipt), lab=label(open_weights=False), registry=[registry(open_weights=False)], probes=[probe(scores=blank)]), {"assurance_supported": ["A0", "A1"]})


def round14() -> None:
    """Gaps that the fourteenth review found."""
    rec, receipt = request("r1", GOOD)
    jan = "2027-01-{:02d}T00:00:00.000000000Z".format
    failed = probe((597, 500, 900), window={"start": jan(6), "end": jan(11)})
    renewed = [registry(), registry(qualified_from=jan(8))]
    lost = {"counts": {"governing": 0}, "refund": "0.005400"}
    add("R-6.11", "A failed window suspends an entry that began inside it", "reconcile", bundle((rec, receipt), probes=[probe(), failed], registry=renewed), lost, "R-10.1")
    add("R-6.11", "A notice set back to before that entry changes nothing", "reconcile",
        bundle((rec, receipt), probes=[probe(), failed], registry=renewed, material_changes=[change_notice(issued_at=jan(14), effective_at=jan(7))]), lost, "R-10.1")
    gap = [registry(qualified_until=jan(8)), registry(qualified_from="2027-01-08T00:00:00.000000001Z")]
    add("R-6.11", "Nor does a gap of a nanosecond between two entries", "reconcile", bundle((rec, receipt), probes=[probe(), failed], registry=gap), lost, "R-10.1")
    full = {"scores": {s: {"tested": 1100, "passed": 1000, "reference_passed": 1000} for s in ("mmlu_pro", "gpqa_diamond", "ifeval")}, "items_registered": 1100, "probes_sent": 3300}
    month = {"start": "2026-12-13T00:00:00.000000000Z", "end": DAY1}
    add("R-10.1", "A window with every item scored did not end for lack of time", "reconcile", bundle((rec, receipt), probes=[probe(closed_by="time", window=month, **full)]), IGNORED, "R-9.23")
    cut = {**full, "scores": {k: {**v, "tested": 1099} for k, v in full["scores"].items()}, "closed_by": "deployment_ended", "window": {"start": DAY0, "end": NOON}}
    add("R-10.1", "A window of another Grade that ended with its entry there does not stop this one", "reconcile", bundle((rec, receipt), probes=[probe(), probe(grade="G3", **cut)]),
        {"counts": {"governing": 100}, "assurance_supported": ["A0", "A1"]}, "R-9.23")
    add("R-10.1", "An entry in another Grade does not keep the Deployment alive in this one", "reconcile",
        bundle((rec, receipt), probes=[probe(**cut)], registry=[registry(qualified_until=NOON), registry(grade="G1")]), {"counts": {"governing": 100}})
    add("R-2.2", "A label that calls open weights closed is not qualified", "reconcile", bundle((rec, receipt), lab=label(open_weights=False)),
        {"outcomes": {"UNQUALIFIED_DEPLOYMENT": 100}}, "R-6.6")
    some = probe()["scores"]
    some = {**some, "ifeval": {**some["ifeval"], "reference_passed": None}}
    add("R-9.25", "A reference score on two suites of three", "reconcile", bundle((rec, receipt), probes=[probe(scores=some)]), IGNORED)
    for right, good in ((0, False), (943, False), (944, True), (1000, True)):  # lower bounds: 943 gives 0.449698 and 944 gives 0.450196
        add("R-10.4", f"A classifier right {right} times in 2,000", "blind_test", {"correct": right, "samples": 2000}, {"indistinguishable": good})
    for version, out in (("1.0.00", BESIDE), ("1.9.0", {"counts": {"governing": 100}, "codes": ["PROBE_RESULT_LEFT_OUT"]})):
        add("R-9.20", f"A failing probe result of version {version}", "reconcile", bundle((rec, receipt), probes=[probe(), probe((597, 500, 900), spec_version=version)]), out)
    close = "2027-01-13T01:00:01.000000000Z"
    add("R-9.21", "Settled the moment the period closed", "reconcile", bundle((rec, receipt), settled_at=close, issued_at=close, probes=[probe(issued_at=DAY1)]), {"counts": {"governing": 100}})


def round15() -> None:
    """Readings on which the clean-room implementation and this one differed."""
    rec, _ = request("r1", GOOD)
    slow = {"timing_bias_ns": 1000 * MS, "window": {"start": DAY0, "end": DAY1}}
    add("R-10.16", "A set whose classifier fails the control is not sound, and its bias is not applied", "reconcile",
        bundle((rec, None), probes=[probe(blind_control={"correct": 0, "samples": 1}, **slow)]), {"counts": {"governing": 100}, "codes": ["ASSURANCE_NOT_SUPPORTED", "NO_PROBE_EVIDENCE"]})
    add("R-10.16", "With a good control it is", "reconcile", bundle((rec, None), probes=[probe(**slow)]), {"counts": {"meter": 0}})
    trio = [request(f"r{h:02d}", GOOD, base=f"2027-01-12T{h:02d}:00:00.000000000Z") for h in (8, 11, 14)]
    split = [registry(qualified_until="2027-01-12T10:00:00.000000000Z"), registry(qualified_from="2027-01-12T13:00:00.000000000Z")]
    add("R-10.1", "A gap between two entries ends the Deployment: a passing window stops there", "reconcile", bundle(*trio, registry=split),
        {"counts": {"governing": 200}, "assurance_supported": ["A0"]})
    add("R-10.1", "An entry that ended before the window opened does not shorten it", "reconcile",
        bundle(*trio, registry=[registry(qualified_until=DAY0), registry(qualified_from="2027-01-12T00:00:00.000000001Z")]),
        {"counts": {"governing": 300}, "assurance_supported": ["A0", "A1"]})


def round16() -> None:
    """Gaps that the ninth grader found. No Meter's fault and no Seller's notice may stop a settlement."""
    late, paper = request("r1", [(1101, 100)])
    none = {k: {"tested": n, "passed": 0, "reference_passed": 0} for k, n in (("mmlu_pro", 5), ("gpqa_diamond", 0), ("ifeval", 5))}
    gone = change_notice(effective_at="2027-01-12T07:00:00.000000000Z", issued_at="2027-01-11T23:00:00.000000000Z")
    first = {"start": DAY0, "end": "2027-01-12T07:00:00.000000000Z"}
    owed_back = {"refund": "0.005400"}
    add("R-10.1", "A change minutes after a window opened: a suite with no item scored, and the refund still flows", "reconcile",
        bundle((late, paper), probes=[probe(scores=none, probes_sent=10, closed_by="deployment_ended", window=first)], material_changes=[gone]),
        {**owed_back, "codes": ["ASSURANCE_NOT_SUPPORTED", "NO_PROBE_EVIDENCE", "PROBE_WINDOW_UNFINISHED"]}, "R-9.23")
    empty = {k: {"tested": 0, "passed": 0, "reference_passed": 0} for k in none}
    add("R-10.1", "A window that closed before any request came", "reconcile",
        bundle((late, paper), probes=[probe(), probe(scores=empty, probes_sent=0, requests_observed=0, delivery=delivered(0, 0), closed_by="deployment_ended", window=first)], material_changes=[gone]),
        owed_back, "R-9.23")

    def deep(levels: int) -> Any:
        return [] if levels == 1 else [deep(levels - 1)]
    for levels in (62, 63):
        add("R-9.23", f"A notice with a member {levels} levels deep", "reconcile", bundle((late, paper), material_changes=[change_notice(effective_at=DAY1, extra=deep(levels))]), owed_back, "R-6.4")
    for title, odd in (("with an integer above 2^53 - 1", {**gone, "extra": 2**53}), ("that is no object", [1])):
        add("R-9.23", f"A line of the notice log {title} is left out", "reconcile", bundle((late, paper), material_changes=[odd]), {**owed_back, "codes": []}, "R-6.4")
    rec, receipt = request("r1", GOOD)
    shut = {"open_weights": False}
    strong = {k: {"tested": 1000, "passed": n, "reference_passed": 950} for k, n in (("mmlu_pro", 700), ("gpqa_diamond", 500), ("ifeval", 900))}
    add("R-10.6", "A reference score given for closed weights is not used", "reconcile",
        bundle((rec, receipt), lab=label(**shut), registry=[registry(**shut)], probes=[probe(scores=strong)]), {"counts": {"governing": 100}, "assurance_supported": ["A0", "A1"]})
    other = {**DEP, "precision": "fp4"}
    sister = {"deployment": other, "deployment_id": deployment_id(other)}
    weak = {k: {"tested": 1000, "passed": n, "reference_passed": r} for k, n, r in (("mmlu_pro", 640, 900), ("gpqa_diamond", 460, 900), ("ifeval", 800, 900))}
    hidden = {k: {**v, "reference_passed": None} for k, v in weak.items()}
    early = {"deployment_id": sister["deployment_id"], "window": {"start": DAY0, "end": "2027-01-12T05:00:00.000000000Z"}}
    both = [registry(), registry(**sister)]
    add("R-6.6", "A sister Deployment on open weights that fails its reference suspends the Seller", "reconcile", bundle((rec, receipt), registry=both, probes=[probe(), probe(scores=weak, **early)]),
        {"counts": {"governing": 0}})
    add("R-6.6", "The same result with its reference left out is reported", "reconcile", bundle((rec, receipt), registry=both, probes=[probe(), probe(scores=hidden, **early)]), BESIDE)
    for to, served in (("2027-01-12T00:00:00.000000000Z", 0), ("2027-01-06T00:00:00.000000000Z", 0), (None, 0)):
        ban = {"from": "2027-01-05T00:00:00.000000000Z", "to": to, "reason": "gaming"}
        add("R-6.11", f"A suspension for gaming published to end at {to} lasts its 12 months", "reconcile", bundle((rec, receipt), registry=[registry(suspensions=[ban])]), {"counts": {"governing": served}}, "R-10.10")
    spent = {"from": "2026-01-12T06:00:00.000000000Z", "to": "2026-02-01T00:00:00.000000000Z", "reason": "gaming"}
    add("R-6.11", "Twelve months to the nanosecond after it began, it is over", "reconcile", bundle((rec, receipt), registry=[registry(suspensions=[spent])]), {"counts": {"governing": 100}}, "R-10.10")
    add("R-6.11", "A gaming suspension published without an end lasts 12 months too", "reconcile", bundle((rec, receipt), registry=[registry(suspensions=[{**spent, "to": None}])]),
        {"counts": {"governing": 100}}, "R-10.10")
    add("R-6.11", "A bond suspension without an end still runs a year later", "reconcile", bundle((rec, receipt), registry=[registry(suspensions=[{**spent, "to": None, "reason": "bond"}])]),
        {"counts": {"governing": 0}})
    add("R-6.11", "A nanosecond before, it is not", "reconcile",
        bundle((rec, receipt), registry=[registry(suspensions=[{**spent, "from": "2026-01-12T06:00:00.000000001Z"}])]), {"counts": {"governing": 0}}, "R-10.10")


def round17() -> None:
    """Gaps that the tenth grader found."""
    jan = "2027-01-{:02d}T00:00:00.000000000Z".format
    rec, receipt = request("r1", GOOD)
    shut = label(open_weights=False)
    closed = registry(open_weights=False)
    later = registry(qualified_from=jan(14))
    blind = {k: {"tested": 1000, "passed": n, "reference_passed": None} for k, n in (("mmlu_pro", 500), ("gpqa_diamond", 400), ("ifeval", 700))}
    fine = {k: {"tested": 1000, "passed": n, "reference_passed": None} for k, n in (("mmlu_pro", 700), ("gpqa_diamond", 500), ("ifeval", 900))}
    for title, scores, out in (("does not undo a fail", blind, {"counts": {"governing": 0}, "codes": ["ASSURANCE_NOT_SUPPORTED"]}),
                               ("does not undo a pass", fine, {"counts": {"governing": 100}, "codes": []})):
        add("R-10.6", f"Weights opened after the window {title}", "reconcile", bundle((rec, receipt), lab=shut, registry=[closed, later], probes=[probe(scores=scores)]), out, "R-9.23")
    strong = {**fine, "mmlu_pro": {"tested": 1000, "passed": 700, "reference_passed": 950}, "gpqa_diamond": {"tested": 1000, "passed": 500, "reference_passed": 500},
              "ifeval": {"tested": 1000, "passed": 900, "reference_passed": 900}}
    add("R-10.6", "No entry in force as the window opened: the reference counts if given", "reconcile",
        bundle((rec, receipt), lab=shut, registry=[registry(open_weights=False, qualified_from="2027-01-12T01:00:00.000000000Z")], probes=[probe(scores=strong)]), {"counts": {"governing": 0}})
    slow = request("r1", [(900, 1), (940, 99)])
    renewal = [registry(), registry(qualified_from="2027-01-12T03:00:00.000000000Z")]
    biased = probe(timing_bias_ns=600 * MS)
    for title, notices in (("", []), (", and a notice set back to before a renewal hides none of it", [change_notice(issued_at=jan(14), effective_at="2027-01-12T02:59:00.000000000Z")])):
        add("R-10.1", f"Probes show a 600 ms bias{title}", "reconcile", bundle(slow, registry=renewal, probes=[biased], material_changes=notices), {"counts": {"governing": 0}, "refund": "0.005400"}, "R-6.4")
    owed = {"counts": {"governing": 100}, "codes": ["KEY_UNUSABLE"]}
    keys = key_list()
    extra = key_entry("stranger", "seller")
    for title, bad in (("valid for two years", {**extra, "not_after": "2029-01-01T00:00:00.000000000Z"}), ("of an unknown role", {**extra, "role": "king"}),
                       ("with the ID of another key", {**extra, "key_id": "0" * 16}), ("that is an empty object", {}), ("that is a number", 7), ("that has no canonical form", {**extra, "x": 2**53})):
        add("R-9.24", f"A stranger's key {title} stops nothing", "reconcile", {**bundle((rec, receipt)), "keys": {**keys, "keys": [*keys["keys"], bad]}}, owed, "R-20.2")
    add("R-9.24", "The same key listed twice alike counts once", "reconcile", {**bundle((rec, receipt)), "keys": {**keys, "keys": [*keys["keys"], keys["keys"][1]]}}, {"counts": {"governing": 100}, "codes": []})
    seller, buyer, *rest = keys["keys"]
    after = jan(14)
    stands = {"counts": {"governing": 100}, "refund": "0.000000", "codes": ["KEY_UNUSABLE"]}
    for title, mine in (("revoked after the traffic with one date", [{**buyer, "revoked_at": after}]), ("with a loss dated after its publication", [{**buyer, "revoked_at": after, "invalid_from": jan(15)}]),
                        ("with a proof and no revocation", [{**buyer, "proof": "https://example.org/p"}]), ("with a loss and no revocation", [{**buyer, "invalid_from": jan(1)}]),
                        ("stretched to two years", [{**buyer, "not_after": "2029-01-01T00:00:00.000000000Z"}]),
                        ("listed again with an earlier end", [buyer, {**buyer, "not_after": jan(10)}]), ("listed again for two years", [buyer, {**buyer, "not_after": "2029-01-01T00:00:00.000000000Z"}])):
        add("R-9.24", f"A Buyer cannot void its bill by its own key entry {title}", "reconcile", {**bundle((rec, receipt)), "keys": {**keys, "keys": [seller, *mine, *rest]}}, stands, "R-20.3")
    add("R-9.24", "A revocation with one date still voids what came after it", "reconcile", {**bundle((rec, receipt)), "keys": {**keys, "keys": [seller, {**buyer, "revoked_at": DAY0}, *rest]}},
        {"counts": {"governing": 0}}, "R-20.3")
    b = bundle((rec, receipt))
    b["keys"]["spec_version"] = "1.0.1"
    add("R-9.24", "A key list of a later version serves an older contract", "reconcile", b, {"counts": {"governing": 100}, "codes": []}, "R-22.3")
    b = bundle((rec, receipt))
    b["keys"]["issued_at"] = "2027-01-15T00:00:00.000000001Z"
    add("R-9.23", "A key list from after the settlement", "reconcile", b, refuse("after the settlement"), "R-9.20")
    add("R-9.23", "A registry entry of another Seller", "reconcile", bundle((rec, receipt), registry=[registry(), registry(seller_id="seller-z")]), refuse("another Seller"), "R-2.2")
    odd = {"from": jan(8), "to": jan(8), "reason": "bond"}
    add("R-9.23", "A suspension that ends as it begins", "reconcile", bundle((rec, receipt), registry=[registry(suspensions=[odd])]), refuse("no later than it begins"))
    # 20,000 tokens at 200 ms take 4,000 s. Settled after one hour the record is not there yet, and a second settlement has it.
    lim = {"ttft_base_ns": 1000 * MS, "ttft_per_input_token_ns": 100_000, "tpot_ns": 200 * MS}
    stream = request("r1", [(500, 1), *((500 + 200_000 * i, 1000) for i in range(20))], base="2027-01-12T23:59:50.000000000Z", claimed=20_001)
    again = "2027-01-13T03:00:00.000000000Z"
    add("R-9.21", "A stream that outlasts the hour is made good when the period is settled again", "reconcile",
        bundle(stream, lab=label(limits=lim), settled_at=again, issued_at=again, probes=[probe(issued_at=DAY1)]), {"counts": {"seller": 20_001, "governing": 20_001}})


def round18() -> None:
    """Gaps that the eleventh grader found."""
    jan = "2027-01-{:02d}T00:00:00.000000000Z".format
    rec, receipt = request("r1", GOOD)
    lost = resign(rec, received_at="garbage")
    add("R-9.2", "A record with no readable arrival belongs to the day it was signed", "reconcile", bundle((lost, None)), {"refund": "0.005400", "codes": ["SELLER_RECORD_INVALID"]}, "R-9.1")
    close = "2027-01-15T00:00:00.000000000Z"
    add("R-9.2", "and is not refunded again the next day", "reconcile", bundle((lost, None), period={"start": DAY1, "end": jan(14)}, settled_at=close, issued_at=close),
        {"charged": "0.000000", "refund": "0.000000", "codes": []}, "R-9.1")
    nowhere = {**lost, "issued_at": "garbage"}
    add("R-9.2", "A record with no readable time at all is left out and reported", "reconcile", bundle((nowhere, None)), {"refund": "0.000000", "codes": ["LINE_UNPLACED"]}, "R-9.1")
    add("R-9.2", "What the invoice charged for it comes back", "reconcile", bundle((nowhere, None), amount_charged="0.005400"), {"refund": "0.005400", "codes": ["LINE_UNPLACED"]}, "R-9.11")
    # Open until January 10, closed after. A reference score given for closed weights is not used.
    shut = label(open_weights=False)
    weak = {k: {"tested": 1000, "passed": n, "reference_passed": r} for k, n, r in (("mmlu_pro", 700, 800), ("gpqa_diamond", 500, 500), ("ifeval", 900, 900))}
    notice = change_notice(issued_at=jan(9), effective_at=jan(10))
    for title, first, served in (("An open entry that ended says nothing about a later window", registry(qualified_until=jan(10)), 100), ("An open entry still published is in force, whatever a notice says", registry(), 0)):
        add("R-10.7", title, "reconcile", bundle((rec, receipt), lab=shut, registry=[first, registry(open_weights=False, qualified_from=jan(10))], probes=[probe(scores=weak)], material_changes=[notice]),
            {"counts": {"governing": served}}, "R-6.4")
    add("R-6.4", "A notice issued exactly at the settlement is used", "reconcile", bundle((rec, receipt), material_changes=[change_notice(issued_at=SETTLED, effective_at=T)]),
        {"counts": {"governing": 0}})
    month = {"start": "2026-12-12T00:00:00.000000000Z", "end": DAY0}
    cut = {"scores": {s: {"tested": 1099, "passed": 1000, "reference_passed": 1000} for s in ("mmlu_pro", "gpqa_diamond", "ifeval")}, "items_registered": 1100, "probes_sent": 3300,
           "closed_by": "time", "window": month}
    add("R-10.1", "An unfinished window that only touches the period is not reported", "reconcile", bundle((rec, receipt), probes=[probe(), probe(**cut)]), {"counts": {"governing": 100}, "codes": []})
    add("R-9.23", "A registry entry of no length", "reconcile", bundle((rec, receipt), registry=[registry(), registry(qualified_until="2027-01-05T00:00:00.000000000Z", qualified_from="2027-01-05T00:00:00.000000000Z")]), refuse("no time"))
    add("R-9.4", "A record that claims nothing, where the Buyer signs for five tokens", "reconcile",
        bundle(request("r1", [], claimed=0, got=[(540, 5)])), {"counts": {"seller": 0, "buyer": 5, "governing": 5}, "net_charge": "0.003500", "refund": "0.000000", "codes": ["TOKENS_NOT_LOGGED"]}, "R-9.5")
    for title, n, codes in (("Exactly 1,000,000 tokens in a countersignature are accepted", 10**6, ["TOKENS_NOT_LOGGED"]), ("One more is refused", 10**6 + 1, ["COUNTERSIGNATURE_INVALID"])):
        add("R-9.1", title, "reconcile", bundle(request("r1", GOOD, got=[(540, n)])), {"codes": codes})
    short = request("r1", [(500, 1), (540, 1999)], got=[(540, 1), (580, 1998)])
    for title, past, codes in (("Ten periods that each differ by exactly 1 token are one-sided", [1] * 9, ["ONE_SIDED_DIFFERENCES"]), ("One of the ten without a difference", [1] * 8 + [0], [])):
        add("R-9.15", title, "reconcile", bundle(short, prior_periods=[{"difference": d, "seller_count": 10**6} for d in past], probes=[probe(delivery=loss(1))]), {"codes": codes})


def round19() -> None:
    """Gaps that the recheck of round 18 found."""
    jan = "2027-01-{:02d}T00:00:00.000000000Z".format
    rec, receipt = request("r1", GOOD)
    keys = key_list()
    seller, buyer, *rest = keys["keys"]

    def listed(*mine: Any, **top: Any) -> dict[str, Any]:
        return {**bundle((rec, receipt)), "keys": {**keys, "keys": [seller, *mine, *rest], **top}}

    fault = {"counts": {"governing": 100}, "refund": "0.000000", "codes": ["KEY_UNUSABLE"]}
    for title, odd in (("a list", []), ("an object", {}), ("a number", 7)):
        add("R-9.24", f"An entry whose key_id is {title} stops nothing", "reconcile", listed(buyer, {**buyer, "key_id": odd}), fault)
    for title, mine in (("an unreadable revocation", {**buyer, "revoked_at": "soon"}), ("no end", {k: v for k, v in buyer.items() if k != "not_after"}), ("an unreadable end", {**buyer, "not_after": 7}),
                        ("an end before its start", {**buyer, "not_after": jan(1)}), ("a proof that is a number", {**buyer, "revoked_at": jan(14), "invalid_from": jan(1), "proof": 7})):
        add("R-9.24", f"A Buyer cannot void its bill by an entry with {title}", "reconcile", listed(mine), fault, "R-20.3")
    def deep(n: int) -> Any:
        return [deep(n - 1)] if n else 1

    for levels in (61, 62, 63, 64, 70):
        add("R-9.24", f"An entry of {levels + 1} levels stops nothing", "reconcile", listed(buyer, {"x": deep(levels)}), fault, "R-8.1")
    missing = resign(rec, received_at="garbage", issued_at="garbage")
    add("R-9.2", "A countersigned request whose only record belongs to no period", "reconcile", bundle((missing, receipt)), {"refund": "0.000000", "requests": [], "codes": ["LINE_UNPLACED"]}, "R-8.3")
    add("R-8.1", "An integer of 5,000 digits can be read, and has no canonical form", "canonicalize", {"json": "[" + "9" * 5000 + "]"}, refuse("2^53"))
    for title, odd in (("no end", {"not_before": "9999-06-01T00:00:00.000000000Z", "not_after": None}), ("an end before it", {"not_before": "9999-12-31T23:59:59.999999999Z", "not_after": jan(1)})):
        add("R-9.24", f"An entry that begins in the year 9999 with {title} stops nothing", "reconcile", listed(buyer, {**buyer, "key_id": "ed25519:" + "0" * 64, **odd}), fault)
    add("R-9.24", "Two entries that differ only in a member no schema names are copies", "reconcile", listed(buyer, {**buyer, "region": "x"}), {"counts": {"governing": 100}, "codes": []})
    last = "9999-12-31T23:59:59.999999999Z"
    add("R-9.24", "An entry that begins at the last moment there is has no time left, and the next one holds", "reconcile", listed({**buyer, "not_before": last}, buyer), fault)
    add("R-9.24", "A revocation in the year 0000 cannot be read", "reconcile", listed({**buyer, "revoked_at": "0000-06-01T00:00:00.000000000Z"}), fault, "R-3.6")
    gone = {"revoked_at": jan(14), "invalid_from": "0001-01-01T00:00:00.000000000Z"}
    add("R-9.24", "A loss stated for the year 1 and not proved changes nothing", "reconcile", listed({**buyer, **gone}), {"counts": {"governing": 100}, "refund": "0.000000", "codes": []}, "R-20.3")
    add("R-9.24", "An ordinary revocation, lost and published at one moment, is no fault", "reconcile", listed({**buyer, "revoked_at": jan(14), "invalid_from": jan(14)}), {"counts": {"governing": 100}, "codes": []}, "R-20.3")
    add("R-9.23", "A member of the list itself without a canonical form stops the settlement", "reconcile", listed(buyer, note=2**53), refuse("2^53"), "R-8.1")
    far = [{"from": "9999-06-01T00:00:00.000000000Z", "to": None, "reason": "gaming"}]
    add("R-6.11", "A suspension that begins in the year 9999", "reconcile", bundle((rec, receipt), registry=[registry(suspensions=far)]), {"counts": {"governing": 100}})
    add("R-9.24", "A revocation in a second entry is ignored", "reconcile", listed(buyer, {**buyer, "revoked_at": jan(6), "invalid_from": jan(6)}), fault, "R-20.3")
    add("R-9.24", "An owner that is no name makes an entry useless", "reconcile", listed({**buyer, "owner": 7}), {"counts": {"governing": 0}, "refund": "0.005400"})
    add("R-9.24", "A later minor version may add members to the list and its entries", "reconcile", {**bundle((rec, receipt)), "keys": {**keys, "spec_version": "1.1.0", "note": "x", "keys": [{**k, "region": "x"} for k in keys["keys"]]}},
        {"counts": {"governing": 100}, "codes": []}, "R-22.3")
    add("R-9.23", "A key list issued exactly at the settlement is used", "reconcile", listed(buyer, issued_at=SETTLED), {"counts": {"governing": 100}, "codes": []})
    # A notice written after the failed window, and dated back before it, changes nothing about that window.
    shut = label(open_weights=False)
    weak = {k: {"tested": 1000, "passed": n, "reference_passed": r} for k, n, r in (("mmlu_pro", 700, 800), ("gpqa_diamond", 500, 500), ("ifeval", 900, 900))}
    both = [registry(), registry(open_weights=False, qualified_from=jan(8))]
    for title, issued in (("after the failure", SETTLED), ("with both its dates set back", jan(6))):
        add("R-10.7", f"A notice written {title} does not undo the failed window", "reconcile",
            bundle((rec, receipt), lab=shut, registry=both, probes=[probe(scores=weak)], material_changes=[change_notice(issued_at=issued, effective_at=jan(7))]), {"counts": {"governing": 0}}, "R-6.4")
    for title, first, served in (("as the window opens is in force", registry(qualified_from=DAY0), 0), ("a nanosecond later is not", registry(qualified_from="2027-01-12T00:00:00.000000001Z"), 100)):
        add("R-10.7", f"An open entry that begins {title}", "reconcile",
            bundle((rec, receipt), lab=shut, registry=[first, registry(open_weights=False)], probes=[probe(scores=weak)]), {"counts": {"governing": served}})
    sister = {**DEP, "precision": "fp4"}
    sid = deployment_id(sister)
    blank = {k: {"tested": 1000, "passed": n, "reference_passed": None} for k, n in (("mmlu_pro", 500), ("gpqa_diamond", 300), ("ifeval", 500))}
    failed = probe(deployment_id=sid, scores=blank, window={"start": jan(8), "end": jan(9)})
    for title, until, served in (("whose entry had ended suspends the Seller without a reference score", jan(7), 0), ("listed as open needs one", jan(20), 100)):
        add("R-10.7", f"A failed window of a sister Deployment {title}", "reconcile", bundle((rec, receipt), registry=[registry(), registry(deployment=sister, deployment_id=sid, qualified_until=until)], probes=[probe(), failed]),
            {"counts": {"governing": served}}, "R-6.11")
    edge = request("r1", GOOD, base=DAY1)
    add("R-9.2", "A request that arrives exactly at the period's end is not in it", "reconcile", bundle(edge), {"charged": "0.000000", "refund": "0.000000", "requests": [], "codes": []})
    close = "2027-01-15T00:00:00.000000000Z"
    add("R-9.2", "It is in the next one, with its countersignature", "reconcile", bundle(edge, period={"start": DAY1, "end": jan(14)}, settled_at=close, issued_at=close, probes=[]), {"charged": "0.005400", "counts": {"buyer": 100}})
    gain = request("r1", [(500, 1), (540, 1998)], got=[(540, 1), (580, 1999)])
    for title, past, codes in (("Ten periods that each lean to the Buyer by 1 token", [-1] * 9, ["ONE_SIDED_DIFFERENCES", "TOKENS_NOT_LOGGED"]), ("The same with one level period", [-1] * 8 + [0], ["TOKENS_NOT_LOGGED"])):
        add("R-9.15", title, "reconcile", bundle(gain, prior_periods=[{"difference": d, "seller_count": 10**6} for d in past]), {"codes": codes})
    lost = resign(rec, received_at="garbage", issued_at="garbage")
    add("R-9.2", "A record that belongs to no period still conflicts with another of its request", "reconcile", {**bundle((rec, receipt)), "seller_log": [rec, lost]},
        {"refund": "0.005400", "codes": ["LINE_UNPLACED", "CONFLICTING_SELLER_RECORDS"]}, "R-9.1")


def round20() -> None:
    """R-9.22: one period settled twice."""
    day = "2027-01-{:02d}T00:00:00.000000000Z".format
    one, two = request("r1", GOOD), request("r2", GOOD)
    first = bundle(one)
    later = day(20)

    def again(*pairs: Any, at: str = later, **over: Any) -> dict[str, Any]:
        return {"settled_at": at, "seller_log": [r for r, _ in pairs], "buyer_log": [b for _, b in pairs if b is not None], "keys": key_list(), **over}

    add("R-9.22", "A late record is settled when the period is settled again", "settle_again", {"first": first, "again": again(one, two)}, {"counts": {"governing": 200}, "charged": "0.010800", "refund": "0.000000"})
    add("R-9.22", "A late countersignature calls for it too", "settle_again", {"first": bundle((one[0], None)), "again": again(one)}, {"counts": {"buyer": 100}})
    for title, x, why in (("Nothing new", again(one), "no record or countersignature of this period is new"), ("A line of the first settlement is gone", again(two), "missing"),
                          ("A new line of another contract only", again(one, (resign(two[0], contract_id="contract-9"), None)), "no record or countersignature of this period is new"),
                          ("At the moment of the first settlement", again(one, two, at=SETTLED), "later than the first"), ("45 days and a nanosecond after the period", again(one, two, at="2027-02-27T00:00:00.000000001Z"), "45 days")):
        add("R-9.22", f"{title}: the first settlement stands", "settle_again", {"first": first, "again": x}, refuse(why))
    add("R-9.22", "45 days after the period it can still be settled again", "settle_again", {"first": first, "again": again(one, two, at="2027-02-27T00:00:00.000000000Z")}, {"counts": {"governing": 200}})
    # A fail on an earlier window that came out after the first settlement. Settled for the first time on January 20, it would suspend the Seller.
    bad = probe((500, 300, 500), window={"start": day(8), "end": day(9)}, issued_at=day(18))
    add("R-9.22", "A fail that came out in between suspends the Seller where the period is first settled after it", "reconcile", bundle(one, two, probes=[probe(), bad], settled_at=later, issued_at=later), {"counts": {"governing": 0}}, "R-6.11")
    add("R-9.22", "and is not seen where the period is only settled again", "settle_again", {"first": first, "again": {**again(one, two), "probe_log": [probe(), bad], "registry": []}}, {"counts": {"governing": 200}}, "R-9.20")
    add("R-9.22", "A late record dated after the new settlement is not yet in the log", "settle_again", {"first": first, "again": again(one, (resign(two[0], issued_at=day(25)), None))}, refuse("of this period is new"))
    for title, when, codes in (("at the first moment of the period belongs to it", DAY0, ["SELLER_RECORD_MISSING"]), ("a nanosecond before is not in it", "2027-01-11T23:59:59.999999999Z", []),
                               ("at the last moment of the period belongs to it", "2027-01-12T23:59:59.999999999Z", ["SELLER_RECORD_MISSING"]), ("as the period ends is not in it", DAY1, [])):
        lone = resign(one[1], issued_at=when, receipts=[])
        add("R-9.2", f"A countersignature with no record, signed {title}", "reconcile", {**bundle(), "buyer_log": [lone]}, {"codes": codes})
    for title, broken, why in (("without a key list that proves its label", {**first, "keys": {**key_list(), "keys": []}}, "not on the published key list"),
                               ("that came before the period closed", bundle(one, settled_at=DAY1, issued_at=DAY1), "before its last request")):
        add("R-9.22", f"A first settlement {title} was none", "settle_again", {"first": broken, "again": again(one, two)}, refuse(why), "R-9.23")
    early = resign(one[1], issued_at=at(T, 90_000), receipts=chunks(T, [(540, 1), (580, 95)]))
    losing = bundle((one[0], None), probes=[probe(delivery=loss(2))])
    add("R-9.22", "A late countersignature dated before the first settlement is used", "settle_again", {"first": losing, "again": again((one[0], early))}, {"counts": {"governing": 96}, "refund": "0.000216"}, "R-9.9")
    other_day = request("r2", GOOD, base=DAY1)
    for title, line in (("A request of the next day", other_day), ("A line that names the contract and nothing else", ({"contract_id": "contract-1"}, None))):
        add("R-9.22", f"{title} reopens nothing", "settle_again", {"first": first, "again": again(one, line)}, refuse("of this period is new"), "R-9.2")
    add("R-9.22", "A record of the next day that takes the ID of one in the period does", "settle_again", {"first": first, "again": again(one, (request("r1", GOOD, base=DAY1)[0], None))},
        {"refund": "0.005400", "codes": ["CONFLICTING_SELLER_RECORDS"]}, "R-8.12")
    for title, x in (("fail", {"probe_log": [probe(), bad]}), ("notice", {"notice_log": [change_notice(issued_at=day(18), effective_at=T)]})):
        add("R-9.22", f"A {title} dated after the first settlement and already in its log stays unused", "settle_again", {"first": {**first, **x}, "again": again(one, two)}, {"counts": {"governing": 200}, "codes": []})
    fresh = Ed25519PrivateKey.from_private_bytes(hashlib.sha256(b"svt test key seller-a second").digest())
    raw = public_bytes(fresh)
    added = {**next(k for k in key_list()["keys"] if k["role"] == "seller"), "key_id": key_id(raw), "public_key": b64(raw)}
    signed = sign({k: v for k, v in two[0].items() if k != "signature"}, fresh)
    add("R-9.22", "A late record signed with a newer key is read by the newer key list", "settle_again",
        {"first": first, "again": again(one, (signed, None), keys={**key_list(), "issued_at": later, "keys": [*key_list()["keys"], added]})}, {"counts": {"governing": 200}})


def strict() -> None:
    """Changes to the reference code that no vector noticed, found by scripts/mutate.py."""
    # RFC 8785, Section 3.2.2.3: the forms ECMAScript prints at each change of notation.
    for text, want in (("1e21", "1e+21"), ("1e20", "100000000000000000000"), ("1e-6", "0.000001"), ("1e-7", "1e-7"), ("1.25e-9", "1.25e-9"),
                       ("-2.5e30", "-2.5e+30"), ("123.456", "123.456")):
        add("R-8.1", f"The number {text} is printed as {want}", "canonicalize", {"json": text}, {"canonical": want})
    p25519 = 2**255 - 19
    for title, y in (("the neutral point", 1), ("the neutral point with its sign bit set", 1 | 1 << 255), ("a point of order 2", p25519 - 1), ("a point of order 4", 0),
                     ("the neutral point, written above the field's prime", p25519 + 1), ("no point on the curve", 2)):
        raw = y.to_bytes(32, "little")
        add("R-8.2", f"A public key that is {title} is refused", "check_key_list",
            {**key_list(), "keys": [{**key_entry("seller-a", "seller"), "public_key": b64(raw), "key_id": key_id(raw)}]}, refuse("prime order"), "R-9.23")
    names = ("mmlu_pro", "gpqa_diamond", "ifeval")

    def scores(tested: int, *passed: int) -> dict[str, Any]:
        return {s: {"tested": tested, "passed": n, "reference_passed": n} for s, n in zip(names, passed, strict=True)}
    short = scores(1000, 700, 500, 900)
    short["ifeval"] = {"tested": 999, "passed": 900, "reference_passed": 900}
    add("R-6.6", "999 items on one suite do not qualify", "qualification", {"grade": "G2", "scores": short}, False)
    add("R-10.8", "1,000 on two suites and 999 on the third: no verdict", "floor_verdict", probe(scores={**short, "mmlu_pro": {"tested": 1000, "passed": 500, "reference_passed": 500}}), "insufficient")
    rec, receipt = request("r1", GOOD)
    for title, over in (("A classifier right every time is possible, and the set is easy to spot", {"blind_test": {"correct": 2000, "samples": 2000}}),
                        ("A window in which every request is a probe", {"requests_observed": 3000})):
        add("R-10.1", title, "reconcile", bundle((rec, receipt), probes=[probe(**over)]), {"counts": {"governing": 100}})
    same = {"reference_probe": [824, 867], "reference_control": [824, 867]}
    for title, run in (("fewer than none", {"probe": [-1, 867], "control": [824, 867]}), ("more than all, in the other arm", {"probe": [824, 867], "control": [868, 867]})):
        add("R-10.9", f"An arm that passed {title} is refused", "gaming", {"runs": [{**run, **same}]}, refuse("cannot pass more"))
    add("R-10.9", "Arms that passed all and none", "gaming", {"runs": [{"probe": [867, 867], "control": [0, 867], **same}]}, {"runs": [{"valid": True, "flagged": True}]})
    add("R-17.11", "A shortfall of exactly 0.000002 is rounding", "input_price",
        {"label_price": "20.000000", "charged": "0.099998", "refund": "0.000000", "additional_charge": "0.000000", "net_charge": "0.100000"}, "20.000000")
    add("R-17.11", "More paid than owed does not raise the price", "input_price",
        {"label_price": "20.000000", "charged": "0.200000", "refund": "0.000000", "additional_charge": "0.000000", "net_charge": "0.100000"}, "20.000000")


def round10() -> None:
    """Gaps that the tenth review found."""
    rec, receipt = request("r1", GOOD)
    dear = label(price_per_msvt="40.000000")

    def stops(title: str, why: str, **over: Any) -> None:
        b = bundle((rec, receipt))
        b["terms"].update(over.pop("terms", {}))
        add("R-9.23", title, "reconcile", {**b, **over}, refuse(why))
    usual = label()
    stops("A label whose price was changed after signing", "signature does not match", terms={"price_label": {**usual, "price_per_msvt": "40.000000"}})
    stops("A label signed by the Buyer", "belongs to a buyer", terms={"price_label": sign({k: v for k, v in usual.items() if k != "signature"}, KEYS["buyer-b"])})
    stops("A label that names another Seller", "another Seller", terms={"price_label": label(seller_id="seller-z")})
    stops("A label that follows version 1.7.0", "follows version", terms={"price_label": label(spec_version="1.7.0")})
    good = probe()
    for title, bad in (("changed after signing", {**good, "probes_sent": 3001}), ("signed by the Seller", sign({k: v for k, v in good.items() if k != "signature"}, KEYS["seller-a"])),
                       ("with more items scored than probes sent", probe(probes_sent=2999)),
                       ("of a window of 31 days and a nanosecond", probe(window={"start": "2026-12-12T23:59:59.999999999Z", "end": DAY1}))):
        add("R-9.25", f"A probe result {title} is not used", "reconcile", bundle((rec, receipt), probes=[bad]), IGNORED)
        add("R-9.25", f"A probe result {title}, beside a good one", "reconcile", bundle((rec, receipt), probes=[good, bad]), BESIDE)
    stops("A label whose identifier is not the hash of its fields", "deployment_id", terms={"price_label": label(deployment={**DEP, "precision": "fp4"})})
    stops("A registry identifier that is not the hash of its fields", "hash of its six", terms={"registry": [registry(deployment={**DEP, "precision": "fp4"})]})
    other = {**DEP, "precision": "fp4"}
    notice = change_notice(to_deployment=other, to_deployment_id=deployment_id(other), changed=["precision"], issued_at=DAY0, effective_at=NOON)
    for title, odd in (("changed after signing", {**notice, "effective_at": T}), ("that names another Seller", resign(notice, seller_id="seller-z", effective_at=T)),
                       ("that is an empty object", {}),
                       ("signed by the Buyer", sign({**{k: v for k, v in notice.items() if k != "signature"}, "effective_at": T}, KEYS["buyer-b"])),
                       ("with a signature that is a number", {**notice, "signature": 7}), ("whose signature is empty", {**notice, "signature": {"alg": "Ed25519"}}),
                       ("whose Deployment is a number", resign(notice, from_deployment_id=7)),
                       ("that is a price label", usual)):
        add("R-6.4", f"A notice {title} is ignored and reported", "reconcile", bundle((rec, receipt), material_changes=[odd]),
            {"counts": {"governing": 100}, "codes": ["MATERIAL_CHANGE_UNUSABLE"]}, "R-9.23")
    dated = {k: v for k, v in notice.items() if k != "effective_at"}
    for title, odd in (("without a date", dated), ("with a date that is a number", {**dated, "effective_at": 7}), ("with a date in another form", {**dated, "effective_at": "2027-01-12T01:00:00Z"})):
        add("R-6.4", f"A notice {title} takes effect as it was issued", "reconcile", bundle((rec, receipt), material_changes=[resign(odd)]),
            {"counts": {"governing": 0}, "codes": ["MATERIAL_CHANGE_LATE"]})
    add("R-6.4", "A notice with a member it should not have still ends the entry", "reconcile",
        bundle((rec, receipt), material_changes=[resign(notice, effective_at=T, description="", extra=1)]), {"outcomes": {"UNQUALIFIED_DEPLOYMENT": 100}})
    add("R-10.1", "A window of 31 days exactly", "reconcile",
        bundle((rec, receipt), probes=[probe(window={"start": "2026-12-13T00:00:00.000000000Z", "end": DAY1})]), {"counts": {"governing": 100}})
    mixed = resign(rec, authorization=resign(rec["authorization"], spec_version="1.9.0"))
    add("R-9.1", "A signed request of another version voids the record", "reconcile", bundle((mixed, None)), {"codes": ["SELLER_RECORD_INVALID"]}, "R-22.3")
    b = bundle((rec, receipt))
    b["terms"]["price_label"] = dear
    add("R-5.6", "A dearer label than the Buyer signed for earns nothing", "reconcile", b,
        {"counts": {"governing": 0}, "net_charge": "0.000000", "codes": ["SELLER_RECORD_INVALID"]}, "R-8.7")
    add("R-8.5", "The same traffic signed under the dearer label is owed at its price", "reconcile", bundle((rec, receipt), lab=dear), {"net_charge": "0.010800"})
    next_year = resign(rec, spec_version="1.1.0")
    add("R-9.1", "A record of another version is not used", "reconcile", bundle((next_year, None)), {"counts": {"governing": 0}, "codes": ["SELLER_RECORD_INVALID"]}, "R-22.3")
    add("R-9.1", "A record dated after the settlement is not used", "reconcile",
        bundle((resign(rec, issued_at="2027-01-15T00:00:00.000000001Z"), None)), {"counts": {"governing": 0}})
    add("R-9.1", "One dated at the settlement is", "reconcile", bundle((resign(rec, issued_at=SETTLED), None)), {"counts": {"governing": 100}})
    add("R-9.1", "A countersignature dated after the settlement is not used", "reconcile",
        bundle((rec, resign(receipt, issued_at="2027-01-15T00:00:00.000000001Z"))), {"codes": ["COUNTERSIGNATURE_INVALID"]})
    add("R-9.1", "A countersignature of another version is not used", "reconcile", bundle((rec, resign(receipt, spec_version="1.1.0"))), {"codes": ["COUNTERSIGNATURE_INVALID"]})
    bad = probe((597, 500, 900))
    add("R-10.8", "1,000 items of 2,000 registered: no verdict, however bad", "floor_verdict", resign(bad, items_registered=1001), "insufficient", "R-10.2")
    add("R-10.8", "All 1,000 registered: fail", "floor_verdict", bad, "fail", "R-10.2")
    add("R-10.2", "More items than were registered is impossible", "reconcile",
        bundle((rec, receipt), probes=[resign(probe(scores={k: {"tested": 1001, "passed": 950, "reference_passed": 950} for k in ("mmlu_pro", "gpqa_diamond", "ifeval")},
                                                         probes_sent=3003), items_registered=1000)]), IGNORED, "R-9.23")
    add("R-10.2", "A Meter may not register fewer than 1,000 items", "validate", resign(probe(), items_registered=999), refuse("items_registered"))
    add("R-10.2", "or more than 10,000", "validate", resign(probe(), items_registered=10_001), refuse("items_registered"))
    for day, want in (("2027-01-12T23:59:59.999999999Z", refuse("before the window closed")), (DAY1, {"requests": 1})):
        add("R-11.3", f"Task results signed at {day}", "cuw",
            {"bundle": bundle((rec, receipt)), "declaration": declaration(), "task_results": resign(task_results(r1=True), issued_at=day)},
            want if "error" in want else {"results": {"aggregate": {"requests": 1}}})
    one = [{**x, "evidence_digest": "aa" * 32} if i < 4 else x for i, x in enumerate(trades("settled", 12, 20))]
    add("R-17.2", "Twelve inputs from nine contracts: withheld", "index", {"inputs": one, "register": ["CERT-0001"]}, {"withheld": True})
    r = rating()

    def cell(**over: Any) -> dict[str, Any]:
        return {**r, "scores": [{**r["scores"][0], **over}, *r["scores"][1:]]}
    add("R-8.1", "An amount with a needless leading zero is refused", "validate", cell(served_tokens_per_unit_hour="00.000000"), refuse("served_tokens_per_unit_hour"))
    add("R-15.5", "A rating that claims A1 is refused", "validate", cell(assurance_level="A1"), refuse("assurance_level"))
    add("R-15.5", "A0 with no open test", "validate", cell(quality_evidence=None), "ok")
    add("R-15.2", "A negative yield is refused", "validate", cell(served_tokens_per_unit_hour="-8.000000"), refuse("served_tokens_per_unit_hour"))
    add("R-15.1", "A panel of another year is refused", "validate", {**r, "panel_year": 2031}, refuse("panel_year"))
    # 1,058,757 tokens in 1,644 s: 2,318,445.985401... an hour, and half of that is 1,159,222.992700729...
    halves = {"served_tokens_per_unit_hour": "2318445.985401", "served_tokens_per_accelerator_hour": "1159222.992701"}
    two = {**r, "accelerators_per_unit": 2, "scores": [{**x, **halves} for x in r["scores"]]}
    add("R-15.3", "Two yields rounded from one count agree to the last place but one", "rating", two, True)
    nothing = dict.fromkeys(("grade", "assurance_level", "quality_evidence", "precision", "serving_system"))
    zero = {"served_tokens_per_unit_hour": "0.000000", "served_tokens_per_accelerator_hour": "0.000000"}
    add("R-15.2", "A model the unit cannot serve: zero, and no Grade", "validate", cell(**nothing, **zero), "ok")
    add("R-15.2", "A zero that names a Grade is refused", "validate", cell(**zero), refuse("null"))
    add("R-15.2", "A score without a Grade is refused", "validate", cell(grade=None), refuse("grade"))
    for suite, answer, want in (("mmlu_pro", "So the answer is (D). I am confident this answer is Correct.", "D"),
                                ("mmlu_pro", "The answer is (D). Any other answer is Incorrect.", "D"), ("gpqa_diamond", "The answer is **(B)**.", "B"),
                                ("gpqa_diamond", "the answer is: C", "C"), ("mmlu_pro", "The answer is (A). Wait. The answer is (J).", "J"),
                                ("gpqa_diamond", "The answer is (E).", None), ("mmlu_pro", "I would pick D.", None),
                                ("mmlu_pro", "The answer is (b), and another answer is C.", "B"), ("mmlu_pro", "ANSWER IS D", "D"), ("mmlu_pro", "The answer is I\u2019d say D", None), ("mmlu_pro", "The answer is I'd say D", None),
                                ("mmlu_pro", "The answer is B2", None), ("mmlu_pro", "The answer is **C**", "C"), ("mmlu_pro", "The answer is _C_", "C"), ("mmlu_pro", "The answer is _C", "C"),
                                ("mmlu_pro", "The answer is a mix of both effects.", None), ("mmlu_pro", "The answer is \u0130", None), ("gpqa_diamond", "The an\u017fwer is (C)", None)):
        add("R-6.12", f"Letter given by: {answer}", "suite_choice", {"suite": suite, "answer": answer}, want)
    ask = ("has one right choice. Reason step by step. Then end with: the answer is (X), where X is the letter of your choice.\n\n")
    cue = "Answer: Let's think step by step."
    sums = {"question": "1 + 1?", "options": ["1", "2", "N/A"], "cot_content": "A: Let's think step by step. One and one make two. The answer is (B)."}
    text = (f"Each question about math {ask}Question:\n1 + 1?\nOptions:\nA. 1\nB. 2\n{cue} One and one make two. The answer is (B).\n\n"
            f"Question:\n2 + 2?\nOptions:\nA. 3\nB. 4\n{cue}")
    add("R-6.12", "An MMLU-Pro prompt, byte for byte", "suite_prompt",
        {"suite": "mmlu_pro", "category": "math", "question": "2 + 2?", "options": ["3", "4", "N/A"], "examples": [sums]},
        {"prompt": text, "sha256": hashlib.sha256(text.encode()).hexdigest()})
    add("R-6.12", "One choice is no question", "suite_prompt", {"suite": "gpqa_diamond", "question": "2 + 2?", "options": ["4", "N/A"]}, refuse("2 to 10"))
    add("R-6.12", "GPQA shows no examples", "suite_prompt", {"suite": "gpqa_diamond", "question": "2 + 2?", "options": ["4", "3"], "examples": [sums]}, refuse("only MMLU-Pro"))
    # SHA-256 begins: 4e07 for "3", 4b22 for "4", ef2d for "5", e7f6 for "6". So the order is 4, 3, 6, 5.
    more = {"question": " 3 + 3? ", "options": ["6", " 7"], "cot_content": "A: Let's think step by step. Three twice. The answer is (A).\u00a0 \n"}
    both = (f"Each question about math {ask}Question:\n1 + 1?\nOptions:\nA. 1\nB. 2\n{cue} One and one make two. The answer is (B).\n\n"
            f"Question:\n 3 + 3? \nOptions:\nA. 6\nB.  7\n{cue} Three twice. The answer is (A).\u00a0\n\nQuestion:\n2 + 2? \nOptions:\nA. 3 \nB. 4\n{cue}")
    add("R-6.12", "Examples in file order, and white space kept as in the file", "suite_prompt",
        {"suite": "mmlu_pro", "category": "math", "question": "2 + 2? ", "options": ["3 ", "4"], "examples": [sums, more]}, {"prompt": both})
    text = f"The question {ask}Question:\n2 + 2?\nOptions:\nA. 4\nB. 3\nC. 6\nD. 5\n{cue}"
    add("R-6.12", "A GPQA prompt: choices in the order of their hashes", "suite_prompt", {"suite": "gpqa_diamond", "question": "2 + 2?", "options": ["4", "3", "5", "6"]}, {"prompt": text})


def edges() -> None:
    """Values exactly on a boundary. Each was added because scripts/mutate.py showed that no vector noticed a change there."""
    noon_on, until_noon = {"start": NOON, "end": DAY1}, {"start": DAY0, "end": NOON}
    at_noon = request("r1", GOOD, base=NOON)
    add("R-2.2", "Qualified from the moment of arrival: counts", "reconcile", bundle(at_noon, registry=[registry(qualified_from=NOON)]), {"counts": {"governing": 100}})
    for to, n in ((NOON, 100), ("2027-01-12T12:00:00.000000001Z", 0)):
        ban = {"from": T, "to": to, "reason": "bond"}
        add("R-6.11", f"Suspended until {to[11:]}, request at noon", "reconcile", bundle(at_noon, registry=[registry(suspensions=[ban])]), {"counts": {"governing": n}})
    ban = {"from": NOON, "to": None, "reason": "bond"}
    add("R-6.11", "Suspended from the moment of arrival", "reconcile", bundle(at_noon, registry=[registry(suspensions=[ban])]), {"counts": {"governing": 0}})
    add("R-3.5", "On the curve a batch window is scaled: 50,000 s is late at half of 86,400 s", "cuw",
        {"bundle": bundle(request("r1", [(50_000_000, 100)], tokens_in=0, cls="batch", base=DAY0),
                          lab=label(service_class="batch", limits={"window_ns": 86_400_000 * MS})), "declaration": declaration()},
        {"results": {"aggregate": {"per_served_token": {"curve": [{"compliance_rate": "0.000000", "cost": None}, *[{"compliance_rate": "1.000000", "cost": "20.000000"}] * 4]}}}}, "R-11.6")
    # Probes received 20,000 tokens and the Seller logged none: rate 1.
    hidden = request("r1", [(500, 10)], got=[(540, 10), (9540, 10)])
    add("R-5.4", "Probes of which the Seller logged nothing have an unlogged rate of 1", "reconcile",
        bundle(hidden, probes=[probe(delivery=delivered(0, 20000))]), {"net_charge": "0.001900"})
    # Share 500 of 2,000 = 25%, so the limit is half of the 1,000 expected. The record states 500: the dispute asks for 500.
    add("R-5.5", "A dispute asks only for what the record left out", "reconcile",
        bundle(request("p1", GOOD, tokens_in=2000, cached=1500), request("r2", GOOD, tokens_in=2000, cached=500, expected=1000),
               probes=[probe(cache_findings=[finding("p1", 2000, 1500)])]), {"codes": ["CACHE_MISREPORTED", "CACHE_CORRECTED"]})
    add("R-5.5", "An expectation equal to the record is no dispute", "reconcile", bundle(request("r1", GOOD, cached=500, expected=500)), {"codes": []})
    add("R-6.1", "An extra field is refused", "deployment_id", {**DEP, "region": "us-east"}, refuse("region"))
    add("R-6.6", "Exactly at each threshold qualifies", "qualification",
        {"grade": "G2", "scores": {k: {"tested": 1000, "passed": n, "reference_passed": n} for k, n in (("mmlu_pro", 630), ("gpqa_diamond", 450), ("ifeval", 790))}}, True)
    add("R-6.8", "Twelve months from February 29 end on February 28", "floor_current", {"published": "2028-02-29", "on": "2029-02-28"}, True)
    add("R-6.8", "and not on March 1", "floor_current", {"published": "2028-02-29", "on": "2029-03-01"}, False)
    # 110 units claimed on a record that cannot be used: 100 x $20/M + 10 x $10/M.
    add("R-9.1", "An unusable record's reasoning charge is refunded too", "reconcile", bundle(request("r1", GOOD, tokens_in=0, reasoning=10, signer="stranger")),
        {"gross_charge": "0.002100", "refund": "0.002100"})
    bad = request("r1", GOOD, signer="stranger")[0]
    for what, doc in (("a word for its reasoning count", {**bad, "reasoning": {"count": "ten"}}), ("no reasoning member", {k: v for k, v in bad.items() if k != "reasoning"})):
        add("R-9.1", f"A record with {what} states no claim", "reconcile", {**bundle(), "seller_log": [doc]}, {"gross_charge": "0.000000", "requests": [{"claimed": 0}]})
    add("R-9.1", "1,000,000 tokens is still a claim", "reconcile", bundle(request("r1", GOOD, tokens_in=0, claimed=1_000_000, signer="stranger")),
        {"gross_charge": "20.000000", "requests": [{"claimed": 1_000_000}]})
    add("R-9.2", "A request at the first moment of the period belongs to it", "reconcile", bundle(request("r1", GOOD, base=DAY0)), {"counts": {"governing": 100}})
    add("R-9.1", "A period that ends as it starts is empty", "reconcile", bundle(at_noon, period={"start": DAY0, "end": DAY0}), refuse("period is empty"))
    one, two = request("r1", GOOD)[1], request("r1", GOOD, base=DAY1)[1]
    add("R-9.2", "Conflicting countersignatures with no record, one of this period", "reconcile", {**bundle(), "buyer_log": [one, two]}, {"codes": ["CONFLICTING_BUYER_RECORDS"]})
    short = request("r1", GOOD, base=NOON, got=[])
    add("R-9.8", "A window holds the request that arrives as it opens", "reconcile", bundle(short, probes=[probe(window=noon_on)]),
        {"counts": {"governing": 100}, "assurance_supported": ["A0", "A1"]}, "R-10.13")
    add("R-9.8", "and not the one that arrives as it closes", "reconcile", bundle(short, probes=[probe(window=until_noon)]),
        {"counts": {"governing": 0}, "assurance_supported": ["A0"]}, "R-10.13")
    even = request("r1", [(500 + 50 * i, 1) for i in range(10)])
    add("R-9.3", "In overlapping windows the larger stream bias counts", "reconcile",
        bundle(even, probes=[probe(stream_bias_ns=200 * MS, probe_set_version="a"), probe(probe_set_version="b")]), {"counts": {"governing": 1}})

    add("R-10.13", "One request in a passing window and one outside it: only A0", "reconcile",
        bundle(request("r1", GOOD), request("r2", GOOD, base=NOON), probes=[probe(window=until_noon)]),
        {"assurance_supported": ["A0"], "codes": ["ASSURANCE_NOT_SUPPORTED", "NO_PROBE_EVIDENCE"]})
    # Logged 1,100 ms, exactly the limit. Allowance: 1,000 + 10 (record) + 1 (receipt) = 1,011 ms.
    for ms, n in ((2111, 100), (2112, 0)):
        add("R-9.5", f"The allowance holds both clocks' uncertainties: received at {ms:,} ms", "reconcile",
            bundle(request("r1", [(1100, 100)], got=[(ms, 100)], uncertainty=10 * MS)), {"counts": {"buyer": n}})
    # Two conflicting records, arriving before and after noon: the earlier arrival puts the request in the first half.
    clash = {**bundle(at_noon, request("r2", [(400, 100)])), "seller_log": [request("r1", GOOD, base=T)[0], at_noon[0], request("r2", [(400, 100)], base="2027-01-12T18:00:00.000000000Z")[0]],
             "buyer_log": []}
    add("R-11.8", "Conflicting records count from the earlier arrival", "cuw", {"bundle": clash, "declaration": declaration()},
        {"results": {"aggregate": {"spend": "0.016200", "per_served_token": {"halves": [None, "54.000000"]}}}})

    def lean(*d: int) -> dict[str, Any]:
        """This period: 2,000 sent and 1,999 received, a difference of 1."""
        return bundle(request("r1", [(500, 1), (540, 1999)], got=[(540, 1), (580, 1998)]), prior_periods=[{"difference": x, "seller_count": 2000} for x in d],
                      probes=[probe(delivery=loss(1))])
    add("R-9.15", "A sum of exactly half the tolerance is no finding", "reconcile", lean(2, 2, 2, 2, 2, 0, 0, -1, 0), {"codes": []})
    add("R-9.15", "One token more is", "reconcile", lean(2, 2, 2, 2, 2, 0, 0, 0, 0), {"codes": ["ONE_SIDED_DIFFERENCES"]})
    wide = [{"difference": -1, "seller_count": 10**6}] * 9
    add("R-9.15", "Ten periods in the Buyer's favor are reported too", "reconcile",
        bundle(request("r1", [(500, 1), (540, 1999)], got=[(540, 1), (580, 2000)]), prior_periods=wide), {"codes": ["ONE_SIDED_DIFFERENCES", "TOKENS_NOT_LOGGED"]})
    add("R-9.20", "Findings of a window that opens as the period ends are of the next one", "reconcile",
        bundle(request("r1", GOOD, expected=1000), probes=[probe(), probe(window={"start": DAY1, "end": "2027-01-13T12:00:00.000000000Z"},
                                                                        cache_findings=[finding("x", 2000, 0, "contract-9")])]), {"codes": ["CACHE_DISPUTED"]}, "R-5.5")
    good = probe()["scores"]
    for title, over in (("A reference that passed more than was tested", {"scores": {**good, "ifeval": {"tested": 1000, "passed": 900, "reference_passed": 1001}}}),
                        ("A window that ends as it starts", {"window": {"start": NOON, "end": NOON}}), ("More probes than requests", {"requests_observed": 2999})):
        add("R-10.6", f"{title} is not used", "reconcile", bundle(request("r1", GOOD), probes=[probe(**over)]), IGNORED)
    add("R-10.1", "Every request may be a probe", "floor_verdict", probe(requests_observed=3000), "pass")
    # Claimed 170 tokens each; input 1,100 and 900 tokens, so 357 and 323 units. Costs 42 and 38, whole 40: exactly 10% apart.
    edge = bundle(request("r1", [(400, 170)], tokens_in=1100), request("r2", [(400, 170)], tokens_in=900, base="2027-01-12T18:00:00.000000000Z"))
    add("R-11.8", "Halves exactly 10% apart are steady", "cuw", {"bundle": edge, "declaration": declaration()},
        {"results": {"aggregate": {"per_served_token": {"halves": ["42.000000", "38.000000"], "cost": "40.000000", "transient": False}}}})
    some = bundle(request("r1", [(400, 100)], tokens_in=0, tag="chat"), request("r2", [], got=[], tokens_in=0))
    add("R-11.3", "A group that attempted nothing carries no shared spend while another did", "cuw",
        {"bundle": some, "declaration": declaration("chat", fixed_spend="0.001000")}, {"results": {"by_scope": {"chat": {"spend": "0.003000"}, "other": {"spend": "0.000000"}}}})
    # Claimed 100, countersigned 200: owed 370 units, $0.0074. Charged $0.0034 and $0.0020 more is due, so $0.0054 is paid.
    more = bundle(request("r1", GOOD, got=[(540, 1), (580, 199)]), amount_charged="0.003400")
    add("R-11.1", "An additional charge still due is part of settled spend", "cuw", {"bundle": more, "declaration": declaration(spend_basis="settled")},
        {"results": {"aggregate": {"spend": "0.005400"}}})
    tasks = bundle(request("r1", GOOD), request("r2", GOOD), request("r3", [], got=[]))
    add("R-12.2", "Two good answers are two tasks, and an empty one is none", "cuw",
        {"bundle": tasks, "declaration": declaration(), "task_results": task_results(r1=True, r2=True, r3=True)},
        {"results": {"aggregate": {"per_compliant_task": {"attempted": 3, "compliant": 2}}}})

    def layer(lost: str, base: str) -> dict[str, Any]:
        part = {"lost": lost, "base": base, "unit": "accelerator-hours", "provenance": "measured"}
        return dict.fromkeys(("unallocated", "idle", "configuration", "placement"), part)
    add("R-13.1", "Nothing lost", "loss", layer("0", "100"), {"combined": {"rate": "0.000000"}})
    add("R-13.1", "Everything lost", "loss", layer("100", "100"), {"combined": {"rate": "1.000000"}})
    add("R-13.1", "More lost than there was is refused", "loss", layer("101", "100"), refuse(""))
    add("R-13.1", "A share of nothing is refused", "loss", layer("0", "0"), refuse(""))
    add("R-15.3", "A yield over no time is refused", "capacity_yield", {"served_tokens": 1, "seconds": 0, "units": 1, "accelerators_per_unit": 1}, refuse("positive duration"))
    add("R-15.3", "One second on one unit", "capacity_yield", {"served_tokens": 1, "seconds": 1, "units": 1, "accelerators_per_unit": 1}, {"per_unit_hour": "3600.000000"})
    add("R-16.1", "No load tested: refused", "goodput", {"loads": [], "seconds": 60}, refuse("at least one"))
    add("R-16.1", "No load meets the goal: goodput is zero", "goodput", {"loads": [{"requests": 10, "compliant_requests": 1, "served_tokens": 5}], "seconds": 1},
        {"goodput_requests_per_s": "0.000000", "served_tokens_per_s": "0.000000"})

    def px(inputs: list[dict[str, Any]]) -> dict[str, Any]:
        return {"inputs": inputs, "register": ["CERT-0001"]}
    add("R-17.2", "Ten inputs, three Sellers, three Buyers: enough", "index", px(trades("settled", 10, 20, sellers=3)), {"withheld": False})
    half = [{**x, "served_tokens": 200 if x["buyer_group"] == "b0" else 100} for x in trades("settled", 12, 20)]
    add("R-17.2", "One Buyer at exactly half the volume: withheld", "index", px(half), {"withheld": True})
    add("R-17.3", "A tokenizer factor of zero is refused", "index", px([{**x, "tokenizer_factor": "0.000000"} for x in half]), refuse("positive tokenizer factor"))
    add("R-17.11", "A discount beside a refund", "input_price",
        {"label_price": "20.000000", "charged": "0.004000", "refund": "0.001000", "additional_charge": "0.000000", "net_charge": "0.006000"}, "10.000000")
    add("R-17.11", "A discount beside a charge still due", "input_price",
        {"label_price": "20.000000", "charged": "0.003000", "refund": "0.000000", "additional_charge": "0.001000", "net_charge": "0.008000"}, "10.000000")
    rec = request("r1", GOOD)[0]
    issued = rec["issued_at"]
    add("R-20.3", "Issued as the key became valid", "verify_signature", {"document": rec, "key_list": key_list(seller_a={"not_before": issued}), "role": "seller"}, "ok")
    add("R-20.3", "Issued as the key expired: void", "verify_signature", {"document": rec, "key_list": key_list(seller_a={"not_after": issued}), "role": "seller"}, refuse("validity"))
    add("R-20.3", "Issued as the revocation was published: void", "verify_signature",
        {"document": rec, "key_list": key_list(seller_a={"revoked_at": issued, "invalid_from": issued}), "role": "seller"}, refuse("revoked"))
    add("R-20.3", "A loss noticed at once", "check_key_list", key_list(seller_a={"revoked_at": DAY0, "invalid_from": DAY0}), "ok")
    add("R-20.2", "366 days", "check_key_list", key_list(seller_a={"not_after": "2028-01-02T00:00:00.000000000Z"}), "ok")
    add("R-20.2", "A nanosecond more", "check_key_list", key_list(seller_a={"not_after": "2028-01-02T00:00:00.000000001Z"}), refuse("366 days"))
    add("R-20.2", "Valid for no time", "check_key_list", key_list(seller_a={"not_after": "2027-01-01T00:00:00.000000000Z"}), refuse("no time"))
    add("R-20.4", "Reported the moment it was found", "incident", incident(issued_at=DAY0), "ok")
    e = {"kind": "emergency", "version": "1.0.1", "changelog": "Close a replay.", "proposed": "2027-02-01", "adopted": "2027-02-01", "effective": "2027-02-01",
         "expires": "2027-05-02", "narrows_buyer_right": False, "votes_for": 6, "seats": 9, "reasons": "A captured request could be replayed."}
    add("R-22.4", "In effect the same day, on exactly two-thirds", "change", e, "ok")
    add("R-22.4", "In effect before it was adopted", "change", {**e, "effective": "2027-01-31"}, refuse("72 hours"))


TITLES = {1: "scope", 2: "served-token", 3: "service-classes", 4: "reasoning", 5: "input", 6: "deployments-grades", 7: "tokenizer", 8: "records",
          9: "settlement", 10: "probes", 11: "cost-of-useful-work", 12: "comparison", 13: "loss", 14: "provenance", 15: "rating", 16: "goodput",
          17: "index", 18: "certification", 19: "privacy", 20: "security", 21: "energy", 22: "versioning"}


def example() -> None:
    """examples/tiny: four requests a reader can check by hand, run by the README."""
    folder = ROOT / "examples/tiny"
    folder.mkdir(parents=True, exist_ok=True)
    b = bundle(request("chat-1", [(420, 1), (460, 2), (560, 2)], tokens_in=100),
               request("chat-2", [(1500, 1), (1540, 4)], tokens_in=100, base="2027-01-12T09:00:00.000000000Z"),
               request("chat-3", [(480, 1), (560, 1), (570, 3)], tokens_in=100, base="2027-01-12T15:00:00.000000000Z"),
               request("chat-4", [(450, 1), (490, 2)], claimed=5, tokens_in=100, reasoning=1, base="2027-01-12T20:00:00.000000000Z"),
               probes=[probe()])
    d = declaration(workload="four synthetic chat requests, five tokens claimed each")
    for name, doc in (("terms", b["terms"]), ("keys", b["keys"]), ("declaration", d)):
        (folder / f"{name}.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", "utf-8")
    for name, log in (("seller", b["seller_log"]), ("buyer", b["buyer_log"]), ("probes", b["probe_log"]), ("notices", b["notice_log"])):
        (folder / f"{name}.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in log), "utf-8")


def main() -> None:
    for build in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11, s12, s13, s14, s15, s16, s17, s18, s20, s21, s22, edges, round9, round10, round12, round13, round14, round15, round16, round17, round18, round19, round20, strict):
        build()
    for old in (ROOT / "vectors").glob("*.json"):
        old.unlink()
    for sec, items in sorted(OUT.items()):
        items.sort(key=lambda v: (int(v["id"][2:].split("-")[0].split(".")[1]), len(v["id"]), v["id"]))
        (ROOT / f"vectors/{sec:02d}-{TITLES[sec]}.json").write_text(
            json.dumps({"section": sec, "spec_version": V, "vectors": items}, indent=1, ensure_ascii=False) + "\n", "utf-8")
    example()
    print(f"{sum(map(len, OUT.values()))} vectors in {len(OUT)} files")


if __name__ == "__main__":
    main()
