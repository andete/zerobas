#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of LOCATE, CSRLIN, POS, LPOS, WIDTH, CLS, COLOR and SCREEN (docs/spec-method.md §3a), with the model that says what each of kscr.py's cases must give.
The numbers and their errors are kmem_model.py's. A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kmem_model  # noqa: E402
import kscr  # noqa: E402
from kmem_model import FCALL, MISMATCH, MISSING, SYNTAX, Err  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kscr.OUTPUTS for k in kscr.CASES}
OUTPUTS_DESC = "each case's error, V, the screen's cells in the work area, and whether a K printed before is still on the screen"
VARS = {"A$": "A", "A%": 3, "Q": 0}
WORDS = ["LOCATE", "SCREEN", "COLOR", "WIDTH", "CLS", "KEYON", "LPRINT", "PRINT", "TAB", "SPC", "LPOS", "POS", "CSRLIN", "PSET", "POINT", "VPOKE", "VPEEK", "PEEK", "INT", "STRING$", "CHR$",
         "LET", "READ", "NEW", "RESTORE"]
TOKEN = re.compile(r'\s*(&H[0-9A-F]+|\d*\.\d+|\d+|"[^"]*"|' + "|".join(map(re.escape, WORDS)) + r"|[A-Z][%$#!]?|.)")
CELLS = list(kscr.CELLS)


class Model(kmem_model.Model):
    def __init__(self, text, alt):
        super().__init__("", alt)
        self.t, self.k, self.lpos, self.dot, self.place = TOKEN.findall(text), 1, 0, None, None
        self.text = 0                                         # the text mode there is, or the last one
        self.c = dict(zip(CELLS, [6, 11, 10, 37, 37, 29, 14, 0, 0, 15, 4, 4, 15, 0xF0, 0xF4, 1, 0, 0]))

    # the pieces
    def end(self):
        return self.next() in ("", ":")

    def operand(self):
        if self.end():
            raise Err(SYNTAX if "missing-is-syntax" in self.alt else MISSING)

    def argument(self, top=255):
        self.operand()
        x = self.value()
        try:
            x = self.byte(x)
            if x > top:
                raise Err(FCALL)
        except Err as e:
            if "checks-late" not in self.alt:
                raise
            self.late, x = self.late or e, 0
        return x

    late = None

    def checked(self):
        if self.late:
            raise self.late

    def must_end(self):
        if not self.end():
            raise Err(SYNTAX)

    def drawing(self):
        return self.c["SCRMOD"] > 1

    def bracket(self):
        """a dummy argument"""
        if self.next() != "(" and "no-brackets" in self.alt:
            return self.value()
        self.take("(")
        x = self.value()
        self.take(")")
        return self.number(x) if "number-only" in self.alt else x

    def factor(self):
        x = self.next()
        if x in VARS:
            return VARS[self.take()]
        if x == "CSRLIN":
            self.take()
            if self.next() == "(" and "takes-brackets" in self.alt:
                self.bracket()
            return self.c["CSRY"] - ("from-1" not in self.alt)
        if x in ("POS", "LPOS"):
            self.take()
            self.bracket()
            return self.c["TTYPOS"] if x == "POS" else self.lpos
        if x in ("INT", "CHR$", "VPEEK", "PEEK"):
            self.take()
            self.take("(")
            y = self.number(self.value())
            self.take(")")
            return int(y // 1) if x == "INT" else chr(int(y)) if x == "CHR$" else self.c["ATRBYT"] if x == "PEEK" else self.place
        if x in ("STRING$", "POINT"):
            self.take()
            self.take("(")
            a = self.value()
            self.comma()
            b = self.value()
            self.take(")")
            return b * int(a) if x == "STRING$" else self.dot
        return super().factor()

    # the screen
    def clear(self):
        self.k, self.dot, self.place = 0, self.c["BAKCLR"], 32
        if not self.drawing() or "moves-in-drawing" in self.alt:
            self.c.update(CSRY=1, CSRX=1)
            if "cls-resets" in self.alt:
                self.c["TTYPOS"] = 0

    def zones(self):
        self.c["CLMLST"] = (self.c["LINLEN"] // 14 * 14 - 14) % 256

    def mode(self, m):
        c = self.c
        c["SCRMOD"], c["RG1SAV"] = m, (0xF0, 0xE0, 0xE0, 0xE8)[m] | (0 if "size-lost" in self.alt else c["RG1SAV"] & 3)
        if m < 2:
            self.text = m
            if "one-width" not in self.alt:
                c["LINLEN"] = c["LINL32" if m else "LINL40"]
            self.zones()
        self.clear()
        self.colours()

    def colours(self):
        c = self.c
        c["RG7SAV"] = c["BDRCLR"] if c["SCRMOD"] or "border-in-text" in self.alt else c["FORCLR"] * 16 + c["BAKCLR"]

    def new_line(self):
        c = self.c
        c["CSRX"], c["TTYPOS"] = 1, 0
        if c["CSRY"] == self.rows():
            self.k = 0                                        # everything goes one row up
        else:
            c["CSRY"] += 1

    def rows(self):
        return 23 if self.c["CNSDFG"] and "no-key-line" not in self.alt else 24

    def put(self, word, ch):
        c = self.c
        if word == "LPRINT":
            if ch == "\t":
                for _ in range(8 - self.lpos % 8):
                    self.put(word, " ")
            elif ch == "\r":
                self.lpos = 0
            elif ch >= " " or "control-counts" in self.alt:
                self.lpos = (self.lpos + 1) % 256
        elif c["CSRX"] == c["LINLEN"]:
            self.new_line()
        else:
            c["CSRX"] += 1
            c["TTYPOS"] = c["CSRX"] - 1

    # the statements
    def print(self, word):
        stay = False
        while not self.end():
            stay = self.next() in (";", ",")
            at = self.lpos if word == "LPRINT" else self.c["TTYPOS"]
            if self.next() == ";":
                self.take()
                continue
            if self.next() == ",":
                self.take()
                x = " " * (14 - at % 14)
            elif self.next() in ("TAB", "SPC"):
                f = self.take()
                self.take("(")
                n = int(self.value())
                self.take(")")
                x = " " * (n - at if f == "TAB" else n)
            else:
                x = self.value()
                x = x if isinstance(x, str) else f" {int(x)} "
            for ch in x:
                self.put(word, ch)
        if not stay:
            if word == "LPRINT":
                self.lpos = 0
            else:
                self.new_line()

    def locate(self):
        c, to = self.c, [None, None, None]
        self.operand()
        for i in range(3):
            if self.next() != "," or i == 2:
                to[i] = self.argument()
            if self.next() != "," or i == 2:
                break
            self.take()
            self.operand()
        if to[2] is None or "end-first" in self.alt:
            self.must_end()
        self.checked()
        if not self.drawing() or "moves-in-drawing" in self.alt:
            if to[0] is not None:
                c["CSRX"] = min(to[0] + 1, c["LINLEN"])
                c["TTYPOS"] = c["CSRX"] - 1
            if to[1] is not None:
                c["CSRY"] = min(to[1] + 1, self.rows())
        if to[2] is not None and (not self.drawing() or "switch-always" in self.alt):
            c["CSRSW"] = to[2] if "switch-raw" in self.alt else int(to[2] > 0)

    def width(self):
        c = self.c
        self.operand()
        n = self.argument()
        if not 1 <= n <= (32 if self.text else 40):
            raise Err(FCALL)
        if "end-first" in self.alt:
            self.must_end()
        if n == c["LINLEN"] and "same-clears" not in self.alt:
            return
        c["LINLEN"] = c["LINL32" if self.text else "LINL40"] = n
        self.zones()
        if not self.drawing() or "drawing-resets" in self.alt:
            c["TTYPOS"] = 0
        if not self.drawing():
            self.clear()

    def color(self):
        c = self.c
        f, b, border = c["FORCLR"], c["BAKCLR"], c["BDRCLR"]
        self.operand()
        if self.next() != ",":
            f = self.argument(15)
        if self.next() == ",":
            self.take()
            if not self.end() and self.next() != "," or "comma-missing" in self.alt:
                b = self.argument(15)
            if self.next() == ",":
                self.take()
                border = self.argument(15)
                self.checked()
                self.set_colours(f, b, border)
        self.checked()
        self.must_end()
        self.set_colours(f, b, border)

    def set_colours(self, f, b, border):
        self.c.update(FORCLR=f, BAKCLR=b, BDRCLR=border, ATRBYT=f)
        self.colours()

    def screen(self):
        c, m = self.c, None
        self.operand()
        if self.next() != ",":
            m = self.argument(3)
            if "mode-late" not in self.alt:
                self.checked()
                self.mode(m)
        for i, (cell, top) in enumerate([("RG1SAV", 3), ("CLIKSW", 255), ("", 2), ("NTMSXP", 255)]):
            if self.next() != ",":
                break
            self.take()
            self.operand()
            if self.next() == ",":
                continue
            x = self.argument(top)
            if i == 0:
                c[cell] = c[cell] & 0xFC | x
            elif i == 2:
                if x == 0:
                    raise Err(FCALL)
            else:
                c[cell] = x
        if "mode-late" in self.alt and m is not None:
            self.mode(m)

    def statement(self):
        word = self.take()
        if word in ("V", "V$"):
            self.take("=")
            self.operand()
            x = self.value()
            if isinstance(x, str) != (word == "V$"):
                raise Err(MISMATCH)
            self.v = x
        elif word == "LOCATE":
            self.locate()
        elif word == "WIDTH":
            self.width()
        elif word == "CLS":
            if "clears-first" not in self.alt:
                self.must_end()
            self.clear()
        elif word == "COLOR":
            self.color()
        elif word == "SCREEN":
            self.screen()
        elif word in ("PRINT", "LPRINT"):
            self.print(word)
        elif word == "KEYON":
            self.c["CNSDFG"] = 255
        elif word == "PSET":
            self.take("(")
            self.value(), self.comma(), self.value(), self.take(")"), self.comma()
            self.dot = self.c["ATRBYT"] = int(self.value())
        elif word == "VPOKE":
            self.value()
            self.comma()
            self.place = int(self.value())
        else:
            raise Err(SYNTAX)
        self.must_end()

    def run(self):
        while self.t:
            self.statement()
            if self.t:
                self.take(":")


def run(c, alt=frozenset()):
    m, e = Model(c.text, alt), 0
    try:
        m.run()
    except Err as x:
        e = x.args[0]
    return e, m.v, [m.c[n] for n in CELLS], m.k


def ok(c, alt=frozenset()):
    return run(c, alt) == (c.err, c.value, c.cells, c.mark)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kscr.load().items()}


by = kmem_model.by


NUMBER = "{} is cut to a whole number and is 0 to {}; other numbers from -32768 to 32767 are error 5, those outside error 6, a string error 13. Nothing changes then."
DUMMY = "The argument may be any number or text and does not count; only an error inside it does."
CALL = "One argument, in brackets: none, two or no brackets are error 2, and so is {0} as a statement. {0} gives a number: into a text variable is error 13."
RULES = {
    "LOCATE": [
        ("PLACE", "1. The place", "LOCATE x,y puts the cursor at column x and row y, both from 0, and one that is left out stays as it is. Past the last column is the last column of the WIDTH; past the "
         "last row is row 23, or 22 with the function keys shown. POS(0) becomes the column. On a drawing screen nothing happens, but wrong arguments give their error."),
        ("SWITCH", "2. The cursor", "The third argument is kept in CSRSW ($FCA9), as 0 for 0 and as 1 for any other number."),
        ("NUMBER", "3. The numbers", NUMBER.format("Each argument", 255)),
        ("FORM", "4. What is missing or too much", "Nothing behind LOCATE or behind a comma is error 24. Behind one or two arguments anything else is error 2 and the cursor stays; behind the third it is "
         "error 2 after the cursor has moved."),
        ("ORDER", "5. Which error", "Each argument is checked before the next one is worked out: LOCATE 300,1/0 is error 5.")],
    "CSRLIN": [
        ("ROW", "1. The value", "CSRLIN is the cursor's row, from 0, in any place of an expression. A line that is full goes on in the next row; in the last row the screen moves up and the row stays."),
        ("FORM", "2. What is too much", "It has no argument: anything behind it that does not go on with the expression is error 2, after the value is stored. So is CSRLIN as a statement or as a "
         "variable to store in; into a text variable is error 13.")],
    "POS": [
        ("COLUMN", "1. The value", "POS(0) is the column the last PRINT or LOCATE left, from 0; behind a full line it is 0. CLS and SCREEN leave it as it is, a new WIDTH in a text mode makes it 0."),
        ("ARGUMENT", "2. The argument", DUMMY), ("FORM", "3. What is missing or too much", CALL.format("POS"))],
    "LPOS": [
        ("COLUMN", "1. The value", "LPOS(0) is the number of characters sent to the printer since the last code 13, and 0 again after 255. Codes below 32 do not count, but a TAB counts as the spaces it "
         "becomes, up to the next multiple of 8. PRINT does not change it."),
        ("ARGUMENT", "2. The argument", DUMMY), ("FORM", "3. What is missing or too much", CALL.format("LPOS"))],
    "WIDTH": [
        ("SIZE", "1. A new width", "WIDTH n sets the width in LINLEN ($F3B0), keeps it for the text mode in LINL32 ($F3AF) or LINL40 ($F3AE), and sets CLMLST ($F3B2), the start of the last comma zone. The text "
         "screen is cleared, with the cursor and POS(0) at 0; a drawing screen and POS(0) stay. The width there is already changes nothing."),
        ("NUMBER", "2. The number", "It is cut to a whole number, and is 1 to 32 in SCREEN 1 and 1 to 40 in SCREEN 0. On a drawing screen the text mode before it counts. Other numbers from -32768 to 32767 "
         "are error 5, those outside error 6, a string error 13. Nothing changes then."),
        ("FORM", "3. What is missing or too much", "Nothing behind WIDTH is error 24. Anything behind the number is error 2, after the width is set.")],
    "CLS": [
        ("CLEAR", "1. What it does", "The screen is blank, also a drawing screen: every dot has the background's colour. In a text mode the cursor goes to the first column of the first row. POS(0) stays "
         "as it is."),
        ("FORM", "2. What is too much", "Anything behind CLS is error 2, and the screen stays.")],
    "COLOR": [
        ("SET", "1. The three colours", "COLOR f,b,r keeps the text's colour in FORCLR ($F3E9), the background's in BAKCLR ($F3EA) and the border's in BDRCLR ($F3EB); one that is left out stays. ATRBYT ($F3F2) "
         "gets the text's colour each time. In SCREEN 0 and 1 the whole text gets f and b at once, in SCREEN 1 to 3 the border gets r; a picture in SCREEN 2 or 3 stays as it is."),
        ("NUMBER", "2. The numbers", NUMBER.format("Each argument", 15)),
        ("FORM", "3. What is missing or too much", "COLOR alone and a comma behind the background's place are error 24. A comma behind the text's place is allowed. Anything else behind one or two colours is "
         "error 2 and changes nothing; behind the third it is error 2 after the colours are set."),
        ("ORDER", "4. Which error", "Each argument is checked before the next one is worked out, and nothing is set before the last one is right: COLOR 99,1/0 is error 5.")],
    "SCREEN": [
        ("MODE", "1. The mode", "SCREEN n, 0 to 3, sets the mode in SCRMOD ($FCAF) and clears the screen, also when it is the mode there is. A text mode gets its own WIDTH and the cursor in the first column "
         "of the first row; a drawing mode leaves both. POS(0) stays what it was until something is printed. The last point, the colours and the function keys' setting stay too."),
        ("OPTIONS", "2. The other arguments", "The second, 0 to 3, is the size of the sprites, bits 0 and 1 of video register 1, and stays with a new mode. The third is kept in CLIKSW ($F3DB), the fifth in "
         "NTMSXP ($F417). One that is left out stays."),
        ("NUMBER", "3. The numbers", "Each argument is cut to a whole number. The mode and the size are 0 to 3, the click and the printer 0 to 255, the cassette's speed 1 or 2; other numbers from -32768 to "
         "32767 are error 5, those outside error 6, a string error 13."),
        ("FORM", "4. What is missing or too much", "Nothing behind SCREEN or behind a comma is error 24; a sixth argument, or its comma, is error 2. What stands before it has been done by then."),
        ("ORDER", "5. Which error", "Each argument is checked and used before the next one is worked out: SCREEN 2,\"A\" is error 13 in SCREEN 2.")],
}


def rules(kw):
    return [Rule(f"R-{kw}-{name}", section, text, by(name.lower()), ok) for name, section, text in RULES[kw]]
