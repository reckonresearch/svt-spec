"""Load the JSON Schemas and validate documents by their `type`."""
from __future__ import annotations

import functools
import json
import pathlib
import re
from collections.abc import Iterator
from typing import Any

from jsonschema import Draft202012Validator, ValidationError
from jsonschema.validators import extend

from .errors import SvtError
from .timeutil import parse

DIR = pathlib.Path(__file__).resolve().parent.parent / "schemas"
if not DIR.exists():  # installed as a wheel: schemas ship inside the package
    DIR = pathlib.Path(__file__).resolve().parent / "schemas"


def _pattern(_: Any, pattern: str, value: Any, __: Any) -> Iterator[ValidationError]:
    """JSON Schema uses ECMA-262, where $ is the end of the string. In Python it also matches before a final newline."""
    if isinstance(value, str) and not re.search(pattern.removesuffix("$") + r"\Z", value):
        yield ValidationError(f"{value!r} does not match {pattern!r}")
    elif isinstance(value, str) and pattern.endswith(r"\.[0-9]{9}Z$"):
        try:
            parse(value)
        except SvtError as exc:
            yield ValidationError(str(exc))


Validator = extend(Draft202012Validator, {"pattern": _pattern})


def _inline(node: Any, home: str, docs: dict[str, Any]) -> Any:
    """Replace every $ref by what it names. One flat schema is checked in one pass and by one set of rules:
    following a reference at run time is slow, and would fall back to the library's own `pattern`."""
    if isinstance(node, list):
        return [_inline(x, home, docs) for x in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        name, _, pointer = node["$ref"].partition("#")
        home = name or home
        target = docs[home]
        for part in filter(None, pointer.split("/")):
            target = target[part]
        return _inline({k: v for k, v in target.items() if k not in ("$defs", "$schema", "$id")}, home, docs)
    return {k: _inline(v, home, docs) for k, v in node.items() if k != "$defs"}


@functools.cache
def _all() -> dict[str, Any]:
    docs = {d["$id"]: d for d in (json.loads(p.read_text("utf-8")) for p in sorted(DIR.glob("*.schema.json")))}
    return {d["properties"]["type"]["const"]: Validator(_inline(d, d["$id"], docs)) for d in docs.values() if "properties" in d}


def types() -> list[str]:
    return sorted(_all())


def validate(doc: Any, expected: str | None = None) -> None:
    """Check a document against the schema its `type` names. `expected` is the one type that belongs where it was found."""
    schemas = _all()
    kind = doc.get("type") if isinstance(doc, dict) else None
    if not isinstance(kind, str) or kind not in schemas:
        raise SvtError(f"unknown document type {kind!r}; expected one of {', '.join(sorted(schemas))}")
    if expected is not None and kind != expected:
        raise SvtError(f"a {kind} stands where a {expected} belongs")
    errors = sorted(schemas[kind].iter_errors(doc),
                    key=lambda e: list(map(str, e.absolute_path)))
    if errors:
        e = errors[0]
        where = "/".join(map(str, e.absolute_path)) or "(document)"
        raise SvtError(f"{kind} is invalid at {where}: {e.message[:300]}")
