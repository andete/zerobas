#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of PSET, PRESET, POINT and LINE (docs/spec-method.md §3a), with the model that says what each of kgfx.py's cases must give: the error, V, the cells of the last
point and the drawing colour, and every byte of the picture. The numbers and their errors are kmem_model.py's. A rule holds when the model gives what was recorded; `alt`
switches one law off, for the controls."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kgfx  # noqa: E402
import kmem_model  # noqa: E402
from kmem_model import FCALL, MISMATCH, SYNTAX, Err  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kgfx.OUTPUTS for k in kgfx.CASES}
OUTPUTS_DESC = "each case's error, V, the last point's cells with the colour and the mode, and the picture"
VARS = {"A$": "AB", "A%": 3, "B": 0, "C": 0, "X": 0}
TOKEN = re.compile(r'\s*(\d+\.?\d*|\.\d+|"[^"]*"|PRESET|PSET|POINT|LINE|STEP|SCREEN|COLOR|TO|[A-Z][%$#!]?|.)')


class Model(kmem_model.Model):
    def __init__(self, c, alt):
        super().__init__("", alt)
        self.t = TOKEN.findall(c.text)
        self.mode, self.front, self.back = 2, 15, 4
        self.corner, self.last, self.ink = [100, 50], [100, 50], 15
        self.clear()

    def clear(self):
        self.dots, self.colours = [0] * 6144, [4] * 6144
        self.blocks = [0x44] * 1536

    def end(self):
        return self.next() in ("", ":")

    def factor(self):
        if self.next() in VARS:
            return VARS[self.take()]
        if self.next() == "POINT":
            self.take()
            x, y = self.point(moves="point-moves" in self.alt)
            return self.read(x, y)
        return super().factor()

    # a dot
    def read(self, x, y):
        if x > 255 or y > 191:
            if "off-is-error" in self.alt:
                raise Err(FCALL)
            return -1
        if self.mode == 3:
            b = self.blocks[self.block(x, y)]
            return b % 16 if x & 4 and "wide-blocks" not in self.alt else b // 16
        a = self.group(x, y)
        return self.colours[a] // 16 if self.dots[a] & 128 >> x % 8 and "reads-back" not in self.alt else self.colours[a] % 16

    @staticmethod
    def group(x, y):
        return y // 8 * 256 + x // 8 * 8 + y % 8

    @staticmethod
    def block(x, y):
        return y // 32 * 256 + x // 8 * 8 + y // 4 % 8

    def set(self, x, y, c):
        if self.mode == 3:
            a = self.block(x, y)
            b = self.blocks[a]
            self.blocks[a] = c * 17 if "wide-blocks" in self.alt else b & 0xF0 | c if x & 4 else b & 15 | c << 4
            return
        a, bit = self.group(x, y), 128 >> x % 8
        front, back = divmod(self.colours[a], 16)
        if c == back and "no-clear" not in self.alt:
            self.dots[a] &= 255 - bit
        elif c == front:
            self.dots[a] |= bit
        elif self.dots[a] | bit == 255 and "no-swap" not in self.alt:
            self.dots[a] &= 255 - bit
            self.colours[a] = front << 4 | c
        else:
            self.dots[a] |= bit
            self.colours[a] = c << 4 | back

    # the arguments
    def pair(self):
        bare = "no-brackets" in self.alt and self.next() != "("
        if not bare:
            self.take("(")
        x = self.coordinate()
        self.comma()
        y = self.coordinate()
        if not bare:
            self.take(")")
        return x, y

    def coordinate(self):
        if self.next() in (",", ")", ""):
            raise Err(SYNTAX)
        return self.int16(self.value())

    def point(self, moves=True):
        step = self.next() == "STEP" and self.take()
        x, y = self.pair()
        if step:
            x, y = x + self.last[0], y + self.last[1]
        p = [x % 65536, y % 65536]
        if moves and "stays" not in self.alt:
            self.corner, self.last = p[:], p[:]
        return p

    def ground(self, default):
        """the colour behind the points, or `default`; the mode is looked at first"""
        if self.mode < 2 and "colour-first" not in self.alt:
            raise Err(FCALL)
        c = default
        if self.next() == ",":
            self.take()
            if self.next() != "," or not self.line:
                if self.end():
                    raise Err(SYNTAX if "missing-is-syntax" in self.alt else kmem_model.MISSING)
                c = self.byte(self.value())
                if c > 15:
                    raise Err(FCALL)
        elif not self.end():
            raise Err(SYNTAX)
        if self.mode < 2:
            raise Err(FCALL)
        self.ink = c
        return c

    # the shapes
    def edge(self, p):
        """a point outside the picture goes to the nearest edge"""
        x, y = [q - 65536 if q > 32767 else q for q in p]
        return min(max(x, 0), 255), min(max(y, 0), 191)

    def segment(self, a, b, c):
        if self.mode == 3:
            a, b = (a[0] // 4, a[1] // 4), (b[0] // 4, b[1] // 4)
        size = 4 if self.mode == 3 else 1
        steep = abs(b[1] - a[1]) > abs(b[0] - a[0])
        if a[1] > b[1] and "has-direction" not in self.alt:
            a, b = b, a
        if steep:
            a, b = a[::-1], b[::-1]
        long, short, way = abs(b[0] - a[0]), abs(b[1] - a[1]), 1 if b[1] > a[1] else -1
        rest, y = 0 if "rest-zero" in self.alt else long // 2, a[1]
        for i in range(long + 1):
            x = a[0] + (i if b[0] >= a[0] else -i)
            self.set(*[q * size for q in ((y, x) if steep else (x, y))], c)
            rest += short
            if rest >= long:
                rest, y = rest - long, y + way

    def shape(self):
        if self.next() == "@":
            self.take()
        if self.next() != "-":
            self.point()
        a = self.last
        self.take("-")
        b = self.point()
        c = self.ground(self.front)
        kind = ""
        if self.next() == ",":
            self.take()
            self.take("B")
            kind = "B"
            if not self.end():
                self.take("F")
                kind = "BF"
            if not self.end() and "end-first" in self.alt:
                raise Err(SYNTAX)
        elif not self.end():
            raise Err(SYNTAX)
        if "skips" in self.alt and max(*a, *b) > 255:
            return
        (x1, y1), (x2, y2) = a, b = self.edge(a), self.edge(b)
        if not kind or "no-boxes" in self.alt:
            self.segment(a, b, c)
            return
        (x1, x2), (y1, y2) = sorted((x1, x2)), sorted((y1, y2))
        if kind == "B":
            for p, q in (((x1, y1), (x2, y1)), ((x1, y2), (x2, y2)), ((x1, y1), (x1, y2)), ((x2, y1), (x2, y2))):
                self.segment(p, q, c)
            return
        size = 4 if self.mode == 3 else 1
        self.corner = [x2 // size, y2 // size]
        for y in range(y1 // size, y2 // size + 1):
            self.row(x1 // size, x2 // size, y, c)

    def row(self, x, last, y, c):
        """a stretch of a filled shape, in SCREEN 3 in blocks"""
        size = 4 if self.mode == 3 else 1
        while x <= last:
            if size == 1 and x % 8 == 0 and x + 7 <= last and "fill-as-dots" not in self.alt:
                self.dots[self.group(x, y)], self.colours[self.group(x, y)] = 0, c
                x += 8
            else:
                self.set(x * size, y * size, c)
                x += 1

    # the statements
    def statement(self):
        word = self.take()
        self.line = word == "LINE"
        if word in ("PSET", "PRESET"):
            p = self.point()
            c = self.ground((self.front if word == "PSET" and "as-preset" not in self.alt or "as-pset" in self.alt else self.back))
            if self.t and not self.end() and "end-first" in self.alt:
                raise Err(SYNTAX)
            if "clips-dots" in self.alt:
                p = self.edge(p)
            if p[0] < 256 and p[1] < 192:
                self.set(*p, c)
        elif word == "LINE":
            self.shape()
        elif word in ("V", "V$"):
            self.take("=")
            x = self.value()
            if (word == "V$") != isinstance(x, str):
                raise Err(MISMATCH)
            self.v = x
        elif word == "SCREEN":
            self.mode = int(self.value())
            self.clear()
        elif word == "COLOR":
            self.front = self.ink = int(self.value())
            self.comma()
            self.back = int(self.value())
        else:
            raise Err(SYNTAX)
        if not self.end():
            raise Err(SYNTAX)

    def run(self):
        while self.t:
            self.statement()
            if self.t:
                self.take(":")

    def picture(self):
        if self.mode < 2:
            return ""
        areas = [(0, self.dots, 0), (0x2000, self.colours, 4)] if self.mode == 2 else [(0, self.blocks, 0x44)]
        return "".join(f"{base + i:04X}{b:02X}" for base, area, clean in areas for i, b in enumerate(area) if b != clean)


def run(c, alt=frozenset()):
    m, e = Model(c, alt), 0
    try:
        m.run()
    except Err as x:
        e = x.args[0]
    return e, m.v, [*m.corner, *m.last, m.ink, m.mode], m.picture()


def ok(c, alt=frozenset()):
    return run(c, alt) == (c.err, c.value, c.cells, c.picture)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kgfx.load().items()}


by = kmem_model.by


OFF = "x from 0 to 255 and y from 0 to 191 are inside the picture. {}"
NUMBER = "A coordinate is -32768 to 32767, others are error 6; a string is error 13. {}"
INK = "The colour is 0 to 15, cut to a whole number: others are error 5, and from 32768 on error 6."
COLOUR = ("Eight dots side by side share two colours. A dot in the colour of the background is cleared, one in the colour of the foreground set. A dot in another colour gives the foreground that colour, "
          "for all dots of the eight that are set. If all eight would be set by it, the dot is cleared instead and the background gets the colour.")
MODE = "In SCREEN 3 a dot is a block of 4 by 4 with a colour of its own. {}"
LAST = "The last point moves to (x,y) before the mode and the colour are looked at, also outside the picture. "


def dot_rules(word, ground):
    return [("PLACE", "1. The dot", f"{word}(x,y) sets a dot. The numbers are cut to whole ones. Without a colour it takes {ground}."),
            ("OFF", "1. The dot", OFF.format(f"{word} outside sets nothing, without an error.")), ("STEP", "1. The dot", LAST + "STEP counts from it, and the sum wraps at 65536."),
            ("COLOUR", "2. The colours", COLOUR), ("MODE", "2. The colours", MODE.format(f"In SCREEN 0 and 1 {word} is error 5, after errors in the coordinates and before those in the colour.")),
            ("NUMBER", "3. Errors", NUMBER.format(INK)),
            ("FORM", "3. Errors", "A comma with nothing behind it in the colour's place is error 24. Any other wrong form is error 2, `@` in front of the pair too. With something behind the colour, a comma too, the dot is set first."),
            ("ORDER", "3. Errors", "The errors come from left to right: x, y, the mode, the colour, its range.")]


RULES = {
    "PSET": dot_rules("PSET", "the foreground of COLOR"), "PRESET": dot_rules("PRESET", "the background of COLOR"),
    "POINT": [("DOT", "1. The value", "POINT(x,y) is the colour of the dot: of the foreground of its eight if it is set, otherwise of the background."),
              ("OFF", "1. The value", OFF.format("Outside POINT is -1.")), ("STEP", "1. The value", "STEP counts from the last point, which POINT does not move."),
              ("MODE", "1. The value", "In SCREEN 3 it is the colour of the block of 4 by 4."), ("NUMBER", "2. Errors", NUMBER.format("Numbers are cut to whole ones.")),
              ("FORM", "2. Errors", "It needs the brackets and two values: other forms are error 2.")],
    "LINE": [("LINE", "1. The line", "The line has one dot for each step along its longer side. It is worked out from its upper end, so both directions give the same dots. They are set from that end on, and those of a level line from the second point back. A sum starts at half the longer side, cut to a "
              "whole number, and grows by the shorter side after each dot. When it reaches the longer side, that is taken off again and the line moves one to the side."),
             ("PATH", "1. The line", "Without a first point the line starts at the last point. A STEP counts from the point before it; the last point becomes the second one."),
             ("BOX", "2. Boxes", "B draws the four sides of the box between the two points."),
             ("FILL", "2. Boxes", "BF fills the box. Eight dots that share their colours and lie inside in full are all cleared, with the colour as the background and 0 as the foreground; others are set one by one."),
             ("OFF", "3. Outside the picture", "An end outside the picture goes to the nearest edge, each coordinate by itself, and the shape is drawn between the new ends. The last point keeps the numbers given."),
             ("COLOUR", "4. The colours", "Each dot is set as PSET does it, which has the rule for the eight dots that share two colours. Without a colour it is the foreground of COLOR."),
             ("MODE", "4. The colours", MODE.format("A line there runs from block to block. In SCREEN 0 and 1 LINE is error 5, after the two points and before the colour.")),
             ("NUMBER", "5. Errors", NUMBER.format(INK)),
             ("FORM", "5. Errors", "A comma with nothing behind it in the colour's place is error 24. Other wrong forms are error 2, a comma behind the colour too; an `@` is allowed in front of the first point only. Nothing is drawn, unless the wrong part stands behind BF."),
             ("ORDER", "5. Errors", "The errors come from left to right: the points, the mode, the colour, its range, the letters.")],
}


def rules(kw):
    return [Rule(f"R-{kw}-{name}", section, text, by(name.lower()), ok) for name, section, text in RULES[kw]]
