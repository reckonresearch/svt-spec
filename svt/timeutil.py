"""RFC 3339 UTC timestamps with exactly nine fractional digits, as integer nanoseconds."""
from __future__ import annotations

import calendar
import datetime as dt
import functools
import re

from .errors import SvtError

_RE = re.compile(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)\.(\d{9})Z", re.ASCII)
_EPOCH = dt.datetime(1970, 1, 1)  # naive on purpose: every value here is UTC
NS = 1_000_000_000
LAST = (253_402_300_800 * NS) - 1  # the last moment of the year 9999, and of the format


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
    """The inverse of `parse`. isoformat writes four digits of the year everywhere; strftime leaves that to the platform."""
    sec, frac = divmod(ns, NS)
    return f"{(_EPOCH + dt.timedelta(seconds=sec)).isoformat()}.{frac:09d}Z"


def months_later(ns: int, months: int) -> int:
    """The same day and time of day so many calendar months on, or the last day of that month if it is shorter. No later than LAST."""
    days, rest = divmod(ns, 86400 * NS)
    day = dt.date(1970, 1, 1) + dt.timedelta(days=days)
    n = day.month - 1 + months
    year, month = day.year + n // 12, n % 12 + 1
    if year > 9999:
        return LAST
    there = dt.date(year, month, min(day.day, calendar.monthrange(year, month)[1]))
    return (there - dt.date(1970, 1, 1)).days * 86400 * NS + rest
