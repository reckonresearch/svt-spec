"""How often one probe window flags a seeded quantization in the pilot study (Section 24).

A Deployment scores `drop` below the undamaged model on every suite. The floor is 99% of a reference score that is the
mean of four runs, rounded down, as in R-10.6. Scores are those of a strong model in G2, so that the threshold does not
decide. Two bounds on how runs vary: all of it redrawn in each run (`worst`), or half of it fixed by the items (`half`).
The normal approximation is used. 20,000 windows per setting and a fixed seed. Run: python scripts/pilot_power.py
"""
from __future__ import annotations

import math
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from svt.params import GRADES, PPM, SUITES, P

SCORES, WINDOWS = (0.80, 0.70, 0.88), 20_000


def flagged(drop: float, n: int, within: float) -> float:
    """The share of windows in which at least one suite fails."""
    rng, z, runs, count = random.Random(1), float(P["probe_z"]), P["reference_runs"], 0  # noqa: S311
    for _ in range(WINDOWS):
        bad = False
        for p, suite in zip(SCORES, SUITES, strict=True):
            sd = math.sqrt(p * (1 - p) / n)
            items = rng.gauss(0, sd * math.sqrt(1 - within))
            live = round(n * (p - drop + items + rng.gauss(0, sd * math.sqrt(within)))) / n
            reference = math.floor(n * (p + items + rng.gauss(0, sd * math.sqrt(within / runs)))) / n
            upper = (live + z * z / (2 * n) + z * math.sqrt(live * (1 - live) / n + z * z / (4 * n * n))) / (1 + z * z / n)
            bad = bad or upper < max(GRADES["G2"][suite] / PPM, reference * P["fidelity_ppm"] / PPM)
        count += bad
    return count / WINDOWS


def main() -> None:
    print("items per suite | unchanged | 2.5 points (8-bit) | 5 points (4-bit)      worst / half")
    for n in (1000, 2000, 3000, 4000, 5000, 6000, 8000):
        cells = [f"{flagged(d, n, 1.0):6.1%} / {flagged(d, n, 0.5):6.1%}" for d in (0.0, 0.025, 0.05)]
        print(f"{n:>6} | " + " | ".join(cells))


if __name__ == "__main__":
    main()
