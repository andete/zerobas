#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of ON and ON INTERVAL (docs/spec-method.md §3a), with the model that says what each of kon.py's cases must show: kwrd_model's small BASIC with subroutines, a clock that
goes on one frame each time a program looks at TIME, and the timer's trap. A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kon  # noqa: E402
import kwrd_model  # noqa: E402
from kmem_model import FCALL, MISSING, OVERFLOW, SYNTAX, Err, by  # noqa: E402
from kprg_model import Ready  # noqa: E402
from kwrd_model import Jump  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kon.OUTPUTS for k in kon.CASES}
OUTPUTS_DESC = "what the screen shows after each command"
NO_LINE = 8
kwrd_model.kdir_model.SAYS[NO_LINE] = "Undefined line number"
TOKEN = re.compile(r"ONERRORGOTO|&H[0-9A-F]+|INTERVAL|INT|GOSUB|GOTO|SPRITE|STRIG|ERROR|STOP|OFF|CLEAR|AND|RETURN|ON|" + kwrd_model.TOKEN.pattern)
AT_THE_PROMPT = 50                      # so many frames, at least, between two typed commands


class Model(kwrd_model.Model):
    TOKEN = TOKEN

    def __init__(self, c, alt):
        super().__init__(c, alt)
        self.stopped, self.stack = None, []
        self.off()

    def off(self):
        self.period, self.left, self.target, self.state, self.waiting = 0, 0, None, "off", False

    def forget(self):
        super().forget()
        self.off()
        self.stack, self.handler, self.error = [], None, None

    # the timer
    def tick(self, n=1):
        for _ in range(n):
            self.time += 1
            if self.period:
                self.left -= 1
                if not self.left:
                    self.left = self.period
                    if self.state != "off" or "off-remembers" in self.alt:
                        self.waiting = self.waiting + 1 if "counts-them-all" in self.alt else True

    def trap(self):
        """does the trap come now?"""
        if self.waiting and self.state == "on" and self.target and (not self.error or "in-the-error-too" in self.alt):
            self.waiting = max(0, self.waiting - 1) if "counts-them-all" in self.alt else False
            if "never-stops" not in self.alt:
                self.state = "held"
            return True
        return False

    # the program
    def do(self, text):
        self.tick(AT_THE_PROMPT if not self.running else 0)
        super().do(re.sub("INT (?=ERVAL)", "INT?", text.upper() if '"' not in text else text))

    running = False

    def go(self):
        while self.t:
            self.go_one()
            if self.running and self.trap():
                self.stack.append((self.at, self.t, True))
                raise Jump(self.target, None)

    def program(self, start, rest=None):
        order, i = sorted(self.lines), 0
        self.running = True
        try:
            while start is not None or i < len(order):
                if start is not None:
                    i, start = order.index(start), None
                self.at = order[i]
                try:
                    if rest is None:
                        self.do(self.lines[self.at])
                    else:
                        self.t = rest
                        self.go()
                    i, rest = i + 1, None
                    continue
                except Jump as j:
                    start, rest = j.args
                except Err as e:
                    if not self.handler or self.error:
                        self.fresh()
                        self.screen += kwrd_model.kdir_model.SAYS[e.args[0]] + f" in {self.at}"
                        raise Ready
                    while self.t and self.t[0] != ":":
                        self.t.pop(0)
                    self.error, start, rest = (e.args[0], self.at, self.t[1:]), self.handler, None
                if self.trap():
                    self.stack.append((start, rest, True))
                    start, rest = self.target, None
            raise Ready
        finally:
            self.running = False

    def s_run(self):
        start = int(self.take()) if not self.end() else None
        if "run-keeps-it" not in self.alt:
            self.forget()
        self.numbers = {}
        self.program(start)

    def s_goto(self):
        n = self.line_number()
        if self.running:
            raise Jump(n, None)
        self.program(n)

    def s_cont(self):
        self.program(*self.stopped)

    def s_stop(self):
        self.stopped = (self.at, self.t[1:])
        self.fresh()
        self.screen += f"Break in {self.at}"
        raise Ready

    def s_clear(self):
        self.forget()

    def s_error(self):
        raise Err(int(self.value()))

    def s_resume(self):
        at, rest, self.error = self.error[1], self.error[2], None
        raise Jump(at, rest)

    def s_return(self):
        at, rest, trap = self.stack.pop()
        if trap and self.state != "off" and "stop-stays" not in self.alt or self.state == "held":
            self.state = "on"
        if not self.end():
            at, rest = self.line_number(), None
        raise Jump(at, rest)

    def s_next(self):
        self.numbers["frames"] = self.numbers.get("frames", 0) + 1
        self.tick(self.numbers["frames"] % 20 == 0)
        super().s_next()

    def line_number(self):
        x = self.take()
        if not x.isdigit():
            raise Err(SYNTAX)
        if int(x) not in self.lines:
            raise Err(NO_LINE)
        return int(x)

    # ON
    def s_on(self):
        if self.end():
            raise Err(SYNTAX if "missing-is-syntax" in self.alt else MISSING)
        if self.next() in ("KEY", "STOP", "SPRITE", "STRIG", "ERROR"):
            raise Err(SYNTAX)                               # no case has one of these in full
        if self.next() == "INTERVAL":
            return self.interval()
        n = self.byte(self.value())
        if self.next() not in ("GOTO", "GOSUB"):
            raise Err(SYNTAX)
        self.take()
        if n:
            raise Jump(self.line_number(), None)
        self.t = []

    def interval(self):
        self.take()
        self.take("=")
        n = self.address(self.value())
        if not n:
            raise Err(FCALL)
        self.take("GOSUB")
        self.target = None if self.end() else self.line_number()
        if not self.target and "no-line-is-off" in self.alt:
            self.state = "off"
        self.period = n
        if "count-goes-on" not in self.alt or not self.left:
            self.left = 1 if "at-once" in self.alt else n

    def address(self, x):
        x = self.number(x)
        if "signed" in self.alt and x > 32767:
            raise Err(OVERFLOW)
        return super().address(round(x) if "rounded" in self.alt else x)

    def s_interval(self):
        x = self.next()
        if x not in ("ON", "OFF", "STOP"):
            raise Err(SYNTAX)
        self.take()
        if x == "ON":
            self.state = "on"
        elif x == "OFF":
            self.state, self.waiting = "off", False
        elif self.state != "off" or "stop-alone" in self.alt:
            self.state = "stop"

    def value(self):
        x = super().value()
        while self.next() == "AND":
            self.take()
            x = int(x) & int(super().value())
        return x

    def factor(self):
        if self.next() == "TIME":
            self.take()
            self.tick()
            return self.time
        if self.next()[:2] == "&H":
            return int(self.take()[2:], 16)
        if self.next() in ("GOTO", "GOSUB", "ON"):
            raise Err(SYNTAX)
        return super().factor()


Model.STATEMENTS = {**kwrd_model.Model.STATEMENTS, "ON": Model.s_on, "INTERVAL": Model.s_interval, "RUN": Model.s_run, "GOTO": Model.s_goto, "CONT": Model.s_cont, "STOP": Model.s_stop, "CLEAR": Model.s_clear, "ERROR": Model.s_error,
                    "RETURN": Model.s_return, "RESUMENEXT": Model.s_resume, "NEXT": Model.s_next}


def run(c, alt=frozenset()):
    m = Model(c, alt)
    m.run()
    return m.shown


def ok(c, alt=frozenset()):
    return run(c, alt) == c.shown


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kon.load().items()}


TEXT = {"ON": {
    "forms": ("Errors", "ON with nothing behind it and INTERVAL= with nothing behind it are error 24 (Missing operand). Other wrong forms, and INTERVAL without ON, OFF or STOP, are error 2 (Syntax error). A blank inside INTERVAL is one too."),
    "number": ("ON INTERVAL", "The period is a number as PEEK's address, so 2.7 is 2, but 65535.5 is 65536, which is 0. -32768 to 65535 will do, and a negative one counts as 65536 more. 0 is error 5 (Illegal function call), others are error 6 (Overflow), and a string is error 13 (Type mismatch). After an error the trap is as it was."),
    "period": ("ON INTERVAL", "ON INTERVAL=n GOSUB calls the line every n frames, the first time n frames after the statement. A frame is a step of TIME."),
    "line": ("ON INTERVAL", "The line must be there, otherwise it is error 8 (Undefined line number); the trap then keeps its old line, but has the new period. Without a line nothing is called, but the timer runs, and one call waits until there is a line again. A second ON INTERVAL takes the place of the first."),
    "switch": ("INTERVAL ON, OFF and STOP", "Nothing is called before INTERVAL ON, which may come before ON INTERVAL. After INTERVAL OFF the calls are lost. After INTERVAL STOP one call waits, however many were due, and comes one statement after the next INTERVAL ON. INTERVAL STOP while the calls are off does nothing, and a second INTERVAL STOP changes nothing. The timer runs on through all of these; only ON INTERVAL starts it again."),
    "runs": ("The subroutine", "It is called between two statements. While it runs, one call waits, which comes right after its RETURN. INTERVAL ON in it lets the next call in at once, INTERVAL OFF ends the calls, and INTERVAL STOP lasts only until the RETURN. RETURN with a line number does the same as one without. In a subroutine of ON ERROR no call comes before the RESUME."),
    "ends": ("The subroutine", "At the prompt nothing is called, but after END or STOP the timer runs on: one call waits, and comes when GOTO or CONT starts the program again. RUN and CLEAR end the trap."),
}}


def rules(kw):
    heads = ["ON INTERVAL", "INTERVAL ON, OFF and STOP", "The subroutine", "Errors"]
    laws = sorted(TEXT[kw].items(), key=lambda x: heads.index(x[1][0]))
    return [Rule(f"R-{kw}-{law.upper()}", f"{1 + heads.index(head)}. {head}", text, by(law), ok) for law, (head, text) in laws]
