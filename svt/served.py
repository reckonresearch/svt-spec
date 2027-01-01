"""Section 2: the ordered decision list that decides whether a token is a Served Token.

The first rule a token fails is the reason it does not count. The code works token by token
because the Constitution defines the unit token by token; clarity is preferred to speed here.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from .canonical import digest
from .errors import SvtError
from .params import FLOOR_PUBLISHED, FLOOR_VERSION, P, input_band
from .timeutil import parse

SERVED = "SERVED"
UNQUALIFIED = "UNQUALIFIED_DEPLOYMENT"
BELOW_FLOOR = "BELOW_GRADE_FLOOR"
LATE_FIRST = "LATE_FIRST_TOKEN"
SLOW = "SLOW_TOKEN"
OUTSIDE_WINDOW = "OUTSIDE_COMPLETION_WINDOW"
REASONING = "REASONING_BILLED_AS_SERVED"
UNDELIVERED = "UNDELIVERED"
EXCLUDED = "RECORD_EXCLUDED"  # set before this list runs, when the record itself cannot be used
OUTCOMES = (SERVED, EXCLUDED, UNQUALIFIED, BELOW_FLOOR, LATE_FIRST, SLOW, OUTSIDE_WINDOW, REASONING, UNDELIVERED)

DEPLOYMENT_FIELDS = ("model", "version", "precision", "tokenizer", "serving_system", "silicon_class")
MS = 1_000_000


def deployment_id(deployment: dict[str, str]) -> str:
    """Name a Deployment by the hash of its six fields, so any change gives a new name."""
    missing = [f for f in DEPLOYMENT_FIELDS if not deployment.get(f)]
    if missing or set(deployment) != set(DEPLOYMENT_FIELDS):
        raise SvtError(f"a deployment has exactly {DEPLOYMENT_FIELDS}; missing or extra: "
                       f"{missing or sorted(set(deployment) - set(DEPLOYMENT_FIELDS))}")
    return "dep:" + digest(deployment)


def _add_months(day: dt.date, months: int) -> dt.date:
    y, m = divmod(day.year * 12 + day.month - 1 + months, 12)
    last = (dt.date(y + (m == 11), (m + 1) % 12 + 1, 1) - dt.timedelta(days=1)).day
    return dt.date(y, m + 1, min(day.day, last))


def floor_current(published: str, on: str, existing_contract: bool = False) -> bool:
    """A floor version serves new qualifications and labels for 12 months, and a contract that names it until it ends."""
    first = dt.date.fromisoformat(published)
    day = dt.date.fromisoformat(on)
    return first <= day and (existing_contract or day <= _add_months(first, P["floor_renewal_months"]))


def class_ceilings(service_class: str) -> dict[str, int]:
    """The loosest limits a label may declare for a class, in nanoseconds."""
    if service_class == "interactive":
        return {"ttft_base_ns": P["ttft_base_ms"] * MS,
                "ttft_per_input_token_ns": P["ttft_per_input_token_ns"],
                "tpot_ns": P["tpot_ms"] * MS}
    key = {"batch": "batch_window_s", "asynchronous": "async_window_s"}[service_class]
    return {"window_ns": P[key] * 1_000_000_000}


def check_label(label: dict[str, Any]) -> None:
    """Refuse a price label whose limits are looser than its class or whose weights are its own."""
    ceilings = class_ceilings(label["service_class"])
    limits = label["limits"]
    if set(limits) != set(ceilings):
        raise SvtError(f"a {label['service_class']} label declares exactly {sorted(ceilings)}")
    if limits.get("ttft_per_input_token_ns") == 0:
        raise SvtError("the first-token limit must grow with declared prompt length")
    for name, ceiling in ceilings.items():
        if limits[name] > ceiling:
            raise SvtError(f"label limit {name}={limits[name]} is looser than the class ceiling {ceiling}")
    if label["floor_version"] != FLOOR_VERSION:
        raise SvtError(f"this version of the Specification defines floor version {FLOOR_VERSION} only")
    if not floor_current(FLOOR_PUBLISHED, label["issued_at"][:10]):
        raise SvtError(f"the label was issued before floor version {FLOOR_VERSION} was published, or over 12 months after")
    if label["input_weights"] != P["input_weights"]:
        raise SvtError("label input weights differ from the published weights; no venue sets its own")
    if label["deployment_id"] != deployment_id(label["deployment"]):
        raise SvtError("label deployment_id is not the hash of its six deployment fields")


def qualified(entry: dict[str, Any], label: dict[str, Any], at: int) -> bool:
    """Does this registry entry cover the label's Grade and floor at this moment? Suspensions are judged apart."""
    if entry["grade"] != label["grade"] or entry["floor_version"] != label["floor_version"]:
        return False
    return parse(entry["qualified_from"]) <= at < parse(entry["qualified_until"])


@dataclass(frozen=True)
class Context:
    """What the public documents say about one request, before any token is looked at."""
    label: dict[str, Any]
    qualified: bool
    above_floor: bool


def expand(chunks: list[dict[str, Any]]) -> list[int]:
    """One timestamp per token. Tokens that leave together share the moment they left."""
    return [parse(c["at"]) for c in chunks for _ in range(c["tokens"])]


def ttft_limit(limits: dict[str, int], input_tokens: int) -> int:
    return limits["ttft_base_ns"] + limits["ttft_per_input_token_ns"] * input_tokens


def classify(received_at: int, input_tokens: int, times: list[int], total: int, reasoning: int,
             ctx: Context, scale: Fraction = Fraction(1)) -> list[str]:
    """Return the outcome of tokens 1..total. `times` holds the moment each delivered token left.

    `scale` multiplies every limit; it is 1 except when drawing the compliance-cost curve.
    """
    if not ctx.qualified:
        return [UNQUALIFIED] * total
    if not ctx.above_floor:
        return [BELOW_FLOOR] * total
    limits = ctx.label["limits"]
    interactive = ctx.label["service_class"] == "interactive"
    if interactive and times and times[0] - received_at > ttft_limit(limits, input_tokens) * scale:
        return [LATE_FIRST] * total  # the first token sets when the whole response began
    out = []
    for i in range(1, total + 1):
        if i > len(times):  # nothing left the Seller's edge for this token
            out.append(REASONING if i - len(times) <= reasoning else UNDELIVERED)
        elif interactive:
            # Token i is due (i - 1) limits after the first token. A burst after a pause is
            # late only if the tokens in it are late, so chunked delivery is not penalized.
            out.append(SERVED if times[i - 1] - times[0] <= (i - 1) * limits["tpot_ns"] * scale else SLOW)
        else:
            out.append(SERVED if times[i - 1] - received_at <= limits["window_ns"] * scale else OUTSIDE_WINDOW)
    return out


def input_equivalents_ppm(input_tokens: int, cached: int) -> int:
    """Section 5: Served Token equivalents of a request's input, in millionths of a token."""
    band = input_band(input_tokens)
    return (input_tokens - cached) * band["input_ppm"] + cached * band["cached_ppm"]
