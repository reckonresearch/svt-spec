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
    if Fraction(x["served_tokens_per_task"]) <= 0 or Fraction(x["reasoning_tokens_per_task"]) < 0:
        raise SvtError("an input needs a positive number of Served Tokens per Compliant Task, and no negative one of Reasoning Tokens")
    if x["tier"] not in TIERS or x["served_tokens"] <= 0 or factor <= 0:
        raise SvtError("an input needs a known tier, positive volume and a positive tokenizer factor")
    return {**x, "volume": x["served_tokens"] * factor, "price": Fraction(x["price_usd_per_msvt"]) / factor,
            "task_price": (Fraction(x["price_usd_per_msvt"]) * Fraction(x["served_tokens_per_task"])
                           + Fraction(x["reasoning_price_usd_per_million"]) * Fraction(x["reasoning_tokens_per_task"])) / PPM}


def input_price(label_price: str, charged: str, refund: str, additional_charge: str, net_charge: str) -> str:
    """R-17.11: a price on the label, less any discount, from the members of a reconciliation report.

    Paid over owed, not charged over claimed: a Seller that rightly leaves late tokens off its invoice gives no discount.
    """
    net = Fraction(net_charge)
    if net == 0:
        raise SvtError("nothing was owed, so there is no price")
    paid = Fraction(charged) - Fraction(refund) + Fraction(additional_charge)
    if min(paid, net, *map(Fraction, (charged, refund, additional_charge))) < 0:
        raise SvtError("no report holds these amounts: one is negative, or more was refunded than paid")
    if net - paid <= Fraction(2, PPM):  # four amounts, each rounded by at most half a millionth
        paid = net
    return fmt(Fraction(label_price) * min(Fraction(1), paid / net))


def sufficient(inputs: list[dict[str, Any]]) -> bool:
    m = P["index_minimum"]
    volume: dict[str, Fraction] = defaultdict(Fraction)
    for x in inputs:
        volume[x["seller_group"]] += x["volume"]
    bought: dict[str, Fraction] = defaultdict(Fraction)
    for x in inputs:
        if x["buyer_group"] is not None:
            bought[x["buyer_group"]] += x["volume"]
    total = sum(volume.values())
    return (len({x["evidence_digest"] for x in inputs}) >= m["transactions"] and len(volume) >= m["sellers"]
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
    if any((x["tier"] == "quote") != (x["buyer_group"] is None) for x in raw):
        raise SvtError("a trade names its Buyer, and a quote has none")
    for x in raw:  # an impossible input is refused even where it would be left out
        normalize(x)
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
    fee = fmt(sum((x["volume"] for x in used if x["has_reservation_fee"]), Fraction(0)) / total) if total else None
    return {"withheld": withheld, "price_usd_per_msvt": None if withheld else fmt(weighted_median(used)),
            "price_usd_per_compliant_task": None if withheld else fmt(weighted_median(used, "task_price")),
            "inputs_used": len(used),
            "volume_with_reservation_fee": fee, "mix_by_volume": mix}

