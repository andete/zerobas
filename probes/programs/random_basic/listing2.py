# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""listing2 -- listing's lines with characters above 127, graphic characters, TAB and LF put in at any place: gen(seed, n) -> a BASIC program's text."""
import random

import listing

LINES, LIMIT, cut = 60, 300, listing.cut


def gen(seed, n=LINES):
    r = random.Random(seed * 86028121)
    out = listing.gen(seed + 500000, n).split("\r\n")
    for i in range(1, n + 1):
        number, _, text = out[i].partition(" ")
        for _ in range(r.randrange(1, 6)):
            k = r.randrange(len(text) + 1)
            graphic = "CALL" not in text.upper() and "_" not in text     # after CALL: docs/keywords/CALL.md, the differences
            text = text[:k] + r.choice([lambda: chr(r.randrange(128, 256)), lambda: chr(r.randrange(128, 256)) * r.randrange(1, 4), lambda: "\t", lambda: chr(1) + chr(r.randrange(65, 96)) if graphic else "\t"])() + text[k:]
        out[i] = f"{number} {text}"
    return "\r\n".join(out)
