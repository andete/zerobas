#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of DSKF, DSKI$ and DSKO$ (docs/spec-method.md §3a), with the model that says what each of kdsk.py's cases must give: what the screen shows after each command, and which
sectors of the disk have changed. A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kdir_model  # noqa: E402
import kdsk  # noqa: E402
from kdir_model import Directory, Entry  # noqa: E402
from kfil_model import Cell  # noqa: E402
from kmem_model import MISMATCH, MISSING, OVERFLOW, SYNTAX, Err, by  # noqa: E402
from kopn_model import DRIVE, file_name  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kdsk.OUTPUTS for k in kdsk.CASES}
OUTPUTS_DESC = "what the screen shows after each command, and the sectors of the disk that have changed: 1300=600 says that sector 1300 now holds what sector 600 had"
TOKEN = re.compile(r"DSKI\$|DSKO\$|&H[0-9A-F]+|" + kdir_model.TOKEN.pattern)


class Model(kdir_model.Model):
    TOKEN = TOKEN

    def __init__(self, c, alt):
        super().__init__(c, alt)
        self.disk = Directory([Entry(file_name("A.TXT"), list("one")), Entry(file_name("B.TXT"), list("two" * 600))])
        self.sectors, self.buffer = {n: n for n in kdsk.OURS}, None

    def known(self, x, a, b=None, n=None):
        return super().known(x, a, chr(b) if x == "STRING$" else b, n)

    def factor(self):
        x = self.next()
        if x[:2] == "&H":
            return int(self.take()[2:], 16)
        if x == "DSKO$":
            raise Err(SYNTAX)
        if x not in ("DSKF", "DSKI$"):
            return super().factor()
        self.take()
        self.take("(")
        if "missing-is-24" in self.alt and self.next() == ")":
            raise Err(MISSING)
        if x == "DSKF":
            drive = self.value()
            self.take(")")
            self.drive(self.byte(drive))
            busy = {f.name: 0 if f.done == 0 else -(-f.done // 1024) for f in self.files.values()} if "open-counts" not in self.alt else {}
            return 713 - sum(busy.get(e.name, max(1, -(-len(e.data) // 1024))) for e in self.disk if e)
        drive, n = self.two()
        self.take(")")
        self.drive(drive)
        at = self.at(n)
        if at in self.sectors:
            self.buffer = self.sectors[at]
        return "x" if "has-a-value" in self.alt else ""

    def drive(self, n):
        if n > 2 and "any-drive" not in self.alt:
            raise Err(DRIVE)

    def two(self):
        """the drive and the sector, both read before the drive is looked at"""
        drive = self.byte(self.value())
        if "drive-first" in self.alt:
            self.drive(drive)
        self.take(",")
        return drive, self.word(self.value())

    def word(self, x):
        if isinstance(x, str):
            raise Err(MISMATCH)
        x = round(x) if "rounded" in self.alt else int(x)
        if not -32768 <= x < 65536 or "signed" in self.alt and x > 32767:
            raise Err(OVERFLOW)
        return x & 0xFFFF

    def at(self, n):
        track, sector = divmod(n, 18)
        n = (track if "all-of-the-track" in self.alt else track % 128) * 18 + sector
        return n if n < 1440 else None

    def s_dsko(self):
        drive, n = self.two()
        if not self.end() and "writes-first" not in self.alt:
            raise Err(SYNTAX)
        self.drive(drive)
        at = self.at(n)
        if at is not None and "no-write" not in self.alt:
            self.sectors[at] = self.buffer
        if not self.end():
            raise Err(SYNTAX)

    def s_if(self):
        x = self.value()
        self.take("=")
        same = x == self.value()
        self.take("THEN")
        if not same:
            self.t = []
        else:
            self.t.insert(0, ":")


Model.STATEMENTS = {**kdir_model.STATEMENTS, "DSKO$": Model.s_dsko, "IF": Model.s_if}


def run(c, alt=frozenset()):
    m = Model(c, alt)
    m.run()
    return m.shown, [f"{n}={v}" for n, v in sorted(m.sectors.items()) if v != n]


def ok(c, alt=frozenset()):
    return run(c, alt) == (c.shown, c.sectors)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kdsk.load().items()}


NUMBER = "The number is cut to a whole one. -32768 to 65535 will do, others are error 6 (Overflow). A negative one counts as 65536 more. On a disk of 720 KB sector n and sector n + 2304 are the same one: 32767 is 511, 40000 is 832 and -1, which is 65535, is 1023."
BYTE = "The drive is cut to a whole number: 0 and 1 are the drive of a machine that has one. 3 to 255 are error 62 (Bad drive name), below 0 or above 255 is error 5 (Illegal function call), past 32767 or -32768 error 6 (Overflow), and a string error 13 (Type mismatch)."
ORDER = "First the drive is read as a byte, then the sector, then the end of the statement. Only then is the drive looked for. When one of these is wrong the disk is as it was."
TEXT = {
    "DSKF": {
        "one": ("What it does", "DSKF gives the free room on the disk in clusters, which are 1 KB on a disk of 720 KB. An empty file that was closed takes one as well. While a file is written, only what has gone to the disk counts."),
        "drive": ("Errors", BYTE),
        "form": ("Errors", "Every other form is error 2 (Syntax error), DSKF at the start of a statement too."),
    },
    "DSKI$": {
        "one": ("What it does", "DSKI$ reads a sector of the disk into the buffer that DSKO$ writes. Its value is an empty string. It works anywhere in a string expression."),
        "sector": ("What it does", NUMBER + " A sector that is not there is no error, and the buffer stays as it is."),
        "drive": ("Errors", BYTE + " The buffer stays as it is then."),
        "form": ("Errors", "Every other form is error 2 (Syntax error), DSKI$ at the start of a statement too. A sector that is a string is error 13 (Type mismatch)."),
        "order": ("Errors", ORDER),
    },
    "DSKO$": {
        "one": ("What it does", "DSKO$ writes the buffer to a sector of the disk, at once. The buffer stays as it is."),
        "sector": ("What it does", NUMBER + " With a sector that is not there nothing is written, and there is no error."),
        "drive": ("Errors", BYTE + " Nothing is written then."),
        "form": ("Errors", "Nothing behind the word or behind the comma is error 24 (Missing operand), other wrong forms are error 2 (Syntax error). A sector that is a string is error 13 (Type mismatch). Nothing is written then."),
        "order": ("Errors", ORDER),
    },
}


def rules(kw):
    heads = sorted(dict.fromkeys(head for head, _ in TEXT[kw].values()), reverse=True)
    laws = sorted(TEXT[kw].items(), key=lambda x: heads.index(x[1][0]))
    return [Rule(f"R-{kw}-{law.upper()}", f"{1 + heads.index(head)}. {head}", text, by(law), ok) for law, (head, text) in laws]
