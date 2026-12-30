#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of SPRITE$, SPRITE ON/OFF/STOP and PUT SPRITE (docs/spec-method.md §3a), with the model that says what each of kspr.py's cases must give: the error, V, V$, the
last point, the drawing colour, the trap's state and the changed bytes of the two sprite tables. A rule holds when the model gives what was recorded; `alt` switches one law off,
for the controls."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kmem_model  # noqa: E402
import kspr  # noqa: E402
from kmem_model import FCALL, MISMATCH, MISSING, SYNTAX, Err  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {"SPRITE": kspr.OUTPUTS}
OUTPUTS_DESC = {"err": "the error's number, 0: none", "value": "V, -1 before the case", "string": "V$, in hex", "cells": "GXPOS, GYPOS, GRPACX, GRPACY, ATRBYT and the trap's state",
                "tables": "each changed byte: its place in the attribute table, or 80 and up in the pattern table, and its value, in hex"}
TOKEN = re.compile(r'(&H[0-9A-F]+|\d+\.?\d*|\.\d+|"[^"]*"|STRING\$|SPRITE\$|SPRITE|SCREEN|COLOR|VPEEK|GOSUB|GOTO|MID\$|STEP|STOP|LINE|LEN|VAL|PUT|LET|OFF|ON|[A-Z][%$]?|.)')
ATTRIBUTES, PATTERNS = 0x1B00, 0x3800


class Model(kmem_model.Model):
    def __init__(self, c, alt):
        super().__init__("", alt)
        self.t = TOKEN.findall(c.text.replace(" ", ""))
        self.vars, self.vs, self.h = {"A$": "AB", "A%": 3}, "", 0
        self.point, self.trap, self.handler, self.hits = [100, 50], 0, False, False
        self.mode = self.size = 0
        self.vram, self.colour = [0] * 16384, 15
        if re.match(r"SCREEN\d(,\d)?:", c.text):
            self.take()
            self.s_screen()
            self.take()
        else:
            self.screen(2, 0)
        self.start = self.vram[:]

    def screen(self, mode, size=None):
        self.mode, self.size = mode, self.size if size is None else size
        if "size-goes" in self.alt and size is None:
            self.size = 0
        if mode:
            for i in range(32):
                a = ATTRIBUTES + 4 * i
                self.vram[a], self.vram[a + 2], self.vram[a + 3] = 209, i * (4 if self.bytes() == 32 else 1), self.colour
                if "x-goes" in self.alt:
                    self.vram[a + 1] = 0
            if size is not None or "shapes-go" in self.alt:
                self.vram[PATTERNS:PATTERNS + 2048] = [0] * 2048

    # the text
    def product(self):
        x = super().product()
        while isinstance(x, str) and self.next() == "+":
            self.take()
            x += super().product()
        return x

    def value(self):
        x = super().value()
        while self.next() in ("=", ">"):
            op, y = self.take(), super().value()
            if isinstance(x, str) != isinstance(y, str):
                raise Err(MISMATCH)
            x = -(x == y if op == "=" else x > y)
        return x

    def factor(self):
        x = self.next()
        if x in ("SPRITE$", "LEN", "VAL", "VPEEK"):
            self.take()
            if "no-brackets" not in self.alt or self.next() == "(":
                self.take("(")
            y = self.value()
            y = self.pattern(self.byte(y)) if x == "SPRITE$" else len(y) if x == "LEN" else 0 if x == "VAL" else self.vram[int(y)]
            if "no-brackets" not in self.alt or self.next() == ")":
                self.take(")")
            return y
        if x in ("STRING$", "MID$"):
            self.take()
            self.take("(")
            y = [self.value()]
            while self.next() == ",":
                self.take()
                y.append(self.value())
            self.take(")")
            return chr(int(y[1])) * int(y[0]) if x[0] == "S" else y[0][int(y[1]) - 1:int(y[1] + y[2]) - 1]
        if x == "V" or x == "H":
            self.take()
            return self.h if x == "H" else self.v
        if x in self.vars:
            return self.vars[self.take()]
        return super().factor()

    def end(self):
        return self.next() in ("", ":")

    # the shapes
    def bytes(self):
        return 32 if self.size > 1 else 8

    def pattern_place(self, n):
        return PATTERNS + n * (8 if "always-8" in self.alt else self.bytes())

    def pattern(self, n):
        a = self.pattern_place(n)
        y = "".join(chr(self.vram[(a + i) % 16384]) for i in range(self.bytes()))
        return y.rstrip("\0") if "reads-short" in self.alt else y

    def s_shape(self):
        if self.mode == 0 and "any-mode" not in self.alt:
            raise Err(FCALL)
        self.take("(")
        n = self.value()
        if "late" not in self.alt:
            n = self.byte(n)
        self.take(")")
        self.take("=")
        x = self.value()
        if not isinstance(x, str):
            raise Err(MISMATCH)
        n = self.byte(n)
        if "not-padded" not in self.alt:
            x = x.ljust(self.bytes(), "\0")
        for i, y in enumerate(x[:self.bytes()]):
            a = self.pattern_place(n) + i
            if a < 16384 or "stays-inside" not in self.alt:
                self.vram[a % 16384] = ord(y)

    # the places
    def s_put(self):
        self.take("SPRITE")
        if self.mode == 0 and "any-mode" not in self.alt:
            raise Err(FCALL)
        n = self.value()
        if "late" not in self.alt:
            self.plane(n)
        self.take(",")
        a = ATTRIBUTES + 4 * self.plane(n)
        if self.next() != ",":
            self.position(a)
        elif "forgets" in self.alt:
            self.vram[a:a + 2] = [209, 0]
        if self.end():
            return
        self.take(",")
        if self.next() != ",":
            x = self.missing()
            self.vram[a + 3] = self.vram[a + 3] & 128 | self.up_to(x, 15)
            if self.end():
                return
        self.take(",")
        x = self.up_to(self.missing(), 255 if self.bytes() == 8 or "pattern-255" in self.alt else 63)
        self.vram[a + 2] = x * (4 if self.bytes() == 32 and "pattern-as-is" not in self.alt else 1) % 256

    def plane(self, n):
        return self.up_to(n, 31)

    def missing(self):
        if self.end():
            raise Err(SYNTAX if "missing-is-syntax" in self.alt else MISSING)
        return self.value()

    def up_to(self, x, most):
        x = self.byte(x)
        if x > most:
            raise Err(FCALL)
        return x

    def pair(self):
        if self.next() == "@":
            self.take()
        step = self.next() == "STEP"
        if step:
            self.take()
        self.take("(")
        x = self.int16(self.value())
        self.take(",")
        y = self.int16(self.value())
        self.take(")")
        if step and "step-is-absolute" not in self.alt:
            x, y = x + self.point[0], y + self.point[1]
        self.point = [x, y]
        return x, y

    def position(self, a):
        x, y = self.pair()
        if "clips" in self.alt:
            x, y = min(max(x, -32), 255), min(max(y, 0), 191)
        self.vram[a] = y % 256
        early = x < 0 and "no-shift" not in self.alt
        self.vram[a + 1] = (x + 32 * early) % 256
        self.vram[a + 3] = self.vram[a + 3] & 127 | 128 * early

    def s_color(self):
        self.colour = int(self.value())

    def s_line(self):
        self.take("-")
        self.pair()

    # the trap
    def collide(self):
        a, b = self.vram[ATTRIBUTES:ATTRIBUTES + 2], self.vram[ATTRIBUTES + 4:ATTRIBUTES + 6]
        return self.vram[PATTERNS] == 255 and a == b

    def tick(self, n):
        for _ in range(n):
            if self.collide() and (self.trap & 1 or "stop-remembers" in self.alt and self.trap):
                self.trap |= 4
            self.check()

    def check(self):
        while self.trap == 5 and self.handler:
            self.trap, self.h = 1, self.h + 1
            if "once" in self.alt:
                self.handler = False

    def s_sprite(self):
        x = self.take() if self.t else ""
        if x not in ("ON", "OFF", "STOP"):
            raise Err(SYNTAX)
        if x == "STOP":
            self.trap = self.trap | 2 if "stop-alone" not in self.alt else 2
        else:
            self.trap = 0 if x == "OFF" else self.trap & 4 | 1

    def s_on(self):
        self.take("SPRITE")
        self.take("GOSUB")
        if self.end():
            self.handler = False
            return
        n = self.take()
        if n not in ("40", "50", "55"):
            raise Err(8)
        if not self.end():
            raise Err(SYNTAX)
        self.handler = True

    def s_gosub(self):
        if self.take() == "50":
            self.tick(9)
        else:
            self.vram[PATTERNS:PATTERNS + 8] = [255] * 8
            self.vram[ATTRIBUTES:ATTRIBUTES + 8] = [9, 9, 0, 8, 9, 9, 0, 9]
            self.point = [9, 9]
            self.tick(1)

    def s_screen(self):
        mode = int(self.value())
        size = None
        if self.next() == ",":
            self.take()
            size = int(self.value())
        self.screen(mode, size)

    WORDS = {"SPRITE$": "shape", "SPRITE": "sprite", "PUT": "put", "ON": "on", "GOSUB": "gosub", "SCREEN": "screen", "COLOR": "color", "LINE": "line"}

    def run(self):
        while True:
            x = self.next()
            if x in self.WORDS:
                self.take()
                getattr(self, "s_" + self.WORDS[x])()
            elif x in ("V", "V$", "H"):
                self.take()
                self.take("=")
                y = self.value()
                if isinstance(y, str) != (x == "V$"):
                    raise Err(MISMATCH)
                if x == "V$":
                    self.vs = y
                elif x == "H":
                    self.h = y
                else:
                    self.v = y
            else:
                raise Err(SYNTAX)
            if not self.end():
                raise Err(SYNTAX)
            if x != "SPRITE" or "at-once" in self.alt:
                self.check()
            if not self.t:
                return
            self.take()

    def tables(self):
        places = [*range(ATTRIBUTES, ATTRIBUTES + 128), *range(PATTERNS, PATTERNS + 2048)]
        return "".join(f"{i:04X}{self.vram[a]:02X}" for i, a in enumerate(places) if self.vram[a] != self.start[a])


def run(c, alt=frozenset()):
    m, e = Model(c, alt), 0
    try:
        m.run()
    except Err as x:
        e = x.args[0]
    p = [x % 65536 for x in m.point]
    return e, m.v, "".join(f"{ord(x):02X}" for x in m.vs), [*p, *p, 15, m.trap], m.tables()


def ok(c, alt=frozenset()):
    return run(c, alt) == (c.err, c.value, c.string, c.cells, c.tables)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kspr.load().items()}


by = kmem_model.by


RULES = [
    ("SET", "1. The shape", "SPRITE$(n)=x$ puts x$ in pattern n: 8 bytes, or 32 when SCREEN's size is 2 or 3. A shorter string is filled up with zeros, a longer one is cut."),
    ("GET", "1. The shape", "SPRITE$(n) always gives all 8 or 32 bytes, in every screen mode, SCREEN 0 too."),
    ("BEYOND", "1. The shape", "With 32 bytes the table holds 64 patterns. n goes on to 255 there: the bytes go to, and come from, the address that follows, and behind &H3FFF at 0 again, where SCREEN 2 has its own shapes."),
    ("SIZE", "1. The shape", "The size stays when SCREEN leaves it out, and the shapes too; SCREEN with a size clears them. Both put each plane's y at 209 and its pattern and colour at the plane's own number and COLOR's, and leave its x."),
    ("PLACE", "2. The place", "PUT SPRITE n,(x,y) puts y and x, modulo 256, in the plane's four bytes. A negative x is stored as x+32, with bit 7 of the colour byte set; another x clears that bit. STEP counts from the last point. The place becomes the last point."),
    ("LEFT", "2. The place", "What is left out stays. A comma with nothing behind it is error 24, after what stands before it is done."),
    ("PATTERN", "2. The place", "The pattern is 0 to 255, or 0 to 63 with 32 bytes: then four times the number is stored."),
    ("MODE", "2. The place", "PUT SPRITE and SPRITE$(n)= are error 5 in SCREEN 0, before anything behind them is read."),
    ("STATE", "3. The trap", "SPRITE ON makes the trap's state in TRPTBL 1, OFF makes it 0, STOP adds 2. A collision adds 4 when it is ON, STOP behind ON included. ON leaves the 4 there."),
    ("EVENT", "3. The trap", "The handler of ON SPRITE GOSUB runs when the state is 5: every frame while the sprites touch, and later for a collision that came under STOP or before the trap had a line. After SPRITE ON one more statement runs first."),
    ("NUMBER", "4. Errors", "Numbers are cut to whole numbers. The plane is 0 to 31, the colour 0 to 15, SPRITE$'s n 0 to 255: others are error 5. x and y take all of -32768 to 32767. Past that every number is error 6. The wrong type is error 13."),
    ("FORM", "4. Errors", "Wrong forms are error 2; nothing behind PUT SPRITE or behind SPRITE$(n)= is error 24; a line that does not exist is error 8. What stands behind the end gives its error after the work is done."),
    ("ORDER", "4. Errors", "Each number is checked before the next is read, and each part is stored before the next is read."),
]


def rules(kw):
    return [Rule(f"R-SPRITE-{name}", section, text, by(name.lower()), ok) for name, section, text in RULES]
