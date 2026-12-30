#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of CMD, IPL, SET, ATTR$, CALL, DEF and INKEY$ (docs/spec-method.md §3a), with the model that says what each of kwrd.py's cases must show: a small BASIC with jumps, a
loop, ON ERROR and keys that come while the program runs. A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kdir_model  # noqa: E402
import kwrd  # noqa: E402
from kfil_model import Cell  # noqa: E402
from kmem_model import FCALL, MISMATCH, MISSING, SYNTAX, Err, by  # noqa: E402
from kprg_model import Ready  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kwrd.OUTPUTS for k in kwrd.CASES}
OUTPUTS_DESC = "what the screen shows after each command"
REFUSED = ("CMD", "IPL", "SET")
TOKEN = re.compile(r"CMD|IPL|SET|ATTR\$|ATTR|CALL|_|DEFINT|DEFSNG|DEFDBL|DEFSTR|DEF|USR\d?|FN|INKEY\$|IN(?=KEY)|KEY|TIME|ERR(?!OR)|ERL|RESUMENEXT|ASC|" + kdir_model.TOKEN.pattern)


class Jump(Exception):
    pass


class Model(kdir_model.Model):
    TOKEN = TOKEN

    def __init__(self, c, alt):
        super().__init__(c, alt)
        self.typed = c.lines[:-1] if c.lines[-1][0] == "~" else c.lines
        self.keys = list(c.lines[-1][1:]) if len(self.typed) < len(c.lines) else []
        self.time, self.handler, self.error, self.at, self.whole_letters, self.function_a = 0, None, None, 0, set(), []

    # the program
    def listing(self):
        big = (lambda x: x) if "as-typed" in self.alt else str.upper
        return [f"{n} " + "".join(x if x[:1] == '"' else big(x) for x in re.split(r'("[^"]*"?)', text)) for n, text in sorted(self.lines.items())]

    def line(self, text):
        n, rest = re.match(r"(\d+) ?(.*)", text).groups()
        self.lines[int(n)] = rest

    def s_list(self):
        for x in self.listing():
            self.screen += x + "\n"
        raise Ready

    def do(self, text):
        text = "".join(x if x[:1] == '"' else x.upper() for x in re.split(r'("[^"]*"?)', text))
        if "blank-is-fine" not in self.alt:
            text = re.sub("DEF (?=INT|STR|SNG|DBL)", "DEF?", text)
        self.t = [m[0] for m in self.TOKEN.finditer("".join(x if x[:1] == '"' else x.replace(" ", "") for x in re.split(r'("[^"]*"?)', text)))]
        self.go()

    def go(self):
        while self.t:
            self.go_one()

    def go_one(self):
        """the next statement, and the colon behind it"""
        x = self.take()
        if x in self.STATEMENTS:
            self.STATEMENTS[x](self)
        elif x == "TIME":
            self.take("=")
            self.time = self.value()
        else:
            self.take("=")
            y = self.value()
            if (x[-1] == "$") != isinstance(y, str):
                raise Err(MISMATCH)
            if x[-1] == "$":
                self.strings[x] = Cell(y)
            else:
                self.numbers[x] = int(y) if x in self.whole_letters else y
        if self.next():
            self.take(":")

    def s_run(self):
        order, i, rest = sorted(self.lines), 0, None
        while i < len(order):
            self.at = order[i]
            try:
                if rest is None:
                    self.do(self.lines[self.at])
                else:
                    self.t = rest
                    self.go()
                i, rest = i + 1, None
            except Jump as j:
                i, rest = order.index(j.args[0]), j.args[1]
            except Err as e:
                if not self.handler:
                    self.fresh()
                    raise
                while self.t and self.t[0] != ":":
                    self.t.pop(0)
                self.error, i, rest = (e.args[0], self.at, self.t[1:]), order.index(self.handler), None
        self.fresh()
        if self.keys and self.keys[0] >= " ":           # what was not read is typed at the prompt
            self.screen += "Ok\n" + "".join(self.keys)
        raise Ready

    def s_onerror(self):
        self.handler = int(self.value())

    def s_resume(self):
        raise Jump(self.error[1], self.error[2])

    def s_if(self):
        yes = self.value()
        self.take("THEN")
        if not yes:
            self.t = []
        elif self.next().isdigit():
            raise Jump(int(self.take()), None)
        else:
            self.t.insert(0, ":")

    def s_for(self):
        x = self.take()
        self.take("=")
        self.numbers[x] = self.value()
        self.take("TO")
        self.loop = (x, self.value(), self.at, self.t[1:])

    def s_next(self):
        x, last, at, rest = self.loop
        self.numbers[x] += 1
        if self.numbers[x] <= last:
            raise Jump(at, rest[:])

    # the words
    def s_refused(self):
        if "reads-first" in self.alt:
            while not self.end():
                self.value()
        raise Err(SYNTAX if "is-syntax" in self.alt else FCALL)

    def s_call(self):
        if self.end() and "none-is-24" in self.alt:
            raise Err(MISSING)
        if "does-nothing" in self.alt:
            self.t = self.t[self.t.index(":"):] if ":" in self.t else []
            return
        raise Err(FCALL if "unknown-is-5" in self.alt and not self.end() else SYNTAX)

    def s_def(self):
        x = self.next()
        if x[:3] == "USR":
            self.take()
            if self.next().isdigit():
                self.take()
            self.take("=")
            self.value()
        elif x == "FN":
            self.take()
            for want in (None, "(", "X", ")", "="):
                self.take(want)
            self.function_a = []
            while not self.end():
                self.function_a.append(self.take())
        elif not (self.end() and "does-nothing" in self.alt):
            raise Err(SYNTAX)

    def s_type(self):
        self.whole_letters.add(self.take())

    def s_attr(self):
        if "is-a-variable" not in self.alt:
            raise Err(SYNTAX)
        self.t = []

    def value(self):
        x = super().value()
        while self.next() in ("=", "<", ">") and self.next():
            how, y = self.take(), super().value()
            if isinstance(x, str) != isinstance(y, str):
                raise Err(MISMATCH)
            x = -int(x == y if how == "=" else x < y if how == "<" else x > y)
        return x

    def key(self):
        if not self.keys:
            if "waits" in self.alt:
                self.time += 100
            return ""
        if "all-the-keys" in self.alt:
            got, self.keys = "".join(self.keys), []
            return got
        return self.keys.pop(-1 if "last-key" in self.alt else 0)

    def factor(self):
        x = self.next()
        if x == "TIME":
            self.take()
            self.time += 100
            return self.time - 100
        if x in ("ERR", "ERL", "IN", "ATTR"):
            self.take()
            return self.numbers.get(x, 0) if not self.error else self.error[x == "ERL"]
        if x == "INKEY$":
            self.take()
            return self.key()
        if x == "ATTR$":
            raise Err(SYNTAX if "is-syntax" in self.alt else FCALL)
        if x == "ASC":
            self.take()
            self.take("(")
            y = self.value()
            self.take(")")
            return ord(y[0])
        if x == "FN":
            for want in ("FN", None, "("):
                self.take(want)
            y = self.value()
            self.take(")")
            rest, self.t = self.t, self.function_a[:]
            self.numbers["X"] = y
            y = self.value()
            self.t = rest
            return y
        if x in REFUSED:
            if "is-a-variable" in self.alt:
                return bool(self.take()) - 1
            raise Err(SYNTAX)
        return super().factor()

    def known(self, x, a, b=None, n=None):
        return self.keys.pop(0) if x == "INPUT$" else super().known(x, a, chr(b) if x == "STRING$" else b, n)


Model.STATEMENTS = {**kdir_model.STATEMENTS, **{x: Model.s_refused for x in REFUSED}, "CALL": Model.s_call, "_": Model.s_call, "DEF": Model.s_def, "DEFINT": Model.s_type, "ATTR$": Model.s_attr, "INKEY$": Model.s_attr, "IF": Model.s_if, "FOR": Model.s_for,
                    "NEXT": Model.s_next, "ONERRORGOTO": Model.s_onerror, "RESUMENEXT": Model.s_resume, "RUN": Model.s_run, "LIST": Model.s_list}


def run(c, alt=frozenset()):
    m = Model(c, alt)
    m.run()
    return m.shown


def ok(c, alt=frozenset()):
    return run(c, alt) == c.shown


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kwrd.load().items()}


def refused(word):
    return {"refused": ("What it does", f"{word} as a statement is error 5 (Illegal function call), whatever stands behind it: that is not read. ON ERROR gets it like any other error."),
            "word": ("What it does", f"{word} is a word of BASIC, also inside a name, so no variable can have these letters in its name. In an expression it is error 2 (Syntax error).")}


TEXT = {
    **{x: refused(x) for x in REFUSED},
    "ATTR$": {
        "refused": ("What it does", "ATTR$ in an expression is error 5 (Illegal function call), whatever stands behind it. ON ERROR gets it like any other error."),
        "word": ("What it does", "At the start of a statement ATTR$ is error 2 (Syntax error). ATTR without the $ is a variable like any other."),
    },
    "CALL": {
        "nobody": ("What it does", "A name that no ROM knows is error 2 (Syntax error), whatever stands behind it, and the statements behind it do not run."),
        "none": ("Errors", "CALL or _ without a name is error 2 (Syntax error)."),
        "text": ("What it does", "The name is stored in capitals, with the blanks as typed, and _ stays _ in LIST. It goes on up to a bracket, a colon or the end of the line: in IF 0 THEN CALL ZZQ ELSE PRINT the ELSE is part of it. A text between quotes keeps its small letters. In an expression both are error 2 (Syntax error)."),
    },
    "DEF": {
        "alone": ("Errors", "DEF with anything but FN or USR behind it, or nothing, is error 2 (Syntax error)."),
        "words": ("What it does", "DEF FN and DEF USR may have a blank between the words or none. DEFINT, DEFSNG, DEFDBL and DEFSTR are words of their own: with a blank behind DEF they are error 2 (Syntax error)."),
    },
    "INKEY$": {
        "waiting": ("What it does", "INKEY$ gives the oldest key that was typed and not read yet, and takes it away. It does so each time it stands in a statement. Every code that a key gives comes through: RETURN is CHR$(13), ESC CHR$(27). What is not read is typed at the next prompt."),
        "wait": ("What it does", "Without a key it is an empty string at once: it does not wait."),
        "form": ("Errors", "It takes no brackets. At the start of a statement it is error 2 (Syntax error), and as a number error 13 (Type mismatch). Without the $ it is no word of BASIC, and no name either, as KEY is in it."),
    },
}


def rules(kw):
    heads = sorted(dict.fromkeys(head for head, _ in TEXT[kw].values()), reverse=True)
    laws = sorted(TEXT[kw].items(), key=lambda x: heads.index(x[1][0]))
    return [Rule(f"R-{kw}-{law.upper()}", f"{1 + heads.index(head)}. {head}", text, by(law), ok) for law, (head, text) in laws]
