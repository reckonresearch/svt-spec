"""How often the 99% test flags a Deployment that runs exactly the reference weights (Section 10.2).

The reference score is a sample as well. `within` is the share of the score's variance that is redrawn in
each run on the same items. 1 is the worst case. The normal approximation is used;
an exact binomial gives up to 11.5% and 3.8% where this gives 10.8% and 3.7%. Each setting uses 40,000 windows and a fixed seed.
Run: python scripts/false_alarms.py
"""
from __future__ import annotations

import math
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from svt.params import GRADES, PPM, SUITES, P

N, WINDOWS = P["probe_min_items"], 40_000


def upper(p: float) -> float:
    z = float(P["probe_z"])
    return (p + z * z / (2 * N) + z * math.sqrt(p * (1 - p) / N + z * z / (4 * N * N))) / (1 + z * z / N)


def flagged(grade: str, scores: tuple[float, ...], runs: int, within: float) -> float:
    rng, count = random.Random(1), 0  # noqa: S311
    floors = [GRADES[grade][s] / PPM for s in SUITES]
    for _ in range(WINDOWS):
        bad = False
        for p, threshold in zip(scores, floors, strict=True):
            v = p * (1 - p) / N
            items = p + rng.gauss(0, math.sqrt(v * (1 - within)))
            live = round(N * (items + rng.gauss(0, math.sqrt(v * within)))) / N
            reference = math.floor(N * (items + rng.gauss(0, math.sqrt(v * within / runs)))) / N
            bad = bad or upper(live) < max(threshold, reference * P["fidelity_ppm"] / PPM)
        count += bad
    return count / WINDOWS


def main() -> None:
    for name, grade, scores in (("the G1 anchors", "G1", (0.483, 0.318, 0.734)), ("the G2 anchors", "G2", (0.664, 0.480, 0.819)),
                                ("a strong model in G2", "G2", (0.80, 0.70, 0.88))):
        for runs in (1, P["reference_runs"]):
            worst, half = (flagged(grade, scores, runs, w) for w in (1.0, 0.5))
            print(f"{name}, {runs} reference run(s): {worst:.1%} of windows at worst, {half:.1%} if half the variance lies between items")


if __name__ == "__main__":
    main()
