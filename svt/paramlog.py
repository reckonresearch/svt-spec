"""Section 18: a hash-chained log of every change to a Meter's measurement parameters."""
from __future__ import annotations

from typing import Any

from .canonical import digest
from .errors import SvtError

GENESIS = "0" * 64


def append(log: list[dict[str, Any]], at: str, parameter: str, old: str, new: str, approvers: list[str],
           ) -> list[dict[str, Any]]:
    """Return the log with one more entry. Each entry holds the digest of the one before it."""
    entry = {"at": at, "parameter": parameter, "old": old, "new": new, "approvers": approvers,
             "previous": digest(log[-1]) if log else GENESIS}
    return [*log, entry]


def check(log: list[dict[str, Any]], head: str) -> None:
    """Raise unless the chain is unbroken, ends at the published head and every entry has two approvers."""
    previous = GENESIS
    for n, entry in enumerate(log):
        if entry["previous"] != previous:
            raise SvtError(f"entry {n} does not follow from the one before it: the log was altered")
        if len(set(entry["approvers"])) < 2:
            raise SvtError(f"entry {n} was approved by fewer than two parties")
        previous = digest(entry)
    if previous != head:
        raise SvtError("the log does not end at the published head")
