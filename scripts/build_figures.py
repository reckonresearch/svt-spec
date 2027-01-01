"""Build every figure in assets/. Same palette and hand-drawn SVG as compute-constitution, with a mark of its own: a token.

Numbers come from svt/params.json and from the worked example, so a figure cannot drift from the
text. Run: python scripts/build_figures.py
"""
from __future__ import annotations

import json
import pathlib
from xml.sax.saxutils import escape

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
P = {p["id"]: p["value"] for s in ("schedule", "provisional") for p in json.loads((ROOT / "svt/params.json").read_text("utf-8"))[s]}

BG, PANEL, EDGE = "#0d1117", "#161b22", "#30363d"
INK, QUIET = "#e6edf3", "#9da7b1"
BLUE, ORANGE, GREEN, RED = "#257de0", "#f0883e", "#3fb950", "#f85149"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"


def svg(w: int, h: int, label: str, body: str) -> str:
    label = escape(label)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-label="{label}" font-family="{SANS}">\n<title>{label}</title>\n'
            '<defs><marker id="a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" '
            f'orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{QUIET}"/></marker></defs>\n'
            f'<rect x="0" y="0" width="{w}" height="{h}" rx="18" fill="{BG}"/>\n{body}</svg>\n')


def t(x, y, s, size=16, fill=INK, weight=400, anchor="start", mono=False) -> str:
    fam = f' font-family="{MONO}"' if mono else ""
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}"{fam}>{escape(str(s))}</text>\n'


def rect(x, y, w, h, fill=PANEL, stroke=EDGE, rx=12) -> str:
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}"/>\n'


def line(x1, y1, x2, y2, stroke=QUIET, width=1.5, arrow=False, dash="") -> str:
    a = ' marker-end="url(#a)"' if arrow else ""
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{stroke}" stroke-width="{width}"{a}{d} fill="none"/>\n'


# "svt" in Inter ExtraBold (SIL Open Font License) as outlines, 100 units to the em, centered on x = 0, so that it looks the same everywhere.
LETTERS = ("M-49.9 1C-35 1 -24.3 -6.2 -24.3 -17.4C-24.3 -25.3 -29.5 -30.1 -40.4 -32.2L-50.8 -34.1C-55.5 -35.1 -57 -36.8 -57 -39C-57 -41.7 -53.8 -43.6 -49.7 -43.6C-45.1 -43.6 -41.9 -41.4 -40.9 -37.7L-25.9 -40.1C-27.8 -49.5 -36.3 -55.3 -50 -55.3C-64.6 -55.3 -74 -48.8 -74 -37.9C-74 -29.6 -68.6 -24.3 -57.8 -22.2L-48.3 -20.4C-43.8 -19.4 -41.6 -18 -41.6 -15.5C-41.6 -12.7 -44.5 -10.9 -49.3 -10.9C-55.1 -10.9 -58.2 -13.4 -59.5 -18.1L-75.3 -15.6C-73.4 -5.2 -63.9 1 -49.9 1ZM-0.3 0H19.4L39.3 -54.6H21.5L13.5 -27.9C12 -22.9 10.9 -18 9.8 -12.7C8.7 -18 7.5 -23 6 -27.9L-2.1 -54.6H-20.1ZM75.4 -54.6H65.6V-67.6H48.5V-54.6H41.3V-41.9H48.5V-15.2C48.5 -4.8 54.6 0.8 66.2 0.8C69.4 0.8 73 0.4 76.9 -0.6L74.7 -13C73.7 -12.8 71.1 -12.5 69.9 -12.5C66.8 -12.5 65.6 -13.8 65.6 -16.7V-41.9H75.4Z")
X_HEIGHT = 54.6


def token(cx, cy, r) -> str:
    """The mark: one token, with a reeded edge and the unit's symbol on its face."""
    k = r * 0.0079
    return (f'<g transform="translate({cx} {cy})"><circle r="{r}" fill="{BLUE}"/>'
            f'<circle r="{r * 0.93:.2f}" fill="none" stroke="#ffffff" stroke-opacity="0.55" stroke-width="{r * 0.075:.2f}" stroke-dasharray="{r * 0.0487:.3f} {r * 0.0487:.3f}"/>'
            f'<circle r="{r * 0.8:.2f}" fill="{BG}"/><circle r="{r * 0.72:.2f}" fill="none" stroke="{BLUE}" stroke-width="{r * 0.025:.2f}"/>'
            f'<path transform="translate(0 {X_HEIGHT * k / 2:.2f}) scale({k:.4f})" fill="#ffffff" d="{LETTERS}"/></g>\n')


def icon() -> str:
    label = "The Served Token mark: a token with the letters svt"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256" role="img" aria-label="{label}">\n'
            f'<title>{label}</title>\n{token(128, 128, 124)}</svg>\n')


def social() -> str:
    b = token(250, 320, 170) + t(480, 262, "The Served Token", 76, weight=700) + t(480, 326, "The unit of account for AI compute", 38)
    b += t(480, 384, "Specification, schemas, reference code and test vectors", 27, QUIET) + t(480, 450, "Reckon Research", 27, BLUE, 700)
    return svg(1280, 640, "The Served Token. The unit of account for AI compute.", b)


def hero() -> str:
    b = token(130, 130, 84) + t(240, 100, "The Served Token Specification", 52, weight=700)
    b += t(240, 146, "The unit of account for AI compute, defined to the token and settled to the cent", 24)
    b += t(240, 186, "Two signed logs and a probe log in. The same count, refund and cost out, for anyone.", 18, QUIET)
    b += rect(240, 208, 330, 34, BLUE, BLUE, 17) + t(405, 231, "v1.0 · public comment to March 6, 2027", 16, "#ffffff", 600, "middle")
    return svg(1200, 260, "The Served Token Specification, version 1.0. The unit of account for AI compute, defined to the token and "
               "settled to the cent. Public comment to March 6, 2027.", b)


def decision_flow() -> str:
    steps = [("D1", "Was the deployment qualified?", "In the registry, for this grade, not suspended", ["UNQUALIFIED_DEPLOYMENT"]),
             ("D2", "Was it above its grade's floor?", "No failed probe window covers the request", ["BELOW_GRADE_FLOOR"]),
             ("D3", "Did the token meet its time limit?", "First token, each later token, or completion window", ["LATE_FIRST_TOKEN · SLOW_TOKEN", "OUTSIDE_COMPLETION_WINDOW"]),
             ("D4", "Was it delivered to the buyer?", "A delivery time exists in the evidence", ["REASONING_BILLED_AS_SERVED", "UNDELIVERED"])]
    b = t(40, 54, "Four tests, in order. The first failure is the reason.", 28, weight=700)
    b += t(40, 84, "Applied to every output token of every request. A token that fails is not billed and its charge is refunded.", 18, QUIET)
    for i, (n, q, note, codes) in enumerate(steps):
        y = 120 + i * 100
        b += rect(40, y, 560, 76)
        b += f'<circle cx="80" cy="{y + 38}" r="21" fill="{BLUE}"/>\n' + t(80, y + 44, n, 16, "#ffffff", 700, "middle")
        b += t(118, y + 33, q, 19, weight=600) + t(118, y + 57, note, 15, QUIET)
        b += line(600, y + 38, 716, y + 38, arrow=True) + t(658, y + 28, "no", 15, QUIET, 600, "middle")
        b += rect(722, y, 438, 76, PANEL, RED)
        for j, c in enumerate(codes):
            b += t(742, y + (44 if len(codes) == 1 else 32 + j * 25), c, 15, INK, 600, mono=True)
        b += line(80, y + 76, 80, y + 97, arrow=True) + t(96, y + 92, "yes", 15, QUIET, 600)
    b += rect(40, 520, 560, 64, PANEL, GREEN) + t(64, 559, "SERVED", 20, GREEN, 700, mono=True)
    b += t(170, 559, "billed, and eligible for the Index", 18)
    return svg(1200, 612, "Decision flow. Each output token is tested in order: qualified deployment, grade floor, time limit, delivery. The "
               "first failed test is its outcome. A token that passes all four is served.", b)


def timeline() -> str:
    tol = P["acceptance_tolerance_ppm"] / 10_000
    lanes = [("Buyer client", 150), ("Seller's edge", 270), ("Meter", 390)]
    b = t(40, 54, "From one request to a settled count", 28, weight=700)
    b += t(40, 84, "No prompt and no output reaches the meter. It sees counts, times and its own probes.", 18, QUIET)
    for name, y in lanes:
        b += t(40, y + 6, name, 18, weight=600) + line(190, y, 1160, y, EDGE, 2)
    dots = [(300, 150, "signs the request"), (380, 270, "starts the clock"), (520, 270, "first token leaves"), (660, 270, "last token leaves"),
            (800, 270, "signs the record"), (890, 150, "countersigns the record")]
    for x, y, s in dots:
        b += f'<circle cx="{x}" cy="{y}" r="8" fill="{BLUE}"/>\n'
        b += t(x, y - 20 if y == 150 else y + 30, s, 15, INK, 400, "middle")
    b += line(306, 158, 373, 260, arrow=True) + line(526, 262, 592, 160, arrow=True) + line(666, 262, 732, 160, arrow=True)
    b += line(806, 262, 882, 161, arrow=True)
    b += line(384, 236, 516, 236, ORANGE, 3) + t(450, 224, "TTFT", 15, ORANGE, 700, "middle")
    b += line(524, 236, 656, 236, GREEN, 3) + t(612, 224, "TPOT", 15, GREEN, 700, "middle")
    b += line(896, 158, 1000, 376, arrow=True) + f'<circle cx="910" cy="270" r="8" fill="{BLUE}"/>' + line(914, 279, 986, 382, arrow=True) + t(1010, 295, "both send their logs", 15, anchor="start")
    b += f'<circle cx="230" cy="390" r="7" fill="{ORANGE}"/>\n' + line(230, 382, 230, 282, ORANGE, 1.5, True, "5 5")
    b += t(246, 378, "unmarked probes, all period long", 15)
    b += f'<circle cx="1000" cy="390" r="10" fill="{BLUE}"/>\n' + t(980, 418, "reconciles both logs", 16, weight=600, anchor="end")
    b += line(1000, 402, 1000, 452, arrow=True)
    for x, w, edge, head, l1, l2 in (
            (40, 360, GREEN, f"Within {tol:.1f}%", "The seller's count governs.", "Excess and deficiency alike."),
            (420, 360, ORANGE, f"Beyond {tol:.1f}%", "Unmarked probes decide which log holds.", "The party further off pays the cost."),
            (800, 360, BLUE, "Then, per request", "Unserved tokens are refunded from the", "bond, at the contract price, unasked.")):
        b += rect(x, 458, w, 106, PANEL, edge) + t(x + 20, 490, head, 19, weight=700) + t(x + 20, 518, l1, 16, QUIET) + t(x + 20, 542, l2, 16, QUIET)
    return svg(1200, 590, f"Reconciliation timeline. The buyer signs the request; the seller stamps arrival and each token; the seller signs its record; the buyer countersigns it; "
               f"the meter reconciles both logs and its probes. Within {tol:.1f} percent the seller's count governs, beyond it "
               "unmarked probes decide. Unserved tokens are refunded from the bond.", b)


def ladder() -> str:
    rows = [("A3", "Attested", "A1, and an enclave report that matches the published weight hash", "Open and closed weights", True),
            ("A2", "Verified", f"A1, and {P['a2_min_samples']} outputs checked against the reference weights with no failure", "Open weights only", True),
            ("A1", "Probed", f"A window passes and none fails: {P['probe_min_items']:,} sealed items per suite, a {P['probe_rate_ppm'] / 10_000:.0f}% probe rate, a blind-tested set", "Any deployment", False),
            ("A0", "Declared", "Certified meter reconciled the records: counts and latency hold. Quality is the seller's word", "Any deployment", False)]
    b = t(40, 54, "Each level names the evidence it takes", 28, weight=700)
    b += t(40, 84, "A claim of verified integrity needs A2 or A3. A3 does not require A2. The Index prices each level apart.", 18, QUIET)
    for i, (lv, name, what, who, strong) in enumerate(rows):
        y, x = 116 + i * 92, 40 + (3 - i) * 46
        b += rect(x, y, 1160 - x, 76, PANEL, BLUE if strong else EDGE)
        b += t(x + 24, y + 48, lv, 28, BLUE if strong else INK, 700, mono=True) + t(x + 84, y + 33, name, 19, weight=700)
        b += t(x + 84, y + 58, what, 15.5, QUIET) + t(1140, y + 33, who, 15, QUIET, 600, "end")
    return svg(1200, 500, "Assurance ladder. A0 declared: counts and latency verified. A1 probed: unmarked probes pass the grade floor. A2 verified: "
               "verifiable computation, open weights only. A3 attested: hardware enclave with a published weight hash.", b)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for name, fn in (("icon", icon), ("social-preview", social), ("hero", hero), ("decision-flow", decision_flow), ("reconciliation-timeline", timeline), ("assurance-ladder", ladder)):
        (OUT / f"{name}.svg").write_text(fn(), "utf-8")
        print(f"assets/{name}.svg")


if __name__ == "__main__":
    main()
