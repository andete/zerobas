# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read, and no program here reads dots of the text screen.
"""kanjiany -- programs of the other kinds with CALL KANJI in front, MSX2+ and turbo R: gen(seed) -> a BASIC program's text.

Left out are the kinds that read back a text screen (letter shapes would be in the answer), those with a way of their own to read the printer, and fm: a string takes the
originals one to three ticks more or less there, also one against the other."""
import importlib
import re

MSX2P, LIMIT = True, 900
KINDS = ["graphics5", "pages", "mistakes2", "using2", "strings", "flow", "memory", "nesting", "trapped", "files", "rawfile", "names", "crunch", "calls", "mistakes3", "printer", "using",
         "expressions"]


def cut(printer):
    """the printer's lines without the codes of a kanji printer -> {test: answer}"""
    text = re.sub(r"\x1b.|\0", "", "\n".join(printer))
    return {m[1]: m[2].strip("\n") for m in re.finditer(r"(?ms)^(\d{3,4}):(.*?)(?=^\d{3,4}:|\Z)", text)}


def gen(seed):
    base = importlib.import_module(KINDS[seed % len(KINDS)])
    program = base.gen(7000 + seed)
    assert int(re.match(r"\d+", program)[0]) > 1
    return f"1 CALL KANJI{seed // len(KINDS) % 4}\r\n" + program
