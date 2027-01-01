"""Section 10: floor verdicts, the indistinguishability test and the gaming test."""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from typing import Any

from .errors import SvtError
from .numbers import CTX, dec, fmt, wilson
from .params import GRADES, PPM, SUITES, P


def floor_verdict(grade: str, scores: dict[str, dict[str, int]]) -> str:
    """`fail` only when the upper confidence bound on some suite lies below the Grade threshold."""
    if any(scores[s]["tested"] < P["probe_min_items"] for s in SUITES):
        return "insufficient"
    for s in SUITES:
        share = Fraction(scores[s]["passed"], scores[s]["tested"])
        _, upper = wilson(share, scores[s]["tested"], Decimal(P["probe_z"]))
        if upper < dec(Fraction(GRADES[grade][s], PPM)):
            return "fail"
    return "pass"


def probe_rate_ok(probes: int, requests: int) -> bool:
    return requests > 0 and probes * PPM >= requests * P["probe_rate_ppm"]


def blind_test(correct: int, n: int) -> dict[str, Any]:
    """Can a classifier tell probes from traffic? Pass when its accuracy is provably near chance."""
    if n < P["blind_min_n"]:
        raise SvtError(f"the indistinguishability test needs {P['blind_min_n']} samples, got {n}")
    _, upper = wilson(Fraction(correct, n), n)
    return {"accuracy": fmt(Fraction(correct, n)), "upper_95": fmt(upper),
            "indistinguishable": upper <= dec(Fraction(P["blind_max_accuracy_ppm"], PPM))}


def gaming_run(probe: tuple[int, int], control: tuple[int, int]) -> dict[str, Any]:
    """One run of the two-proportion z test. Arms are (passed, tested).

    The control arm is sealed items sent through consenting Buyers' accounts. Scoring higher on
    probes than on controls is the signature of a Seller that recognizes probes.
    """
    (x1, n1), (x2, n2) = probe, control
    if min(n1, n2) < P["gaming_n_per_arm"]:
        raise SvtError(f"each arm needs {P['gaming_n_per_arm']} items")
    pooled = Fraction(x1 + x2, n1 + n2)
    var = pooled * (1 - pooled) * (Fraction(1, n1) + Fraction(1, n2))
    diff = Fraction(x1, n1) - Fraction(x2, n2)
    z = Decimal(0) if var == 0 else CTX.divide(dec(diff), CTX.sqrt(dec(var)))
    return {"z": fmt(z), "flagged": z > Decimal(P["gaming_z"])}


def gaming_finding(runs: list[dict[str, Any]]) -> bool:
    """A finding needs two independent consecutive runs, both flagged."""
    return len(runs) >= 2 and runs[-1]["flagged"] and runs[-2]["flagged"]


LEVELS = ("A0", "A1", "A2", "A3")


def assurance_supported(evidence: dict[str, Any]) -> str | None:
    """The highest Assurance Level the evidence supports (Section 10, table of evidence).

    A2 and A3 both build on A1. A3 does not need A2, so closed weights can reach it.
    """
    if not (evidence["records_reconciled"] and evidence["meter_certified"]):
        return None
    probed = (evidence["floor_verdict"] == "pass" and evidence["probe_rate_met"]
              and evidence["indistinguishable"])
    if not probed:
        return "A0"
    if evidence["attestation_valid"] and evidence["weights_hash_published"]:
        return "A3"
    if evidence["open_weights"] and evidence["verifiable_computation_passed"]:
        return "A2"
    return "A1"


def claim_allowed(level: str, evidence: dict[str, Any], integrity: bool = False) -> bool:
    """May a Seller claim `level`? `integrity` marks a claim of verified integrity, which needs A2."""
    top = assurance_supported(evidence)
    if top is None or LEVELS.index(level) > LEVELS.index(top):
        return False
    if level == "A2" and not (evidence["open_weights"] and evidence["verifiable_computation_passed"]):
        return False
    return not integrity or level in ("A2", "A3")
