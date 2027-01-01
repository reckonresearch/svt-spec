"""RFC 3339 UTC timestamps with exactly nine fractional digits, as integer nanoseconds."""
from __future__ import annotations

import datetime as dt
import functools
import re

from .errors import SvtError

_RE = re.compile(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)\.(\d{9})Z", re.ASCII)
_EPOCH = dt.datetime(1970, 1, 1)  # naive on purpose: every value here is UTC
NS = 1_000_000_000


@functools.lru_cache(maxsize=65536)  # each time is read by the schema and again by each count
def parse(ts: str) -> int:
    """Nanoseconds since 1970-01-01T00:00:00Z. Integers only: floats lose nanoseconds."""
    m = _RE.fullmatch(ts)
    if not m:
        raise SvtError(f"timestamp {ts!r} is not RFC 3339 UTC with nine fractional digits")
    *parts, frac = m.groups()
    try:
        d = dt.datetime(*map(int, parts)) - _EPOCH
    except ValueError as exc:  # includes second 60, which the Specification excludes
        raise SvtError(f"timestamp {ts!r} is not a valid date and time: {exc}") from exc
    return (d.days * 86400 + d.seconds) * NS + int(frac)


def render(ns: int) -> str:
    sec, frac = divmod(ns, NS)
    return f"{_EPOCH + dt.timedelta(seconds=sec):%Y-%m-%dT%H:%M:%S}.{frac:09d}Z"
