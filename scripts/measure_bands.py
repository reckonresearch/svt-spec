"""Measure UTF-8 bytes per language on parallel text, to set the language-band divisors.

Input: an unpacked copy of the `udhr` npm package 6.0.0 (MIT), which carries the Universal
Declaration of Human Rights. Every translation states the same content, so byte length per
language is what the encoding costs, not what was said.

Run: python scripts/measure_bands.py PATH_TO/package/declaration
Writes data/udhr_bytes.json. `scripts/build_docs.py` derives the divisors from that file.
"""
from __future__ import annotations

import html
import json
import pathlib
import re
import sys
import unicodedata

LANGS = {
    "english": ["eng"],
    "latin": ["fra", "deu_1996", "spa", "por_PT", "ita", "nld", "pol", "vie", "ind", "tur", "swh"],
    "cyrillic-greek": ["rus", "ukr", "bul", "ell_monotonic"],
    "arabic-hebrew": ["arb", "heb", "pes_1"],
    "chinese": ["cmn_hans", "cmn_hant"],
    "japanese-korean": ["jpn", "kor"],
    "indic-sea": ["hin", "ben", "tam", "tel", "mar", "tha", "mya", "khm"],
}


def text_bytes(path: pathlib.Path) -> int:
    body = path.read_text("utf-8").split("<body>", 1)[1].split("</body>", 1)[0]
    text = html.unescape(re.sub(r"<[^>]+>", " ", body))
    return len(unicodedata.normalize("NFC", " ".join(text.split())).encode("utf-8"))


def articles(path: pathlib.Path) -> int:
    return path.read_text("utf-8").count("<article")


def main() -> None:
    src = pathlib.Path(sys.argv[1])
    out: dict[str, dict[str, int]] = {}
    for band, langs in LANGS.items():
        out[band] = {}
        for code in langs:
            p = src / f"{code}.html"
            if not p.exists() or articles(p) != articles(src / "eng.html"):
                print(f"skipped {code}: missing or not the full 30 articles", file=sys.stderr)
                continue
            out[band][code] = text_bytes(p)
    dest = pathlib.Path(__file__).resolve().parent.parent / "data" / "udhr_bytes.json"
    dest.write_text(json.dumps({"source": "npm udhr 6.0.0, Universal Declaration of Human Rights",
                                "measure": "UTF-8 bytes of NFC text, whitespace collapsed",
                                "bytes": out}, indent=2) + "\n")
    print(dest.read_text())


if __name__ == "__main__":
    main()
