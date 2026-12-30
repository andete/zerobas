#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of PLAY (docs/spec-method.md §3a), with the model that says what each of kply.py's cases must give: the error, V, and every byte that PLAY puts in the queues of the
three voices. How the string is read is DRAW's (kshp_model.py). A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kmem_model  # noqa: E402
import kply  # noqa: E402
import kshp_model  # noqa: E402
from kmem_model import FCALL, MISMATCH, MISSING, SYNTAX, Err  # noqa: E402
from kshp_model import MEMORY  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kply.OUTPUTS for k in kply.CASES}
OUTPUTS_DESC = "each case's error, V (9 before), and the bytes that PLAY added to the queues of the three voices"
TOKEN = re.compile(r"\s*(PLAY|BEEP|SOUND|TIME|FOR|NEXT|CHR\$|" + kshp_model.TOKEN.pattern[4:])
NOTES = {"C": 1, "D": 3, "E": 5, "F": 6, "G": 8, "A": 10, "B": 12}
RANGE = {"T": (32, 255), "V": (0, 15), "S": (0, 15), "O": (1, 8), "L": (1, 64), "M": (1, 65535)}
FRESH = {"T": 120, "O": 4, "L": 4, "M": 255}
END = b"\xff"


class Voice:
    def __init__(self):
        self.set, self.loud, self.period = dict(FRESH), 8, False      # `loud`: V, or 16 and S; `period`: M goes with the next note
        self.active, self.queue = False, b""


class Model(kshp_model.Model):
    def __init__(self, c, alt):
        super().__init__(c, alt)
        self.t = TOKEN.findall(c.text)
        self.vars, self.v = {}, 9
        self.voices, self.sent = [Voice() for _ in range(3)], [b"", b"", b""]

    # one note
    def ticks(self, n):
        """how long a note of length n lasts, with the dots behind it"""
        if not 0 <= n <= 64:
            raise Err(FCALL)
        whole = 12000 / (self.voice.set["T"] * (n or self.voice.set["L"]))
        return self.dotted(round(whole) if "rounds-the-length" in self.alt else int(whole))

    def dotted(self, ticks):
        more = ticks
        while (c := self.letter()) == ".":
            ticks, more = ticks + more // 2 + (0 if "cuts-the-dots" in self.alt else more % 2), more // 2
        self.text = c + self.text
        return ticks if "no-shortest" in self.alt else max(5, ticks)

    def packet(self, ticks, tone):
        v, body = self.voice, b""
        if tone:
            body = bytes([0x80 + v.loud + 0x40 * v.period]) + (v.set["M"].to_bytes(2, "big") if v.period else b"") + tone.to_bytes(2, "big")
            v.period = "always-the-period" in self.alt
        else:
            body = b"\x80"
        self.sent[self.voices.index(v)] += (ticks + (len(body) << 13)).to_bytes(2, "big") + body

    def note(self, n, octave):
        """the note n of an octave, 1 to 12, and what may stand behind it"""
        c = self.letter()
        if c in ("#", "+", "-") and c:
            n += -1 if c == "-" else 1
            c = self.letter()
        if n in (0, 13) and "leaves-the-octave" in self.alt:
            octave = max(1, octave + (1 if n else -1))
        n = (n - 1) % 12
        length = 0
        if c.isdigit():
            length = self.amount(c)
        elif c != ";":
            self.text = c + self.text
        ticks = self.ticks(length)
        lowest = {0: 3421, 1: 3228}.get(n) or round(3579545 / 32 / (440 * 2 ** ((n - 45) / 12)))      # the sound chip's number for it in octave 1; C and C# lie at a half
        self.packet(ticks, (lowest + (2 ** (octave - 1) >> 1)) >> octave - 1)

    def variable(self):
        x = super().variable()
        return round(x) if "rounds-variables" in self.alt and not isinstance(x, str) else x

    def command(self, c):
        v = self.voice
        if c in NOTES:
            self.note(NOTES[c], v.set["O"])
        elif c == "N":
            n = self.given(-1)
            if not 0 <= n <= 96:
                raise Err(FCALL)
            if n:
                self.note((n - ("from-C" in self.alt)) % 12 + 1, (n - ("from-C" in self.alt)) // 12 + 1)
            else:
                self.packet(self.dotted(0), 0)
        elif c == "R":
            n = self.given(4 if "rest-takes-L" not in self.alt else v.set["L"])
            if not n:
                raise Err(FCALL)
            self.packet(self.ticks(n), 0)
        elif c in RANGE:
            low, high = RANGE[c]
            n = self.given(None)
            if n is None:
                n = {**FRESH, "V": 8, "S": 1}[c] if "bare-keeps" not in self.alt else v.set.get(c, 8)
            n = n % 65536 if c == "M" else n % 256 if "whole-byte" in self.alt else n
            if not low <= n <= high:
                raise Err(FCALL)
            if c in "VS":
                v.loud = n + 16 * (c == "S")
            else:
                v.period = v.period or c == "M" and n != v.set["M"]
                v.set[c] = n
        elif c == "X":
            x = self.variable()
            if not isinstance(x, str):
                raise Err(MISMATCH)
            self.outer.append((self.text, dict(v.set)))
            self.text = x
            if len(self.outer) > 200:
                raise Err(MEMORY)
        elif c in "<>" and "octave-signs" in self.alt:
            v.set["O"] += 1 if c == ">" else -1
        else:
            raise Err(FCALL)

    # the statement
    def play(self):
        if self.end():
            raise Err(MISSING)
        strings = []
        while True:
            x = self.value()
            if not isinstance(x, str):
                raise Err(MISMATCH)
            strings.append(x)
            if "one-by-one" in self.alt:
                self.music(len(strings) - 1, x)
            if self.end():
                break
            if len(strings) == 3 and "four-voices" not in self.alt:
                raise Err(SYNTAX)
            self.take(",")
            if self.end():
                raise Err(MISSING)
        for v in self.voices:
            v.active = True
        for i in range(len(strings), 3):
            self.sent[i] += END
        for i, x in enumerate(strings[:3]):
            if "one-by-one" not in self.alt:
                self.music(i, x)

    def music(self, i, text):
        self.voice, self.outer, self.text = self.voices[0 if "one-setting" in self.alt else i], [], text
        if "fresh-each-time" in self.alt:
            self.voices[i] = self.voice = Voice()
        while True:
            c = self.letter()
            if c:
                self.command(c)
            elif self.outer:
                self.text, was = self.outer.pop()
                if "string-has-its-own" in self.alt:
                    self.voice.set = was
            else:
                break
        self.sent[i] += END

    def value(self):
        x = super().value()
        if self.next() == "=" and isinstance(x, str):
            raise Err(MISMATCH)                                 # no case compares two strings
        return x

    def factor(self):
        if self.next() == "CHR$":
            self.take()
            return chr(int(self.factor()))
        if self.next() == "PLAY":
            self.take()
            self.take("(")
            n = self.byte(self.value())
            self.take(")")
            if n > 3:
                raise Err(FCALL)
            on = [v.active for v in self.voices]
            return -(any(on) if not n or "any-of-them" in self.alt else on[n - 1])
        return super().factor()

    def statement(self):
        word = self.next()
        if word == "PLAY":
            self.take()
            self.play()
        elif word == "BEEP":
            self.take()
            if "beep-changes-nothing" not in self.alt:
                self.voices, self.sent = [Voice() for _ in range(3)], [b"", b"", b""]
        elif word in ("SOUND", "TIME", "FOR", "I", "NEXT"):
            what = []
            while not self.end():
                what.append(self.take())
            if what[-1] == "99":                                # the loop that waits longer than a tick
                self.wait()
        else:
            super().statement()

    def wait(self):
        """more than a tick: a voice that has nothing to play is ready"""
        for v, sent in zip(self.voices, self.sent):
            v.active = v.active and len(sent.strip(END)) > 0 and int.from_bytes(sent[:2], "big") % 8192 > 5


def run(c, alt=frozenset()):
    m, e = Model(c, alt), 0
    try:
        m.run()
    except Err as x:
        e = x.args[0]
    return e, m.v, [q.hex().upper() for q in m.sent]


def ok(c, alt=frozenset()):
    return run(c, alt) == (c.err, c.value, c.queues)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kply.load().items()}


by = kmem_model.by
TEXT = {"PLAY": {
    "note": ("Notes", "A letter A to G is a note of the octave, a # or + behind it makes it a semitone higher and a - lower. It stays in its octave: C- is the B at the top, B# the C at the bottom. A second sign is an error. Small letters are the same as capitals. The queue gets the period of the sound chip, 3579545 / 32 / frequency with A at 440 Hz in octave 4, as a whole number: 3421, 3228, 3047, 2876, 2715, 2562, 2419, 2283, 2155, 2034, 1920 and 1812 for C to B in octave 1. One octave higher it is a half of that, two a quarter, and so on, rounded once."),
    "number": ("Notes", "N1 to N96 are the notes from C# in octave 1 up to C at the top; the octave of O does not matter. N0 is a rest of 5 ticks. What stands behind a ; is a length as behind a letter."),
    "length": ("Lengths", "The number behind a note is its length, 1 to 64, the part of a whole note; without one, or with 0, it is L's. A note takes 12000 / (T x length) ticks of 1/50 second, cut to a whole number. A dot adds half of the note, each further one half of that half. Half a tick is added as a whole one, but not passed on: 25 ticks are 38, 44 and 47 with one, two and three dots. The shortest note takes 5 ticks."),
    "rest": ("Lengths", "R is a rest, with a length as behind a note, but without one it is a quarter, whatever L says. R0, R. and R; are error 5 (Illegal function call)."),
    "tempo": ("Settings", "T is the number of quarter notes a minute, 32 to 255."),
    "volume": ("Settings", "V is the volume, 0 to 15. S, 0 to 15, takes the shape of an envelope in its place, until the next V. M is the envelope's period, 1 to 65535; it goes to the sound chip with the next note, and only when it has changed."),
    "octave": ("Settings", "O is the octave, 1 to 8."),
    "bare": ("Settings", "A letter without a number sets what BEEP sets: T120, O4, L4, V8, S1 and M255. A ; alone behind it stands for 0, so L;, O; and R; are error 5."),
    "keeps": ("Settings", "The settings of each voice stay from one PLAY to the next, until BEEP. What a string has set before an error stays too."),
    "variable": ("Variables", "=name; stands for a number behind T, O, L, V, S, M, N and R, not behind a note. The name may be an element of an array; without a DIM the array is made with the elements 0 to 10. A negative value counts as 65536 more, which only M takes. The value is cut to a whole number; outside -32768 to 32767 it is error 6 (Overflow), and a string is error 13 (Type mismatch)."),
    "substring": ("Variables", "Xname; plays the string in that variable and goes on behind the ;. What it sets stays set. A string that plays itself ends in error 7 (Out of memory)."),
    "voices": ("The statement", "The three strings are the voices A, B and C, each with settings of its own. A voice whose string is empty or left out plays nothing. A fourth string is an error."),
    "function": ("PLAY(n)", "PLAY(1), PLAY(2) and PLAY(3) are -1 when that voice plays, otherwise 0, and PLAY(0) is -1 when one of them does. The number is cut to a whole one. A rest counts as playing. Right behind a PLAY that starts the music all three are -1, up to the next tick, also a voice without a string. Another number is error 5 (Illegal function call)."),
    "form": ("Errors", "Any other sign in a string is error 5 (Illegal function call): &, < and > too, a ; that is not right behind a note, a letter or a number, a tab. Blanks do not count. Nothing starts, but the notes before it stay in the queue and sound with the next PLAY."),
    "error": ("Errors", "The whole statement is checked before the first note, so an error here plays nothing. Nothing behind PLAY or behind the last comma is error 24 (Missing operand), a number error 13 (Type mismatch), other wrong forms error 2 (Syntax error)."),
}}


def rules(kw):
    heads = ["The statement", "Notes", "Lengths", "Settings", "Variables", "PLAY(n)", "Errors"]
    laws = sorted(TEXT[kw].items(), key=lambda x: heads.index(x[1][0]))
    return [Rule(f"R-{kw}-{law.upper()}", f"{1 + heads.index(head)}. {head}", text, by(law), ok) for law, (head, text) in laws]
