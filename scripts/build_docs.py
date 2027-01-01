"""Generate everything that is derived from SPEC.md and svt/params.json, and check the text.

Writes: svt/rules.json, Appendix A inside SPEC.md, docs/TRACEABILITY.md.
Fails when a MUST sits outside a numbered rule, a citation names a Section the Constitution does
not have, a rule has no vector, or a vector names a rule that does not exist.

Run: python scripts/build_docs.py
"""
from __future__ import annotations

import json
import pathlib
import re
import statistics
import sys
from fractions import Fraction
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
ROLES = {"seller", "buyer", "meter", "venue", "administrator"}
CHECKS = {"computed", "schema", "declared", "computed and declared"}
RULE = re.compile(r"^\*\*(R-(\d+)\.(\d+))\*\* (.+)$")
TAG = re.compile(r"`\[([^\]·`]+)·([^\]·`]+)·([^\]·`]+)\]`")
KEYWORD = re.compile(r"\b(MUST NOT|MUST|SHALL NOT|SHALL|SHOULD NOT|SHOULD|REQUIRED|RECOMMENDED|MAY|OPTIONAL)\b")


# What each vector operation returns. Its input members are read from the vectors themselves.
GIVES = {
    "settle_again": "The report when a period is settled again (R-9.22). `first` is the bundle first settled, and for a third settlement it holds "
                    "the two logs of the second. `again` holds the new `settled_at`, `seller_log`, `buyer_log` and `keys`",
    "classify": "The outcome of each token, in order (Section 2)",
    "reconcile": "The report, plus `codes` and `report_digest`",
    "cuw": "The figure", "compare": "`same_model`, `assurance_level`, `rankings_differ`, `provenance`, and `governing_unit`: `served_token` or `compliant_task`. `cheaper_by_served_token`, `cheaper_by_compliant_task` and `governing` are `a`, `b`, `tie`, or null when a figure has no such cost (Section 12)",
    "validate": "`ok`", "parse": "The parsed value", "suite_prompt": "`prompt`, and its `sha256` in UTF-8 (R-6.12)", "suite_choice": "The letter, or null (R-6.12)", "log": "`documents`: lines of a log in JSON Lines that are not dropped (Section 9). `digest`: the digest of the log in a report", "canonicalize": "The canonical form and its SHA-256",
    "verify_signature": "`ok`", "check_key_list": "`ok` (R-8.2, R-20.2, R-20.3)", "check_label": "`ok` (R-3.1, R-5.3, R-6.8)",
    "deployment_id": "The identifier", "input_equivalents": "Served Token equivalents", "bond": "The bond required",
    "round": "numerator / denominator, rounded by R-9.18",
    "reasoning": "The root, the path of leaf `open`, and whether it opens with the right count and with one more",
    "qualification": "True or false", "floor_verdict": "`pass`, `fail` or `insufficient`", "probe_rate": "True or false",
    "blind_test": "Accuracy, its two bounds, and whether the set may be used", "gaming": "z and flag of each run, and the finding",
    "assurance": "The levels supported, and whether the claim is allowed", "floor_current": "True or false (R-6.8)",
    "material": "True or false (R-6.3)", "material_change": "`ok`", "incident": "`ok`", "change": "`ok`",
    "consultation": "True when one is needed (R-22.2)", "parameter_log": "`ok`", "conform": "`ok`", "settleable": "`ok`",
    "reference_tokens": "SVT-RT1 tokens", "tokenizer_factor": "Reference tokens per raw token", "tokens_per_task": "*k* of R-12.5",
    "capacity_yield": "Served Tokens per unit-hour and per accelerator-hour", "goodput": "The conversion of R-16.1",
    "rating": "True when complete (R-15.1)", "index": "The print's price, mix and inputs used", "input_price": "The price of R-17.11",
    "loss": "The four layers and the combined rate", "weakest": "One label", "within_tolerance": "True or false"}


def fail(messages: list[str]) -> None:
    if messages:
        sys.exit("\n".join(messages))


def parse_rules(text: str) -> list[dict[str, Any]]:
    sections = json.loads((ROOT / "data/constitution_sections.json").read_text("utf-8"))["articles"]
    rules, problems, last = [], [], (0, 0)
    chapter = 0
    for n, line in enumerate(text.splitlines(), 1):
        if m := re.match(r"^## (\d+)\. ", line):
            chapter = int(m[1])
        m = RULE.match(line)
        if not m:
            if KEYWORD.search(line) and not line.startswith("The key words"):
                problems.append(f"SPEC.md:{n}: a key word outside a numbered rule: {line[:80]}")
            continue
        rid, sec, num, body = m[1], int(m[2]), int(m[3]), m[4]
        if sec != chapter or (sec, num) != ((sec, last[1] + 1) if sec == last[0] else (sec, 1)):
            problems.append(f"SPEC.md:{n}: {rid} is out of sequence")
        last = (sec, num)
        tag = TAG.search(body)
        if not tag:
            problems.append(f"SPEC.md:{n}: {rid} has no [Articles · roles · check] tag")
            continue
        cites = [c.strip() for c in tag[1].split(";")]
        roles = [r.strip() for r in tag[2].split(",")]
        check = tag[3].strip()
        for c in cites:
            art, _, s = c.partition(".")
            if s not in sections.get(art, {}):
                problems.append(f"SPEC.md:{n}: {rid} cites {c}, which the Constitution does not have")
        if not set(roles) <= ROLES or check not in CHECKS:
            problems.append(f"SPEC.md:{n}: {rid} has an unknown role or check")
        statement = TAG.sub("", body).strip()
        if "MUST" not in statement:
            problems.append(f"SPEC.md:{n}: {rid} has no MUST")
        rules.append({"id": rid, "text": statement, "articles": cites, "roles": roles, "check": check})
    fail(problems)
    return rules


def appendix(params: dict[str, Any]) -> str:
    def value(v: Any) -> str:
        if isinstance(v, list) and all(isinstance(x, str) for x in v):
            return ", ".join(str(float(Fraction(x))).rstrip("0").rstrip(".") for x in v) + " times the limit"
        return f"{v:,}" if isinstance(v, int) else str(v)
    out = ["### A.1 Values the Constitution fixes", "",
           "Used exactly as the Schedule of Parameters fixes them. This Specification cannot change them.", "",
           "| Article | Parameter | Value | Used in |", "| --- | --- | --- | --- |"]
    for p in params["schedule"]:
        unit = f" {p['unit']}" if "unit" in p else ""
        out.append(f"| {p['article']} | {p['parameter']} | {value(p['value'])}{unit} | Section {p['used_in']} |")
    out += ["", "### A.2 Values this Specification proposes", "",
            f"**Every value below is provisional, open for comment until {params['comment_long']}.** "
            "\"My pick\" means that no outside source fixes the value and the author chose it for the reason given.", "",
            "| Article | Parameter | Value | Rationale | Source | Tier |", "| --- | --- | --- | --- | --- | --- |"]
    for p in params["provisional"]:
        v = p["value"]
        shown = ("stated at left" if isinstance(v, (list, dict)) else value(v)) + (
            f" {p['unit']}" if "unit" in p and not isinstance(v, (list, dict)) else "")
        if p["id"] == "language_bands":
            shown = "Table A.3"
        out.append(f"| {p['article']} | {p['parameter']} | {shown} | {p['rationale']} | {p['source']} | {p['tier']} |")
    data = json.loads((ROOT / "data/udhr_bytes.json").read_text("utf-8"))["bytes"]
    english = data["english"]["eng"]
    out += ["", "### A.3 Language bands", "",
            "Provisional. The divisor is 4 × the band's median byte length / the English byte length, on the Universal "
            "Declaration of Human Rights. The last column shows how far a language's own length lies from its band's "
            "median. That residue is the error the band leaves, and it is the case for narrower bands.", "",
            "| Band | Languages measured | Divisor (bytes per reference token) | Spread inside the band |",
            "| --- | --- | --- | --- |"]
    for band, langs in data.items():
        med = Fraction(statistics.median(Fraction(x) for x in langs.values()))
        divisor = Fraction(round(med * 4 * 100 / english), 100)
        if f"{float(divisor):.2f}" != params["band_divisors"][band]:
            sys.exit(f"params.json divisor for {band} should be {float(divisor):.2f}")
        spread = [float(x / med - 1) * 100 for x in langs.values()]
        names = ", ".join(c.split("_")[0] if not c.startswith("cmn") else c for c in langs)
        out.append(f"| {band} | {names} | {float(divisor):.2f} | {min(spread):+.0f}% to {max(spread):+.0f}% |")
    out += ["", "English has its own band because it is the baseline and would otherwise be undercounted beside longer "
            "Latin-script languages. Languages are ISO 639-3 codes."]
    return "\n".join(out)


def operations() -> str:
    """The table of Appendix C.3: one row per operation, with the members its vectors use."""
    members: dict[str, list[str]] = {}
    for f in sorted((ROOT / "vectors").glob("*.json")):
        for v in json.loads(f.read_text("utf-8"))["vectors"]:
            x, seen = v["input"], members.setdefault(v["op"], [])
            if isinstance(x, list):
                names = ["a list of labels"]
            elif "type" in x or v["op"] in ("validate", "deployment_id", "loss"):
                names = ["the document or object itself"]
            else:
                names = [f"`{k}`" for k in x]
            seen += [k for k in names if k not in seen]
    fail([f"operation {o} is not described" for o in members if o not in GIVES])
    return "\n".join(["| `op` | Members of `input` | Result when accepted |", "| --- | --- | --- |",
                      *(f"| `{o}` | {', '.join(members[o])} | {GIVES[o]} |" for o in GIVES if o in members)])


def traceability(rules: list[dict[str, Any]]) -> str:
    vectors = [v for f in sorted((ROOT / "vectors").glob("*.json")) for v in json.loads(f.read_text("utf-8"))["vectors"]]
    known = {r["id"] for r in rules}
    problems = [f"vector {v['id']} names unknown rule {r}" for v in vectors for r in v["rules"] if r not in known]
    ids = [v["id"] for v in vectors]
    problems += [f"vector ID {i} is used twice" for i in {i for i in ids if ids.count(i) > 1}]
    by_rule = {r["id"]: [v["id"] for v in vectors if r["id"] in v["rules"]] for r in rules}
    problems += [f"{r} has no test vector" for r, v in by_rule.items() if not v]
    fail(problems)
    n = {c: sum(r["check"] == c for r in rules) for c in sorted(CHECKS)}
    out = ["# Traceability", "", "Generated by `python scripts/build_docs.py`. Every numbered rule in "
           "[SPEC.md](../SPEC.md), the Articles it implements, and the tests that run it. A test ID is the vector ID "
           "inside `tests/test_vectors.py::test_vector[ID]`.", "",
           f"{len(rules)} rules: {n['computed']} computed, {n['schema']} enforced by schema, {n['declared']} declared, {n['computed and declared']} both computed and declared. "
           f"{len(vectors)} vectors.", "",
           "For a `declared` rule, the vector shows that a conformance statement which omits the rule is rejected. It "
           "does not show that the party does what it declares. That takes an audit.", "",
           "| Rule | Articles | Binds | Check | Tests |", "| --- | --- | --- | --- | --- |"]
    for r in rules:
        out.append(f"| {r['id']} | {', '.join(r['articles'])} | {', '.join(r['roles'])} | {r['check']} | "
                   + ", ".join(f"`{v}`" for v in by_rule[r["id"]]) + " |")
    return "\n".join(out) + "\n"


def main() -> None:
    params = json.loads((ROOT / "svt/params.json").read_text("utf-8"))
    params["comment_long"] = "March 6, 2027"
    spec = ROOT / "SPEC.md"
    text = spec.read_text("utf-8")
    for name, build in (("appendix-a", lambda: appendix(params)), ("operations", operations)):
        begin, end = f"<!-- BEGIN GENERATED: {name} (python scripts/build_docs.py) -->", f"<!-- END GENERATED: {name} -->"
        head, rest = text.split(begin)
        text = head + begin + "\n" + build() + "\n" + end + rest.split(end)[1]
    rules = parse_rules(text)
    if "\u2014" in text:
        sys.exit("SPEC.md holds an em-dash")
    spec.write_text(text, "utf-8")
    (ROOT / "svt/rules.json").write_text(json.dumps(rules, indent=1, ensure_ascii=False) + "\n", "utf-8")
    if "--rules-only" not in sys.argv:
        (ROOT / "docs/TRACEABILITY.md").write_text(traceability(rules), "utf-8")
    print(f"{len(rules)} rules: {', '.join(sorted({r['check'] for r in rules}))}")


if __name__ == "__main__":
    main()
