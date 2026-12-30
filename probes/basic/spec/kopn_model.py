#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of OPEN and CLOSE, with PRINT # and INPUT # (docs/spec-method.md §3a), with the model that says what each of kopn.py's cases must give: the errors, V, V$, A$, B$
and the files on the disk. A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls."""
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kfil_model  # noqa: E402
import kopn  # noqa: E402
from kfil_model import CLOSED, MODE, NUMBER, PAST, Cell  # noqa: E402
from kmem_model import FCALL, MISMATCH, MISSING, SYNTAX, Err, by  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kopn.OUTPUTS for k in kopn.CASES}
OUTPUTS_DESC = "the errors' numbers one after the other, V, the strings V$, A$ and B$, and the case's own files on the disk"
MISSING_FILE, IN_USE, NAME, DRIVE = 53, 54, 56, 62
TOKEN = re.compile(r"VARPTR|PEEK|USING|ALL|" + kfil_model.TOKEN.pattern)
OWN = "\ue000\ue001"            # the two letters of a case's own
DEVICES = {"GRP": 252, "CRT": 253, "LPT": 254, "CAS": 255}
HEADER = 50000                  # VARPTR(#n) is this and 1000 * n


def tokens(text):
    parts = text.replace("L E N", "L?").split('"')
    return [m[0] for m in TOKEN.finditer('"'.join(p.replace(" ", "") if i % 2 == 0 else p for i, p in enumerate(parts)))]


def file_name(text, alt=frozenset()):
    """the eleven characters of the directory"""
    parts, blank = ["", ""], False
    at = 0
    for c in text:
        if "a" <= c <= "z" and "lower-case-stays" not in alt:
            c = c.upper()
        if at and len(parts[1]) == 3:
            break
        if c == ".":
            if not parts[0] or parts[1]:
                raise Err(NAME)
            at, blank = 1, False
        elif c == " ":
            if not parts[0]:
                raise Err(NAME)
            blank = True
        elif c < " " or c in '+,/:;=[]\\*?"' or blank:
            raise Err(NAME)
        else:
            if not at and len(parts[0]) == 8:
                if "rest-is-dropped" in alt:
                    continue
                at = 1
            parts[at] += c
    if not parts[0]:
        raise Err(NAME)
    return parts[0].ljust(8) + parts[1].ljust(3)


def number_text(x):
    """as PRINT writes the few numbers of these cases"""
    text = f"{abs(x):.14g}".removeprefix("0") if x else "0"
    return ("-" if x < 0 else " ") + text + " "


def val(text):
    text = text.strip()
    if text.upper().startswith("&H"):
        return int(text[2:], 16)
    m = re.match(r"[+-]?(\d+\.?\d*|\.\d+)(E[+-]?\d+)?", text)
    return float(m[0]) if m else 0


class File(kfil_model.File):
    def __init__(self, name, mode, size, data, drive, alt):
        super().__init__(name, mode, size, data)
        self.drive, self.tail = drive, []
        if mode == "APPEND" and data:
            end = len(data)
            if "\x1a" in data and "mark-stays" not in alt:
                end = data.index("\x1a")
            elif len(data) % 256 == 0 and "never-over" not in alt:
                end -= 256
            self.tail, data[end:] = data[:], []
            self.done = end // 256 * 256

    def close(self, alt):
        if self.mode in ("OUTPUT", "APPEND"):
            if "no-mark" not in alt:
                self.data.append("\x1a")
            self.data += self.tail[len(self.data):]


class Model(kfil_model.Model):
    def __init__(self, c, alt):
        super().__init__(c, alt)
        self.t = tokens(c.text)
        self.disk = {file_name(k): list(v.decode()) for k, v in kopn.FILES.items()}
        self.disk |= {file_name(OWN + k): list(kopn.COPIES[k].decode()) for k in re.findall('"@([CEKLMNUXYZ])"', c.text)}
        self.records = {i: ["."] * 256 for i in range(9)}

    def channel(self, word):
        n = self.byte(self.value())
        if n > 8 and "any-number" not in self.alt:
            raise Err(NUMBER)
        return lambda: self.open(n)

    def factor(self):
        if self.next() == "ALL":
            self.take()
            return 0.
        if self.next() == "VARPTR":
            for x in ("VARPTR", "(", "#"):
                self.take(x)
            n = self.value()
            self.take(")")
            return HEADER + 1000 * n
        if self.next() == "PEEK":
            self.take()
            self.take("(")
            at = self.value() - HEADER
            self.take(")")
            f = self.open(at // 1000)
            return f.drive if at % 1000 else {"INPUT": 1, "random": 4}.get(f.kind, 2)
        return super().factor()

    # OPEN
    def device(self, name):
        """the device's or drive's number, and the file's name as typed, None for a device"""
        head, colon, rest = name.partition(":")
        if not colon:
            return 0, name
        if head.upper() in DEVICES:
            return DEVICES[head.upper()], None
        if len(head) != 1:
            raise Err(NAME)
        if head.upper() != "A":
            raise Err(DRIVE)
        return 1, rest

    def s_open(self):
        name = self.value()
        if not isinstance(name, str):
            raise Err(MISMATCH)
        drive, key = self.device(name.replace("@", OWN))
        typed = None if key is None else file_name(key, {*self.alt, "lower-case-stays"})
        key = key if key is None else file_name(key, self.alt)
        mode, size = "random", 256
        if self.next() == "FOR":
            self.take()
            mode = self.take() if self.t else ""
            if mode not in kopn.KINDS:
                raise Err(SYNTAX)
        early = "disk-first" in self.alt and key and mode in ("INPUT", "APPEND") and key not in self.disk
        if early:
            raise Err(MISSING_FILE)
        self.take("AS")
        if self.next() == "#":
            self.take()
        n = self.byte(self.value())
        if self.next() == "LEN" and (mode == "random" or "len-anywhere" in self.alt):
            self.take()
            self.take("=")
            size = self.int16(self.value())
            if not 1 <= size <= 256:
                raise Err(FCALL)
        if not self.end():
            raise Err(SYNTAX)
        if not 1 <= n <= 8 and "any-number" not in self.alt:
            raise Err(NUMBER)
        if n in self.files:
            raise Err(IN_USE)
        if key is None:
            if mode in ("INPUT", "APPEND") and "any-mode" not in self.alt or drive == DEVICES["CAS"]:
                raise Err(NAME)
            f = File("", "device", size, [], drive, self.alt)
        else:
            if n > 6 and "disk-on-7" not in self.alt:
                raise Err(NUMBER)
            if any(f.name == typed for f in self.files.values()) and "twice-is-fine" not in self.alt:
                raise Err(IN_USE)
            if mode in ("INPUT", "APPEND") and key not in self.disk:
                raise Err(MISSING_FILE)
            data = self.disk.setdefault(key, [])
            old = data[:]
            f = File(typed, mode, size, data, drive, self.alt)
            if mode == "OUTPUT" and "old-text-stays" in self.alt:
                data[:] = old
        f.kind = mode if key else "OUTPUT"
        self.files[n] = f

    # CLOSE
    def end_file(self, n):
        if n in self.files:
            self.files.pop(n).close(self.alt)

    def s_close(self):
        if self.end():
            for n in [1] if "only-the-first" in self.alt else sorted(self.files, reverse=True):
                self.end_file(n)
            return
        waiting = []
        while True:
            if self.next() == "#":
                self.take()
            n = self.byte(self.value())
            if n > 8 and "any-number" not in self.alt:
                raise Err(NUMBER)
            waiting.append(n)
            if "list-first" not in self.alt:
                self.end_file(waiting.pop())
            if self.next() != ",":
                break
            self.take()
        for n in waiting:
            self.end_file(n)

    # PRINT # and INPUT #
    def text(self, x):
        return x if isinstance(x, str) else number_text(x)

    def s_print(self):
        f = None
        if self.next() == "#":
            self.take()
            n = self.value()
            self.take(",")
            f = self.open(self.byte(n))
            if f.mode == "random" or f.mode == "INPUT" and "one-direction-error" in self.alt:
                raise Err(MODE)
            if f.mode == "INPUT":
                raise Err(NUMBER)
            if f.drive == DEVICES["GRP"]:
                raise Err(FCALL)
        line = "\r\n"
        while not self.end():
            if self.next() in ";,":
                line = "" if self.take() == ";" else "\r\n"
                continue
            line = "\r\n"
            if self.next() == "USING":
                self.take()
                form = self.value()
                self.take(";")
                x = f"{math.floor(self.value() * 10 + .5) / 10:.1f}".rjust(len(form))
            else:
                x = self.text(self.value())
            if f:
                f.out(x)
        if f and "lines-run-on" not in self.alt:
            f.out(line)

    def reader(self):
        self.take("#")
        n = self.value()
        self.take(",")
        f = self.open(self.byte(n))
        if f.mode == "random" or f.mode != "INPUT" and "one-direction-error" in self.alt:
            raise Err(MODE)
        if f.mode != "INPUT":
            raise Err(NUMBER)
        return f

    def peek(self, f):
        return "" if f.at >= len(f.data) or f.data[f.at] == "\x1a" and "mark-is-text" not in self.alt else f.data[f.at]

    def end_of_item(self, f, ends):
        if self.peek(f) in ends and self.peek(f):
            f.at += 1
            if f.data[f.at - 1] == "\r" and self.peek(f) == "\n":
                f.at += 1

    def item(self, f, number):
        while self.peek(f) == " ":
            f.at += 1
        if not self.peek(f):
            raise Err(PAST)
        text = ""
        if self.peek(f) == '"' and not number and "quotes-are-text" not in self.alt:
            f.at += 1
            while self.peek(f) not in ("", '"'):
                text += self.peek(f)
                f.at += 1
            f.at += 1
            number = True
        else:
            while self.peek(f) and self.peek(f) not in (" ,\r" if number else ",\r") and len(text) < 255:
                text += self.peek(f)
                f.at += 1
            if len(text) == 255:
                return text
        while number and self.peek(f) == " ":
            f.at += 1
        self.end_of_item(f, ",\r")
        return text

    def s_input(self):
        f = self.reader()
        while True:
            x = self.next()
            if not re.fullmatch("[A-Z][%$#!]?", x):
                raise Err(SYNTAX)
            self.take()
            text = self.item(f, x[-1] != "$")
            if x[-1] == "$":
                self.strings[x] = Cell(text)
            else:
                self.numbers[x] = val(text)
                self.v = self.numbers[x] if x == "V" else self.v
            if self.next() != ",":
                return
            self.take()

    def s_lineinput(self):
        f = self.reader()
        x = self.take()
        if x[-1] != "$":
            raise Err(MISMATCH)
        text = ""
        if not self.peek(f):
            raise Err(PAST)
        while self.peek(f) and self.peek(f) != "\r" and len(text) < 255:
            text += self.peek(f)
            f.at += 1
        if len(text) < 255:
            self.end_of_item(f, "\r")
        self.strings[x] = Cell(text)

    def known(self, x, a, b=None, n=None):
        if x == "INPUT$":
            f = self.open(int(b))
            if f.mode == "random" or f.mode != "INPUT" and "one-direction-error" in self.alt:
                raise Err(MODE)
            if not a:
                raise Err(FCALL)
            out = ""
            for _ in range(int(a)):
                if f.mode != "INPUT" or not self.peek(f):
                    raise Err(PAST)
                out += self.peek(f)
                f.at += 1
            return out
        return super().known(x, a, b, n)

    def s_for(self):
        x = self.take()
        self.take("=")
        self.numbers[x] = int(self.value())
        self.take("TO")
        self.loop = x, int(self.value()), self.t[:]

    def s_next(self):
        x, last, t = self.loop
        self.numbers[x] += 1
        if self.numbers[x] <= last:
            self.t = t[:]


def run(c, alt=frozenset()):
    m = Model(c, alt)
    e = m.run()
    strings = [m.strings.get(x, Cell()).get().encode("latin-1").hex().upper() for x in ("V$", "A$", "B$")]
    m.t = []
    for n in list(m.files):
        m.end_file(n)
    return e, m.v, strings, sorted(kopn.line("@" + k[2:], "".join(v).encode("latin-1")) for k, v in m.disk.items() if k.startswith(OWN))


def ok(c, alt=frozenset()):
    e, v, strings, files = run(c, alt)
    return (e, strings, files) == (c.err, c.strings, c.files) and math.isclose(v, c.value, rel_tol=1e-12)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kopn.load().items()}


CHANNEL = "{0}The number is cut to a whole number. Below 0 or above 255 is error 5, below -32768 or above 32767 error 6, a string error 13."
TEXT = {
    "OPEN": {
        "mode": ("The file", "FOR OUTPUT makes a new file or empties the one that is there. FOR INPUT and FOR APPEND need one that is there, else error 53. Without FOR a file is for random access, and is made when it isn't there. "
                 "PEEK(VARPTR(#n)) is 1 for INPUT, 2 for OUTPUT and APPEND, 4 for random access; at +4 stands 0, or 1 when the name begins with A:."),
        "append": ("The file", "FOR APPEND goes on at the first ^Z in the file, wherever that is, or at the end when there is none. When there is none and the length is a multiple of 256, it goes on 256 before the end. "
                   "What stood behind that place stays where the new text and its ^Z do not reach."),
        "name": ("The file", "Of the name, up to eight characters come before the dot and up to three behind it. The ninth and later ones go behind the dot, and what does not fit there is dropped. Small letters become capitals. A blank may only end a part; "
                 "+ , / : ; = [ ] \\ * ? \" and codes below 32 are error 56, and so are an empty name, one that begins with a dot, and a second dot behind the extension's first character. A drive that is not there is error 62, a longer word before the colon that is no device error 56."),
        "device": ("The file", "CRT:, LPT: and GRP: can be opened FOR OUTPUT or without FOR; with INPUT or APPEND they are error 56, and so is CAS: with APPEND or without FOR. What stands behind the colon doesn't matter. At PEEK(VARPTR(#n)+4) they are 253, 254 and 252. PRINT # to GRP: on a text screen is error 5."),
        "channel": ("The channel", "A channel that is in use is error 54, whatever the second OPEN asks for. So is a file that is open on another channel. That looks at the name as it was typed: \"T\" and \"t\" can be open together. A device may be open more than once."),
        "number": ("The channel", CHANNEL.format("0 and a number above MAXFILES are error 52, and for a disk file 7 and up are too. ")),
        "length": ("The channel", "LEN= is 1 to 256, cut to a whole number. Others are error 5, below -32768 or above 32767 error 6, a string error 13. With FOR it is error 2."),
        "write": ("Text", "PRINT # writes what PRINT shows, with a carriage return and a line feed at the end, or without them behind a ;. The disk gets it 256 characters at a time. A ^Z closes the file. An error in an item leaves out that item and the line's end."),
        "read": ("Text", "INPUT # skips blanks. A number ends at a blank, a comma or the line's end; words are 0. A text ends at a comma or the line's end and keeps its last blanks; one that begins with a quote ends at the next quote. LINE INPUT # takes the whole line. "
                 "Both stop after 255 characters and take the line feed with the carriage return. INPUT$ takes every character as it is. Nothing left, or a ^Z, is error 55."),
        "direction": ("Text", "PRINT # to a file open FOR INPUT, and INPUT # or LINE INPUT # from one FOR OUTPUT or APPEND, are error 52; INPUT$ from those is error 55. All of them are error 61 for random access and 59 for a channel that is not open."),
        "form": ("Errors", "Nothing behind OPEN, AS, # or LEN= is error 24, other wrong forms are error 2. The # may be left out, and blanks may stand in OUTPUT and AS, but not in LEN. A number for the name is error 13."),
        "order": ("Errors", "First the name is checked, then the rest of the statement up to its end, then the channel's number, then whether it is free, then the device's mode, and last the disk. So a file that is there keeps its text when the statement has an error."),
    },
    "CLOSE": {
        "write": ("The file", "CLOSE writes what PRINT # still holds and a ^Z to the disk; after that the file can be opened again. A file for random access or INPUT gets no ^Z."),
        "which": ("The channel", "Without a number every channel is closed, with numbers only those. The # may be left out at each. A channel that is not open is no error, and neither is 0. The others go on where they were."),
        "number": ("The channel", CHANNEL.format("A number above MAXFILES is error 52. ")),
        "form": ("Errors", "Nothing behind a # or a comma is error 24, other wrong forms are error 2. A word is the name of a variable: CLOSE ALL closes channel 0."),
        "order": ("Errors", "The channels are closed one by one as the numbers are read. An error leaves those behind it open."),
    },
}


def rules(kw):
    heads = list(dict.fromkeys(head for head, _ in TEXT[kw].values()))
    return [Rule(f"R-{kw}-{law.upper()}", f"{1 + heads.index(head)}. {head}", text, by(law), ok) for law, (head, text) in TEXT[kw].items()]
