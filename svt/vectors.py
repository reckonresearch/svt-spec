"""Run conformance vectors. Each vector names an operation, its input and what must come out.

`expect` is compared member by member, so a vector states only what it tests. An expectation of
{"error": true} means the input must be refused; `reference_message` is the text this
implementation gives and does not bind others.
"""
from __future__ import annotations

import hashlib
import pathlib
from collections.abc import Callable
from fractions import Fraction
from typing import Any

from . import canonical, convert, cuw, index, loss, notices, paramlog, probes, provenance, reasoning, reconcile, scoring, served, sign
from . import conform as conformance
from .errors import SvtError
from .numbers import fmt
from .schema import validate
from .served import Context, check_label, classify, deployment_id, expand, input_equivalents_ppm
from .timeutil import parse


def _classify(x: dict[str, Any]) -> Any:
    ctx = Context(label={"service_class": x["service_class"], "limits": x["limits"]},
                  qualified=x["qualified"], above_floor=x["above_floor"])
    times = expand(x["deliveries"])
    return classify(parse(x["received_at"]), x["input_tokens"], times, max(x["claimed"], len(times)),
                    x["reasoning_count"], ctx)


def _reasoning(x: dict[str, Any]) -> Any:
    leaves = [reasoning.leaf(i, bytes.fromhex(t["salt"]), bytes.fromhex(t["fingerprint"]))
              for i, t in enumerate(x["tokens"])]
    root = reasoning.commit(leaves)
    i = x["open"]
    salt, fingerprint = (bytes.fromhex(x["tokens"][i][k]) for k in ("salt", "fingerprint"))
    path = reasoning.prove(leaves, i)
    table = frozenset(bytes.fromhex(r) for r in x["embedding_rows"])
    return {"root": root, "path": path,
            "opens": reasoning.verify(root, len(leaves), i, salt, fingerprint, path, table),
            "opens_with_wrong_count": reasoning.verify(root, len(leaves) + 1, i, salt, fingerprint, path, table)}


def _valid(doc: dict[str, Any], kind: str) -> dict[str, Any]:
    """Whatever this implementation produces must pass its own schema. A failure here is a fault, not a refusal."""
    try:
        validate(doc, kind)
    except SvtError as exc:
        raise AssertionError(f"an invalid {kind} was produced: {exc}") from exc
    return doc


def _reconcile(x: dict[str, Any]) -> Any:
    report = reconcile.reconcile(**x)
    _valid(report, "svt.reconciliation-report")
    return {**report, "report_digest": canonical.digest(report), "codes": [f["code"] for f in report["findings"]]}


def _ok(fn: Callable[..., Any], *args: Any, **kw: Any) -> str:
    fn(*args, **kw)
    return "ok"


def _goodput(x: dict[str, Any]) -> Any:
    if "measure" in x:
        return convert.from_availability(x["measure"])
    return convert.goodput(x["loads"], x["seconds"], x.get("attainment_ppm"))


def _gaming(x: dict[str, Any]) -> Any:
    runs = [probes.gaming_run(*(tuple(r[k]) for k in ("probe", "control", "reference_probe", "reference_control"))) for r in x["runs"]]
    return {"runs": runs, "finding": probes.gaming_finding(runs)}


def _log(x: dict[str, Any]) -> Any:
    from .cli import parse_jsonl
    docs = parse_jsonl(x["text"].encode(), "log", skip_bad=True)
    return {"documents": len(reconcile._digests(docs)), "digest": reconcile.log_digest(docs)}


OPS: dict[str, Callable[[dict[str, Any]], Any]] = {
    "classify": _classify,
    "reconcile": _reconcile,
    "cuw": lambda x: _valid(cuw.figure(x["declaration"], **x["bundle"], task_results=x.get("task_results")),
                            "svt.cost-of-useful-work-figure"),
    "compare": lambda x: cuw.compare(x["a"], x["b"]),
    "validate": lambda x: _ok(validate, x),
    "settle_again": lambda x: _valid(reconcile.settle_again(x["first"], x["again"]), "svt.reconciliation-report"),
    "parse": lambda x: canonical.loads(x["text"]),
    "log": _log,
    "canonicalize": lambda x: {"canonical": canonical.canonicalize(canonical.loads(x["json"])).decode(),
                               "sha256": canonical.digest(canonical.loads(x["json"]))},
    "verify_signature": lambda x: _ok(sign.verify, x["document"], x["key_list"], x["role"]),
    "check_key_list": lambda x: _ok(notices.check_key_list, x),
    "check_label": lambda x: _ok(check_label, x),
    "deployment_id": lambda x: deployment_id(x),
    "input_equivalents": lambda x: fmt(Fraction(input_equivalents_ppm(x["input_tokens"], x["cached"]), 10**6)),
    "reasoning": _reasoning,
    "qualification": lambda x: probes.qualifies(x["grade"], x["scores"]),
    "suite_prompt": lambda x: (lambda p: {"prompt": p, "sha256": hashlib.sha256(p.encode()).hexdigest()})(scoring.prompt(**x)),
    "suite_choice": lambda x: scoring.choice(x["suite"], x["answer"]),
    "floor_current": lambda x: served.floor_current(x["published"], x["on"], x.get("existing_contract", False)),
    "material": lambda x: notices.is_material(x["changed"], x["before"], x["after"]),
    "material_change": lambda x: _ok(notices.check_material_change, x),
    "incident": lambda x: _ok(notices.check_incident, x),
    "change": lambda x: _ok(notices.check_change, x),
    "consultation": lambda x: notices.consultation_needed(x["before"], x["after"]),
    "reference_tokens": lambda x: fmt(convert.reference_tokens(x["text"], x["band"])),
    "tokenizer_factor": lambda x: fmt(
        convert.tokenizer_factor([(p["text"], p["raw_tokens"]) for p in x["corpus"]], x["band"])),
    "tokens_per_task": lambda x: convert.tokens_per_task(x["suites"]),
    "bond": lambda x: reconcile.bond_required(x["trailing_90_day_billings"]),
    "settleable": lambda x: _ok(reconcile.check_settleable, x["report"], x["key_list"], x["register"]),
    "round": lambda x: fmt(Fraction(x["numerator"], x["denominator"])),
    "within_tolerance": lambda x: reconcile.within_tolerance(x["count"], x["reference"], x["tolerance_ppm"]),
    "probe_rate": lambda x: probes.probe_rate_ok(x["probes"], x["requests"]),
    "blind_test": lambda x: probes.blind_test(x["correct"], x["samples"]),
    "floor_verdict": probes.verdict,
    "gaming": _gaming,
    "assurance": lambda x: {"supported": sorted(levels := probes.supported_levels(x["probe_results"], x["label"])),
                            "allowed": probes.claim_allowed(x["claim"], levels, x["verified_integrity"])},
    "loss": lambda x: loss.accounting(x),
    "weakest": lambda x: provenance.weakest(x),
    "rating": lambda x: convert.rating_valid(x),
    "capacity_yield": lambda x: convert.capacity_yield(**x),
    "goodput": _goodput,
    "index": lambda x: index.price(x["inputs"], x["register"]),
    "input_price": lambda x: index.input_price(**x),
    "parameter_log": lambda x: _ok(paramlog.check, x["log"], x["head"]),
    "conform": lambda x: _ok(conformance.check_statement, x),
}


def _differs(want: Any, got: Any, path: str = "") -> str | None:
    """First place where got lacks or contradicts want."""
    if isinstance(want, dict) and isinstance(got, dict):
        for k, v in want.items():
            if k not in got:
                return f"{path}/{k} is missing"
            if problem := _differs(v, got[k], f"{path}/{k}"):
                return problem
        return None
    if isinstance(want, list) and isinstance(got, list) and len(want) == len(got):
        problems = (_differs(w, g, f"{path}[{i}]") for i, (w, g) in enumerate(zip(want, got, strict=True)))
        return next((p for p in problems if p), None)
    if type(want) is not type(got) or want != got:
        return f"{path or '/'}: expected {want!r}, got {got!r}"
    return None


def load(folder: pathlib.Path) -> list[dict[str, Any]]:
    files = sorted(folder.glob("*.json"))
    if not files:
        raise SvtError(f"no vector files in {folder}")
    return [v for f in files for v in canonical.loads(f.read_bytes())["vectors"]]


def run(vector: dict[str, Any]) -> str | None:
    """None when the vector passes, else what went wrong."""
    want = vector["expect"]
    refused = isinstance(want, dict) and want.get("error") is True
    try:
        got = OPS[vector["op"]](vector["input"])
    except SvtError as exc:
        if not refused:
            return f"refused: {exc}"
        return None if want["reference_message"] in str(exc) else f"refused for another reason: {exc}"
    if refused:
        return "was accepted, and must be refused"
    return _differs(want, got)
