"""The generated files match their sources, and the fixed numbers match the Constitution."""
import json
import pathlib
import re
import subprocess
import sys

from svt import cli
from svt.params import P
from svt.schema import types, validate

ROOT = pathlib.Path(__file__).parent.parent


def run_script(name):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / name)], capture_output=True, text=True, cwd=ROOT)  # noqa: S603


def snapshot(*patterns):
    return {f: f.read_bytes() for p in patterns for f in ROOT.glob(p)}


def test_derived_files_are_current():
    watched = ("SPEC.md", "svt/rules.json", "docs/TRACEABILITY.md", "vectors/*.json", "examples/tiny/*", "assets/*.svg")
    before = snapshot(*watched)
    for script in ("build_docs.py", "build_vectors.py", "build_docs.py", "build_figures.py"):
        done = run_script(script)
        assert done.returncode == 0, done.stdout + done.stderr
    assert snapshot(*watched) == before


def test_schedule_values_are_the_constitutions():
    """Typed again here from the Schedule of Parameters, so an edit to params.json cannot pass alone."""
    assert P["interval_confidence"] == "95%"
    assert P["curve_multipliers"][0] == "1/2" and P["curve_multipliers"][-1] == "2" and len(P["curve_multipliers"]) >= 5
    assert P["transient_ppm"] == 100_000
    assert (P["transition_days"], P["data_hold_days"], P["withdrawal_notice_days"]) == (30, 30, 90)
    assert (P["bond_share_ppm"], P["bond_restore_days"]) == (100_000, 30)
    assert (P["incident_hours"], P["incident_public_days"]) == (24, 30)
    assert P["energy_from_version"] == "1.1" and P["gaming_loss_months"] == 12
    assert (P["floor_renewal_months"], P["reverification_months"]) == (12, 12)
    assert P["consultation_ppm"] == 10_000 and P["retention_years"] == 5
    assert (P["emergency_effect_hours"], P["emergency_expiry_days"]) == (72, 90)
    assert (P["comment_days"], P["effective_days"]) == (60, 30)
    assert P["maintenance_tolerance_ppm"] <= 2 * P["acceptance_tolerance_ppm"]  # Article X, Section 3


def test_every_provisional_value_has_a_rationale_and_a_source():
    for p in json.loads((ROOT / "svt/params.json").read_text())["provisional"]:
        assert len(p["rationale"]) > 20 and p["source"] and p["tier"] in (1, 2, 3), p["id"]
        assert p["tier"] != 3 or "my pick" in p["source"] or "Goodput Is Not" in p["source"], p["id"]


def test_style():
    for f in [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md"), *ROOT.glob("svt/*.py"), *ROOT.glob("schemas/*.json")]:
        assert "\u2014" not in f.read_text("utf-8"), f"{f.name} holds an em-dash"


def test_local_links_resolve():
    for f in [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md")]:
        text = f.read_text("utf-8")
        for target in re.findall(r"\]\((?!https?:|mailto:)([^)\s]+)\)|(?:src)=\"(?!https?:)([^\"]+)\"", text):
            path, _, anchor = (target[0] or target[1]).partition("#")
            dest = (f.parent / path) if path else f
            assert dest.exists(), f"{f.name} links to {path}"
            if anchor and dest.suffix == ".md":
                heads = re.findall(r"^#+ (.+)$", dest.read_text("utf-8"), re.M)
                slugs = {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-") for h in heads}
                assert anchor in slugs, f"{f.name} links to #{anchor}"


def test_every_schema_is_exercised():
    seen = set()

    def walk(v):
        if isinstance(v, dict):
            if str(v.get("type", "")).startswith("svt."):
                seen.add(v["type"])
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    for f in ROOT.glob("vectors/*.json"):
        walk(json.loads(f.read_text("utf-8")))
    assert set(types()) <= seen


def test_a_line_separator_inside_a_string_does_not_end_the_line(tmp_path):
    f = tmp_path / "log.jsonl"
    f.write_bytes('{"tag":"a\u2028b"}\n{broken\n'.encode())
    assert cli.read_jsonl(f, skip_bad=True) == [{"tag": "a\u2028b"}]


def test_cli_output_validates_and_repeats(capsys):
    outputs = []
    for command in ("reconcile", "cuw"):
        for _ in range(2):
            assert cli.main([command, str(ROOT / "examples/tiny"), "--json"]) == 0
            outputs.append(capsys.readouterr().out)
    assert outputs[0] == outputs[1] and outputs[2] == outputs[3]
    for text in outputs[::2]:
        validate(json.loads(text))
    assert cli.main(["validate", str(ROOT / "examples/tiny")]) == 0
    assert cli.main(["count", str(ROOT / "no-such-folder")]) == 2


def test_a_repeated_key_in_a_log_file_drops_the_line(tmp_path, capsys):
    """From raw bytes, which no vector of parsed JSON can test: the record is missing, not invalid (R-1.3, Section 9)."""
    for f in (ROOT / "examples/tiny").iterdir():
        (tmp_path / f.name).write_bytes(f.read_bytes())
    log = tmp_path / "seller.jsonl"
    first, rest = log.read_bytes().split(b"\n", 1)
    log.write_bytes(b'{"type":"svt.token-record",' + first[1:] + b"\n" + rest)
    assert cli.main(["reconcile", str(tmp_path), "--json"]) == 0
    codes = [f["code"] for f in json.loads(capsys.readouterr().out)["findings"]]
    assert "SELLER_RECORD_MISSING" in codes and "SELLER_RECORD_INVALID" not in codes
