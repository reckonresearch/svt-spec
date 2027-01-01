"""Every number the code uses, read from params.json. Appendix A is generated from the same file."""
from __future__ import annotations

import json
import pathlib
from fractions import Fraction
from typing import Any

_RAW = json.loads((pathlib.Path(__file__).parent / "params.json").read_text("utf-8"))
SCHEDULE: dict[str, Any] = {p["id"]: p["value"] for p in _RAW["schedule"]}
PROVISIONAL: dict[str, Any] = {p["id"]: p["value"] for p in _RAW["provisional"]}
P: dict[str, Any] = {**SCHEDULE, **PROVISIONAL}
RAW = _RAW
PPM = 1_000_000
MULTIPLIERS = [Fraction(m) for m in P["curve_multipliers"]]
SUITES = ("mmlu_pro", "gpqa_diamond", "ifeval")
GRADES = {g["grade"]: {s: g[f"{s}_ppm"] for s in SUITES} for g in P["grades"]}
FLOOR_VERSION, FLOOR_PUBLISHED = "2027.1", "2027-01-05"

# Bytes per reference token, derived by scripts/build_docs.py from data/udhr_bytes.json.
BAND_DIVISORS = {k: Fraction(v) for k, v in _RAW.get("band_divisors", {}).items()}


def input_band(input_tokens: int) -> dict[str, Any]:
    """The context band of a request: one band for the whole request, set by its input length."""
    for band in P["input_weights"]:
        if band["max_input_tokens"] is None or input_tokens <= band["max_input_tokens"]:
            return band
    raise AssertionError("the last band has no upper limit")
