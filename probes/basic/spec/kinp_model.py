#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of INPUT, LINE INPUT and INPUT$ (docs/spec-method.md §3a), with the model that says what each of kinp.py's cases must show: kon_model.py's small BASIC with the answers
that are typed, and a screen of 40 columns. A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls."""
import os
import re
import sys
from decimal import ROUND_HALF_UP, Context, Decimal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kinp  # noqa: E402
import kon_model  # noqa: E402
from kmem_model import FCALL, MISMATCH, OVERFLOW, SYNTAX, Err, by  # noqa: E402
from kprg_model import Ready  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kinp.OUTPUTS for k in kinp.CASES}
OUTPUTS_DESC = "what the screen shows from RUN on, in rows"
SUBSCRIPT, NOT_OPEN, BAD_FILE, DIRECT = 9, 59, 52, 12
SAYS = kon_model.kwrd_model.kdir_model.SAYS
SAYS.update({SUBSCRIPT: "Subscript out of range", NOT_OPEN: "File not OPEN", BAD_FILE: "Bad file number", DIRECT: "Illegal direct"})
TOKEN = re.compile(r"AB|AX|LINEINPUT|INPUT\$|INPUT|A[%!#]|" + kon_model.TOKEN.pattern)
NAME = re.compile(r"(?!FN)[A-Z]{1,2}[%$!#]?")
NUMBER = re.compile(r"([+-]?)(?:&H([0-9A-F]*)|&O([0-7]*)|&B([01]*)|(\d*\.?\d*)(?:[ED]([+-]?\d*))?[%!#]?)")


class Redo(Exception):
    pass


def number_text(x):
    if not x:
        return " 0 "
    x = Context(prec=14, rounding=ROUND_HALF_UP).create_decimal(x).normalize()
    digits, e = "".join(map(str, x.as_tuple().digits)), x.adjusted()
    if not -3 < e < 14:
        text = digits[0] + ("." + digits[1:]) * (len(digits) > 1) + f"E{e:+03d}"
    else:
        text = f"{abs(x):f}".removeprefix("0")
    return ("-" if x < 0 else " ") + text + " "


class Model(kon_model.Model):
    TOKEN = TOKEN

    def __init__(self, c, alt):
        super().__init__(c, alt)
        self.vars, self.answers = {}, []

    def run(self):
        start = next(i for i, x in enumerate(self.typed) if not x[0].isdigit())
        for x in self.typed[:start]:
            self.line(x)
        self.answers = [[x[0], list(x[1:])] for x in (*self.typed[start + 1:], *self.last_keys)]
        try:
            self.do(self.typed[start])
        except Ready:
            pass
        except Err as e:
            self.fresh()
            self.screen += SAYS[e.args[0]]
        if self.answers and self.answers[0][1] and not self.waits:
            self.fresh()
            self.screen += "Ok\n" + "".join(self.answers[0][1])        # what was not read is typed at the prompt
        self.shown = [y.strip() for y in self.screen.split("\n") if y.strip()]

    waits = False

    @property
    def last_keys(self):
        return ["~" + "".join(self.keys)] if self.keys else []

    # variables
    def place_of(self):
        """a variable's name, with the element of an array"""
        x = self.take() if NAME.fullmatch(self.next()) else self.take("a name")
        if self.next() == "(":
            self.take()
            n = self.byte(self.value())
            self.take(")")
            if n > 10:
                raise Err(SUBSCRIPT)
            x += f"({n})"
        return x

    def put_in(self, name, x):
        if ("$" in name) != isinstance(x, str):
            raise Err(MISMATCH)
        if "%" in name:
            x = Decimal(round(x) if "rounds" in self.alt else int(x))
            if not -32768 <= x <= 32767:
                raise Err(OVERFLOW)
        elif "!" in name:
            x = Context(prec=6, rounding=ROUND_HALF_UP).create_decimal(x)
        self.vars[name] = x

    def go_one(self):
        if NAME.fullmatch(self.next()) and self.next() not in self.STATEMENTS and self.next() != "IF":
            name = self.place_of()
            self.take("=")
            x = self.value()
            self.put_in(name, x if isinstance(x, str) else Decimal(x))
            if self.next():
                self.take(":")
        else:
            super().go_one()

    def factor(self):
        x = self.next()
        if x == "INPUT$":
            self.take()
            return self.some_keys()
        if x == "POS":
            return super().factor()
        if NAME.fullmatch(x) and x not in ("FN", "IN"):
            name = self.place_of()
            return self.vars.get(name, "" if "$" in name else Decimal(0))
        return super().factor()

    # the screen
    def put(self, text):
        for x in text:
            if self.column() == self.width:
                self.screen += "\n"
            self.screen += x

    def s_print(self, paper=False):
        line = "\n"
        while not self.end():
            if self.next() == ";":
                self.take()
                line = ""
                continue
            x, line = self.value(), "\n"
            x = x if isinstance(x, str) else number_text(x)
            if len(x) <= self.width < self.column() + len(x):
                self.fresh()
            self.put(x)
        self.screen += line

    # the answers
    def typed_line(self):
        if not self.answers:
            self.waits = True
            raise Ready
        how, keys = self.answers.pop(0)
        if how == ">":
            self.put(keys)
            text = "".join(keys)
        else:
            head, _, row = self.screen.rpartition("\n")
            row, at, start, inserts = list(row), len(row), len(row), False
            for k in keys[:keys.index("\r")]:
                if k in "\x08\x7f":
                    at -= k == "\x08"
                    del row[at:at + 1]
                elif k == "\x1d":
                    at -= 1
                elif k == "\x12":
                    inserts = True
                elif k == "\x15":
                    del row[start:]
                    at = start
                else:
                    row[at:at + (not inserts)] = k
                    at += 1
            self.screen = (head + "\n" if head else "") + "".join(row)
            text = "".join(row[0 if "prompt-counts" in self.alt else start:])
        self.screen += "\n"
        return text.rstrip(" ")

    def prompt(self, mark):
        text = ""
        if self.next()[:1] == '"':
            text = self.take().strip('"')
            self.take(";")
        if "own-row" in self.alt:
            self.fresh()
        self.put(text + ("" if text and "no-mark-behind-text" in self.alt else mark))

    def s_input(self):
        if "not-direct" in self.alt and not self.running:
            raise Err(DIRECT)
        whole, before = self.t[:], dict(self.vars)
        while True:
            self.t = whole[:]
            try:
                return self.all_answers()
            except Redo:
                self.screen += "?Redo from start\n"
            except Err:
                self.vars = before if "all-or-nothing" in self.alt else self.vars
                raise

    def all_answers(self):
        if "checks-first" in self.alt and not NAME.fullmatch(self.next()) and self.next()[:1] != '"':
            raise Err(SYNTAX)
        self.prompt("? ")
        text = self.typed_line()
        while True:
            if not text and "empty-counts" not in self.alt:
                while not self.end():
                    self.take()
                return
            while True:                                         # the fields of one line
                name = self.place_of()
                text, more = self.field(name, text)
                if self.next() != ",":
                    if more and "extra-is-redo" in self.alt:
                        raise Redo
                    if more:
                        self.screen += "?Extra ignored\n"
                    if not self.end():
                        raise Err(SYNTAX)
                    return
                self.take()
                if not more:
                    break
            if not NAME.fullmatch(self.next()):
                raise Err(SYNTAX)
            self.put("? " if "one-mark" in self.alt else "?? ")
            text = self.typed_line()

    def field(self, name, text):
        """puts the first field of `text` in the variable; what is behind it, and whether there was a comma"""
        text = text.lstrip(" ") if "blanks-stay" not in self.alt else text
        if "$" in name and text[:1] == '"' and "quotes-stay" not in self.alt:
            x, _, rest = text[1:].partition('"')
            rest = rest.lstrip(" ")
            self.put_in(name, x)
            if rest and rest[0] != ",":
                raise Redo
            return rest[1:], bool(rest)
        x, comma, rest = text.partition(",")
        if "$" in name:
            self.put_in(name, x)
            return rest, bool(comma)
        m = NUMBER.fullmatch(x.replace(" ", "").upper())
        if m:
            sign, *bases, plain, power = m.groups()
            digits = next(((d, b) for d, b in zip(bases, (16, 8, 2)) if d is not None), None)
            if digits:
                n = Decimal(int(digits[0] or "0", digits[1]))
                if n > 65535:
                    raise Err(OVERFLOW)
                n -= 65536 * (n > 32767)
            else:
                n = Decimal((plain if plain.strip(".") else "0") + "E" + (power if power and power.strip("+-") else "0"))
                if n.adjusted() > 62:
                    if "overflow-is-redo" in self.alt:
                        raise Redo
                    raise Err(OVERFLOW)
            self.put_in(name, -n if sign == "-" else n)
            return rest, bool(comma)
        if "keeps-the-old-one" not in self.alt:
            self.put_in(name, Decimal(re.match(r"\d*", x)[0] or 0))
        raise Redo

    def s_line(self):
        self.prompt("")
        if "asks-first" in self.alt:
            self.typed_line()
        name = self.place_of()
        if "$" not in name:
            raise Err(MISMATCH)
        text = self.typed_line()
        if "as-input" in self.alt:
            text = text.lstrip(" ") or self.vars.get(name, "")
        self.put_in(name, text)
        if not self.end():
            raise Err(SYNTAX)

    def some_keys(self):
        self.take("(")
        n = self.value()
        n = self.byte(round(n) if "rounds" in self.alt and not isinstance(n, str) else n)
        if self.next() == ",":
            self.take()
            if self.next() == "#":
                self.take()
            f = self.byte(self.value() if self.next() != ")" else self.take("a number"))
            if "bracket-first" in self.alt:
                self.take(")")
            raise Err(BAD_FILE if f > 1 else NOT_OPEN)
        self.take(")")
        if not n:
            raise Err(FCALL)
        if not self.answers:
            self.waits = True
            raise Ready
        keys = self.answers[0][1]
        got = [keys.pop(0) for _ in range(int(n))]
        if "shows-the-keys" in self.alt:
            self.put(got)
        return "".join(got)


def file_input(self):
    """INPUT$ at the start of a statement is INPUT with a wrong name"""
    self.t.insert(0, "$")
    self.s_input()


Model.STATEMENTS = {**kon_model.Model.STATEMENTS, "PRINT": Model.s_print, "INPUT": Model.s_input, "LINEINPUT": Model.s_line, "INPUT$": file_input}


def run(c, alt=frozenset()):
    m = Model(c, alt)
    m.run()
    return m.shown


def ok(c, alt=frozenset()):
    return run(c, alt) == c.shown


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kinp.load().items()}


TEXT = {"INPUT": {
    "prompt": ("INPUT", "INPUT writes the text between quotes, when there is one, and then a question mark and a blank, where the cursor is. After the answer the cursor is on the next row."),
    "list": ("INPUT", "The variables get the parts of the answer between its commas, from left to right, so INPUT I,A(I) works. An empty part is 0 or an empty string. When the answer is too short, ?? asks for the rest, and the parts that are too many are dropped with ?Extra ignored. A comma at the end has an empty part behind it."),
    "empty": ("INPUT", "RETURN alone, or only blanks, ends the statement: the variables that had no answer yet keep their values."),
    "number": ("The answer", "A number is written as in a program, with a sign, E or D, or with &H, &O or &B and no sign, and %, ! or # behind it; blanks do not count. It is stored as an assignment does it: a variable with % gets it cut to a whole number."),
    "overflow": ("The answer", "A number too large for its variable is error 6 (Overflow), and the variable keeps its value."),
    "redo": ("The answer", "Anything else in the place of a number gives ?Redo from start: the prompt comes again and all the variables have to be answered again. The parts before the mistake have been stored, and the wrong one as the digits it starts with, or 0. A & with nothing behind it is error 2 instead."),
    "string": ("The answer", "A string is what stands between the commas, without the blanks in front and those at the end of the line. Between quotes it can have commas and blanks. A quote farther on is a character like any other, and something other than blanks behind the second quote gives ?Redo from start. Without a second quote the text goes on to the end of the line."),
    "edit": ("The answer", "The keys of the screen editor work, and the answer may be longer than a row. It begins where the cursor was behind the prompt."),
    "direct": ("INPUT", "Both statements work at the prompt too."),
    "form": ("Errors", "The names are only read when the answer is there, so a wrong statement asks first. A text between quotes without a ; behind it is error 2 (Syntax error) at once."),
    "late": ("Errors", "The variables in front of a mistake have been stored. The mistake is an error as in an assignment: a wrong name is error 2 (Syntax error), an element that is not there error 9 (Subscript out of range)."),
    "line": ("LINE INPUT", "LINE INPUT writes its text without a question mark and puts the whole line in the string, with its commas, quotes and blanks in front; the blanks at the end are lost. RETURN alone makes the string empty."),
    "lineform": ("LINE INPUT", "It takes one string variable, looked at after the text is written and before the answer: a number variable is error 13 (Type mismatch), other wrong forms error 2 (Syntax error). What stands behind the variable is an error after the answer."),
    "keys": ("INPUT$(n)", "INPUT$ waits for n keys and gives them as they are, RETURN and ESC too. The screen does not show them. The keys behind them stay for the next one who reads."),
    "keysform": ("INPUT$(n)", "The number is cut to a whole one, 1 to 255; others are error 5 (Illegal function call), above 32767 error 6 (Overflow), a string is error 13 (Type mismatch). With a file behind it, the file is looked at before the closing bracket: error 52 (Bad file number) above MAXFILES, error 59 (File not OPEN) when it is not open."),
}}


def rules(kw):
    heads = ["INPUT", "The answer", "LINE INPUT", "INPUT$(n)", "Errors"]
    laws = sorted(TEXT[kw].items(), key=lambda x: heads.index(x[1][0]))
    return [Rule(f"R-{kw}-{law.upper()}", f"{1 + heads.index(head)}. {head}", text, by(law), ok) for law, (head, text) in laws]
