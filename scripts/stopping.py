"""How often a Meter that may stop early fails a Deployment that sits exactly on its floor (Section 10.2).

Exact, by dynamic programming over the number of items passed: no random numbers.
Run: python scripts/stopping.py
"""
from __future__ import annotations

import math
import pathlib
import sys
from decimal import Decimal
from fractions import Fraction

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from svt.numbers import wilson
from svt.params import GRADES, PPM, SUITES, P

STEP = 100


def fails(passed: int, n: int, floor: float) -> bool:
    return wilson(Fraction(passed, n), n, Decimal(P["probe_z"]))[1] < Decimal(str(floor))


def failed(floor: float, looks: list[int]) -> float:
    """Chance that one suite fails at one of these looks, when the true score is the floor."""
    step = looks[0] if len(looks) == 1 else STEP
    gain = [math.comb(step, k) * floor**k * (1 - floor) ** (step - k) for k in range(step + 1)] if step <= STEP else None
    if gain is None:
        cut = next(k for k in range(step + 1) if not fails(k, step, floor))
        return sum(math.exp(math.lgamma(step + 1) - math.lgamma(k + 1) - math.lgamma(step - k + 1)
                            + k * math.log(floor) + (step - k) * math.log(1 - floor)) for k in range(cut))
    alive, n, lost = {0: 1.0}, 0, 0.0
    while n < looks[-1]:
        n += step
        new: dict[int, float] = {}
        for have, p in alive.items():
            for k, q in enumerate(gain):
                if p * q > 1e-15:
                    new[have + k] = new.get(have + k, 0.0) + p * q
        if n in looks:
            cut = next(k for k in range(n + 1) if not fails(k, n, floor)) if n else 0
            lost += sum(p for have, p in new.items() if have < cut)
            new = {have: p for have, p in new.items() if have >= cut}
        alive = new
    return lost


def main() -> None:
    floors = [GRADES["G2"][s] / PPM for s in SUITES]
    for title, looks in (("once, at 1,000 items", [1000]), ("every 100 items from 1,000 to 5,000", list(range(1000, 5001, STEP)))):
        spared = math.prod(1 - failed(f, looks) for f in floors)
        print(f"looking {title}: {1 - spared:.1%} of Deployments exactly on the G2 floor fail")


if __name__ == "__main__":
    main()
