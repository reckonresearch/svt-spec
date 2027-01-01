"""Section 10: floor verdicts, blind and gaming tests, and the Assurance Levels they support."""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from typing import Any

from .errors import SvtError
from .numbers import CTX, dec, fmt, wilson
from .params import GRADES, PPM, SUITES, P
from .timeutil import NS, parse


def floor_verdict(grade: str, scores: dict[str, dict[str, int]]) -> str:
    """`fail` when, on some suite, the score is provably below the floor.

    The floor is the higher of the Grade's threshold and 99% of what the reference run scored on
    the same items, so a strong model cannot be cut back to its Grade's threshold unseen. Closed weights
    have no reference, and only the threshold applies.
    """
    if any(scores[s]["tested"] < P["probe_min_items"] for s in SUITES):
        return "insufficient"
    for s in SUITES:
        n = scores[s]["tested"]
        _, upper = wilson(Fraction(scores[s]["passed"], n), n, Decimal(P["probe_z"]))
        floor = max(Fraction(GRADES[grade][s], PPM), Fraction((scores[s]["reference_passed"] or 0) * P["fidelity_ppm"], n * PPM))
        if upper < dec(floor):
            return "fail"
    return "pass"


def qualifies(grade: str, scores: dict[str, dict[str, int]]) -> bool:
    """R-6.6: every score meets the Grade's threshold, and nothing shows a loss against the reference."""
    return (all(scores[s]["passed"] * PPM >= GRADES[grade][s] * scores[s]["tested"] for s in SUITES)
            and floor_verdict(grade, scores) == "pass")


def probe_rate_ok(probes: int, requests: int) -> bool:
    return requests > 0 and probes * PPM >= requests * P["probe_rate_ppm"]


def check_result(r: dict[str, Any]) -> None:
    """Refuse a probe result whose numbers cannot all be true."""
    b, c, s = r["blind_test"], r["blind_control"], r["scores"].values()
    if (b["correct"] > b["samples"] or c["correct"] > c["samples"]
            or any(max(x["passed"], x["reference_passed"] or 0) > x["tested"] for x in s)
            or (r["integrity"] or {}).get("failures", 0) > (r["integrity"] or {}).get("samples", 0)
            or r["probes_sent"] > r["requests_observed"] or any(x["tested"] > r["items_registered"] for x in s)
            or len({x["reference_passed"] is None for x in s}) > 1  # a model has a reference on every suite or on none
            or sum(x["tested"] for x in s) > r["probes_sent"]  # each item is a probe of its own
            or parse(r["window"]["end"]) - parse(r["window"]["start"]) > P["probe_window_max_days"] * 86400 * NS
            or not parse(r["window"]["start"]) < parse(r["window"]["end"]) <= parse(r["issued_at"])):
        raise SvtError("probe result is impossible: a part exceeds its whole, or the window is empty, too long or not yet over")
    check_close(r)


def check_close(r: dict[str, Any]) -> None:
    """R-10.1: a window ends when its items are scored, after 31 days, or with its Deployment. Nothing else closes it."""
    scored = all(x["tested"] == r["items_registered"] for x in r["scores"].values())
    full = parse(r["window"]["end"]) - parse(r["window"]["start"]) == P["probe_window_max_days"] * 86400 * NS
    if (r["closed_by"] == "complete") != scored or (r["closed_by"] == "time" and not full):
        raise SvtError("a probe window was closed before its items were scored or its time was up, or gives the wrong reason")


def sound(result: dict[str, Any]) -> bool:
    """R-10.1, R-10.4 and R-10.8: enough probes, hard to tell from other traffic, that moved some token."""
    b, c, d = result["blind_test"], result["blind_control"], result["delivery"]
    return (max(d["tokens_logged"], d["tokens_received"]) > 0
            and probe_rate_ok(result["probes_sent"], result["requests_observed"])
            and c["samples"] >= P["blind_min_n"] and c["correct"] * PPM >= c["samples"] * P["blind_control_ppm"]
            and b["samples"] >= P["blind_min_n"] and blind_test(b["correct"], b["samples"])["indistinguishable"])


def verdict(result: dict[str, Any]) -> str:
    """The verdict of one probe result. Too few probes, or easy ones to spot, cannot pass it, and do not excuse a failure."""
    if any(x["tested"] < result["items_registered"] for x in result["scores"].values()):
        return "insufficient"  # stopped early: looking often and stopping on a bad run would fail honest Sellers
    found = floor_verdict(result["grade"], result["scores"])
    return "insufficient" if found == "pass" and not sound(result) else found


def blind_test(correct: int, n: int) -> dict[str, Any]:
    """Can a classifier tell probes from traffic? Pass when its accuracy is provably near chance."""
    if n < P["blind_min_n"]:
        raise SvtError(f"the indistinguishability test needs {P['blind_min_n']} samples, got {n}")
    lower, upper = wilson(Fraction(correct, n), n)
    most = Fraction(P["blind_max_accuracy_ppm"], PPM)
    return {"accuracy": fmt(Fraction(correct, n)), "lower_95": fmt(lower), "upper_95": fmt(upper),
            "indistinguishable": dec(1 - most) <= lower and upper <= dec(most)}  # always wrong tells as much as always right


def _pooled_z(a: tuple[int, int], b: tuple[int, int]) -> Decimal:
    (x1, n1), (x2, n2) = a, b
    pooled = Fraction(x1 + x2, n1 + n2)
    var = pooled * (1 - pooled) * (Fraction(1, n1) + Fraction(1, n2))
    diff = Fraction(x1, n1) - Fraction(x2, n2)
    return Decimal(0) if var == 0 else CTX.divide(dec(diff), CTX.sqrt(dec(var)))


def gaming_run(probe: tuple[int, int], control: tuple[int, int], reference_probe: tuple[int, int],
               reference_control: tuple[int, int]) -> dict[str, Any]:
    """One run of the two-proportion z test. Arms are (passed, tested).

    Scoring higher on ordinary probes than on wrapped ones is the signature of a Seller that recognizes probes.
    The reference run answers both arms too: where it shows a gap, the wrapping did it, and the run says nothing.
    """
    if min(probe[1], control[1]) < P["gaming_n_per_arm"]:
        raise SvtError(f"each arm needs {P['gaming_n_per_arm']} items")
    if (probe[1], control[1]) != (reference_probe[1], reference_control[1]):
        raise SvtError("the reference run answers every item of both arms")
    if any(not 0 <= passed <= tested for passed, tested in (probe, control, reference_probe, reference_control)):
        raise SvtError("an arm cannot pass more items than it holds, or fewer than none")
    z, limit = _pooled_z(probe, control), Decimal(P["gaming_z"])
    valid = abs(_pooled_z(reference_probe, reference_control)) <= limit
    return {"z": fmt(z), "valid": valid, "flagged": valid and z > limit}


def gaming_finding(runs: list[dict[str, Any]]) -> bool:
    """A finding needs consecutive independent runs, all flagged. A later clean run does not undo it."""
    need = P["gaming_runs"]
    flags = [r["flagged"] for r in runs if r["valid"]]
    return any(all(flags[i:i + need]) for i in range(len(flags) - need + 1))


def supported_levels(results: list[dict[str, Any]], label: dict[str, Any]) -> set[str]:
    """Assurance Levels that the probe results support, for traffic wholly inside their windows.

    Empty results leave A0: a certified Meter reconciled the records, and quality is declared.
    """
    levels = {"A0"}
    if not results or any(verdict(r) != "pass" or r["grade"] != label["grade"]
                          or r["floor_version"] != label["floor_version"] for r in results):
        return levels
    levels.add("A1")
    checks = [r["integrity"] for r in results]
    if label["open_weights"] and all(
            c and c["kind"] == "verifiable-computation" and c["samples"] >= P["a2_min_samples"] and c["failures"] == 0 for c in checks):
        levels.add("A2")
    if label["weights_sha256"] and all(
            c and c["kind"] == "attestation" and c["weights_sha256"] == label["weights_sha256"] for c in checks):
        levels.add("A3")
    return levels


def claim_allowed(level: str, levels: set[str], verified_integrity: bool = False) -> bool:
    """May a party claim `level`? A claim of verified integrity needs A2 or A3."""
    return level in levels and (not verified_integrity or level in ("A2", "A3"))
