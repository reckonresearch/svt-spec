"""Section 14: provenance labels, strongest first. A derived figure takes the weakest input."""
from __future__ import annotations

from .errors import SvtError

ORDER = ("measured", "configured", "specified", "simulated", "estimated")


def weakest(labels: list[str]) -> str:
    unknown = set(labels) - set(ORDER)
    if unknown or not labels:
        raise SvtError(f"provenance labels must come from {ORDER}; got {sorted(unknown) or 'none'}")
    return max(labels, key=ORDER.index)
