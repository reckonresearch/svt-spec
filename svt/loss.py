"""Section 13: loss is stated in four layers, each over its own denominator, and never summed."""
from __future__ import annotations

from fractions import Fraction
from typing import Any

from .errors import SvtError
from .numbers import fmt
from .provenance import weakest

LAYERS = ("unallocated", "idle", "configuration", "placement")
DENOMINATORS = {"unallocated": "capacity leased", "idle": "capacity allocated",
                "configuration": "output of the same silicon at its best measured configuration",
                "placement": "output per dollar of the best-suited class of silicon"}


def accounting(layers: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Each layer is {lost, base, unit, provenance}. All four must be stated, as `null` if unknown."""
    if set(layers) != set(LAYERS):
        raise SvtError(f"state every layer, {LAYERS}; give null for one that was not measured")
    rates: dict[str, Any] = {}
    for name in LAYERS:
        layer = layers[name]
        if layer is None:
            rates[name] = None
            continue
        lost, base = Fraction(layer["lost"]), Fraction(layer["base"])
        if base <= 0 or not 0 <= lost <= base:
            raise SvtError(f"layer {name}: lost must lie between 0 and its denominator")
        rates[name] = {"rate": fmt(lost / base), "denominator": DENOMINATORS[name], "unit": layer["unit"],
                       "provenance": layer["provenance"]}
    combined = None
    if all(layers[n] is not None for n in LAYERS):
        keep = Fraction(1)
        for n in LAYERS:
            keep *= 1 - Fraction(layers[n]["lost"]) / Fraction(layers[n]["base"])
        combined = {"rate": fmt(1 - keep), "rule": "1 - product over layers of (1 - rate)",
                    "provenance": weakest([layers[n]["provenance"] for n in LAYERS])}
    return {"layers": rates, "combined": combined}
