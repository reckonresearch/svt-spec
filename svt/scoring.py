"""Section 6.2: what a suite item looks like when it is asked, and which letter an answer gives.

Two Meters that render one item differently, or read one answer differently, reach different
scores, and a verdict moves money. So both steps are fixed here to the byte.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any

from .errors import SvtError

LETTERS = "ABCDEFGHIJ"
CHOICES = {"mmlu_pro": 10, "gpqa_diamond": 4}
ASK = ("has one right choice. Reason step by step. Then end with: the answer is (X), "
       "where X is the letter of your choice.")
CUE = "Answer: Let's think step by step."
# A letter counts only when nothing that could continue a word follows it: "answer is Correct" gives no C.
# No flag is used, because engines disagree on what "ignore case" means outside A to Z.
_BOXED = re.compile(r"(?:[Aa]nswer is|ANSWER IS):?[ *_]*\(([A-Ja-j])\)")
_BARE = re.compile(r"(?:[Aa]nswer is|ANSWER IS):?[ *_]*([A-J])(?![A-Za-z0-9'’])")


def _item(question: str, options: list[str]) -> str:
    return "".join([f"Question:\n{question}\nOptions:\n", *(f"{a}. {o}\n" for a, o in zip(LETTERS, options, strict=False))])


def _checked(suite: str, options: list[str]) -> list[str]:
    kept = [o for o in options if o != "N/A"]  # MMLU-Pro pads short lists with this text
    if suite not in CHOICES or not 2 <= len(kept) <= CHOICES[suite]:
        raise SvtError("an item needs a known suite and 2 to 10 choices, or 2 to 4 for GPQA Diamond")
    if suite == "gpqa_diamond":  # the file lists the right answer first, so the order is taken from the text itself
        kept = sorted(kept, key=lambda o: hashlib.sha256(o.encode()).hexdigest())
    return kept


def prompt(suite: str, question: str, options: list[str], category: str | None = None,
           examples: list[dict[str, Any]] | None = None) -> str:
    """The user message for one multiple-choice item."""
    if suite != "mmlu_pro" and examples:
        raise SvtError("only MMLU-Pro shows examples")
    about = f"Each question about {category} " if suite == "mmlu_pro" else "The question "
    shown = []
    for e in examples or []:
        worked = e["cot_content"].removeprefix("A: Let's think step by step.").strip(" \t\n\r")
        shown.append(f"{_item(e['question'], _checked(suite, e['options']))}{CUE} {worked}\n\n")
    return f"{about}{ASK}\n\n{''.join(shown)}{_item(question, _checked(suite, options))}{CUE}"


def choice(suite: str, answer: str) -> str | None:
    """The letter an answer gives: the last one in parentheses, or else the last bare one. None is not passed."""
    found = _BOXED.findall(answer) or _BARE.findall(answer)
    letter = found[-1].upper() if found else None
    return letter if letter and LETTERS.index(letter) < CHOICES[suite] else None
