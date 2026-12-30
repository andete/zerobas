#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of CSAVE and CLOAD (docs/spec-method.md §3a), with the model that says what each of ktap.py's cases must give: what the screen shows, and the bytes on the tape with their
speed. A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kon_model  # noqa: E402
import ktap  # noqa: E402
from kmem_model import FCALL, MISMATCH, MISSING, SYNTAX, Err, by  # noqa: E402
from kprg_model import Ready  # noqa: E402
from kwrd_model import Jump  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: ktap.OUTPUTS for k in ktap.CASES}
OUTPUTS_DESC = "what the screen shows after each command, and the bytes on the tape with their speed in bits a second"
NO_CONT, VERIFY = 17, 20
kon_model.kwrd_model.kdir_model.SAYS.update({NO_CONT: "Can't CONTINUE", VERIFY: "Verify error"})
TOKEN = re.compile(r"CSAVE|CLOAD|SCREEN|" + kon_model.TOKEN.pattern)
CODES = {"PRINT": 0x91, "REM": 0x8F, "END": 0x81, "CSAVE": 0x9A, "GOSUB": 0x8D, "RETURN": 0x8E}
FILES = {"ONE": ["10 PRINT 1"], "TWO": ["10 PRINT 22"], "SIXSIX": ["10 A=6", "20 PRINT A:END", "30 REM last"], "two": ["10 PRINT 3"]}           # ktap's tape: only what CSAVE wrote counts


def coded(text):
    """the simple lines of the cases as they stand in memory"""
    out, rem, jump = b"", False, False
    for x in re.findall(r'"[^"]*"|' + "|".join(CODES) + r"|\d+|.", text):
        if x in CODES and not rem:
            out += bytes([CODES[x]])
            rem, jump = x == "REM", x == "GOSUB"
        elif x.isdigit() and not rem:
            out += b"\x0e" + int(x).to_bytes(2, "little") if jump else bytes([0x11 + int(x)])
        else:
            out += x.encode()
    return out


class Model(kon_model.Model):
    TOKEN = TOKEN

    def __init__(self, c, alt):
        super().__init__(c, alt)
        self.speed, self.data, self.at_file = 1, "", 0

    def run(self):
        parts, all_lines = [[]], self.typed
        for x in all_lines:
            if x == ktap.TAPE:
                parts.append([])
            else:
                parts[-1].append(x)
        for part in parts:
            self.typed, self.data, self.at_file = part, "", 0
            super().run()

    def do(self, text):
        super().do(text + '"' * (text.count('"') % 2))

    def listing(self):
        return [x if "REM" not in x else x.replace("LAST", "last") for x in super().listing()]

    def s_gosub(self):
        n = self.line_number()
        self.stack.append((self.at, self.t[1:], False))
        raise Jump(n, None)

    def s_cont(self):
        if not self.stopped:
            raise Err(NO_CONT)
        super().s_cont()

    def s_screen(self):
        self.speed = [int(x) for x in self.t if x != ","][0]
        self.t = []

    def name(self):
        x = self.value()
        if not isinstance(x, str):
            raise Err(MISMATCH)
        if not x and "no-name-is-fine" not in self.alt:
            raise Err(FCALL)
        return (x.upper() if "capitals" in self.alt else x)[:8 if "eight" in self.alt else 6].ljust(6)

    def s_csave(self):
        if self.end():
            raise Err(MISSING)
        name, was = self.name(), self.speed
        if not self.end():
            self.take(",")
            speed = self.value()
            speed = self.byte(round(speed) if "rounded" in self.alt and not isinstance(speed, str) else speed)
            if speed not in (1, 2):
                raise Err(FCALL)
            self.speed = speed
            if not self.end() and "checks-first" in self.alt:
                raise Err(SYNTAX)
        image = b""
        for n, text in sorted(self.lines.items()):
            body = coded(text)
            image += (0x8001 + len(image) + 5 + len(body)).to_bytes(2, "little") + n.to_bytes(2, "little") + body + b"\0"
        self.data = f"{(bytes([0xD3] * 10) + name.encode() + image + bytes(2 if 'no-zeros' in self.alt else 9)).hex()} at {1200 * self.speed}"
        if "does-not-stay" in self.alt:
            self.speed = was
        if "ends-the-line" in self.alt:
            raise Ready

    def s_cload(self):
        compare = self.next() in ("?", "PRINT")
        if compare:
            self.take()
        name = None if self.end() else self.name()
        if "reads-the-rest" in self.alt and not self.end():
            raise Err(SYNTAX)
        while True:
            title, lines = list(FILES.items())[self.at_file]
            self.at_file += 1
            hit = name in (None, title.ljust(6)) or "any-name" in self.alt
            if not self.running or "always-says-it" in self.alt:
                self.fresh()
                self.screen += ("Found:" if hit else "Skip :") + title + "\n"
            if hit:
                break
        if compare and "loads-it" not in self.alt:
            if self.listing() != lines:
                raise Err(VERIFY)
        else:
            self.lines, self.stopped = {}, None
            for x in lines:
                self.line(x)
        if "keeps-variables" not in self.alt:
            self.forget()
            self.numbers, self.strings = {}, {}
        if "goes-on" not in self.alt or self.running:
            raise Ready
        self.t = self.t if self.next() == ":" else []


Model.STATEMENTS = {**kon_model.Model.STATEMENTS, "GOSUB": Model.s_gosub, "CONT": Model.s_cont, "SCREEN": Model.s_screen, "CSAVE": Model.s_csave, "CLOAD": Model.s_cload, "REM": lambda self: self.t.clear()}


def run(c, alt=frozenset()):
    m = Model(c, alt)
    m.run()
    return m.shown, m.data


def ok(c, alt=frozenset()):
    return run(c, alt) == (c.shown, c.tape)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in ktap.load().items()}


TEXT = {
    "CSAVE": {
        "bytes": ("What it does", "The tape gets a header, ten bytes &HD3 and the name, and then the program as it stands in memory, with the addresses of its lines, and seven zeros. A program without lines is saved as well. The variables stay, and the statements behind CSAVE run."),
        "name": ("What it does", "The first six characters of the name count, as typed; a shorter name gets blanks. Every character is fine, and a name of a device means nothing here. An empty name is error 5 (Illegal function call)."),
        "speed": ("What it does", "The speed is 1 (1200 bits a second) or 2 (2400), cut to a whole number. It stays for the next CSAVE, and SCREEN ,,,n sets it too. Other numbers are error 5 (Illegal function call), above 32767 error 6 (Overflow)."),
        "form": ("Errors", "Nothing behind the word or behind the comma is error 24 (Missing operand), a name that is a number error 13 (Type mismatch), other wrong forms error 2 (Syntax error). What stands behind the speed is only seen when the program is on the tape."),
    },
    "CLOAD": {
        "find": ("What it does", "CLOAD takes the next program that CSAVE wrote, or the next one of that name. Six characters count, and small letters are not capitals. Other kinds of files are passed over without a word."),
        "load": ("What it does", "The program takes the place of the one in memory, the variables are cleared, and what stands behind CLOAD does not run. A line shows Skip : and the name for each program it passes and Found: for the one it takes, but not when a program runs."),
        "compare": ("What it does", "CLOAD? compares the program on the tape with the one in memory. When they are the same it clears the variables and ends as CLOAD does, otherwise it is error 20 (Verify error), and the variables stay."),
        "form": ("Errors", "An empty name is error 5 (Illegal function call), a number error 13 (Type mismatch). Other wrong forms are error 2 (Syntax error), and an open bracket error 24 (Missing operand). What stands behind the name is not looked at."),
    },
}


def rules(kw):
    heads = sorted(dict.fromkeys(head for head, _ in TEXT[kw].values()), reverse=True)
    laws = sorted(TEXT[kw].items(), key=lambda x: heads.index(x[1][0]))
    return [Rule(f"R-{kw}-{law.upper()}", f"{1 + heads.index(head)}. {head}", text, by(law), ok) for law, (head, text) in laws]
