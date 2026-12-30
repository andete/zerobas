#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of VARPTR and USR (docs/spec-method.md §3a), with the model that says what each of kvar.py's cases must give: a small BASIC that keeps the simple
variables in one table and the arrays in a second one behind it. A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls
(kvar_controls.py)."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kmem_model  # noqa: E402
import kvar  # noqa: E402
from kmem_model import DIVISION, FCALL, MISMATCH, MISSING, SYNTAX, Err  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kvar.OUTPUTS for k in kvar.CASES}
OUTPUTS_DESC = "each case's error, V and the number of counted calls"
TOKEN = re.compile(r'\s*(&H[0-9A-F]+[%!#]?|\d*\.\d+[!#]?|\d+[!#]?|"[^"]*"|VARPTR|DEF(?= ?USR)|USR|TIME|PEEK|LEFT\$|LEN|ASC|DIM|ERASE|SWAP|CLEAR|[A-Z][A-Z0-9]*[%$#!]?|.)')
SUBSCRIPT, BADFILE = 9, 52
SIZE = {"%": 2, "$": 3, "!": 4, "#": 8}
BASE, CHANNELS = 0x8000 - 65536 + 0x1000, 0xE800 - 65536  # any address past 32767 will do: only distances are compared
RETURNS, ADDS, IN_HL, DESCRIPTOR, TEXT, COUNTS = 0xD000, 0xD010, 0xD020, 0xD030, 0xD040, 0xD050
UNSET = 0x475A


class Text(str):
    """a string, with the address of its descriptor; `slot` says that it is a passing one that has been let go of"""
    at, slot = None, False


class Model(kmem_model.Model):
    def __init__(self, text, alt):
        super().__init__("", alt)
        self.t, self.calls = TOKEN.findall(text), 0
        self.simple, self.arrays = [["E#", 0], ["V#", -1]], []
        self.usr = [RETURNS, ADDS, IN_HL, DESCRIPTOR, TEXT, COUNTS, 0, 0, 0, UNSET]

    # the variables
    def full(self, name):
        m = re.fullmatch(r"([A-Z][A-Z0-9]*)([%$!#]?)" if "long-names" in self.alt else r"([A-Z][A-Z0-9]?)[A-Z0-9]*([%$!#]?)", name)
        return m[1] + (m[2] or "#")

    def address_of(self, name):
        a = BASE
        for n, _ in self.simple:
            a += 3
            if n == name:
                return a
            a += 8 if "one-size" in self.alt else SIZE[n[-1]]
        return None

    def array(self, name, dims):
        for x in self.arrays:
            if x[0] == name:
                return x
        self.arrays.append([name, dims])
        return self.arrays[-1]

    def element(self, name, subs):
        """the address of an element: the first subscript counts fastest"""
        x = self.array(name, [10] * len(subs))
        if len(subs) != len(x[1]) or any(s > d for s, d in zip(subs, x[1])):
            raise Err(SUBSCRIPT)
        a = BASE + sum(3 + SIZE[n[-1]] for n, _ in self.simple if "stays" not in self.alt)
        for y in self.arrays:
            a += 6 + 2 * len(y[1])
            if y is x:
                break
            a += self.length(y)
        at, step = 0, 1
        for s, d in (zip(subs, x[1]) if "last-first" not in self.alt else zip(subs[::-1], x[1][::-1])):
            at, step = at + s * step, step * (d + 1)
        return a + at * SIZE[name[-1]]

    @staticmethod
    def length(x):
        n = SIZE[x[0][-1]]
        for d in x[1]:
            n *= d + 1
        return n

    def subscripts(self):
        self.take("(")
        out = []
        while True:
            n = self.int16(self.value())
            if n < 0:
                raise Err(FCALL)
            out.append(n)
            if self.next() != ",":
                break
            self.take()
        self.take(")")
        return out

    def store(self, name, x):
        if isinstance(x, str) != (name[-1] == "$"):
            raise Err(MISMATCH)
        x = self.int16(x) if name[-1] == "%" else str(x) if isinstance(x, str) else x
        for v in self.simple:
            if v[0] == name:
                v[1] = x
                return
        self.simple.append([name, x])

    # the values
    def value(self):
        x = self.total()
        while self.next() in ("<", "="):
            op, y = self.take(), self.total()
            x = -int(x < y if op == "<" else x == y)
        return x

    def total(self):
        x = self.product()
        while self.next() in ("+", "-"):
            op, y = self.take(), self.product()
            if isinstance(x, str) != isinstance(y, str):
                raise Err(MISMATCH)
            if isinstance(x, str):
                x = str(y) + str(y) if x.slot and y.at is None and "keeps" not in self.alt else str(x) + str(y)
                x = Text(x)
            else:
                x = x + y if op == "+" else x - y
        return x

    def product(self):
        x = self.factor()
        while self.next() in ("*", "/", "^"):
            op, y = self.take(), self.factor()
            if op == "/" and not y:
                raise Err(DIVISION)
            x = x * y if op == "*" else x / y if op == "/" else x ** y
        return x

    def factor(self):
        w = self.next()
        if w in ("", ")", ",", ":"):
            raise Err(SYNTAX if w or "missing-is-syntax" in self.alt else MISSING)
        self.take()
        if w[0] == '"':
            return Text(w[1:-1])
        if w == "-":
            return -self.factor()
        if w == "(":
            x = self.value()
            self.take(")")
            return x
        if w[:2] == "&H":
            return (int(w[2:], 16) + 32768) % 65536 - 32768
        if w[0].isdigit() or w[0] == ".":
            x = float(w.rstrip("!#"))
            return int(x) if x == int(x) else x
        if w == "VARPTR":
            return self.varptr()
        if w == "USR":
            return self.call()
        if w in ("LEN", "ASC", "PEEK"):
            self.take("(")
            x = self.value()
            self.take(")")
            if isinstance(x, str) != (w != "PEEK"):
                raise Err(MISMATCH)
            return len(x) if w == "LEN" else ord(x[0]) if w == "ASC" else self.calls
        if not w[0].isalpha() or w == "TIME":
            raise Err(SYNTAX)
        name = self.full(w)
        if self.next() == "(":
            a = self.element(name, self.subscripts())
            x = 0 if name[-1] != "$" else ""
        else:
            a, x = self.address_of(name), dict(map(tuple, self.simple)).get(name, "" if name[-1] == "$" else 0)
        if isinstance(x, str):
            x = Text(x)
            x.at = a
        return x

    def varptr(self):
        self.take("(")
        if self.next() == "#":
            self.take()
            n = self.int16(self.value())
            if not 0 <= n <= 255:
                raise Err(FCALL)
            if n > (15 if "any-channel" in self.alt else 2):
                raise Err(BADFILE)
            self.take(")")
            return CHANNELS + (256 if "no-header" in self.alt else 265) * n
        w = self.next()
        if not w or not w[0].isalpha() or w in ("TIME", "USR", "VARPTR"):
            raise Err(SYNTAX)
        name = self.full(self.take())
        a = self.element(name, self.subscripts()) if self.next() == "(" else self.address_of(name)
        if a is None and "creates" in self.alt:
            self.simple.append([name, 0])
            a = self.address_of(name)
        if a is None:
            raise Err(FCALL)
        if self.next() == ")" or "open-bracket" not in self.alt:
            self.take(")")
        return a + 65536 * ("positive" in self.alt)

    def digit(self):
        return int(self.take()) if self.next().isdigit() and len(self.next()) == 1 else int(self.next()[0]) if self.next()[:1].isdigit() else 0

    def call(self):
        n = self.digit()
        self.take("(")
        x = self.value()
        at = self.usr[n] % 65536
        if "early-call" in self.alt and at == COUNTS:
            self.calls += 1
        self.take(")")
        if "integer-argument" in self.alt and not isinstance(x, str):
            x = int(x)
        if isinstance(x, Text):
            x.slot = x.at is None
        if at == ADDS or at == 0xD061:
            return (self.int16(x) + 1 + 32768) % 65536 - 32768
        if at == IN_HL:
            return 0x1234 if "from-hl" in self.alt else x
        if at == DESCRIPTOR:
            return x.at if "copy" not in self.alt else x.at + 1
        if at == TEXT:
            y = Text("XYZ")
            y.at = 0xD0A0
            return x if "same-type" in self.alt else y
        if at == COUNTS and "early-call" not in self.alt:
            self.calls += 1
        if at == UNSET:
            raise Err(FCALL)
        return x

    # the statements
    def statement(self):
        w = self.take()
        if w == "DIM":
            while True:
                name = self.full(self.take())
                self.array(name, self.subscripts())
                if self.next() != ",":
                    break
                self.take()
        elif w == "ERASE":
            name = self.full(self.take())
            self.arrays = [x for x in self.arrays if x[0] != name]
        elif w == "SWAP":
            a = self.full(self.take())
            self.take(",")
            b = self.full(self.take())
            v = {x[0]: x for x in self.simple}
            v[a][1], v[b][1] = v[b][1], v[a][1]
        elif w == "CLEAR":
            self.value()
            self.simple, self.arrays = [], []
            if "clear-forgets" in self.alt:
                self.usr[9] = UNSET
        elif w == "DEF":
            self.take("USR")
            n = self.digit()
            self.take("=")
            self.usr[n] = self.address(self.value())
        elif w in ("VARPTR", "USR"):
            raise Err(SYNTAX)
        else:
            name = self.full(w)
            if self.next() == "(":
                self.element(name, self.subscripts())
                self.take("=")
                self.value()
            else:
                self.take("=")
                self.store(name, self.value())
        if self.next() not in ("", ":"):
            raise Err(SYNTAX)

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
    v = dict(map(tuple, m.simple)).get("V#", -1)
    return e, float(f"{v:.13e}") if isinstance(v, float) else v, m.calls  # 14 digits, as they are printed


def ok(c, alt=frozenset()):
    return run(c, alt) == (c.err, c.value, c.calls)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kvar.load().items()}


by = kmem_model.by


def rules(kw):
    if kw == "VARPTR":
        return [
            Rule("R-VARPTR-SIMPLE", "1. A variable", "The simple variables lie behind each other in the order in which they were made. From one value to the next it is the size of the first one's value, 2 "
                 "for an integer, 3 for a string, 4 for a single and 8 for a double, plus 3. A name counts to its second character.", by("simple"), ok),
            Rule("R-VARPTR-ELEMENT", "2. An array element", "Elements lie behind each other, the first subscript counting fastest. The arrays lie behind all simple variables, in the order in which they were "
                 "made, with 6 bytes and 2 for each dimension in front of the elements. An array that does not exist is made, with 10 as its bounds.", by("element"), ok),
            Rule("R-VARPTR-MOVES", "3. When an address changes", "A new simple variable moves the arrays up by its size, and ERASE moves the later arrays down. A simple variable stays where it is, and so "
                 "does an array when another one is made.", by("moves"), ok),
            Rule("R-VARPTR-MISSING", "4. What does not exist", "A simple variable that does not exist is error 5. A subscript past the bound and a wrong number of subscripts are error 9, a negative one "
                 "error 5, a string error 13.", by("missing"), ok),
            Rule("R-VARPTR-CHANNEL", "5. A file channel", "The blocks of the channels 0 to MAXFILES are 265 bytes apart. The number is cut to a whole one; past MAXFILES it is error 52, below 0 or past 255 "
                 "error 5, past 32767 error 6, a string error 13.", by("channel"), ok),
            Rule("R-VARPTR-SIGN", "6. The number", "The address is an integer: from 32768 on it is negative.", by("sign"), ok),
            Rule("R-VARPTR-FORM", "7. What is missing or too much", "Anything but one variable, one element or `#` and one number in the brackets is error 2, and so is VARPTR as a statement. In a string's "
                 "place it is error 13.", by("form"), ok),
        ]
    return [
        Rule("R-USR-ARGUMENT", "1. The argument", "A number of any type goes to the routine and comes back as it is when the routine leaves it alone. USR is USR0.", by("argument"), ok),
        Rule("R-USR-STRING", "2. Strings", "A string goes to the routine as the address of its descriptor, a variable's own one. A routine can give back a string whatever it was given; in a number's place "
             "that is error 13. A constant or a worked-out string is let go of before the call: handed back, it is lost as soon as the expression makes another string.", by("string"), ok),
        Rule("R-USR-RESULT", "3. The result", "The result is what the routine leaves in the number accumulator, not what it leaves in HL.", by("result"), ok),
        Rule("R-USR-ONCE", "4. The call", "Each USR calls its routine once, also when the expression then fails; a bracket that does not close fails before the call.", by("once"), ok),
        Rule("R-USR-DEFINE", "5. DEF USR", "The address is a number from -32768 to 65535, a negative one counting down from 65536, cut to a whole number, but up from 32768 on; outside that is error 6, a string error 13. A slot "
             "that was never set gives error 5 at the call. CLEAR keeps the slots.", by("define"), ok),
        Rule("R-USR-FORM", "6. What is missing or too much", "The slot is one digit. Nothing behind `DEF USR=` is error 24; everything else that is missing or too much is error 2.", by("form"), ok),
    ]
