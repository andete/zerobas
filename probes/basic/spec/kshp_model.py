#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of CIRCLE, PAINT and DRAW (docs/spec-method.md §3a), with the model that says what each of kshp.py's cases must give: the error, the cells of the last point and the
drawing colour, and every byte of the picture. Dots, lines, colours and arguments are kgfx_model.py's. A rule holds when the model gives what was recorded; `alt` switches one
law off, for the controls."""
import os
import re
import sys
from decimal import ROUND_DOWN, ROUND_HALF_UP, Context, Decimal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kgfx_model  # noqa: E402
import kmem_model  # noqa: E402
import kshp  # noqa: E402
from kmem_model import FCALL, MISMATCH, MISSING, SYNTAX, Err  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kshp.OUTPUTS for k in kshp.CASES}
OUTPUTS_DESC = kgfx_model.OUTPUTS_DESC
SUBSCRIPT, MEMORY = 9, 7
TOKEN = re.compile(r'\s*(&H[0-9A-F]+|(?:\d[\d ]*\.?\d*|\.\d+)(?:E[+-]?\d+)?|"[^"]*"|CIRCLE|PAINT|DRAW|POKE|CLS|PRESET|PSET|POINT|LINE|STEP|SCREEN|COLOR|[A-Z][%$#!]?|.)')
CUT, NEAR = Context(prec=6, rounding=ROUND_DOWN), Context(prec=6, rounding=ROUND_HALF_UP)
TURN, EIGHTH, LIMIT = Decimal(".159155"), Decimal(".707107"), Decimal("6.283245")


class Model(kgfx_model.Model):
    def __init__(self, c, alt):
        super().__init__(c, alt)
        self.t = TOKEN.findall(c.text)
        self.vars = {"A$": "AB", "A%": 3}
        self.scale, self.angle = 0, 0

    # the text
    def value(self):
        x = self.product()
        while self.next() in ("+", "-"):
            op, y = self.take(), self.product()
            if isinstance(x, str) != isinstance(y, str):
                raise Err(MISMATCH)
            x = x + y if op == "+" else x - y
        return x

    def factor(self):
        x = self.next()
        if re.fullmatch(r"[\d. ]+(E.*)?", x) and x != ".":
            return float(self.take().replace(" ", ""))
        if re.fullmatch(r"[A-Z][%$#!]?", x):
            self.take()
            if self.next() == "(":
                self.take()
                n = self.byte(self.value())
                self.take(")")
                if n > 10:
                    raise Err(SUBSCRIPT)
                x += str(n)
            return self.vars.get(x, "" if x[1:2] == "$" else 0)
        return super().factor()

    # CIRCLE
    def argument(self):
        """the next argument; None: left out, and False: the statement ends"""
        if self.end():
            return False
        self.take(",")
        if self.next() == ",":
            return None
        if self.end():
            raise Err(SYNTAX if "missing-is-syntax" in self.alt else MISSING)
        return Decimal(repr(self.number(self.value())))

    def count(self, a, bit):
        if abs(a) >= LIMIT and "any-angle" not in self.alt:
            raise Err(FCALL)
        if a < 0:
            self.spokes |= bit
        turns = CUT.multiply(NEAR.plus(abs(a)), TURN)
        return int(turns * (8 * self.eighth))

    def circle(self):
        if self.next() == "@":
            self.take()
        old = self.last[:]
        self.point()
        self.last = old if "stays-put" in self.alt else self.last
        self.take(",")
        r = self.int16(self.value())
        self.corner[0] = (r % 32768 if "no-sign" in self.alt else r) % 65536
        c = self.ground(self.front)
        self.eighth = int(r * EIGHTH) % 65536
        start, end, self.spokes, inside = 0, 65535, 0, True
        flat, ratio, args = True, 256, []
        while len(args) < 3:
            x = self.argument()
            if x is False:
                break
            args.append(x)
            if len(args) == 3 and x is None:
                raise Err(SYNTAX)
            if x is None:
                continue
            if len(args) == 1:
                start = self.count(x, 1)
            elif len(args) == 2:
                end = self.count(x, 2)
            elif x <= 0:
                raise Err(FCALL)
            else:
                flat = x < 1 or "always-flat" in self.alt
                ratio = int((x if x < 1 else 1 / x) * 256)
        if len(args) == 3 and not self.end() and "end-first" in self.alt:
            raise Err(SYNTAX)
        if end < start and "no-swap-ends" not in self.alt:
            start, end, inside, self.spokes = end, start, False, self.spokes >> 1 | (self.spokes & 1) << 1

        def shorter(q):
            n = (abs(q) * ratio + (0 if "cuts" in self.alt else 128)) // 256
            return n if q >= 0 else -n

        def dot(dx, dy, n):
            n %= 65536
            spoke = self.spokes & 1 if n == start else self.spokes & 2 if n == end else 0
            if n not in (start, end) and (start < n < end) != inside:
                return
            if ratio < 256:
                dx, dy = (dx, shorter(dy)) if flat else (shorter(dx), dy)
            p = [(self.last[0] + dx) % 65536, (self.last[1] + dy) % 65536]
            if spoke and "no-spokes" not in self.alt:
                self.stroke(self.last, p, c)
            elif p[0] < 256 and p[1] < 192:
                self.set(*p, c)
            elif "clips-dots" in self.alt:
                self.set(*self.edge(p), c)

        def four(dx, dy, n):
            for _ in range(4):
                dot(dx, dy, n)
                dx, dy, n = dy, -dx, n + 2 * self.eighth

        x, y, rest = 0, 2 * r % 65536, 0                      # half dots
        while True:
            if x % 2 == 0:
                a, b = x // 2, (y + (0 if "half-down" in self.alt else 1)) // 2
                four(b, -a, a)
                four(a, -b, 2 * self.eighth - a)
                if a >= b:
                    return
            rest += 2 * x + 1
            x += 1
            if rest >= 0:
                rest -= 2 * y - 1
                y -= 1

    def stroke(self, a, b, c):
        """a line of DRAW and CIRCLE between two points, which leaves its lower end in the work area"""
        a, b = self.edge(a), self.edge(b)
        low = a if a[1] > b[1] else b
        size = 4 if self.mode == 3 else 1
        self.corner = [low[0] // size, low[1] // size]
        self.segment(a, b, c)

    # PAINT
    def paint(self):
        if self.next() == "@":
            self.take()
        p = self.point()
        c = border = self.ground(self.front)
        if self.next() == ",":
            self.take()
            if self.end():
                raise Err(SYNTAX if "missing-is-syntax" in self.alt else MISSING)
            border = self.byte(self.value())
            if self.mode == 3 and border > 15:
                raise Err(FCALL)
        elif not self.end():
            raise Err(SYNTAX)
        if not self.end() and "end-first" in self.alt:
            raise Err(SYNTAX)
        if self.mode == 2 and "own-border" not in self.alt:
            border = c
        if p[0] > 255 or p[1] > 191:
            if "off-is-quiet" in self.alt:
                return
            raise Err(FCALL)
        size = 4 if self.mode == 3 else 1
        wide, high, first = 256 // size, 192 // size, True
        seen, wait = set(), [(p[0] // size, p[1] // size)]
        while wait:
            x, y = wait.pop()

            def free(q):
                return 0 <= q < wide and self.read(q * size, y * size) != border
            if first and "always-fills" in self.alt:
                border = -1
            if not free(x) or not first and self.read(x * size, y * size) == c and border == c:
                continue
            left = right = x
            while free(left - 1):
                left -= 1
            while free(right + 1):
                right += 1
            done = all(self.read(q * size, y * size) == c for q in range(left, right + 1))
            self.row(left, right, y, c)
            if not done or first or "crosses" in self.alt and (x, y) not in seen:
                seen.add((x, y))
                edge = 1 if "diagonal" in self.alt else 0
                wait += [(q, y + d) for d in (-1, 1) if 0 <= y + d < high for q in range(max(0, left - edge), min(wide - 1, right + edge) + 1)]
            first = False

    # DRAW
    def draw(self):
        if self.mode < 2 and "mode-last" not in self.alt:
            raise Err(FCALL)
        if self.end():
            raise Err(SYNTAX if "missing-is-syntax" in self.alt else MISSING)
        text = self.value()
        if not isinstance(text, str):
            raise Err(MISMATCH)
        if self.mode < 2:
            raise Err(FCALL)
        if not self.end() and "end-first" in self.alt:
            raise Err(SYNTAX)
        self.outer, self.text, self.flags = [], text, set()
        while True:
            c = self.letter()
            if c:
                self.command(c)
            elif self.outer:
                self.text = self.outer.pop()
            else:
                return

    def letter(self, need=False):
        while self.text[:1] == " ":
            self.text = self.text[1:]
        c, self.text = self.text[:1].upper(), self.text[1:]
        if need and not c:
            raise Err(FCALL)
        return c

    def given(self, default):
        """the number behind a letter, or `default`"""
        c = self.letter()
        if not c:
            return default
        if "A" <= c <= "Z":
            self.text = c + self.text
            return default
        return self.amount(c)

    def amount(self, c):
        if c == "=":
            return self.int16(self.variable())
        if c in "+-":
            n = self.amount(self.letter(True))
            return -n if c == "-" else n
        n = 0
        while c and c != ";":
            if not c.isdigit():
                self.text = c + self.text
                break
            n = 10 * n + int(c)
            if n > 65535:
                raise Err(FCALL)
            c = self.letter()
        return n if n < 32768 else n - 65536

    def variable(self):
        name = c = self.letter(True)
        if c < "A":
            raise Err(FCALL)
        while c != ";":
            c = self.letter(True)
            name += c
        rest, self.t = self.t, TOKEN.findall(name[:-1])
        x = self.value()
        self.t = rest
        return x

    def times(self, n):
        if not self.scale or "no-scale" in self.alt:
            return n
        n = (n * self.scale + 32768) % 65536 - 32768
        n = 32768 if n == -32768 else n
        return abs(n) // 4 * (1 if n > 0 else -1)

    def command(self, c):
        if c in "BN":
            self.flags.add(c)
        elif c == "X":
            x = self.variable()
            if not isinstance(x, str):
                raise Err(MISMATCH)
            self.outer.append(self.text)
            self.text = x
            self.flags = set() if "fresh-flags" in self.alt else self.flags
            if len(self.outer) > 200:
                raise Err(MEMORY)
        elif c in "ACS":
            n = self.given(None)
            if n is None or not 0 <= (n if c == "S" or "whole-byte" in self.alt else n % 256) <= {"A": 3, "C": 15, "S": 255}[c]:
                raise Err(FCALL)
            if c == "S":
                self.scale = n
            elif c == "A":
                self.angle = n % 256
            else:
                self.ink = n % 256
        elif c == "M":
            c = self.letter(True)
            x = self.amount(c)
            self.letter_is(",")
            y = self.amount(self.letter(True))
            if c in "+-":
                self.step(self.times(x), self.times(y), self.angle)
            else:
                self.to([x % 65536, y % 65536])
        elif c in "RULDEHGF":
            n = self.times(self.given(1))
            if c in "RULD":
                self.step(n, 0, "RULD".index(c) + self.angle)
            else:
                self.step(n, -n, "EHGF".index(c) + self.angle)
        else:
            raise Err(FCALL)

    def letter_is(self, want):
        if self.letter(True) != want:
            raise Err(FCALL)

    def step(self, dx, dy, turns):
        for _ in range((-turns if "clockwise" in self.alt else turns) % 4):
            dx, dy = dy, -dx
        self.to([(self.last[0] + dx) % 65536, (self.last[1] + dy) % 65536])

    def to(self, p):
        if "B" not in self.flags:
            self.stroke(self.last, p, self.front if "own-colour" in self.alt else self.ink)
        if "N" not in self.flags or "no-return" in self.alt:
            self.last = list(self.edge(p)) if "edge-stays" in self.alt else p
        self.flags = set()

    # the statements
    def statement(self):
        word = self.next()
        self.line = True                                      # the colour may be left out between two commas
        if word in ("CIRCLE", "PAINT", "DRAW"):
            self.take()
            getattr(self, word.lower())()
        elif word == "POKE":
            self.take()
            a = self.value()
            self.comma()
            setattr(self, "scale" if a % 65536 == 0xFCBC else "angle", int(self.value()))
        elif word == "CLS":
            self.take()
            self.clear()
        elif re.fullmatch(r"[A-Z][%$]?", word) and word != "V":
            self.take()
            if self.next() == "(":
                self.take()
                word += str(int(self.value()))
                self.take(")")
            self.take("=")
            self.vars[word] = self.value()
        else:
            super().statement()
        if not self.end():
            raise Err(SYNTAX)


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
    return {who: [c for c in cs if c.kw == kw] for who, cs in kshp.load().items()}


by = kmem_model.by


INK = "The colour is 0 to 15, cut to a whole number: others are error 5, and from 32768 on error 6."
MODE = "In SCREEN 0 and 1 {} is error 5, {}."
LAST = "becomes the last point before the mode is looked at; STEP counts from the old one, and an `@` may stand in front of it."
NUMBER = "A coordinate{} is -32768 to 32767, cut to a whole number, others are error 6; a string is error 13. "
RULES = {
    "CIRCLE": [
        ("CIRCLE", "1. The circle", "The dots of an eighth are those of the midpoint method, in steps of half a dot: from x = 0, y = 2r and a sum of 0 on, each step adds 2x + 1 to the sum and 1 to x; if the sum is not "
         "below 0 then, 2y - 1 is taken off it and 1 off y. At every whole x with x/2 not past y/2 a dot is set at (x/2, y/2), a half rounded up, and at the seven places that mirror it."),
        ("ASPECT", "1. The circle", "Below 1 the aspect makes the vertical distances from the centre shorter, from 1 on its inverse the horizontal ones. It counts in 256ths, cut, and the distance is rounded to the nearest dot, a half away from the centre. "
         "From 255/256 up to 1 nothing changes."),
        ("NEGATIVE", "1. The circle", "A radius below 0 is drawn without its sign bit: -32758 as 10. GXPOS keeps the number given."),
        ("OFF", "1. The circle", "Dots outside the picture are left out, without an error."),
        ("LAST", "2. The centre", "The centre " + LAST),
        ("ARC", "3. Arcs", "The dots are counted from the right, counterclockwise, 8 * E of them, where E is the radius * .707107, cut. An angle is rounded to six digits and times .159155 of the round, cut. The arc has the "
         "dots from the count of the start up to that of the end; if the end's is the smaller one, it goes on through 0. The two end dots belong to it."),
        ("SPOKE", "3. Arcs", "An angle below 0 counts without its sign, and a line goes from the centre to its dot, drawn as LINE does it: an end outside the picture goes to the nearest edge."),
        ("COLOUR", "4. The colours", "Each dot is set as PSET does it. Without a colour it is the foreground of COLOR."),
        ("MODE", "4. The colours", "In SCREEN 3 the dots are worked out in the same way and set their blocks. " + MODE.format("CIRCLE", "after the centre and the radius and before the colour")),
        ("NUMBER", "5. Errors", NUMBER.format(" or a radius") + INK + " An angle of 6.283245 or more, with or without its sign, is error 5, and so is an aspect of 0 or below."),
        ("FORM", "5. Errors", "A comma with nothing behind it is error 24, but error 2 behind the aspect or in its place. Other wrong forms are error 2. What stands behind the aspect gives its error when the circle is drawn."),
        ("ORDER", "5. Errors", "The errors come from left to right, one argument after the other.")],
    "PAINT": [
        ("FILL", "1. The area", "PAINT fills all dots that can be reached from (x,y) up, down, left and right without a dot of the border; in the last column a dot may be left (see Details). In each row eight dots that share their colours and lie inside in full are all cleared, "
         "with the colour as the background and 0 as the foreground; others are set as PSET does it."),
        ("BORDER", "1. The area", "In SCREEN 2 the border is always the colour of the paint; another one is checked and has no effect. Lines in other colours are painted over."),
        ("NOTHING", "1. The area", "If the first dot has the border's colour nothing happens."),
        ("LAST", "2. The first dot", "(x,y) " + LAST),
        ("OFF", "2. The first dot", "It must be inside the picture, else it is error 5, after the errors in the arguments."),
        ("MODE", "3. Other screens", "In SCREEN 3 the border may be a colour of its own, and the fill goes from block to block. A row that has the paint's colour already between its borders is not crossed, unless it is the "
         "first one. " + MODE.format("PAINT", "before the colour")),
        ("NUMBER", "4. Errors", NUMBER.format("") + INK + " The border is 0 to 255, in SCREEN 3 0 to 15."),
        ("FORM", "4. Errors", "A comma with nothing behind it in the place of the colour or the border is error 24, other wrong forms are error 2. What stands behind the border, a comma too, gives its error when the area is filled."),
        ("ORDER", "4. Errors", "The errors come from left to right; the place of the first dot is looked at last.")],
    "DRAW": [
        ("LETTER", "1. Lines", "U, D, L and R go up, down, left and right, E, F, G and H to the upper right, lower right, lower left and upper left, one dot without a number. The line has both its ends. Small letters and "
         "blanks are allowed, and a `;` ends the number: behind a letter without one it makes the number 0."),
        ("MOVE", "1. Lines", "Mx,y goes to a point, and with a sign in front of x it is a step from the last one; x may be left out and is 0, y not. B in front of a line moves without drawing, N comes back afterwards; both wait for the next line in the same text."),
        ("OFF", "1. Lines", "Each end outside the picture goes to the nearest edge, as LINE does it. The last point keeps its real place."),
        ("SCALE", "2. Settings", "S makes each step n/4 as long, cut towards 0 to a whole number: the product wraps at 65536. S0 and S4 are full size. M to a point keeps its numbers. S stays for the DRAWs after it."),
        ("ANGLE", "2. Settings", "A turns each step by n quarters, counterclockwise, but not M to a point. It stays for the DRAWs after it."),
        ("COLOUR", "2. Settings", "The lines have the colour of the last graphics statement or COLOR, but not PUT SPRITE's; C sets another, which stays."),
        ("VARIABLE", "3. Variables", "`=` with a variable or an array's element and a `;` gives a number, X with a string variable and a `;` runs its text and goes on. The settings B and N hold across it."),
        ("MODE", "4. Errors", "In SCREEN 3 the lines are drawn in blocks. " + MODE.format("DRAW", "before the text is worked out")),
        ("NUMBER", "4. Errors", "A number of more than 65535 is error 5, and a variable's from 32768 on error 6. S is 0 to 255; C is 0 to 15 and A 0 to 3 of the number's low byte: others are error 5. An X that runs itself is error 7."),
        ("FORM", "4. Errors", "No text is error 24, a number error 13. A wrong letter or a missing number is error 5, once the commands before it are drawn; what stands behind the text is error 2 after that.")],
}


def rules(kw):
    return [Rule(f"R-{kw}-{name}", section, text, by(name.lower()), ok) for name, section, text in RULES[kw]]
