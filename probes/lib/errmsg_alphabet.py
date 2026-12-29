# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""errmsg_alphabet -- the messages this ROM can print, read from its source.

A probe that names the message on a screen by a list of its own goes wrong in silence: a message the list
lacks, or spells another way, reads as an empty screen. So the list comes from the source: the error texts, which are
packed (err_texts, with the words of et_words and the keywords' tokens), and INPUT's two messages in basic/str-engine.asm.

    errmsg_alphabet.MESSAGES          # tuple, longest first
    errmsg_alphabet.classify(text)    # "<Type mismatch>", "<UNREADABLE: ...>" with the text, or "" for a blank screen

One-word messages (`Overflow`) are not in it: they would match a program's own output.
"""
from __future__ import annotations

import glob
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_DB = re.compile(r'^\s*(?:\w+\s*:)?\s*db\s+"([^"]*)",0\s*(?:;.*)?$', re.M)


_PART = re.compile(r'"([^"]*)"|(\w+)')


def _packed(source, label):
    """The texts of the list at `label`, each as its parts: (text, None) or (None, name)."""
    at = re.search(rf"^{label}:\s*db\s+0\s*$\n((?:\s+db\s.*\n)+)", source, re.M)
    return [[(t, n or None) for t, n in _PART.findall(re.sub(r"\s;.*", "", line).split("db", 1)[1])][:-1]
            for line in at[1].splitlines()] if at else []


def _derive():
    source = ""
    for path in sorted(glob.glob(os.path.join(ROOT, "basic", "*.asm"))):    # the parts of BASIC move between the files
        with open(path, encoding="utf-8") as f:
            source += f.read() + "\n"
    words, number = _packed(source, "et_words"), dict(re.findall(r"^(EW_\w+)\s+equ\s+(\d+)", source, re.M))

    def text(parts):
        return "".join(t if name is None else name[:-6] if name.endswith("_TOKEN") else text(words[int(number[name]) - 1])
                       for t, name in parts)

    out = {text(parts) for parts in _packed(source, "err_texts")}
    with open(os.path.join(ROOT, "basic/str-engine.asm"), encoding="utf-8") as f:
        out.update(_DB.findall(f.read()))
    # Longest first: `File not found` before any shorter part of it.
    return tuple(sorted((s for s in out if " " in s and s == s.strip() and re.search(r"[a-z]", s)), key=lambda s: (-len(s), s)))


MESSAGES = _derive()


def classify(txt: str) -> str:
    """`<Name>` for a message this ROM can print, `<UNREADABLE: ...>` for text it
    cannot name, `""` for a genuinely blank screen."""
    for e in MESSAGES:
        if e in txt:
            return f"<{e}>"
    rest = txt.replace("Ok", "").strip()
    return f"<UNREADABLE: {rest[:48]}>" if rest else ""


if __name__ == "__main__":
    import sys
    if "--selftest" in sys.argv:
        bad = 0
        # Known-answer arms, hand-verified against the ROM source. Each is a
        # string the machine PRINTS, so a derivation that misses one is red.
        for want in ("Syntax error", "Type mismatch", "Subscript out of range",
                     "Out of memory", "Out of string space", "FIELD overflow",
                     "Missing operand", "Illegal function call",
                     "Undefined user function", "String formula too complex",
                     "Line buffer overflow", "Unprintable error"):
            if want not in MESSAGES:
                print(f"  FAIL  derived alphabet is missing {want!r}")
                bad += 1
        # The case is part of the text.
        if "Field overflow" in MESSAGES:
            print("  FAIL  `Field overflow` is not what the ROM says")
            bad += 1
        for m in MESSAGES:
            if any(c for c in m if ord(c) < 0x20):
                print(f"  FAIL  {m!r} is not a decoded message")
                bad += 1
        if classify("") != "":
            print("  FAIL  a blank screen must classify as empty")
            bad += 1
        if not classify("Nonsense here").startswith("<UNREADABLE"):
            print("  FAIL  unnameable text must be UNREADABLE, never a sentinel")
            bad += 1
        if classify("Ok") != "":
            print("  FAIL  a bare prompt is a blank screen")
            bad += 1
        print(f"{len(MESSAGES)} message(s) derived; "
              f"{'0 failures' if not bad else f'{bad} FAILURE(S)'}")
        raise SystemExit(1 if bad else 0)
    for m in MESSAGES:
        print(m)
