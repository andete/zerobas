#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of VDP, SOUND, BEEP, STICK, STRIG, PAD, PDL and MOTOR (docs/spec-method.md §3a), with the model that says what each of kdev.py's cases must give: the error, V and
the cells or registers. A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kdev  # noqa: E402
import kmem_model  # noqa: E402
from kmem_model import FCALL, MISMATCH, MISSING, SYNTAX, Err  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: ["err", "value"] + ["cells"] * (k in kdev.LOOK) for k in kdev.CASES}
OUTPUTS_DESC = {"err": "the error's number, 0: none", "value": "V, -1 before the case", "cells": "the copies of the VDP's registers, status and colours, the sound chip's registers 0-13, the states of the five STRIG traps, or the motor's bit"}
TOKEN = re.compile(r'\s*(&H[0-9A-F]+|\d+\.?\d*|\.\d+|"[^"]*"|CHR\$|PEEK|INP|SCREEN|COLOR|PRINT|GOSUB|SOUND|MOTOR|STICK|STRIG|PLAY|BEEP|STOP|TIME|READ|SWAP|NEXT|VDP|PAD|PDL|LET|FOR|OFF|AND|OR|ON|TO|[A-Z][%$]?|.)')
REGISTERS = {0: [0, 240, 0, 0, 1, 0, 0, 0], 1: [0, 224, 6, 128, 0, 54, 7, 0], 2: [2, 224, 6, 255, 3, 54, 7, 0], 3: [0, 232, 2, 0, 0, 54, 7, 0]}
WAYS = {(0, -1): 1, (1, -1): 2, (1, 0): 3, (1, 1): 4, (0, 1): 5, (-1, 1): 6, (-1, 0): 7, (-1, -1): 8, (0, 0): 0}
LINES = {"PADDLE": 1, "TABLET": 7, "ARKANOID": 1}             # what a joystick's reader makes of the device
SEMITONES = {"C": 0, "E": 4, "G": 7, "A": 9}


class Model(kmem_model.Model):
    def __init__(self, c, alt):
        m = re.match(r"\[(.*?)\] ", c.text)
        super().__init__("", alt)
        self.held = m[1].split() if m else []
        self.t = TOKEN.findall(c.text[m.end():] if m else c.text)
        self.colours, self.status, self.clock = [15, 4, 4], 128, 0
        self.vars = {"A$": "AB", "A%": 3}
        self.psg = [0] * 7 + [184] + [0] * 6
        self.voice, self.playing, self.waiting = [4, 8], False, []
        self.traps, self.motor, self.pen = [0] * 5, 16, [0, 0]
        self.screen(0)
        if "SPRITES" in self.held:
            self.screen(1)
            self.status = 160

    def screen(self, mode):
        self.mode, self.vdp = mode, REGISTERS[mode][:]
        self.paint()
        if "forgets-7" in self.alt:
            self.vdp[7] = 0

    def paint(self):
        front, back, border = self.colours
        self.vdp[7] = border if self.mode else front * 16 + back

    # the text
    def value(self):
        x = self.both()
        while self.next() == "OR":
            self.take()
            x = int(x) | int(self.both())
        return x

    def both(self):
        x = self.compare()
        while self.next() == "AND":
            self.take()
            x = int(x) & int(self.compare())
        return x

    def compare(self):
        x = super().value()
        while self.next() in ("=", ">"):
            x = -(x == super().value()) if self.take() == "=" else -(x > super().value())
        return x

    def argument(self):
        if "no-brackets" in self.alt and self.next() != "(":
            return self.int16(self.value())
        self.take("(")
        if self.next() == ")":
            raise Err(SYNTAX)
        x = self.int16(self.value())
        self.take(")")
        return x

    def limit(self, x, first, last):
        if not first <= x <= last:
            raise Err(FCALL)
        return x

    def factor(self):
        x = self.next()
        if x in FUNCTIONS:
            self.take()
            return getattr(self, "f_" + x.lower())()
        if x == "TIME":
            self.take()
            return self.clock
        if x == "CHR$":
            self.take()
            return chr(self.argument())
        if re.fullmatch(r"[A-Z][%$]?", x):
            self.take()
            return self.v if x == "V" else self.vars.get(x, 0)
        if x in self.WORDS:
            raise Err(SYNTAX)
        return super().factor()

    # the functions
    def f_vdp(self):
        n = self.limit(self.argument(), 0, 8)
        if n == 8 and "status-clears" in self.alt:
            x, self.status = self.status, 128
            return x
        return self.status if n == 8 else self.vdp[n]

    def f_stick(self):
        n = self.limit(self.argument(), 0, 2)
        if n:
            return self.plugged(3 - n if "ports-swapped" in self.alt else n, LINES, 0)
        x, y = [(a in self.held) - (b in self.held) for a, b in (("RIGHT", "LEFT"), ("DOWN", "UP"))]
        if "first-wins" in self.alt:
            x, y = x or ("RIGHT" in self.held), y or ("DOWN" in self.held)
        return WAYS[x, y]

    def plugged(self, port, table, default):
        return next((table[d[:-1]] for d in self.held if d[:-1] in table and d[-1] == str(port)), default)

    def f_strig(self):
        n = self.limit(self.argument(), 0, 4)
        if n and "low-is-button" in self.alt:
            return -(self.plugged((n - 1) % 2 + 1, LINES, 0) == 1)
        return -(("SPACE" in self.held) and (n == 0 or "space-is-all" in self.alt)) * (1 if "strig-is-1" not in self.alt else -1)

    def f_pad(self):
        n = self.limit(self.argument(), 0, 7)
        if n % 4 == 0:
            touched = self.plugged(n // 4 + 1, {"ARKANOID": 1, **({"PADDLE": 1} if "paddle-touches" in self.alt else {})}, int("free-touches" in self.alt))
            if touched:
                self.pen = [255, 255]
            return -touched
        if n % 4 == 3:
            return 0
        if "reads-itself" in self.alt:
            return self.plugged(n // 4 + 1, {"ARKANOID": 255}, 0)
        return self.pen[n % 4 - 1]

    def f_pdl(self):
        n = self.limit(self.argument(), 1, 12)
        port, which = (n + 1) % 2 + 1, (n + 1) // 2
        if "by-sixes" in self.alt:
            port, which = (n - 1) // 6 + 1, (n - 1) % 6 + 1
        return self.plugged(port, {"PADDLE": 128 if which == 1 else 255, "TABLET": 0 if which in (2, 3) else 255, "ARKANOID": 0 if which == 1 else 255}, 0 if "free-is-0" in self.alt else 255)

    def f_play(self):
        self.argument()
        return -self.playing

    def f_inp(self):
        self.argument()
        return self.motor

    def f_peek(self):
        self.argument()
        return self.status

    # the statements
    def end(self):
        return self.next() in ("", ":")

    def s_vdp(self):
        if "missing-is-register-0" not in self.alt and self.next() != "(":
            raise Err(SYNTAX)
        n = self.argument()
        if "value-first" not in self.alt:
            self.limit(n, 0, 7)
        self.take("=")
        x = self.byte(self.value())
        self.vdp[self.limit(n, 0, 7)] = x
        if n == 7 and "sets-colours" in self.alt:
            self.colours[:2] = divmod(x, 16)

    def s_sound(self):
        r = self.byte(self.value())
        if "value-first" not in self.alt:
            self.limit(r, 0, 13)
        self.take(",")
        x = self.byte(self.value())
        self.limit(r, 0, 13)
        if r == 7 and "whole-mixer" not in self.alt:
            x = x & 63 | self.psg[7] & 192
        self.psg[r - ("one-lower" in self.alt and r > 0)] = x
        if "sound-stops" in self.alt:
            self.playing = False

    def beep(self):
        self.psg[0:2] = [85, 0]
        self.clock += 3
        self.start()
        if "keeps-mixer" not in self.alt:
            self.psg[7] = 184
        self.psg[8:11] = [0, 0, 0]
        if "music-goes-on" not in self.alt:
            self.playing, self.voice = False, [4, 8]

    def s_beep(self):
        if "end-first" in self.alt and not self.end():
            raise Err(SYNTAX)
        self.beep()

    def s_print(self):
        if self.value() == "\a":
            self.beep()
        if self.next() == ";":
            self.take()

    def s_play(self):
        for i in range(3):
            for letter, n in re.findall(r"([A-Z])(\d*)", self.value()):
                if letter in "OV":
                    self.voice["OV".index(letter)] = int(n)
                elif letter in SEMITONES:
                    self.waiting.append((i, SEMITONES[letter] + 12 * self.voice[0], self.voice[1]))
            if self.next() != ",":
                break
            self.take()
        self.playing = bool(self.waiting)

    def start(self):
        """the interrupt plays the notes that wait"""
        for i, note, volume in self.waiting:
            period = round(3579545 / 32 / (440 * 2 ** ((note - 57) / 12)))
            self.psg[2 * i:2 * i + 2] = [period % 256, period // 256]
            self.psg[8 + i] = 128 + volume
        self.waiting = []

    def s_motor(self):
        if self.end():
            self.motor = 0 if "always-on" in self.alt else 16 - self.motor
        elif self.next() in ("ON", "OFF"):
            self.motor = 0 if self.take() == "ON" else 16
        else:
            self.motor = 16 - self.motor if "changes-anyway" in self.alt else self.motor
            raise Err(SYNTAX)

    def s_strig(self):
        n = self.limit(self.argument(), 0, 4)
        x = self.take() if self.t else ""
        if x not in ("ON", "OFF", "STOP"):
            raise Err(SYNTAX)
        self.traps[n] = 0 if x == "OFF" else self.traps[n] | 2 if x == "STOP" and "stop-alone" not in self.alt else 2 if x == "STOP" else 1

    def s_screen(self):
        self.screen(int(self.value()))

    def s_color(self):
        self.colours = [int(self.value()), self.comma() or int(self.value()), self.comma() or int(self.value())]
        self.paint()

    def s_gosub(self):
        self.value()
        self.clock += 10
        self.start()

    def s_for(self):
        if self.next() != "I":
            raise Err(SYNTAX)
        while self.take() != "NEXT":
            pass
        self.clock += 30 * (bool(self.vdp[1] & 32) or "copy-only" in self.alt)

    WORDS = ["VDP", "SOUND", "BEEP", "PRINT", "PLAY", "MOTOR", "STRIG", "SCREEN", "COLOR", "GOSUB", "FOR"]

    def run(self, text):
        while True:
            x, spaced = self.next(), re.search(r"STRIG \(1\)ON", text)
            if x in self.WORDS and not spaced:
                self.take()
                getattr(self, "s_" + x.lower())()
            elif re.fullmatch(r"[A-Z][%$]?", x):
                self.take()
                self.take("=")
                y = self.value()
                if isinstance(y, str) != (x[1:] == "$"):
                    raise Err(MISMATCH)
                if x == "V":
                    self.v = y
                self.vars[x] = y
            else:
                raise Err(SYNTAX)
            if not self.end():
                raise Err(SYNTAX)
            if not self.t:
                return
            self.take()


FUNCTIONS = ("VDP", "STICK", "STRIG", "PAD", "PDL", "PLAY", "INP", "PEEK")
kdev_seen = {"VDP": lambda m: [*m.vdp, m.status + 31, 241, *m.colours], "SOUND": lambda m: m.psg, "BEEP": lambda m: m.psg, "STRIG": lambda m: m.traps, "MOTOR": lambda m: [m.motor]}


def run(c, alt=frozenset()):
    m, e = Model(c, alt), 0
    try:
        m.run(c.text)
    except Err as x:
        e = x.args[0]
    return e, m.v, list(kdev_seen.get(c.kw, lambda m: [])(m))


def ok(c, alt=frozenset()):
    return run(c, alt) == (c.err, c.value, c.cells)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kdev.load().items()}


by = kmem_model.by


ARG = "The argument is cut to a whole number. {}, others are error 5; past -32768 to 32767 it is error 6. A string is error 13."
BRACKETS = "The brackets with one argument must be there, a blank may stand in front of them. Other forms, and the word as a statement, are error 2."
RULES = {
    "VDP": [
        ("READ", "1. Reading", "VDP(0) to VDP(7) give the system's copy of the register, RG0SAV and on: what BASIC, the BIOS or VDP(n)= wrote there last."),
        ("STATUS", "1. Reading", "VDP(8) gives STATFL, the status register as the interrupt found it; reading it changes nothing. It cannot be written: error 5, before the value is worked out."),
        ("WRITE", "2. Writing", "VDP(n)=x puts x in the copy of register n. The colours that COLOR keeps stay."),
        ("CHIP", "2. Writing", "The register itself is written too: without bit 5 of register 1 TIME stands still."),
        ("NUMBER", "3. Errors", "Register and value are cut to whole numbers. The register is 0 to 8, or 0 to 7 for writing, the value 0 to 255: others are error 5, and past -32768 to 32767 error 6. A string is error 13."),
        ("FORM", "3. Errors", "No value behind the = is error 24, other wrong forms are error 2. What stands behind the value gives its error after the writing. LET, FOR, READ and SWAP do not take VDP(n)."),
        ("ORDER", "3. Errors", "The register is checked before the = is looked for.")],
    "SOUND": [
        ("WRITE", "1. The registers", "SOUND r,x puts x in register r of the sound chip."),
        ("MIXER", "1. The registers", "Of register 7 only the bits 0 to 5 change."),
        ("MUSIC", "1. The registers", "Music of PLAY goes on."),
        ("NUMBER", "2. Errors", "Both numbers are cut to whole numbers. The register is 0 to 13, the value 0 to 255: others are error 5, and past -32768 to 32767 error 6. A string is error 13."),
        ("FORM", "2. Errors", "Nothing behind SOUND or behind the comma is error 24, other wrong forms are error 2. What stands behind the value gives its error after the writing."),
        ("ORDER", "2. Errors", "The register is checked before the comma is looked for.")],
    "BEEP": [
        ("TONE", "1. The tone", "BEEP sets a period of 85 in channel A and waits, two to four ticks of TIME. Afterwards the volumes are 0 and the mixer is 184: three tones, no noise. The other registers stay. PRINT CHR$(7) does the same."),
        ("MUSIC", "1. The tone", "It ends the music of PLAY and sets octave, length and volume back. A note that starts during the beep leaves its period in the registers."),
        ("FORM", "2. Errors", "Anything behind it is error 2, after the beep.")],
    "STICK": [
        ("KEYS", "1. The direction", "STICK(0) reads the cursor keys: 1 is up, and so on clockwise to 8; 0 is none. Two opposite keys cancel each other."),
        ("PORT", "1. The direction", "STICK(1) and STICK(2) read a joystick port, 0 with nothing plugged in. A paddle or a pad there gives a direction that means nothing."),
        ("NUMBER", "2. Errors", ARG.format("It is 0 to 2")), ("FORM", "2. Errors", BRACKETS)],
    "STRIG": [
        ("SPACE", "1. The function", "STRIG(0) is -1 while the space bar is down, else 0. STRIG(1) to STRIG(4) do not look at it."),
        ("PORT", "1. The function", "STRIG(1) to STRIG(4) are 0 without a joystick, and with a paddle or a pad at rest too."),
        ("TRAP", "2. The statement", "STRIG(n) ON sets the state of trap n in TRPTBL to 1, OFF to 0. STOP adds 2 to it."),
        ("TRAPFORM", "2. The statement", "n is checked as the function does it, then ON, OFF or STOP must follow: else error 2. What stands behind that gives its error after the change. No blank may stand in front of the bracket."),
        ("NUMBER", "3. Errors", ARG.format("It is 0 to 4")), ("FORM", "3. Errors", BRACKETS)],
    "PAD": [
        ("REST", "1. The answers", "With nothing plugged in all eight are 0."),
        ("PLUGGED", "1. The answers", "PAD(0) and PAD(4) are -1 while the pad in port 1 or 2 is touched. A paddle and a pad that nobody touches give 0, as PAD(3) and PAD(7) do without the pad's button."),
        ("ORDER", "1. The answers", "PAD(0) or PAD(4) takes the position when the pad is touched, and only then. PAD(1) and PAD(5) both give its x, PAD(2) and PAD(6) both its y: there is one place for the two ports."),
        ("NUMBER", "2. Errors", ARG.format("It is 0 to 7")), ("FORM", "2. Errors", BRACKETS)],
    "PDL": [
        ("REST", "1. The answers", "With nothing plugged in all twelve are 255."),
        ("PLUGGED", "1. The answers", "The odd numbers are the six lines of port 1, the even ones those of port 2. A paddle in the middle gives 128 on the first line. The lines that a pad holds low give 0."),
        ("NUMBER", "2. Errors", ARG.format("It is 1 to 12")), ("FORM", "2. Errors", BRACKETS)],
    "MOTOR": [
        ("SWITCH", "1. The motor", "MOTOR ON makes bit 4 of port $AA 0, which lets the motor run, MOTOR OFF makes it 1. MOTOR alone changes it to the other."),
        ("FORM", "2. Errors", "Anything else is error 2. What stands behind ON or OFF gives its error after the change; without them nothing changes.")],
}


def rules(kw):
    return [Rule(f"R-{kw}-{name}", section, text, by(name.lower()), ok) for name, section, text in RULES[kw]]
