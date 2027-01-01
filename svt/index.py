"""Section 17: one Index print from ranked inputs, or a withheld print."""
from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
from typing import Any

from .errors import SvtError
from .numbers import fmt
from .params import PPM, P

TIERS = ("settled", "executed", "quote")
NOTICE = ("This is a reference print published by Reckon Research under Article IX, Section 7 of The Compute "
          "Constitution. It is not the Index. No contract or instrument shall settle on it.")


def normalize(x: dict[str, Any]) -> dict[str, Any]:
    """Restate one input in reference tokens: volume times the factor, price over the factor (R-17.3)."""
    factor = Fraction(x["tokenizer_factor"])
    if x["tier"] not in TIERS or x["served_tokens"] <= 0 or factor <= 0:
        raise SvtError("an input needs a known tier, positive volume and a positive tokenizer factor")
    return {**x, "volume": x["served_tokens"] * factor, "price": Fraction(x["price_usd_per_msvt"]) / factor,
            "task_price": (Fraction(x["price_usd_per_msvt"]) * Fraction(x["served_tokens_per_task"])
                           + Fraction(x["reasoning_price_usd_per_million"]) * Fraction(x["reasoning_tokens_per_task"])) / PPM}


def input_price(label_price: str, charged: str, gross: str) -> str:
    """R-17.11: the label's price, less any discount on the invoice."""
    c, g = Fraction(charged), Fraction(gross)
    return fmt(Fraction(label_price) * (min(Fraction(1), c / g) if g else Fraction(1)))


def sufficient(inputs: list[dict[str, Any]]) -> bool:
    m = P["index_minimum"]
    volume: dict[str, Fraction] = defaultdict(Fraction)
    for x in inputs:
        volume[x["seller_group"]] += x["volume"]
    bought: dict[str, Fraction] = defaultdict(Fraction)
    for x in inputs:
        if x["buyer_group"] is not None:  # a firm quote has no Buyer yet
            bought[x["buyer_group"]] += x["volume"]
    total = sum(volume.values())
    return (len(inputs) >= m["transactions"] and len(volume) >= m["sellers"]
            and len(bought) >= m["buyers"] and total > 0 and max(bought.values()) * PPM < m["largest_buyer_ppm"] * sum(bought.values())
            and max(volume.values()) * PPM < m["largest_seller_ppm"] * total)


def weighted_median(inputs: list[dict[str, Any]], key: str = "price") -> Fraction:
    """Price at which half the volume trades at or below. Robust to one extreme input."""
    half, run = sum((x["volume"] for x in inputs), Fraction(0)) / 2, Fraction(0)
    for x in sorted(inputs, key=lambda x: x[key]):
        run += x["volume"]
        if run >= half:
            return x[key]
    raise SvtError("no volume behind the inputs")


def price(raw: list[dict[str, Any]], certificates: list[str]) -> dict[str, Any]:
    """Settled transactions first; add executed contracts, then quotes, only while inputs fall short."""
    if len({(x["grade"], x["service_class"], x["assurance_level"]) for x in raw}) > 1:
        raise SvtError("one print covers one Grade, one Service Class and one Assurance Level")
    # Settled volume counts only when a certified Meter's report stands behind it.
    inputs = [normalize(x) for x in raw if x["tier"] != "settled" or x["meter_certificate"] in certificates]
    inputs = [x for x in inputs if x["seller_group"] != x["buyer_group"]]  # a sale to oneself shows no price
    used: list[dict[str, Any]] = []
    for tier in TIERS:
        used += [x for x in inputs if x["tier"] == tier]
        if sufficient(used):
            break
    withheld = not sufficient(used)
    total = sum((x["volume"] for x in used), Fraction(0))
    mix = {t: fmt(sum((x["volume"] for x in used if x["tier"] == t), Fraction(0)) / total) if total else None
           for t in TIERS}
    return {"withheld": withheld, "price_usd_per_msvt": None if withheld else fmt(weighted_median(used)),
            "price_usd_per_compliant_task": None if withheld else fmt(weighted_median(used, "task_price")),
            "inputs_used": len(used), "mix_by_volume": mix}

