#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of TIME and BASE (docs/spec-method.md §3a), with the model that says what each of kclock.py's cases must give. The numbers and their errors are
kmem_model.py's. A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls (kclock_controls.py)."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kclock  # noqa: E402
import kmem_model  # noqa: E402
from kmem_model import FCALL, MISMATCH, OVERFLOW, SYNTAX, Err  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kclock.OUTPUTS for k in kclock.CASES}
OUTPUTS_DESC = "each case's error, V, V's type, and TIME or the video registers with the changed addresses"
VARS = {"A$": "A", "A%": -3, "B%": 8, "B!": 6.9, "D%": 2048, "A": 0}
TOKEN = re.compile(r'\s*(&H[0-9A-F]+|\d*\.\d+|\d+|"[^"]*"|TIME|BASE|USR|PEEK|POKE|GOSUB|LET|FOR|READ|SWAP|[A-Z][%$#!]?|.)')
START = [0, 0, 2048, 0, 0, 6144, 8192, 0, 6912, 14336, 6144, 8192, 0, 6912, 14336, 2048, 0, 0, 6912, 14336]
STEP = [1024, 64, 2048, 128, 2048] * 2 + [1024, 8192, 8192, 128, 2048] + [1024, 64, 2048, 128, 2048]
UNITS = [1024, 64, 2048, 128, 2048]


class Model(kmem_model.Model):
    def __init__(self, text, mode, alt):
        super().__init__("", alt)
        self.t, self.mode, self.type, self.time, self.base = TOKEN.findall(text), mode, 0, 1234, list(START)
        self.regs = self.registers(mode)

    def registers(self, mode):
        """the video chip's registers 2-6 for a mode, from its five addresses; SCREEN 2 sets the low bits of the colours' and the patterns'"""
        out = [a // u for a, u in zip(self.base[5 * mode:], UNITS)]
        return [out[0], out[1] | 127, out[2] | 3, *out[3:]] if mode == 2 else out

    def product(self):
        x = super().product()
        while self.next() == "\\":
            self.take()
            x = self.int16(x) // self.int16(super().product())
        return x

    def factor(self):
        if self.next() == "TIME":
            self.take()
            return self.time - 65536 if self.time > 32767 and "signed-time" in self.alt else self.time
        if self.next() == "BASE":
            self.take()
            return self.base[self.slot()]
        if self.next() == "USR":
            self.take()
            self.take("(")
            x = self.value()
            self.take(")")
            self.type = 2 if "integer" in self.alt else 4
            return x
        if self.next() == "PEEK":
            self.take()
            self.take("(")
            x = self.address(self.value())
            self.take(")")
            return [self.time % 256, self.time // 256][x - 0xFC9E]
        if self.next() in VARS:
            return VARS[self.take()]
        if self.next() == ")":
            raise Err(SYNTAX)
        return super().factor()

    def slot(self):
        self.take("(")
        n = self.value()
        self.take(")")
        n = self.int16(n)
        if not 0 <= n <= 19:
            raise Err(FCALL)
        return n

    def statement(self):
        word = self.take()
        if word == "TIME":
            self.take("=")
            self.time = self.address(self.value())
        elif word == "BASE":
            if "address-first" in self.alt:
                k = list(self.t)
                while k and k.pop(0) != "=":
                    pass
                self.t, k = k, self.t
                self.value()
                self.t = k
            n = self.slot()
            self.take("=")
            a = self.int16(self.value())
            if not 0 <= a <= 16383 or a % (1 if "any-address" in self.alt else 1024 if "one-step" in self.alt else UNITS[n % 5] if "screen-2-as-others" in self.alt else STEP[n]):
                raise Err(FCALL)
            self.base[n] = a
            if n // 5 == self.mode and "not-at-once" not in self.alt or "always-at-once" in self.alt:
                self.regs = self.registers(self.mode if "own-mode" in self.alt else {1: 2, 2: 3}.get(self.mode, self.mode))
        elif word == "POKE":
            x = self.address(self.value())
            self.comma()
            y = self.byte(self.value())
            self.time = self.time // 256 * 256 + y if x == 0xFC9E else self.time % 256 + 256 * y
        elif word == "GOSUB":
            self.take("80")
            self.time = (self.time + (0 if "stands-still" in self.alt else 80)) % 65536 if "no-wrap" not in self.alt else min(65535, self.time + 80)
        elif word in ("V", "V$", "A$", "A%"):
            self.take("=")
            x = self.value()
            if self.next() not in ("", ":"):
                self.v = x if word == "V" else self.v
                raise Err(SYNTAX)
            if isinstance(x, str) != (word[-1] == "$"):
                raise Err(MISMATCH)
            if word == "A%":
                VARS["A%"] = self.int16(x)
            elif word == "V":
                self.v = x
        else:
            raise Err(SYNTAX)
        if self.next() not in ("", ":"):
            raise Err(SYNTAX)

    def run(self):
        while self.t:
            self.statement()
            if self.t:
                self.take(":")


def run(c, alt=frozenset()):
    VARS["A%"] = -3
    m, e = Model(c.text, c.mode, alt), 0
    try:
        m.run()
    except Err as x:
        e = x.args[0]
    state = [m.time] if c.kw == "TIME" else m.regs + [x for i, (a, b) in enumerate(zip(START, m.base)) if a != b for x in (i, b)]
    return e, m.v, m.type, state


def ok(c, alt=frozenset()):
    return run(c, alt) == (c.err, c.value, c.type, c.state)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kclock.load().items()}


by = kmem_model.by


def rules(kw):
    if kw == "TIME":
        return [
            Rule("R-TIME-READ", "1. The value", "TIME is the two bytes at $FC9E, 0 to 65535, as a single-precision number; it stands anywhere in an expression.", by("read"), ok),
            Rule("R-TIME-STORE", "2. Setting it", "TIME=n takes a number from -32768 to 65535, a negative one counting down from 65536; outside that is error 6, a string error 13. A "
                 "fraction is cut off after 65536 is taken from a number of 32768 and more: 32768.9 stores 32769, and 65535.9 stores 0.", by("store"), ok),
            Rule("R-TIME-RUNS", "3. Counting", "It goes up with every frame interrupt, and from 65535 to 0.", by("runs"), ok),
            Rule("R-TIME-FORM", "4. What is missing or too much", "Nothing behind `TIME=` is error 24. TIME alone, with brackets or `$`, behind LET, and as the variable of FOR, READ or SWAP is "
                 "error 2. So is a second value, after the first is stored.", by("form"), ok),
        ]
    return [
        Rule("R-BASE-READ", "1. The value", "BASE(n) is the address of table n MOD 5 of screen mode n \\ 5, as a single-precision number, whatever mode is on. n is cut to a whole number, 0 to 19; "
             "other numbers from -32768 to 32767 are error 5, those outside error 6, a string error 13.", by("read"), ok),
        Rule("R-BASE-STORE", "2. Setting it", "The address is cut to a whole number and is a multiple of the table's step below 16384: 1024 for the names, 64 for the colours, 2048 for the "
             "patterns, 128 for the sprites' places, 2048 for their patterns, and 8192 for SCREEN 2's colours and patterns. Any other number from -32768 to 32767 is error 5, "
             "one outside error 6, a string error 13.", by("store"), ok),
        Rule("R-BASE-OTHER", "3. The screen", "An address of a mode that is not on the screen is only kept.", by("other"), ok),
        Rule("R-BASE-OWN", "3. The screen", "An address of the mode on the screen sets the video chip's registers 2 to 6 at once: in SCREEN 0 and 3 from that mode's five addresses, in SCREEN 1 from "
             "SCREEN 2's and as SCREEN 2 does, in SCREEN 2 from SCREEN 3's.", by("own"), ok),
        Rule("R-BASE-FORM", "4. What is missing or too much", "Nothing behind `BASE(n)=` is error 24. No brackets or none in them, no `=`, two numbers in the brackets and LET are error 2; so is a "
             "second value, after the first is stored.", by("form"), ok),
        Rule("R-BASE-ORDER", "5. Which error", "n is checked before anything behind the brackets is read.", by("order"), ok),
    ]
