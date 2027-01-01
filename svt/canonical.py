"""JSON Canonicalization Scheme (RFC 8785) and strict JSON parsing.

Why this exists: two parties must hash and sign the same bytes for the same record.
RFC 8785 fixes key order (UTF-16 code units), string escaping and number formatting.
"""
from __future__ import annotations

import functools
import hashlib
import json
import math
from typing import Any

from .errors import CanonicalError

MAX_DEPTH = 64  # arrays and objects inside one another, the outermost included
MAX_SAFE_INTEGER = 2**53 - 1  # I-JSON (RFC 7493): larger integers do not survive IEEE 754


@functools.lru_cache(maxsize=65536)  # member names and identifiers repeat on every line of a log
def _string(s: str) -> str:
    try:
        s.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise CanonicalError("string holds a lone surrogate, which has no UTF-8 form") from exc
    # json.dumps with ensure_ascii=False escapes exactly the set RFC 8785 requires:
    # quote, backslash, \b \t \n \f \r, and other controls as lowercase \u00xx.
    return json.dumps(s, ensure_ascii=False)


def _number(x: float | int) -> str:
    if isinstance(x, int):
        if abs(x) > MAX_SAFE_INTEGER:
            raise CanonicalError(f"integer {x} exceeds 2^53 - 1; carry it as a string")
        return str(x)
    if not math.isfinite(x):
        raise CanonicalError("NaN and Infinity are not JSON numbers")
    if x == 0:
        return "0"  # also maps -0 to 0, as ECMAScript does
    sign = "-" if x < 0 else ""
    # repr gives the shortest digits that round-trip, which is what ECMAScript prints.
    mantissa, _, exp = repr(abs(x)).partition("e")
    whole, _, frac = mantissa.partition(".")
    frac = "" if frac == "0" else frac
    digits = (whole + frac).lstrip("0")
    leading = len(whole + frac) - len(digits)
    point = len(whole) - leading + int(exp or 0)  # position of the decimal point
    digits = digits.rstrip("0")
    k = len(digits)
    if k <= point <= 21:
        body = digits + "0" * (point - k)
    elif 0 < point <= 21:
        body = digits[:point] + "." + digits[point:]
    elif -6 < point <= 0:
        body = "0." + "0" * -point + digits
    else:
        e = point - 1
        body = digits[0] + ("." + digits[1:] if k > 1 else "") + f"e{'+' if e >= 0 else '-'}{abs(e)}"
    return sign + body


def _encode(v: Any, depth: int = 0) -> str:
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, str):
        return _string(v)
    if isinstance(v, (int, float)):
        return _number(v)
    if depth == MAX_DEPTH:
        raise CanonicalError(f"nested more than {MAX_DEPTH} levels deep")
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(_encode(x, depth + 1) for x in v) + "]"
    if isinstance(v, dict):
        if not all(isinstance(k, str) for k in v):
            raise CanonicalError("object keys must be strings")
        keys = sorted(v, key=lambda k: k.encode("utf-16-be", "surrogatepass"))
        return "{" + ",".join(_string(k) + ":" + _encode(v[k], depth + 1) for k in keys) + "}"
    raise CanonicalError(f"{type(v).__name__} has no JSON form")


def canonicalize(value: Any) -> bytes:
    """Return the RFC 8785 canonical UTF-8 bytes of a JSON value."""
    return _encode(value).encode("utf-8")


def digest(value: Any) -> str:
    """Lowercase hex SHA-256 of the canonical form."""
    return hashlib.sha256(canonicalize(value)).hexdigest()


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise CanonicalError(f"duplicate key {k!r}: two readers could see two records")
        out[k] = v
    return out


def _reject_constant(name: str) -> None:
    raise CanonicalError(f"{name} is not a JSON number")


def _float(text: str) -> float | int:
    """10.0 and 1e1 are the integer 10: JSON Schema and RFC 8785 treat all three spellings alike."""
    x = float(text)
    return int(x) if x.is_integer() and abs(x) <= MAX_SAFE_INTEGER else x


def _int(text: str) -> int:
    """Python refuses to read an integer of more than 4,300 digits, which would make the whole file unreadable.
    Any integer past 2^53 - 1 has no canonical form, so a stand-in of that kind has the same effect."""
    return int(text) if len(text) <= 20 else 2**64


def loads(text: str | bytes) -> Any:
    """Parse JSON in UTF-8, rejecting duplicate keys, non-finite numbers and a byte order mark."""
    try:
        text = text.decode("utf-8") if isinstance(text, bytes) else text
        return json.loads(text, object_pairs_hook=_no_duplicates, parse_constant=_reject_constant, parse_float=_float,
                          parse_int=_int)
    except CanonicalError:
        raise
    except (ValueError, RecursionError) as exc:  # bad JSON, bad UTF-8, thousands of digits, deep nesting
        raise CanonicalError(f"not valid JSON: {exc}") from exc
