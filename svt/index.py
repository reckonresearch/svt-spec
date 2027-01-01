"""Section 17: one Index print from ranked inputs, or a withheld print."""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
from typing import Any

from .errors import SvtError
from .numbers import fmt
from .params import PPM, P

TIERS = ("settled", "executed", "quote")
NOTICE = ("This is a reference print published by Reckon Research under Article IX, Section 7 of The Compute "
          "Constitution. It is not the Index. No contract or instrument shall settle on it.")


def sufficient(inputs: list[dict[str, Any]]) -> bool:
    m = P["index_minimum"]
    volume: Counter[str] = Counter()
    for x in inputs:
        volume[x["seller_group"]] += x["served_tokens"]
    total = sum(volume.values())
    return (len(inputs) >= m["transactions"] and len(volume) >= m["sellers"]
            and len({x["buyer_group"] for x in inputs}) >= m["buyers"] and total > 0
            and max(volume.values()) * PPM <= m["largest_seller_ppm"] * total)


def weighted_median(inputs: list[dict[str, Any]]) -> Fraction:
    """Price at which half the volume trades at or below. Robust to one extreme input."""
    half, run = Fraction(sum(x["served_tokens"] for x in inputs), 2), 0
    for x in sorted(inputs, key=lambda x: Fraction(x["price_usd_per_msvt"])):
        run += x["served_tokens"]
        if run >= half:
            return Fraction(x["price_usd_per_msvt"])
    raise SvtError("no volume behind the inputs")


def price(inputs: list[dict[str, Any]]) -> dict[str, Any]:
    """Settled transactions first; add executed contracts, then quotes, only while inputs fall short."""
    for x in inputs:
        if x["tier"] not in TIERS or x["served_tokens"] <= 0:
            raise SvtError("an input needs a known tier and positive volume")
    used: list[dict[str, Any]] = []
    for tier in TIERS:
        used += [x for x in inputs if x["tier"] == tier]
        if sufficient(used):
            break
    withheld = not sufficient(used)
    total = sum(x["served_tokens"] for x in used)
    mix = {t: fmt(Fraction(sum(x["served_tokens"] for x in used if x["tier"] == t), total)) if total else None
           for t in TIERS}
    return {"withheld": withheld, "price_usd_per_msvt": None if withheld else fmt(weighted_median(used)),
            "inputs_used": len(used), "mix_by_volume": mix}

