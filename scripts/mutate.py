"""Mutation test: change one operator or number in svt/ at a time, and see whether a vector notices.

A change that no vector notices ("survived") is either harmless or a gap in the vectors. Read each one.
Not part of CI, because it takes minutes. Run: python scripts/mutate.py [module ...]
"""
from __future__ import annotations

import ast
import concurrent.futures
import copy
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODULES = ("served", "reconcile", "cuw", "probes", "index", "convert", "notices", "loss", "sign", "numbers", "provenance", "paramlog",
           "scoring", "schema", "canonical", "reasoning", "timeutil", "curve", "conform")
SWAP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Is: ast.IsNot,
        ast.IsNot: ast.Is, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Add, ast.Div: ast.Mult,
        ast.And: ast.Or, ast.Or: ast.And}


def mutants(source: str) -> list[tuple[int, str, str]]:
    """Each as (line, what changed, new source)."""
    tree, out = ast.parse(source), []
    for n, node in enumerate(ast.walk(tree)):
        kinds = []
        if isinstance(node, ast.Compare):
            kinds = [("ops", i) for i in range(len(node.ops))]
        elif isinstance(node, (ast.BinOp, ast.BoolOp)):
            kinds = [("op", None)]
        elif isinstance(node, ast.Name) and node.id in ("min", "max", "any", "all") and isinstance(node.ctx, ast.Load):
            kinds = [("id", None)]
        elif isinstance(node, ast.Constant) and type(node.value) is int:
            kinds = [("value", None)]
        for field, i in kinds:
            new = copy.deepcopy(tree)
            target = list(ast.walk(new))[n]
            old = getattr(target, field) if i is None else target.ops[i]
            if field == "id":
                put = {"min": "max", "max": "min", "any": "all", "all": "any"}[old]
            elif field == "value":
                put = old + 1
            elif type(old) in SWAP:
                put = SWAP[type(old)]()
            else:
                continue
            if i is None:
                setattr(target, field, put)
            else:
                target.ops[i] = put
            out.append((node.lineno, f"{old if field in ('id', 'value') else type(old).__name__} -> "
                                     f"{put if field in ('id', 'value') else type(put).__name__}", ast.unparse(new)))
    return out


def survives(job: tuple[str, int, str, str]) -> str | None:
    module, line, what, source = job
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("svt", "schemas", "vectors"):
            shutil.copytree(ROOT / name, pathlib.Path(tmp) / name, ignore=shutil.ignore_patterns("__pycache__"))
        (pathlib.Path(tmp) / f"svt/{module}.py").write_text(source, "utf-8")
        try:
            done = subprocess.run([sys.executable, "-m", "svt.cli", "vectors"], cwd=tmp, capture_output=True, timeout=120, check=False)
        except subprocess.TimeoutExpired:
            return None
    return f"svt/{module}.py:{line}: {what}" if done.returncode == 0 else None


def main() -> None:
    jobs = [(m, *x) for m in (sys.argv[1:] or MODULES) for x in mutants((ROOT / f"svt/{m}.py").read_text("utf-8"))]
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        left = [x for x in pool.map(survives, jobs) if x]
    print("\n".join(left))
    print(f"{len(jobs) - len(left)} of {len(jobs)} changes were noticed")


if __name__ == "__main__":
    main()
