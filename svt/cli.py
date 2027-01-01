"""Command line: svt validate, count, reconcile, cuw, vectors.

A bundle is a folder with terms.json, keys.json, seller.jsonl, buyer.jsonl, probes.jsonl and notices.jsonl.
Output is canonical JSON with --json, so two runs can be compared byte for byte.
"""
from __future__ import annotations

import argparse
import pathlib
import sys
from typing import Any

from .canonical import canonicalize, loads
from .errors import SvtError
from .params import P


def read_json(path: pathlib.Path) -> Any:
    return loads(path.read_bytes())


def read_jsonl(path: pathlib.Path, skip_bad: bool = False) -> list[Any]:
    """One document per line. Only a line feed ends a line: U+2028 may stand inside a string."""
    return parse_jsonl(path.read_bytes(), str(path), skip_bad)


def parse_jsonl(data: bytes, name: str, skip_bad: bool = False) -> list[Any]:
    out = []
    for n, line in enumerate(data.split(b"\n"), 1):
        if not line.strip(b" \t\r"):
            continue
        try:
            out.append(loads(line))
        except SvtError as exc:
            if not skip_bad:
                raise
            print(f"svt: {name}:{n} is not a document and is left out: {exc}", file=sys.stderr)
    return out


def read_bundle(folder: str) -> dict[str, Any]:
    d = pathlib.Path(folder)
    return {"terms": read_json(d / "terms.json"), "seller_log": read_jsonl(d / "seller.jsonl", skip_bad=True),
            "buyer_log": read_jsonl(d / "buyer.jsonl", skip_bad=True), "probe_log": read_jsonl(d / "probes.jsonl", skip_bad=True),
            "notice_log": read_jsonl(d / "notices.jsonl", skip_bad=True),
            "keys": read_json(d / "keys.json")}


def _emit(doc: Any) -> None:
    sys.stdout.write(canonicalize(doc).decode() + "\n")


def cmd_validate(a: argparse.Namespace) -> int:
    from .schema import validate
    bad = total = 0
    for name in a.paths:
        root = pathlib.Path(name)
        files = [f for f in sorted(root.iterdir()) if f.suffix in (".json", ".jsonl")] if root.is_dir() else [root]
        for f in files:
            try:
                docs = read_jsonl(f) if f.suffix == ".jsonl" else [read_json(f)]
            except SvtError as exc:
                print(f"FAIL {f}: {exc}")
                bad, total = bad + 1, total + 1
                continue
            for n, doc in enumerate(docs, 1):
                total += 1
                try:
                    validate(doc)
                except SvtError as exc:
                    bad += 1
                    print(f"FAIL {f}:{n}: {exc}")
            print(f"read {f}: {len(docs)} document(s)")
    print(f"{total - bad} of {total} documents valid")
    return 1 if bad else 0


def _report(bundle: str, notes: list[str] | None = None) -> dict[str, Any]:
    from .reconcile import reconcile
    return reconcile(**read_bundle(bundle), notes=notes)


def cmd_count(a: argparse.Namespace) -> int:
    r = _report(a.bundle)
    if a.json:
        _emit({"counts": r["counts"], "outcomes": r["outcomes"]})
        return 0
    claimed = sum(x["claimed"] for x in r["requests"])
    print(f"{r['counts']['governing']} Served Tokens of {claimed} claimed")
    for name, n in r["outcomes"].items():
        if n:
            print(f"  {n:>8}  {name}")
    for x in r["requests"]:
        print(f"  {x['request_id']}: {x['governing']} of {x['claimed']}")
    return 0


def cmd_reconcile(a: argparse.Namespace) -> int:
    notes: list[str] = []
    r = _report(a.bundle, notes)
    if a.json:
        _emit(r)
        return 0
    c = r["counts"]
    print(f"seller {c['seller']}, buyer {c['buyer']}, meter {c['meter']} Served Tokens")
    answer = "yes" if r["within_tolerance"] else "no"
    print(f"within {P['acceptance_tolerance_ppm'] / 10_000:.1f}% tolerance: {answer}; "
          f"the {r['governing_record']}'s count governs: {c['governing']}")
    print(f"charged {r['gross_charge']} {r['currency']}, owed {r['net_charge']}, refund {r['refund']} "
          f"({r['refund_from_bond']} from the bond), additional {r['additional_charge']}")
    print(f"assurance claimed {r['assurance_claimed']}, supported {', '.join(r['assurance_supported'])}")
    if r["reconstruction_cost_borne_by"] != "none":
        print(f"reconstruction cost borne by: {r['reconstruction_cost_borne_by']}")
    for n in notes:
        print(f"  {n}")
    return 0


def cmd_cuw(a: argparse.Namespace) -> int:
    from .cuw import figure
    path = pathlib.Path(a.declaration) if a.declaration else pathlib.Path(a.bundle) / "declaration.json"
    tasks = pathlib.Path(a.bundle) / "tasks.json"
    f = figure(read_json(path), **read_bundle(a.bundle), task_results=read_json(tasks) if tasks.exists() else None)
    if a.json:
        _emit(f)
        return 0
    for name, r in {"aggregate": f["results"]["aggregate"], **f["results"]["by_scope"]}.items():
        for b in filter(None, (r["per_served_token"], r["per_compliant_task"])):
            if b["cost"] is None:
                print(f"{name}: no price per {b['unit']}; {r['spend']} {f['currency']} bought no compliant work")
                continue
            i = b["interval"]
            print(f"{name}: {b['cost']} {f['currency']} per {b['unit']}, 95% interval {i['lower']} to {i['upper']}"
                  f"{', TRANSIENT' if b['transient'] else ''}")
    print(f"provenance: {f['provenance']}")
    return 0


def cmd_vectors(a: argparse.Namespace) -> int:
    from .vectors import load, run
    failed = 0
    vectors = load(pathlib.Path(a.folder))
    for v in vectors:
        problem = run(v)
        failed += problem is not None
        if problem or a.verbose:
            print(f"{'FAIL' if problem else 'ok  '} {v['id']}  {v['title']}{': ' + problem if problem else ''}")
    print(f"{len(vectors) - failed} of {len(vectors)} vectors pass")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="svt", description="Served Token Specification 1.0, reference implementation")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("validate", help="check documents against the JSON Schemas")
    p.add_argument("paths", nargs="+", help="files or folders")
    p.set_defaults(fn=cmd_validate)
    for name, fn, text in (("count", cmd_count, "count Served Tokens and say why others fail"),
                           ("reconcile", cmd_reconcile, "settle the two logs and compute refunds"),
                           ("cuw", cmd_cuw, "compute the cost of useful work")):
        p = sub.add_parser(name, help=text)
        p.add_argument("bundle", help="folder with terms, keys and the three logs")
        p.add_argument("--json", action="store_true", help="print canonical JSON")
        if name == "cuw":
            p.add_argument("--declaration", help="default: declaration.json in the bundle")
        p.set_defaults(fn=fn)
    p = sub.add_parser("vectors", help="run the conformance vectors")
    p.add_argument("folder", nargs="?", default="vectors")
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(fn=cmd_vectors)
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except (SvtError, OSError) as exc:
        print(f"svt: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
