"""Properties that hold for every input, checked on many. Seeds are fixed so a failure repeats."""
import copy
import pathlib
import random
import sys
from decimal import Decimal, localcontext
from fractions import Fraction

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "scripts"))
import build_vectors as bv

from svt import canonical, reasoning, timeutil
from svt.errors import SvtError
from svt.numbers import Z95, fmt, wilson
from svt.reconcile import reconcile, within_tolerance
from svt.schema import validate
from svt.served import OUTCOMES, Context, classify, deployment_id


def random_times(rng, n):
    t, out = rng.randrange(0, 1500) * bv.MS, []
    for _ in range(n):
        out.append(t)
        t += rng.choice([0, 0, 20, 45, 55, 120]) * bv.MS
    return out


CTX = Context({"service_class": "interactive", "limits": bv.LIMITS}, True, True)


def test_each_token_gets_exactly_one_outcome():
    rng = random.Random(1)  # noqa: S311
    for _ in range(300):
        n = rng.randrange(0, 40)
        total = n + rng.randrange(0, 5)
        out = classify(0, rng.randrange(0, 3000), random_times(rng, n), total, rng.randrange(0, 4), CTX)
        assert len(out) == total and set(out) <= set(OUTCOMES)


def test_looser_limits_never_serve_fewer_tokens():
    rng = random.Random(2)  # noqa: S311
    for _ in range(300):
        times = random_times(rng, 30)
        served = [classify(0, 500, times, 30, 0, CTX, Fraction(k, 4)).count("SERVED") for k in (2, 3, 4, 6, 8)]
        assert served == sorted(served)


def test_sending_a_token_sooner_never_hurts_once_the_first_is_out():
    """Grouping tokens earlier, as speculative decoding does, cannot lower the count."""
    rng = random.Random(3)  # noqa: S311
    for _ in range(300):
        times = random_times(rng, 30)
        early = [times[0], *(max(times[0], t - rng.randrange(0, 200) * bv.MS) for t in times[1:])]
        early = [max(early[: i + 1]) for i in range(len(early))]
        early = [min(a, b) for a, b in zip(early, times, strict=True)]
        count = lambda ts: classify(0, 500, ts, 30, 0, CTX).count("SERVED")  # noqa: E731
        assert count(early) >= count(times)


@pytest.mark.parametrize("silicon", ["gpu", "tpu-slice", "wafer-scale", "cpu", "fpga", "deterministic-asic", "gpu-other-vendor"])
def test_silicon_neutrality(silicon):
    """Article VI, Section 5: change only the class of silicon, and every number stays the same."""
    def settle(name):
        dep = {**bv.DEP, "silicon_class": name}
        did = deployment_id(dep)
        label = bv.label(deployment=dep, deployment_id=did)
        pairs = (bv.request("r1", bv.GOOD, dep=did), bv.request("r2", [(1101, 50)], dep=did),
                 bv.request("r3", [(500, 4), (650, 4), (1300, 2)], dep=did, got=[(540, 4), (690, 4)]))
        r = reconcile(**bv.bundle(*pairs, lab=label, registry=[bv.registry(deployment=dep, deployment_id=did)],
                                  probes=[bv.probe(deployment_id=did, delivery=bv.loss(3))]))
        return {k: v for k, v in r.items() if k != "inputs"}
    assert settle(silicon) == settle("accelerator-class-x")


def test_delivery_patterns_of_different_silicon_are_billed_alike():
    """Article VI, Section 5: how a class of silicon times its tokens does not matter, so long as each is on time."""
    patterns = {"many slow streams": [(900 + 50 * i, 1) for i in range(64)],
                "few fast streams": [(120 + 2 * i, 1) for i in range(64)],
                "speculative groups": [(400, 1), *((410 + 150 * i, 7) for i in range(9))],
                "whole-rack burst": [(300, 64)],
                "uneven batching": [(700 + 50 * i - (i % 3) * 15, 1) for i in range(64)]}
    reports = []
    for sent in patterns.values():
        r = reconcile(**bv.bundle(bv.request("r1", sent)))
        reports.append({k: v for k, v in r.items() if k != "inputs"})
    assert reports[0]["counts"]["governing"] == 64 and all(r == reports[0] for r in reports)


def test_no_receipt_a_buyer_can_sign_lowers_an_honest_bill():
    """With probes that lost nothing, false receipts never take a token from the Seller."""
    rng = random.Random(6)  # noqa: S311
    for _ in range(60):
        n = rng.randrange(0, 101)
        late = rng.choice([0, 500, 2000, 90_000])
        got = [(540 + late, n)] if n else []
        r = reconcile(**bv.bundle(bv.request("r1", bv.GOOD, got=got)))
        assert r["counts"]["governing"] == 100 and r["refund"] == "0.000000"


def test_false_receipts_win_at_most_twice_the_loss_probes_saw():
    """With a lossy probe window, a Buyer may sign anything: the gain stays under twice the loss rate."""
    rng = random.Random(7)  # noqa: S311
    for _ in range(60):
        percent = rng.randrange(1, 60)
        pairs = [bv.request(f"r{i:02d}", bv.GOOD, got=[(540, n)] if (n := rng.choice([0, 0, 50, 97, 99, 100])) else []) for i in range(12)]
        r = reconcile(**bv.bundle(*pairs, probes=[bv.probe(delivery=bv.loss(percent))]))
        assert 1200 - r["counts"]["meter"] <= min(100, 2 * percent) * 12


def test_false_cache_claims_win_at_most_twice_what_probes_caught():
    rng = random.Random(8)  # noqa: S311
    for _ in range(40):
        recorded = rng.randrange(0, 1001)
        claims = [rng.randrange(0, 1001) for _ in range(8)]
        pairs = [bv.request("p", bv.GOOD, cached=recorded), *(bv.request(f"r{i}", bv.GOOD, expected=c) for i, c in enumerate(claims))]
        r = reconcile(**bv.bundle(*pairs, probes=[bv.probe(cache_findings=[bv.finding("p", 1000, recorded)])]))
        bound = min(Fraction(1), 2 * Fraction(1000 - recorded, 1000)) * sum(claims)
        # Each token moved to cached input saves (0.17 - 0.017) x $20 per million.
        won = sum(Fraction("0.005400") - Fraction(x["net_charge"]) for x in r["requests"] if x["request_id"] != "p")
        assert won <= bound * Fraction("0.153") * 20 / 10**6 + Fraction(8, 2 * 10**6)


def test_a_seller_cannot_bill_what_no_buyer_signed():
    honest = [bv.request(f"r{i}", [(500, 1), (540, 999)]) for i in range(5)]
    for n in (1, 2, 5, 500):
        fake = bv.request("fake", [(500, n)], got=None, authorized=False)
        r = reconcile(**bv.bundle(*honest, fake))
        assert r["counts"]["governing"] == 5000 and r["refund"] == fake_charge(n)


def fake_charge(tokens):
    """Gross charge of a fake request: its tokens and 170 input equivalents at $20 per million."""
    return fmt(Fraction(tokens + 170, 50_000))


def test_line_order_does_not_matter():
    pairs = [bv.request(f"r{i}", bv.GOOD, base=bv.at(bv.T, i * 1000)) for i in range(6)]
    b = bv.bundle(*pairs)
    want = reconcile(**b)
    rng = random.Random(4)  # noqa: S311
    for _ in range(5):
        rng.shuffle(b["seller_log"])
        rng.shuffle(b["buyer_log"])
        assert reconcile(**b) == want


def test_tolerance_is_symmetric():
    rng = random.Random(5)  # noqa: S311
    for _ in range(2000):
        a, b = rng.randrange(1, 10**6), rng.randrange(1, 10**6)
        assert within_tolerance(a, b) == within_tolerance(b, a)
    assert within_tolerance(0, 0) and not within_tolerance(0, 1)


def test_any_changed_field_voids_a_signed_record():
    b = bv.bundle(bv.request("r1", bv.GOOD))
    for field, value in (("output_tokens", 99), ("cached_input_tokens", 1), ("finished", "length"), ("retry_of", "r0")):
        x = copy.deepcopy(b)
        x["seller_log"][0][field] = value
        r = reconcile(**x)
        assert r["counts"]["governing"] == 0 and r["findings"][0]["code"] == "SELLER_RECORD_INVALID"


def test_wilson_bounds_solve_the_score_equation():
    """Second method: each bound p satisfies (share - p)^2 = z^2 p (1 - p) / n."""
    with localcontext() as c:
        c.prec = 60
        for k, n in ((1, 3), (3, 4), (50, 100), (999, 1000), (1, 100000)):
            for p in wilson(Fraction(k, n), n):
                share = Decimal(k) / Decimal(n)
                assert abs((share - p) ** 2 - Z95**2 * p * (1 - p) / n) < Decimal("1e-40")
    assert wilson(Fraction(0), 10)[0] == 0 and wilson(Fraction(1), 10)[1] == 1


def test_fmt_rounds_half_to_even_and_has_no_negative_zero():
    assert fmt(Fraction(-1, 10**7)) == "0.000000" == fmt(Decimal("-0.0000001"))
    assert fmt(Fraction(-3, 2 * 10**6)) == "-0.000002" and fmt(None) is None


@pytest.mark.parametrize(("bits", "text"), [  # RFC 8785, Appendix B
    ("0000000000000000", "0"), ("8000000000000000", "0"), ("0000000000000001", "5e-324"), ("7fefffffffffffff", "1.7976931348623157e+308"),
    ("4340000000000000", "9007199254740992"), ("4430000000000000", "295147905179352830000"), ("44b52d02c7e14af5", "9.999999999999997e+22"),
    ("44b52d02c7e14af6", "1e+23"), ("444b1ae4d6e2ef4e", "999999999999999700000"), ("444b1ae4d6e2ef50", "1e+21"),
    ("3eb0c6f7a0b5ed8c", "9.999999999999997e-7"), ("3eb0c6f7a0b5ed8d", "0.000001"), ("41b3de4355555553", "333333333.3333332"),
    ("becbf647612f3696", "-0.0000033333333333333333"), ("43143ff3c1cb0959", "1424953923781206.2")])
def test_rfc8785_numbers(bits, text):
    import struct
    assert canonical.canonicalize(struct.unpack(">d", bytes.fromhex(bits))[0]).decode() == text


def test_bad_json_is_refused():
    for text in ('{"a":NaN}', '{"a":1,"a":1}', "{", '"\\ud800"'):
        with pytest.raises(SvtError):
            canonical.canonicalize(canonical.loads(text))


def test_every_reasoning_leaf_opens_and_only_in_its_place():
    for n in range(1, 18):
        fps = [bytes([i]) * 32 for i in range(n)]
        leaves = [reasoning.leaf(i, b"s" * 16, f) for i, f in enumerate(fps)]
        root, table = reasoning.commit(leaves), frozenset(fps)
        for i in range(n):
            path = reasoning.prove(leaves, i)
            assert reasoning.verify(root, n, i, b"s" * 16, fps[i], path, table)
            assert not reasoning.verify(root, n + 1, i, b"s" * 16, fps[i], path, table)
            assert n == 1 or not reasoning.verify(root, n, (i + 1) % n, b"s" * 16, fps[i], path, table)


def junk(rng, doc):
    """The same document with one member removed or replaced by something of another kind, often signed again."""
    doc = node = copy.deepcopy(doc)
    while (inner := [k for k, v in node.items() if isinstance(v, dict) and v]) and rng.random() < 0.5:
        node = node[rng.choice(inner)]
    if node:
        k = rng.choice(list(node))
        if rng.random() < 0.3:
            del node[k]
        else:
            node[k] = rng.choice([None, 7, -1, 1.5, "", "x", [], {}, [1], {"a": 1}, True, "2027-02-30T00:00:00.000000000Z"])
    if isinstance(doc.get("type"), str) and "issued_at" in doc and rng.random() < 0.7:
        who = rng.choice(list(bv.KEYS.values()))
        doc = bv.sign({k: v for k, v in doc.items() if k != "signature"}, who)
    return doc


def test_no_document_in_the_wrong_place_crashes_and_no_party_can_stop_a_settlement():
    """Every kind of document, whole or damaged, in every place. A party's line or a Seller's notice always leaves a valid report (R-9.22)."""
    rng = random.Random(9)  # noqa: S311
    rec, receipt = bv.request("r1", [(1101, 100)])
    base = bv.bundle((rec, receipt))
    kinds = [rec, receipt, bv.probe(), bv.label(), bv.change_notice(), bv.key_list(), bv.terms(), bv.rating(), bv.declaration(),
             bv.task_results(r1=True), bv.fig("1.000000"), reconcile(**base), {}, {"type": 7}, {"type": []}]
    for _ in range(1500):
        place, doc = rng.choice(["seller_log", "buyer_log", "notice", "probe_log", "keys", "terms", "label"]), rng.choice(kinds)
        doc = junk(rng, doc) if rng.random() < 0.8 else doc
        b = copy.deepcopy(base)
        if place in ("keys", "terms"):
            b[place] = doc
        elif place == "label":
            b["terms"]["price_label"] = doc
        elif place == "notice":
            b["notice_log"] = [doc]
        else:
            b[place].append(doc)
        try:
            validate(reconcile(**b), "svt.reconciliation-report")
        except SvtError:
            assert place in ("keys", "terms", "label"), (place, doc)


def test_no_entry_of_the_key_list_crashes_or_stops_a_settlement():
    """Two reviews in a row found a key entry that did. Any entry may be odd, except in who owns the key (R-20.6)."""
    rng = random.Random(20)  # noqa: S311
    base = bv.bundle(bv.request("r1", bv.GOOD))
    values = [None, 7, -1, 1.5, "", "x", [], {}, [1], {"a": 1}, True, 2**53, "\ud800", "ed25519:" + "0" * 64,
              *(f"{y}T00:00:00.000000000Z" for y in ("0001-01-01", "0999-12-31", "2027-01-14", "2027-02-30", "9999-01-01", "9999-12-31"))]
    for _ in range(1500):
        b = copy.deepcopy(base)
        entries = b["keys"]["keys"]
        for _ in range(rng.randrange(1, 4)):
            odd = copy.deepcopy(rng.choice(base["keys"]["keys"]))
            for name in rng.sample([k for k in odd if k not in ("owner", "role")], rng.randrange(1, 4)):
                if rng.random() < 0.2:
                    del odd[name]
                else:
                    odd[name] = rng.choice(values)
            entries.append(rng.choice([odd, odd, odd, rng.choice(values)]))
        report = reconcile(**b)
        validate(report, "svt.reconciliation-report")
        assert report["counts"]["governing"] == 100 and report["refund"] == "0.000000"


def test_times_read_back_as_they_were_written():
    for text in ("0001-01-01T00:00:00.000000000Z", "0999-12-31T23:59:59.999999999Z", "1969-12-31T23:59:59.000000001Z", "9999-12-31T23:59:59.999999999Z"):
        assert timeutil.render(timeutil.parse(text)) == text
    assert timeutil.parse("9999-12-31T23:59:59.999999999Z") == timeutil.LAST


def test_months_later_stays_inside_the_calendar():
    for text, months, want in (("2028-02-29T01:02:03.000000004Z", 12, "2029-02-28T01:02:03.000000004Z"), ("9998-12-31T00:00:00.000000000Z", 12, "9999-12-31T00:00:00.000000000Z"),
                               ("9999-06-01T00:00:00.000000000Z", 12, "9999-12-31T23:59:59.999999999Z")):
        assert timeutil.render(timeutil.months_later(timeutil.parse(text), months)) == want
