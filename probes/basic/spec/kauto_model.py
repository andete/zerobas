#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of AUTO and LLIST (docs/spec-method.md §3a), with the model that says what each of kauto.py's cases must show on the screen and send to the printer.
The model knows only the statements the cases use; line ranges and the spelling of a listed line are kstop_model.py's. A rule holds when the model gives the
recorded screen and paper; `alt` switches one law off, for the controls (kauto_controls.py)."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kauto  # noqa: E402
import kstop_model as K  # noqa: E402
from spec_rules import Rule  # noqa: E402

FIELDS = ["scr", "paper"]
OUTPUTS = {"AUTO": FIELDS, "LLIST": FIELDS}
OUTPUTS_DESC = "each case's screen from the CLS on, and what the printer got"
WIDTH, LAST = 37, 65529
WORDS = re.compile(r"\b(print|rem|stop)\b")


class Stop(Exception):
    """the running program ended: its message"""


class Model:
    def __init__(self, alt=frozenset()):
        self.alt, self.prog, self.vars, self.scr, self.paper, self.col = alt, {}, {}, ["Ok"], "", 0
        self.auto, self.step, self.dot, self.cont, self.printer = None, 0, 0, None, True

    # the screen and the printer
    def row(self, text):
        self.scr += [text[i:i + WIDTH].strip() for i in range(0, len(text), WIDTH)] or []

    def prompt(self):
        return f"{self.auto}{'*' if self.auto in self.prog and 'no-star' not in self.alt else ' '}"

    def lprint(self, text):
        self.paper, self.col = self.paper + text, 0 if text.endswith("\n") else self.col + len(text)

    # program lines
    def store(self, n, text):
        if re.search(r"=1E99$", text):
            raise K.Err(6)
        self.prog[n] = K.Basic.spell(self, WORDS.sub(lambda m: m.group().upper(), text))
        self.cont = None
        if "auto-keeps-vars" not in self.alt:
            self.vars = {}

    def listed(self, arg):
        if "comma-separates" in self.alt:
            arg = arg.replace(",", "-")
        if "from-n-on" in self.alt and arg.isdigit():
            arg += "-"
        lo, hi = K.Basic.range(self, arg, True)
        hit = [n for n in sorted(self.prog) if lo <= n <= hi]
        self.dot = hit[-1] if hit else self.dot
        return [f"{n} {self.prog[n]}" for n in hit]

    # statements; True: the line, or the program, ends here
    def statement(self, s, at=None):
        word, _, arg = s.partition(" ")
        if word == "AUTO":
            self.start_auto(arg)
            return "auto-goes-on" not in self.alt
        if word == "LIST":
            for text in self.listed(arg):
                self.row(text)
            return True
        if word == "LLIST":
            text = self.listed(arg)
            if text and self.col and "llist-same-line" not in self.alt:
                self.lprint("\r\n")
            for t in text:
                if "llist-wraps" in self.alt:
                    t = "\r\n".join(t[i:i + 80] for i in range(0, len(t), 80))
                self.row(t) if "llist-to-screen" in self.alt else self.lprint(t + "\r\n")
            return "llist-goes-on" not in self.alt
        if word == "PRINT":
            self.row(arg.strip('"') if arg[0] == '"' else str(self.vars.get(arg, 0)) if arg.isalpha() else arg)
        elif word == "LPRINT":
            self.lprint(arg.rstrip(";").strip('"') + ("" if arg.endswith(";") else "\r\n"))
        elif word == "RUN":
            self.vars = {}
            self.run(0)
        elif word == "CONT":
            self.run(self.cont)
        elif word == "STOP":
            self.cont = at
            raise Stop(f"Break in {at}")
        elif "=" in s:
            name, _, v = s.partition("=")
            self.vars[name] = v
        elif word != "REM":
            raise K.Err(2)
        return False

    def run(self, after):
        """the program's lines behind line `after` (its first line may be 0: not in these cases)"""
        for n in sorted(self.prog):
            if n > after and any(self.statement(s, n) for s in self.prog[n].split(":")):
                return

    def start_auto(self, arg):
        parts = arg.split(",")
        if arg == ".":
            parts = [str(self.dot)]
        if len(parts) > 2 or any(p and not p.isdigit() for p in parts) or int(parts[0] or 0) > LAST:
            raise K.Err(2)
        if not arg:
            first, step = 10, 10
        elif len(parts) == 1:
            first, step = int(parts[0]), self.step if "step-kept" in self.alt and self.step else 10
        else:
            first = int(parts[0] or ("10" if "comma-start-10" in self.alt else "0"))
            step = int(parts[1]) if parts[1] else 10 if "comma-step-10" in self.alt else self.step
        if step == 0 and "step-0-ok" not in self.alt:
            raise K.Err(5)
        self.auto, self.step = first, step

    def next(self):
        self.auto += self.step
        if self.auto > LAST and "no-end" not in self.alt:
            self.auto = None

    # the keyboard
    def direct(self, line):
        """a line typed at the prompt; Ok behind it, but not when AUTO or a program line follows from it"""
        if re.match(r"\d", line):
            n, _, text = line.partition(" ")
            self.store(int(n), text)
            return
        try:
            for s in line.split(":"):
                if self.statement(s):
                    break
        except K.Err as e:
            self.row(K.MSG[e.args[0]])
            self.auto = None
        except Stop as e:
            self.row(str(e))
        if self.auto is None:
            self.row("Ok")

    def typed(self, line):
        if line == kauto.UNPLUG:
            self.printer = False
        elif not self.printer and line == "LLIST":
            self.row(line)                                              # it waits
        elif not self.printer and line == kauto.STOP:
            self.row("Ok" if "llist-stop-silent" in self.alt else K.MSG[19])
            self.scr += [] if "llist-stop-silent" in self.alt else ["Ok"]
        elif line == "CLS":
            self.scr = ["Ok"]
        elif line == kauto.UP2:                                         # the cases have line 10 there; what follows is wiped by a CLS
            self.auto = self.auto if "number-fixed" in self.alt else 10
            self.next()
        elif self.auto is None:
            self.row(line)
            self.direct(line)
        elif line in (kauto.C, kauto.STOP):
            self.row(self.prompt())
            self.auto = None
            if "break-ok" in self.alt:
                self.row("Ok")
        elif line.startswith("~"):                                      # the number rubbed out, another line typed
            text = line.strip("~\b\r")
            self.row(text)
            if re.match(r"\d", text):
                self.direct(text)
                self.auto = self.auto if "number-fixed" in self.alt else int(text.split()[0])
                self.next()
            else:
                self.auto = None
                self.direct(text)
        elif not line:
            self.row(self.prompt())
            if "empty-deletes" in self.alt:
                self.prog.pop(self.auto, None)
            self.next()
        else:
            self.row(self.prompt() + line)
            try:
                self.store(self.auto, line)
                self.next()
            except K.Err as e:
                self.row(K.MSG[e.args[0]])
                self.row("Ok")
                if "error-ends-auto" in self.alt:
                    self.auto = None


def run(lines, alt=frozenset()):
    m = Model(alt)
    for x in lines:
        m.typed(x)
    if m.auto is not None:
        m.row(m.prompt())
    return m.scr, m.paper


def ok(c, alt=frozenset()):
    try:
        return (list(c.scr), c.paper) == run(c.lines, alt)
    except (K.Err, Stop, TypeError, KeyError, ValueError):
        return False


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kauto.load().items()}


by = K.by


def rules(kw):
    if kw == "AUTO":
        return [
            Rule("R-AUTO-NUMBERS", "1. The numbers", "AUTO alone starts at 10 and counts in tens; AUTO n starts at n, in tens whatever the last step was; "
                 "AUTO n,step counts in that step; with a comma an absent start is 0, and `.` is the last line LIST showed.",
                 by("AUTO alone", "a start", "a start and a step", "a step alone", "no comma, after a step of 5", "AUTO . after a LIST"), ok),
            Rule("R-AUTO-LASTSTEP", "1. The numbers", "A comma without a step takes the last AUTO's step; before any AUTO that is 0, which is refused (error 5).",
                 by("a comma without a step, the first time", "a comma without a step, after a step of 5"), ok),
            Rule("R-AUTO-STAR", "2. The prompt", "The number is followed by a space, or by `*` when that line exists; a line typed there replaces it, and Return "
                 "alone leaves it as it is and goes on to the next number.", by("a line that exists", "Return on an empty line"), ok),
            Rule("R-AUTO-RETYPED", "2. The prompt", "The number is part of the line on the screen: with another number typed over it AUTO goes on from there, also after "
                 "Return on a program line higher up; a command typed over it runs and ends AUTO.",
                 by("another number typed over it", "a command typed over it", "Return on a line higher up"), ok),
            Rule("R-AUTO-ERROR", "2. The prompt", "A line that cannot be stored gives its error and `Ok`, and AUTO asks for the same number again.",
                 by("a line that cannot be stored"), ok),
            Rule("R-AUTO-END", "3. The end", "CTRL+STOP and CTRL+C end AUTO without `Ok`; so does a next number past 65529.",
                 by("CTRL+STOP", "past the last line number"), ok),
            Rule("R-AUTO-LINE", "3. The end", "Nothing behind AUTO on its line runs, and a program that comes to it stops there.",
                 by("AUTO ends the line", "AUTO inside a program"), ok),
            Rule("R-AUTO-VARS", "3. The end", "AUTO itself keeps the variables; the first line stored clears them, as any program line does.",
                 by("the variables, nothing stored", "the variables, a line stored"), ok),
            Rule("R-AUTO-ERRORS", "4. Errors", "A step of 0 is error 5; a start past 65529 or a third number is error 2.",
                 by("a step of 0", "a start past 65529", "a third number"), ok),
        ]
    return [
        Rule("R-LLIST-RANGE", "1. Which lines", "As LIST: n, n-m (neither end has to exist), n-, -m or everything; a reversed range, a missing line or no program "
             "prints nothing, without an error. The last line printed is `.` for the next LIST.",
             by("LLIST alone", "one line", "a range whose ends do not exist", "a range open at the top", "a range open at the bottom", "a reversed range",
                "a line that is not there", "LLIST with no program", "LIST . after an LLIST"), ok),
        Rule("R-LLIST-PAPER", "2. On paper", "Each line is its number, a space, the text as LIST spells it, CR and LF; a long line is not broken. With the printer in "
             "the middle of a line, a CR and LF come first. Nothing is shown on the screen, where the next PRINT goes again.",
             by("a line wider than the screen and than 80", "numbers and words in the machine's spelling", "the printer in the middle of a line",
                "a PRINT after it"), ok),
        Rule("R-LLIST-LINE", "3. The end", "Nothing behind LLIST on its line runs, and a program that comes to it stops; the variables and CONT stay.",
             by("LLIST ends the line", "LLIST inside a program stops it", "LLIST keeps the variables and CONT"), ok),
        Rule("R-LLIST-WAIT", "3. The end", "Without a printer LLIST waits; CTRL+STOP ends the wait with `Device I/O error`.",
             by("no printer, then CTRL+STOP"), ok),
        Rule("R-LLIST-ERRORS", "4. Errors", "A comma is not a separator: LLIST 10,30 is error 2.", by("a comma"), ok),
    ]
