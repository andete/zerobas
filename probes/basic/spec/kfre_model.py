#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of FRE and FN (docs/spec-method.md §3a), with the model that says what each of kfre.py's cases must give: a small BASIC that counts the bytes its
variables take and the bytes an unfinished expression holds. A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls
(kfre_controls.py)."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kfre  # noqa: E402
import kmem_model  # noqa: E402
from kmem_model import DIVISION, FCALL, MISMATCH, MISSING, OVERFLOW, SYNTAX, Err  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kfre.OUTPUTS for k in kfre.CASES}
OUTPUTS_DESC = "each case's error and V"
NOFOR, NOROOM, SUBSCRIPT, NOFN = 1, 7, 9, 18
WORDS = r"FRE|FN|DEF(?=FN| FN|USR|A=)|USR|VARPTR|TIME|PEEK\(|VPEEK\(|POS\(|CSRLIN|VPOKE|POKE|LEFT\$\(|RIGHT\$\(|MID\$\(|STRING\$\(|SPACE\$\(|STR\$\(|CHR\$\(|VAL\(|LEN\(|ASC\(|ABS\(|INT\(|INSTR\(" \
        r"|DIM|ERASE|SWAP|CLEAR|FOR|TO|STEP|NEXT|GOSUB|ON|IF|THEN|OR|LOCATE|COLOR|KEY|PRINT|TAB\(|SPC\(|BASE|VDP|LET"
TOKEN = re.compile(r"\s*(&H[0-9A-F]+|\d*\.\d+[!#]?|\d+[!#]?|\"[^\"]*\"|" + WORDS + r"|[A-Z](?:(?!" + WORDS + r")[A-Z0-9])*[%$#!]?|.)")
SIZE = {"%": 2, "$": 3, "!": 4, "#": 8}
# what a statement holds, against a LET, while an argument of it is worked out
LET, POKE_TO, VALUE, TIME, COLOR, KEY, LOCATE, IF, ON, FOR, TO, STEP, MID, STORE, TAB = 0, -4, 0, -2, 2, -2, 0, -4, -2, 2, 0, 6, 0, 8, 0
# what a function holds while its argument (the first, the second, ...) is worked out
FUNCTIONS = {"LEFT$(": (8, 12), "RIGHT$(": (8, 12), "MID$(": (8, 12, 14), "STRING$(": (8, 8), "SPACE$(": (10,), "STR$(": (10,), "CHR$(": (10,), "VAL(": (10,), "LEN(": (10,), "ASC(": (10,),
             "ABS(": (10,), "INT(": (10,)}
TOP = 25000


class Num(float):
    """a number with its type: % integer, ! single, # double"""
    def __new__(cls, x, kind="#"):
        n = super().__new__(cls, x)
        n.kind = kind
        return n


class Str(str):
    pool = False


def string(x, pool=True):
    s = Str(x)
    s.pool = pool and bool(x)
    return s


def round_to(x, kind):
    digits = {"!": 6, "#": 14}[kind]
    return float(f"{x:.{digits - 1}e}")


class Model:
    def __init__(self, text, alt, first=""):
        self.alt, self.lines = alt, first + text
        self.t = TOKEN.findall(self.lines)
        self.simple = {"E#": Num(0, "#"), "V#": Num(-1, "#"), "B#": Num(0, "#"), "C#": Num(0, "#")}
        self.arrays, self.fns, self.held, self.running, self.loops = {}, {}, 0, [], []
        self.cells = {}

    # the text
    def next(self):
        return self.t[0] if self.t else ""

    def take(self, want=None):
        if want and self.next() != want:
            raise Err(SYNTAX)
        if not self.t:
            raise Err(MISSING)
        return self.t.pop(0)

    def holding(self, n, what):
        """work out `what` while n more bytes are held"""
        self.held += n if "free" not in self.alt else 0
        try:
            return what()
        finally:
            self.held -= n if "free" not in self.alt else 0

    def beside(self, n):
        """what a statement holds beside a LET"""
        return 0 if "as-let" in self.alt else n

    # memory
    def used(self):
        n = sum(3 + SIZE[k[-1]] for k in self.simple)
        for name, (dims, _) in self.arrays.items():
            count = 1
            for d in dims:
                count *= d + 1
            n += (6 if "no-header" not in self.alt else 0) + 2 * len(dims) + count * SIZE[name[-1]]
        return n + 25 * len(self.loops)

    def pool(self):
        values = [*self.simple.values(), *(x for _, a in self.arrays.values() for x in a.values())]
        return 500 - sum(len(x) for x in values if isinstance(x, Str) and (x.pool or "all-in-pool" in self.alt))

    # names
    @staticmethod
    def full(name):
        m = re.fullmatch(r"([A-Z][A-Z0-9]?)[A-Z0-9]*([%$!#]?)", name)
        if not m:
            raise Err(SYNTAX)
        return m[1] + (m[2] or "#")

    def convert(self, name, x):
        kind = name[-1]
        if (kind == "$") != isinstance(x, str):
            raise Err(MISMATCH)
        if kind == "$":
            return x
        if kind == "%":
            return Num(self.int16(x), "%")
        return Num(round_to(x, kind), kind)

    def store(self, name, x):
        self.simple[name] = self.convert(name, x)

    def int16(self, x):
        if isinstance(x, str):
            raise Err(MISMATCH)
        if not -32769 < x < 32768:
            raise Err(OVERFLOW)
        return int(x)

    def subscripts(self, first=18):
        self.take("(")
        out = []
        while True:
            out.append(self.int16(self.holding(first + 2 * bool(out), self.value)))
            if out[-1] < 0:
                raise Err(FCALL)
            if self.next() != ",":
                break
            self.take()
        self.take(")")
        return out

    def element(self, name, subs):
        dims, values = self.arrays.setdefault(name, ([10] * len(subs), {}))
        if len(dims) != len(subs) or any(s > d for s, d in zip(subs, dims)):
            raise Err(SUBSCRIPT)
        return values

    # the values
    ORDER = [("OR",), ("=", "<", ">"), ("+", "-"), ("*", "/"), ("^",)]

    def value(self, level=0):
        if level == len(self.ORDER):
            return self.factor()
        x = self.value(level + 1)
        while self.next() in self.ORDER[level]:
            op = self.take()
            if isinstance(x, str):
                cost = 2 if op == "+" else 10
            else:
                cost = 8 if op == "OR" else (10 if op in "=<>" else 8) + SIZE[x.kind]
            y = self.holding(cost, lambda: self.value(level + 1))
            x = self.binary(op, x, y)
        return x

    def binary(self, op, x, y):
        if isinstance(x, str) != isinstance(y, str):
            raise Err(MISMATCH)
        if op in "=<>":
            return Num(-int(x == y if op == "=" else x < y if op == "<" else x > y), "%")
        if isinstance(x, str):
            return string(x + y)
        if op == "OR":
            return Num(self.int16(x) | self.int16(y), "%")
        if op == "/" and not y:
            raise Err(DIVISION)
        z = x + y if op == "+" else x - y if op == "-" else x * y if op == "*" else x / y if op == "/" else x ** y
        whole = x.kind == y.kind == "%" and op in "+-*" and -32768 <= z <= 32767
        return Num(z if whole else round_to(z, "#"), "%" if whole else "#")

    def factor(self):
        w = self.next()
        if w in ("", ":"):
            raise Err(SYNTAX if "missing-is-syntax" in self.alt else MISSING)
        self.take()
        if w[0] == '"':
            return string(w[1:-1], False)
        if w == "-":
            x = self.holding(6, self.factor)
            return Num(-x, x.kind)
        if w == "(":
            x = self.holding(6, self.value)
            self.take(")")
            return x
        if w[:2] == "&H":
            return Num((int(w[2:], 16) + 32768) % 65536 - 32768, "%")
        if w[0].isdigit() or w[0] == ".":
            x = float(w.rstrip("!#"))
            return Num(x, w[-1] if w[-1] in "!#" else "%" if x == int(x) and x < 32768 else "#")
        if w == "FRE":
            self.take("(")
            x = self.whole_argument()
            return Num(self.pool() if isinstance(x, str) and "one-kind" not in self.alt else x if "argument" in self.alt else TOP - self.used() - self.held, "!")
        if w == "FN":
            return self.call()
        if w == "TIME":
            return Num(self.cells.get("TIME", 0))
        if w == "CSRLIN":
            return Num(self.cells["row"], "%")
        if w == "VARPTR":
            self.take("(")
            name, at = self.full(self.take()), 0
            if self.next() == "(":
                subs = self.subscripts()
                self.element(name, subs)
                self.take(")")
                return Num(1000 + subs[0] * SIZE[name[-1]])
            self.take(")")
            for k in [*self.simple]:
                at += 3
                if k == name:
                    return Num(at)
                at += SIZE[k[-1]]
            raise Err(FCALL)
        if w in FUNCTIONS or w in ("INSTR(", "PEEK(", "VPEEK(", "POS("):
            return self.function(w)
        if w in ("BASE", "VDP"):
            self.subscripts()
            return Num(self.cells[w])
        if not w[0].isalpha() or w in WORDS.split("|"):
            raise Err(SYNTAX)
        name = self.full(w)
        if self.next() == "(":
            subs = self.subscripts()
            return self.element(name, subs).get(tuple(subs), string("") if name[-1] == "$" else Num(0, name[-1]))
        for frame in self.running[::-1] if "sees-outer" in self.alt else self.running[-1:]:
            if name in frame:
                return frame[name]
        return self.simple.get(name, string("") if name[-1] == "$" else Num(0, name[-1]))

    def whole_argument(self):
        """FRE's argument: what it holds does not count, since it is done"""
        x = self.value()
        if self.next() == ")" or "open-bracket" not in self.alt:
            self.take(")")
        return x

    def function(self, w):
        if w == "INSTR(":
            x = self.holding(6, self.value)
            start = 1
            if not isinstance(x, str):
                start = int(x)
                self.take(",")
                x = self.value()
            self.take(",")
            y = self.holding(10, self.value)
            self.take(")")
            return Num(x.find(y, start - 1) + 1, "%")
        args, costs = [], FUNCTIONS.get(w, (10,))
        while True:
            args.append(self.holding(costs[min(len(args), len(costs) - 1)], self.value))
            if self.next() != ",":
                break
            self.take()
        self.take(")")
        a, n = args[0], [int(x) if not isinstance(x, str) else x for x in args]
        if w == "PEEK(" or w == "VPEEK(":
            return Num(self.cells.get(n[0], 0), "%")
        if w == "POS(":
            return Num(self.cells["column"], "%")
        if w in ("LEFT$(", "RIGHT$("):
            return string(a[:n[1]] if w == "LEFT$(" else a[-n[1]:])
        if w == "MID$(":
            return string(a[n[1] - 1:][:n[2] if len(n) > 2 else None])
        if w == "STRING$(":
            return string((n[1][0] if isinstance(n[1], str) else chr(n[1])) * n[0])
        if w in ("SPACE$(", "STR$(", "CHR$("):
            return string(" " * n[0] if w == "SPACE$(" else chr(n[0]) if w == "CHR$(" else f"{a:g}")
        if w in ("LEN(", "ASC("):
            return Num(len(a) if w == "LEN(" else ord(a[0]), "%")
        return Num(float(a)) if w == "VAL(" else Num(abs(a) if w == "ABS(" else a // 1, a.kind)

    # functions of one's own
    def letter(self):
        if not re.match(r"[A-Z]", self.next()) or self.next() in WORDS.split("|"):
            raise Err(SYNTAX)
        return self.take()

    def define(self):
        name, names = self.letter(), None
        name = self.full(name + self.take() if self.next().isdigit() else name)  # a space may stand in a name
        self.simple.setdefault("FN" + name, Num(0))
        if self.next() == "(":
            self.fns[name] = ([None], [])  # not a definition yet, but no longer unknown
            self.take()
            names = []
            while True:
                w = self.full(self.letter())
                if self.next() == "(":
                    self.element(w, self.subscripts())
                    names.append(None)
                else:
                    if "no-variables" not in self.alt:
                        self.simple.setdefault(w, string("") if w[-1] == "$" else Num(0, w[-1]))
                    names.append(w)
                if self.next() != ",":
                    break
                self.take()
            self.take(")")
        body = []
        while self.next() not in ("", ":"):
            body.append(self.take())
        if "checks-body" in self.alt and body[:1] != ["="]:
            raise Err(SYNTAX)
        self.fns[name] = (names, body)

    def call(self):
        name = self.full(self.letter())
        if name not in self.fns:
            if "leaves-nothing" not in self.alt:
                self.simple.setdefault("FN" + name, Num(0))
            raise Err(NOFN)
        names, body = self.fns[name]
        frame = {}
        if names is not None:
            self.take("(")
            for i, w in enumerate(names):
                if w is None:
                    raise Err(SYNTAX)
                x = self.holding(16 + 12 * i * ("flat" not in self.alt), self.value)
                if i > 8:
                    raise Err(FCALL)
                frame[w] = self.convert(w, x) if "any-type" not in self.alt else x
                self.take("," if i + 1 < len(names) else ")")
        if len(self.running) > 60:
            raise Err(NOROOM)
        outer, text = self.running[-1:], self.t
        self.t = list(body)
        if "shared-parameters" in self.alt:
            self.simple.update(frame)
        self.running.append(frame)
        try:
            self.take("=") if self.t else self.syntax()
            x = self.holding(14 + 11 * sum(map(len, outer)) * ("flat" not in self.alt), self.value)
            if self.t:
                raise Err(SYNTAX)
        finally:
            self.running.pop()
            self.t = text
        return self.convert(name, x) if "own-type" not in self.alt else x

    def syntax(self):
        raise Err(SYNTAX)

    # the statements
    def statement(self):
        w = self.take()
        if w == "DEF":
            w = self.take()
            if w == "FN":
                self.define()
            elif w == "USR":
                self.take()
                self.take("=")
                self.value()
            else:
                raise Err(SYNTAX)
        elif w == "DIM":
            while True:
                name = self.full(self.take())
                self.arrays[name] = (self.subscripts(), {})
                if self.next() != ",":
                    break
                self.take()
        elif w == "ERASE":
            del self.arrays[self.full(self.take())]
        elif w == "CLEAR":  # and the GOSUB 60 behind it
            self.value()
            self.simple = {k: Num(-(k == "V#"), "#") for k in ("E#", "V#", "B#", "C#")}
            self.arrays, self.fns = {}, {}
            self.take(":"), self.take("GOSUB"), self.take()
        elif w == "FOR":
            name = self.full(self.take())
            self.take("=")
            self.simple.setdefault(name, Num(0, name[-1]))
            start = self.holding(FOR, self.value)
            self.take("TO")
            end, step = self.holding(TO, self.value), Num(1, "%")
            if self.next() == "STEP":
                self.take()
                step = self.holding(STEP, self.value)
            self.simple[name] = self.convert(name, start)
            self.loops.append((name, end, step, list(self.t)))
        elif w == "NEXT":
            name, end, step, body = self.loops[-1]
            self.simple[name] = Num(self.simple[name] + step, name[-1])
            if self.simple[name] <= end:
                self.t = list(body)
            else:
                self.loops.pop()
        elif w == "GOSUB":
            self.take()
            self.simple["V#"] = self.holding(7, lambda: Num(TOP - self.used() - self.held - self.simple["B#"] + 100))
        elif w == "ON":
            n = int(self.holding(self.beside(ON), self.value))
            self.t = []
            self.simple["V#"] = Num([96, 97, 98, 99, 100][n - 1] if 0 < n < 6 else self.simple["V#"])
        elif w == "IF":
            x = self.holding(self.beside(IF), self.value)
            self.take("THEN")
            self.t = self.t if x else []
            if x:
                self.statement()
        elif w == "POKE" or w == "VPOKE":
            a = self.int16(self.holding(self.beside(POKE_TO), self.value))
            self.take(",")
            self.cells[a] = int(self.holding(VALUE, self.value))
        elif w == "TIME":
            self.take("=")
            self.cells["TIME"] = int(self.holding(self.beside(TIME), self.value))
        elif w in ("BASE", "VDP"):
            self.subscripts()
            self.take("=")
            self.cells[w] = int(self.holding(TIME if w == "BASE" else VALUE, self.value))
        elif w == "COLOR" or w == "LOCATE":
            for cell in ("column", "row") if w == "LOCATE" else (0xF3E9 - 65536, 0xF3EA - 65536):
                self.cells[cell] = int(self.holding(LOCATE if w == "LOCATE" else COLOR, self.value))
                if self.next() != ",":
                    break
                self.take()
        elif w == "KEY":
            self.take()
            self.take(",")
            self.cells[0xF87F - 65536] = ord(self.holding(self.beside(KEY), self.value))
        elif w == "PRINT":
            if self.next() in ("TAB(", "SPC("):
                self.take()
                self.cells["column"] = int(self.holding(TAB, self.value))
                self.take(")")
                self.take(";")
        elif w == "MID$(":
            name = self.full(self.take())
            self.take(",")
            n = int(self.holding(MID, self.value))
            self.take(")")
            self.take("=")
            x = self.simple[name]
            self.simple[name] = string(x[:n - 1] + self.value() + x[n:])
        else:
            name = self.full(w) if w not in WORDS.split("|") else self.syntax()
            if self.next() == "(":
                subs = self.subscripts(STORE)
                self.take("=")
                self.element(name, subs)[tuple(subs)] = self.convert(name, self.value())
            else:
                self.take("=")
                if name not in self.simple and self.next() not in ("", ":"):
                    self.simple[name] = string("") if name[-1] == "$" else Num(0, name[-1])
                x = self.value()
                self.store(name, string(x, x.pool) if isinstance(x, Str) else x)
        if self.next() not in ("", ":"):
            raise Err(SYNTAX)

    def run(self):
        """to the end: after an error with the next statement, as RESUME NEXT does"""
        while self.t:
            before = list(self.t)
            try:
                self.statement()
            except Err as x:
                self.simple["E#"] = Num(x.args[0])
                self.held, self.running = 0, []
                self.t = before
                while self.t and self.t[0] != ":":
                    self.t.pop(0)
            if self.t:
                self.t.pop(0)


def run(c, alt=frozenset()):
    m = Model(c.text, alt, kfre.before(c.law))
    m.run()
    return int(m.simple["E#"]), float(m.simple["V#"])


def ok(c, alt=frozenset()):
    return run(c, alt) == (c.err, c.value)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kfre.load().items()}


by = kmem_model.by


def rules(kw):
    if kw == "FRE":
        return [
            Rule("R-FRE-NUMBER", "1. Free memory", "With any number between the brackets FRE gives the free memory, whatever the number is.", by("number"), ok),
            Rule("R-FRE-POOL", "2. Free string space", "With any string it gives what is left of the string space. A string worked out by the program takes its length there, and so does a copy, B$=A$. It is counted out again when "
                 "no variable has it any more. A constant or a DATA text of the program takes nothing, and neither does a copy of it.", by("pool"), ok),
            Rule("R-FRE-STORE", "3. What things take", "A variable takes 3 bytes and its value: 2 for an integer, 3 for a string, 4 for a single, 8 for a double. An array takes 6 bytes, 2 for each dimension and its "
                 "elements; an open FOR 25; a DEF FN 11 and its parameters as variables.", by("store"), ok),
            Rule("R-FRE-OPEN", "4. An unfinished expression", "What the expression still has open takes memory while FRE is worked out: a bracket and a minus sign 6 bytes, a function 10, `+ - * /` 8 and the "
                 "size of the left value, a comparison 10 and that size, OR 8. What is finished takes nothing.", by("open"), ok),
            Rule("R-FRE-WITHIN", "4. An unfinished expression", "The second argument of LEFT$, RIGHT$ and MID$ takes 12, the third of MID$ 14, both of STRING$ 8, the start of INSTR 6 and its last string 10; `+` between "
                 "strings 2, a comparison of strings 10; a subscript 18, a later one 2 more, and 8 where an element is set. A FOR's start takes 2, its step 6.", by("within"), ok),
            Rule("R-FRE-FUNCTION", "5. DEF FN", "The body of a function takes 14, and 11 for each argument of the call it is itself in. An argument takes 16, and 12 for each one before it.", by("function"), ok),
            Rule("R-FRE-STATEMENT", "6. The statement", "Against a LET, IF and the address of POKE and VPOKE hold 4 bytes less, TIME, BASE, KEY and ON 2 less, COLOR 2 more; the value of POKE, VPOKE and VDP, LOCATE, TAB "
                 "and the MID$ statement as much. A GOSUB holds 7 until its RETURN.", by("statement"), ok),
            Rule("R-FRE-FORM", "7. What is missing or too much", "It takes one value in brackets: anything else is error 2. An error in the value is that error. In a string's place it is error 13.", by("form"), ok),
        ]
    return [
        Rule("R-FN-VALUE", "1. The value", "The body is worked out with the arguments as its parameters. Parameters and result are converted to the type of their names. A name counts to its second character and with "
             "its type; a variable or an array may have the same one. The last DEF FN of a name counts.", by("value"), ok),
        Rule("R-FN-PRIVATE", "2. The parameters", "DEF FN makes its parameters as ordinary variables, 0 or empty, unless they are there. A call does not touch them. The arguments are worked out outside the function; "
             "other variables are read as they are at the call.", by("private"), ok),
        Rule("R-FN-NESTED", "3. Functions in functions", "An argument and a body may call functions. A body sees its own parameters only, not those of the function that called it. A function that calls itself is "
             "error 7.", by("nested"), ok),
        Rule("R-FN-MISSING", "4. A function that is not there", "Error 18, before the arguments are read; its name takes the memory of a variable. CLEAR forgets all functions.", by("missing"), ok),
        Rule("R-FN-ARGUMENTS", "5. The arguments", "Too few, too many or empty brackets are error 2; a function of ten parameters is error 5 at its tenth argument; a string for a number or a number for a string error 13. An error in an argument is that "
             "error.", by("arguments"), ok),
        Rule("R-FN-DEFINE", "6. What DEF FN checks", "A name that starts with a letter, and between the brackets names; anything else there is error 2. What follows is looked at when the function is called: no `=` is error "
             "2, nothing behind it error 24. A parameter with a subscript is looked up as an element, and the function is error 2 when it is called.", by("define"), ok),
        Rule("R-FN-MEMORY", "7. Memory", "A definition takes 11 bytes, 6 for a string function and 5 for an integer one, and its parameters as variables; defining it again takes nothing.", by("memory"), ok),
    ]
