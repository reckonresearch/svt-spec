"""Section 1: conformance statements, which cover the rules that no record can prove.

Custody of a key or a firewall between two teams cannot be computed from a log. Such rules are
marked `declared` in the Specification. A party states that it meets each, with evidence a
certifier can inspect. This module checks that the statement is complete, not that it is true.
"""
from __future__ import annotations

import json
import pathlib
from typing import Any

from .errors import SvtError
from .schema import validate

_FILE = pathlib.Path(__file__).parent / "rules.json"


def rules() -> list[dict[str, Any]]:
    """Every normative rule, generated from SPEC.md by scripts/build_docs.py."""
    return json.loads(_FILE.read_text("utf-8"))


def declared_rules(role: str) -> set[str]:
    return {r["id"] for r in rules() if "declared" in r["check"] and role in r["roles"]}


def check_statement(doc: dict[str, Any]) -> None:
    validate(doc, "svt.conformance-statement")
    stated = {r["id"]: r for r in doc["rules"]}
    need = declared_rules(doc["role"])
    met = {i for i, r in stated.items() if r["met"]}
    missing = sorted(need - met, key=lambda i: [int(x) for x in i[2:].split(".")])
    if missing:
        raise SvtError(f"statement does not show that {doc['role']} meets {', '.join(missing)}")
    if doc["vectors"]["failed"] or doc["vectors"]["passed"] < 1:
        raise SvtError("statement reports failing or missing test vectors")
