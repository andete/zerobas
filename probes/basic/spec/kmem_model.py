#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of PEEK, POKE, INP, OUT, WAIT, VPEEK and VPOKE (docs/spec-method.md §3a), with the model that says what each of kmem.py's cases must give: the
error, V, and the bytes afterwards. A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls (kmem_controls.py)."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kmem  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kmem.OUTPUTS for k in kmem.CASES}
OUTPUTS_DESC = "each case's error, V, and the seven bytes afterwards"
VARS = {"A$": "A", "A%": -12288, "A#": 53248, "B%": 66, "B#": 67.9, "B!": 68.9, "C%": 161, "D%": 16000, "D#": 16001.5, "E%": 162}
TOKEN = re.compile(r'\s*(&H[0-9A-F]+|\d*\.\d+|\d+|"[^"]*"|VPEEK|VPOKE|PEEK|POKE|WAIT|INP|OUT|[A-Z][%$#!]?|.)')
SYNTAX, FCALL, OVERFLOW, DIVISION, MISMATCH, MISSING = 2, 5, 6, 11, 13, 24


class Err(Exception):
    pass


class Model:
    def __init__(self, text, alt):
        self.t, self.alt, self.v = TOKEN.findall(text), alt, -1
        self.ram, self.vram, self.psg = {0xD000: 9, 0xD001: 8, 0xD002: 207}, {16000: 5, 16001: 206}, {0: 205, 2: 66}

    # the text
    def next(self):
        return self.t[0] if self.t else ""

    def take(self, want=None):
        if want and self.next() != want:
            raise Err(SYNTAX)
        return self.t.pop(0)

    def comma(self):
        self.take(",")

    def value(self):
        x = self.product()
        while self.next() in ("+", "-"):
            x = x + self.number(self.product()) if self.take() == "+" else x - self.number(self.product())
        return x

    def product(self):
        x = self.factor()
        while self.next() in ("*", "/"):
            if self.take() == "*":
                x *= self.factor()
            else:
                y = self.factor()
                if not y:
                    raise Err(DIVISION)
                x /= y
        return x

    def factor(self):
        if not self.t:
            raise Err(SYNTAX if "missing-is-syntax" in self.alt else MISSING)
        x = self.take()
        if x == "-":
            return -self.factor()
        if x == "(":
            x = self.value()
            self.take(")")
            return x
        if x in ("PEEK", "INP", "VPEEK"):
            if "no-brackets" in self.alt and self.next() != "(":
                return self.read(x, self.value())
            self.take("(")
            y = self.read(x, self.value())
            self.take(")")
            return y
        if x[0] == '"':
            return x[1:-1]
        if x in VARS:
            return VARS[x]
        if x[:2] == "&H":
            y = int(x[2:], 16)
            return y - 65536 if y > 32767 else y
        if x[0] in ".0123456789":
            return float(x)
        raise Err(SYNTAX)

    def number(self, x):
        if isinstance(x, str):
            raise Err(MISMATCH)
        return x

    def whole(self, x):
        return round(x) if "rounds" in self.alt else int(x // 1) if "rounds-down" in self.alt else int(x)

    # the arguments
    def address(self, x):
        x = self.number(x)
        if "any-address" not in self.alt and not (-32768 if "strict-bottom" in self.alt else -32769) < x < 65536 or "signed-address" in self.alt and x >= 32768:
            raise Err(OVERFLOW)
        return self.whole(x - 65536 if x >= 32768 else x) % 65536

    def int16(self, x):
        x = self.whole(self.number(x))
        if not -32768 <= x <= 32767:
            raise Err(FCALL if "one-error" in self.alt else OVERFLOW)
        return x

    def byte(self, x):
        x = self.int16(x)
        if not 0 <= x <= 255 and "byte-wraps" not in self.alt:
            raise Err(FCALL)
        return x % 256

    def place(self, x):
        x = self.int16(x)
        if not 0 <= x <= 16383 and "vram-wraps" not in self.alt:
            raise Err(FCALL)
        return x % 16384

    def where(self, word, x):
        return self.place(x) if word[0] == "V" else self.address(x)

    # the statements and functions
    def read(self, word, x):
        a = self.where(word, x)
        if word == "INP":
            y = self.psg[0] if a % 256 == 0xA2 else 0
        else:
            y = (self.vram if word == "VPEEK" else self.ram).get(a, 32 if a == 0 else 0)
        return y - 256 if "signed-byte" in self.alt and y > 127 else y

    def write(self, word, a, y):
        if word == "OUT":
            if a % 256 == 0xA1:
                self.psg[0] = y
            elif "wide-port" in self.alt:
                raise Err(OVERFLOW)
        else:
            (self.vram if word == "VPOKE" else self.ram)[a] = y

    def statement(self):
        word = self.take()
        if word in ("V", "V$"):
            self.take("=")
            x = self.number(self.value())
            if self.t:
                raise Err(SYNTAX)
            self.v = x
            return
        if word not in ("POKE", "OUT", "WAIT", "VPOKE"):
            raise Err(SYNTAX)
        x = self.value()
        late = "address-checked-late" in self.alt
        a = None if late else self.where(word, x)
        self.comma()
        y = self.value()
        if "checks-together" in self.alt and word == "WAIT" and self.next() == ",":
            self.take()
            z = self.value()
            y, z = self.byte(y), self.byte(z)
        else:
            y, z = self.byte(y), 0
            if word == "WAIT" and self.next() == ",":
                self.take()
                z = self.byte(self.value())
        a = self.where(word, x) if late else a
        if self.t and "end-first" in self.alt:
            raise Err(SYNTAX)
        if word == "WAIT":
            z = 0 if "no-xor" in self.alt else z
            if a % 256 != 0xA2 or not (self.psg[0] ^ z) & y or "all-bits" in self.alt and (self.psg[0] ^ z) & y != y:
                raise Err("waits")
        else:
            self.write(word, a, y)
        if self.t:
            raise Err(SYNTAX)


def run(text, alt=frozenset()):
    m, e = Model(text, alt), 0
    try:
        m.statement()
    except Err as x:
        e = x.args[0]
    return e, m.v, [m.ram[0xD000], m.ram[0xD001], m.ram[0xD002], m.vram[16000], m.vram[16001], m.psg[0], m.psg[2]]


def ok(c, alt=frozenset()):
    return run(c.text, alt) == (c.err, c.value, c.bytes)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kmem.load().items()}


def by(law):
    return lambda c: c.law == law


ADDRESS = "The address is a number from -32768 to 65535, a negative one counting down from 65536; outside that is error 6, a string error 13. {} A fraction is cut off "\
    "after 65536 is taken from a number of 32768 and more, so 53248.9 is $D001 and -12288.9 is $D000."
PORT = "The port goes by the rule of PEEK's address, -32768 to 65535, and its low byte counts: 161, 417, -95 and 65185 are one port. Outside that is error 6, a "\
    "string error 13. A fraction goes as there too: 65440.5 is port $A1."
VRAM = "The address is cut to a whole number and is 0 to 16383; other numbers from -32768 to 32767 are error 5, those outside error 6, a string error 13."
VALUE = "The value is cut to a whole number and is 0 to 255; other numbers from -32768 to 32767 are error 5, those outside error 6, a string error 13. Nothing is "\
    "written then."
TEXT = {
    "PEEK": {"read": "PEEK(a) is the byte at address a, 0 to 255, in any place of an expression.", "address": ADDRESS.replace(" {}", "")},
    "POKE": {"address": "POKE a,v writes v at address a and changes nothing else. " + ADDRESS.replace(" {}", ""), "value": VALUE},
    "INP": {"read": "INP(p) is what port p gives, in any place of an expression.", "address": PORT},
    "OUT": {"address": "OUT p,v sends v to port p. " + PORT, "value": VALUE.replace("written", "sent")},
    "WAIT": {"test": "WAIT p,m,x goes on as soon as (what port p gives XOR x) AND m is not 0: one bit is enough. Without x it is 0.", "address": PORT,
             "value": "Both m and x are cut to a whole number and are 0 to 255; other numbers from -32768 to 32767 are error 5, those outside error 6, a string error 13."},
    "VPEEK": {"read": "VPEEK(a) is the byte at address a of video memory, 0 to 255, in any place of an expression.", "address": VRAM},
    "VPOKE": {"address": "VPOKE a,v writes v at address a of video memory and changes nothing else. " + VRAM, "value": VALUE},
}
FUNCTION = "One argument, in brackets: none, two or no brackets are error 2, and so is {} as a statement."
STATEMENT = "Nothing behind {0}, or behind its comma, is error 24; a missing comma or first argument is error 2. A third argument is error 2 too, but the byte has been {1} by then."
ORDER = "The {} is checked before the value is worked out: {} 99999,1/0 is error 6."
WAITS = {"form": "Nothing behind WAIT, or behind a comma, is error 24; a missing comma or first argument is error 2. A fourth argument is error 2 too, once the wait is over.",
         "order": "Each argument is checked before the next one is worked out, and all of them before the port is read: WAIT &HA2,256,1/0 is error 5."}
SECTIONS = {"test": "The test", "read": "The byte", "address": "The {}", "value": "The value", "form": "What is missing or too much", "order": "Which error"}


def rules(kw):
    text = dict(TEXT[kw])
    if kw == "WAIT":
        text.update(WAITS)
    elif "read" in text:
        text["form"] = FUNCTION.format(kw)
    else:
        text["form"], text["order"] = STATEMENT.format(kw, "sent" if kw == "OUT" else "written"), ORDER.format("port" if kw == "OUT" else "address", kw)
    where = "port" if kw in ("INP", "OUT", "WAIT") else "address"
    return [Rule(f"R-{kw}-{'PORT' if law == 'address' and where == 'port' else law.upper()}", f"{n}. {SECTIONS[law].format(where)}", text[law], by(law), ok)
            for n, law in enumerate((x for x in SECTIONS if x in text), 1)]
