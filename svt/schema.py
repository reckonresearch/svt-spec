"""Load the JSON Schemas and validate documents by their `type`."""
from __future__ import annotations

import functools
import json
import pathlib
from typing import Any

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from .errors import SvtError

DIR = pathlib.Path(__file__).resolve().parent.parent / "schemas"
if not DIR.exists():  # installed as a wheel: schemas ship inside the package
    DIR = pathlib.Path(__file__).resolve().parent / "schemas"


@functools.cache
def _all() -> tuple[dict[str, Any], Registry]:
    docs = [json.loads(p.read_text("utf-8")) for p in sorted(DIR.glob("*.schema.json"))]
    registry = Registry().with_resources((d["$id"], Resource.from_contents(d)) for d in docs)
    return {d["properties"]["type"]["const"]: d for d in docs if "properties" in d}, registry


def types() -> list[str]:
    return sorted(_all()[0])


def validate(doc: Any) -> None:
    schemas, registry = _all()
    kind = doc.get("type") if isinstance(doc, dict) else None
    if kind not in schemas:
        raise SvtError(f"unknown document type {kind!r}; expected one of {', '.join(sorted(schemas))}")
    errors = sorted(Draft202012Validator(schemas[kind], registry=registry).iter_errors(doc),
                    key=lambda e: list(map(str, e.absolute_path)))
    if errors:
        e = errors[0]
        where = "/".join(map(str, e.absolute_path)) or "(document)"
        raise SvtError(f"{kind} is invalid at {where}: {e.message[:300]}")
