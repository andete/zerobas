#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of FIELD, LSET, RSET, GET, PUT, LOC, LOF, EOF and FPOS (docs/spec-method.md §3a), with the model that says what each of kfil.py's cases must give: the errors, V, V$,
A$, B$ and the file on the disk. A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls."""
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kfil  # noqa: E402
import kmem_model  # noqa: E402
from kmem_model import DIVISION, FCALL, MISMATCH, MISSING, OVERFLOW, SYNTAX, Err  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kfil.OUTPUTS for k in kfil.CASES}
OUTPUTS_DESC = "the errors' numbers one after the other, V, the strings V$, A$ and B$, and the case's own file on the disk"
SUBSCRIPT, FULL, MODE, PAST, NUMBER, CLOSED, DEVICE, FIELDS, FPOS = 9, 66, 61, 55, 52, 59, 58, 50, 51
TOKEN = re.compile(r'("[^"]*"|\d*\.\d+[!#]?|\d+(?:E\d+)?[!#]?|LINEINPUT|INPUT\$|INPUT|OUTPUT|APPEND|PRINT|STRING\$|CHR\$|STR\$|LEFT\$|MID\$|LEN|FRE|OPEN|CLOSE|KILL|FIELD|LSET|RSET|GET|PUT|'
                   r'LOC|LOF|EOF|FPOS|SWAP|ERASE|DIM|FOR|NEXT|NOT|IF|THEN|ELSE|TO|AS|[A-Z][%$#!]?|.)')
FREE = 700000


class Cell:
    """a string variable: text of its own, or a piece of a file's record"""

    def __init__(self, text="", record=None, at=0, size=0):
        self.own, self.record, self.at, self.size = list(text), record, at, size

    def get(self):
        return "".join(self.own if self.record is None else self.record[self.at:self.at + self.size])

    def put(self, text):
        if self.record is None:
            self.own[:len(text)] = text
        else:
            self.record[self.at:self.at + len(text)] = text


class File:
    def __init__(self, name, mode, size, data):
        self.name, self.mode, self.len, self.data, self.loc, self.at = name, mode, size, data, 0, 0
        if mode == "OUTPUT":
            data.clear()
        self.done = len(data) // 256 * 256      # what is on the disk of a file that is written
        self.size = len(data)

    def out(self, text):
        self.data += text
        while len(self.data) - self.done >= 256:
            self.done += 256
            self.size = max(self.size, self.done)


def six(x):
    """x in six digits"""
    if not x:
        return x
    p = 5 - math.floor(math.log10(abs(x)))
    return math.floor(abs(x) * 10 ** p + .5) / 10 ** p


class Model(kmem_model.Model):
    def __init__(self, c, alt):
        super().__init__("", alt)
        self.c = c
        self.t = TOKEN.findall(c.text.removeprefix("[gap] ").replace(" ", ""))
        self.strings = {}
        self.array, self.numbers = {}, {"A%": 3}
        self.disk = {k: list(v.decode()) for k, v in kfil.FILES.items()}
        self.disk["C"] = self.disk["R"][:]
        self.records = {1: ["."] * 256, 2: ["."] * 256}
        self.files, self.loop = {}, None

    # the text
    def end(self):
        return self.next() in ("", ":", "ELSE")

    def value(self):
        x = self.product()
        while self.next() in ("+", "-"):
            plus, y = self.take() == "+", self.product()
            if isinstance(x, str) != isinstance(y, str) or isinstance(x, str) and not plus:
                raise Err(MISMATCH)
            x = x + y if plus else x - y
        return x

    def product(self):
        x = self.factor()
        while self.next() in ("*", "/"):
            times, y = self.take() == "*", self.number(self.factor())
            if not times and not y:
                raise Err(DIVISION)
            x = self.number(x) * y if times else self.number(x) / y
        return x

    def factor(self):
        if self.end():
            raise Err(SYNTAX if "missing-is-syntax" in self.alt or self.next() == "ELSE" else MISSING)
        x = self.take()
        if x == "-":
            return -self.number(self.factor())
        if x == "NOT":
            return ~int(self.number(self.factor()))
        if x in ("LOC", "LOF", "EOF", "FPOS"):
            return self.function(x)
        if x in ("STRING$", "CHR$", "STR$", "LEFT$", "MID$", "LEN", "FRE", "INPUT$"):
            self.take("(")
            y = [self.value()]
            while self.next() == ",":
                self.take()
                if self.next() == "#":
                    self.take()
                y.append(self.value())
            self.take(")")
            return self.known(x, *y)
        if x == "(":
            y = self.value()
            self.take(")")
            return y
        if x[0] == '"':
            return x[1:-1]
        if x[0] in ".0123456789":
            y = float(x.rstrip("!#"))
            return int(y) if x.isdigit() and y < 32768 else y
        if x == "AS" or re.fullmatch("[A-Z]", x) and self.next() == "AS":
            while re.fullmatch("AS|[A-Z][$]?", self.next()):    # the letters of one long name
                x = self.take()
            return "" if x[-1] == "$" else 0.
        if x[0].isalpha() and x[-1] in "$":
            return self.cell(x).get()
        if re.fullmatch("[A-Z][%#!]?", x):
            return self.numbers.get(x, 0.)
        raise Err(SYNTAX)

    def known(self, x, a, b=None, n=None):
        if x == "STRING$":
            return b[0] * int(a)
        if x == "INPUT$":
            return "".join(self.char(self.files[int(b)]) for _ in range(int(a)))
        if x == "MID$":
            return a[int(b) - 1:int(b + n) - 1 if n is not None else None]
        return {"CHR$": lambda: chr(int(a)), "STR$": lambda: f" {a:g}", "LEFT$": lambda: a[:int(b)], "LEN": lambda: len(a), "FRE": lambda: 0}[x]()

    def cell(self, name):
        if self.next() != "(":
            return self.strings.setdefault(name, Cell())
        self.take()
        n = int(self.value())
        self.take(")")
        if n > 10:
            raise Err(SUBSCRIPT)
        return self.array.setdefault(n, Cell())

    def target(self):
        """the string variable of FIELD, LSET and RSET"""
        x = self.next()
        if not re.fullmatch("[A-Z][%$#!]?", x):
            raise Err(SYNTAX)
        self.take()
        return self.cell(x) if x[-1] == "$" else None

    # the files
    def channel(self, word):
        n = self.byte(self.value())
        if n > 2 and "any-number" not in self.alt:
            raise Err(NUMBER)
        return self.files.get(n) if word == "FPOS" else (lambda: self.open(n))

    def open(self, n):
        if n not in self.files:
            raise Err(CLOSED)
        return self.files[n]

    def function(self, word):
        if self.next() != "(" and "no-brackets" in self.alt:
            f = self.channel(word)
        else:
            self.take("(")
            f = self.channel(word)
            self.take(")")
        if word != "FPOS":
            f = f()
        if f and f.mode == "device":
            raise Err(MODE if "one-mode-error" in self.alt else FCALL)
        if word == "FPOS":
            if "fpos-works" in self.alt:
                return 0
            raise Err(FPOS)
        if word == "EOF":
            if f.mode != "INPUT" and "any-mode" not in self.alt:
                raise Err(MODE)
            over = f.at >= len(f.data) or f.data[f.at] == "\x1a" and "only-the-end" not in self.alt
            f.at += "eof-reads" in self.alt
            return -1 if over else 0
        if word == "LOF":
            size = len(f.data) if f.mode in ("INPUT", "random") or "counts-now" in self.alt else f.size
            if "lof-to-the-end" in self.alt and "\x1a" in f.data:
                size = f.data.index("\x1a")
            return -(-size // 256) * 256 if "lof-in-256s" in self.alt else size
        if f.mode == "random":
            return f.loc + ("loc-is-next" in self.alt)
        if f.mode == "INPUT":
            return f.at if "bytes-read" in self.alt else min(len(f.data), max(1, -(-f.at // 256)) * 256)
        return len(f.data) if "counts-now" in self.alt else f.done

    def char(self, f):
        if f.at >= len(f.data) or f.data[f.at] == "\x1a":
            raise Err(PAST)
        f.at += 1
        return f.data[f.at - 1]

    def s_open(self):
        name, mode, size = self.take()[1:-1], "random", 256
        if self.next() == "FOR":
            self.take()
            mode = self.take()
        self.take("AS")
        self.take("#")
        n = self.take()
        if self.next() == "LEN":
            self.take()
            self.take("=")
            size = int(self.value())
        self.files[int(n)] = File(name, "device" if name[-1] == ":" else mode, size, self.disk.setdefault(name, []))

    def s_close(self):
        for f in self.files.values():
            if f.mode in ("OUTPUT", "APPEND"):
                f.data.append("\x1a")
        self.files = {}
        if "close-ends-it" in self.alt:
            for x in self.strings.values():
                if x.record is not None:
                    x.size = 0

    def s_kill(self):
        del self.disk[self.take()[1:-1]]

    def s_print(self):
        self.take("#")
        f = self.open(int(self.value()))
        self.take(",")
        text = self.value()
        if self.next() == ";":
            self.take()
        else:
            text += "\r\n"
        f.out(text)

    def s_input(self, ends=",\r"):
        self.take("#")
        f = self.open(int(self.value()))
        self.take(",")
        x, text = self.take(), ""
        while (y := self.char(f)) not in ends:
            text += y
        if y == "\r":
            self.char(f)
        self.strings[x] = Cell(text)

    def s_lineinput(self):
        self.s_input("\r")

    # FIELD
    def s_field(self):
        if self.next() == "#":
            self.take()
        f = self.channel("FIELD")
        if self.end():
            raise Err(SYNTAX)
        f = f()
        if f.mode == "device":
            raise Err(MODE if "one-mode-error" in self.alt else FCALL)
        if f.mode != "random" and "any-mode" not in self.alt:
            raise Err(MODE)
        n = [k for k in self.files if self.files[k] is f][0]
        if "again-clears" in self.alt:
            for x in self.strings.values():
                if x.record is self.records[n]:
                    x.size = 0
        at = 0
        while not self.end():
            self.take(",")
            size = self.byte(self.value())
            self.take("AS")
            room = at + size <= (256 if "always-256" in self.alt else f.len)
            if not room and "room-first" in self.alt:
                raise Err(FIELDS)
            x = self.target()
            if x is None:
                raise Err(MISMATCH)
            if not room:
                raise Err(FIELDS)
            x.record, x.at, x.size = self.records[n], at, size
            at += 0 if "all-from-0" in self.alt else size

    # LSET and RSET
    def s_lset(self, right=False):
        x = self.target()
        if x is None and "any-type" not in self.alt:
            raise Err(MISMATCH)
        x = x or Cell()
        self.take("=")
        y = self.value()
        if not isinstance(y, str):
            raise Err(MISMATCH)
        old = x.get()
        if "takes-the-length" in self.alt:
            x.own, x.record = list(y), None
            return
        y = y[-len(old):] if right and "keeps-the-end" in self.alt and old else y[:len(old)]
        if "rest-stays" in self.alt:
            y = old[:-len(y)] + y if right and y else y + old[len(y):]
        x.put(y.rjust(len(old)) if right else y.ljust(len(old)))

    def s_rset(self):
        self.s_lset(True)

    # GET and PUT
    def record(self, x):
        self.number(x)
        if isinstance(x, int) or "wraps-all" in self.alt and x < 0:
            return int(x) % 65536
        if x < 0:
            raise Err(OVERFLOW)
        if "cuts-only" in self.alt:
            if x >= 2 ** 32:
                raise Err(OVERFLOW)
            return int(x)
        many = x // 65536
        rest = six(x - 65536 * many)
        if many > 65535 or rest >= 65536:
            raise Err(OVERFLOW)
        return int(many * 65536 + int(rest - 65536 * (rest >= 32768)) % 65536)

    def s_get(self, put=False):
        if self.next() == "#":
            self.take()
        early = "number-first" in self.alt and "," in self.t
        f = self.channel("GET")
        if early:
            saved = self.t[:]
            self.take(",")
            self.record(self.value())
            self.t = saved
        f = f()
        if f.mode == "device":
            raise Err(MODE if "one-mode-error" in self.alt else DEVICE)
        if f.mode != "random":
            raise Err(MODE)
        n = f.loc + ("from-0" not in self.alt)
        if not self.end():
            self.take(",")
            n = self.record(self.value()) + ("from-0" in self.alt)
            if not n:
                raise Err(FCALL)
        size = 256 if "always-256" in self.alt else f.len
        at = (n - 1) * size
        before, f.loc = f.loc, n - 1
        k = [k for k in self.files if self.files[k] is f][0]
        try:
            if put:
                if n * size > FREE:
                    raise Err(FULL)
                f.data += "?" * (at - len(f.data))
                f.data[at:at + size] = self.records[k][:size]
                if "ends-there" in self.alt:
                    del f.data[at + size:]
            else:
                if at + ("whole-only" in self.alt) * (size - 1) >= len(f.data):
                    raise Err(PAST)
                self.records[k][:size] = (f.data[at:at + size] + ["\0"] * size)[:size]
        except Err:
            if "loc-stays" in self.alt:
                f.loc = before
            raise
        f.loc = n

    def s_put(self):
        self.s_get(True)

    # the other statements
    def s_mid(self):
        self.take("(")
        x = self.target()
        self.take(",")
        at = int(self.value())
        self.take(",")
        n = int(self.value())
        self.take(")")
        self.take("=")
        y, old = self.value(), x.get()
        x.put(old[:at - 1] + y[:n] + old[at - 1 + n:])

    def s_swap(self):
        a = self.take()
        self.take(",")
        b = self.take()
        self.cell(a), self.cell(b)
        self.strings[a], self.strings[b] = self.strings[b], self.strings[a]

    def s_erase(self):
        self.take()

    def s_dim(self):
        self.take()
        self.take("(")
        self.value()
        self.take(")")

    def s_for(self):
        x = self.take()
        self.take("=")
        self.numbers[x] = int(self.value())
        self.take("TO")
        self.value()
        self.loop = x, self.t[:]

    def s_next(self):
        self.numbers[self.loop[0]] += 1
        self.t = self.loop[1][:]

    def s_if(self):
        yes = self.value()
        self.take("THEN")
        if not yes:
            while self.take() != "ELSE":
                pass
        self.again = True

    WORDS = {"OPEN": "open", "CLOSE": "close", "KILL": "kill", "PRINT": "print", "INPUT": "input", "LINEINPUT": "lineinput", "FIELD": "field", "LSET": "lset", "RSET": "rset", "GET": "get",
             "PUT": "put", "MID$": "mid", "SWAP": "swap", "ERASE": "erase", "DIM": "dim", "FOR": "for", "NEXT": "next", "IF": "if"}

    def statement(self):
        x = self.take()
        if x in self.WORDS:
            getattr(self, "s_" + self.WORDS[x])()
        elif re.fullmatch("[A-Z][%$#!]?", x):
            name = x if self.next() != "(" else self.cell(x)
            self.take("=")
            y = self.value()
            if isinstance(y, str) != (x[-1] == "$"):
                raise Err(MISMATCH)
            if isinstance(name, Cell):
                name.own, name.record = list(y), None
            elif x[-1] == "$":
                self.strings[x] = Cell(y)
            elif x == "V":
                self.v = y
            self.numbers[x] = y
        else:
            raise Err(SYNTAX)

    def run(self):
        e = 0
        while self.t:
            self.again = False
            try:
                self.statement()
                if not self.end() and not self.again:
                    raise Err(SYNTAX)
            except Err as x:
                e = e * 100 + x.args[0]
                while not self.end():
                    self.take()
            if self.next() == "ELSE":
                break
            if self.t and not self.again:
                self.take()
        return e


def run(c, alt=frozenset()):
    m = Model(c, alt)
    e = m.run()
    strings = [m.strings.get(x, Cell()).get().encode("latin-1").hex().upper() for x in ("V$", "A$", "B$")]
    m.s_close()
    data = m.disk.get("W" if '"W"' in c.text else "C" if '"C"' in c.text else "")
    size = "" if data is None else str(len(data))
    return e, m.v, strings, size if not size or c.text.startswith("[gap]") or len(data) > 60 else f"{size} {''.join(data).encode('latin-1').hex()}"


def ok(c, alt=frozenset()):
    e, v, strings, data = run(c, alt)
    return (e, strings, data) == (c.err, c.strings, c.file) and math.isclose(v, c.value, rel_tol=1e-12)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kfil.load().items()}


by = kmem_model.by


CHANNEL = "The channel is cut to a whole number. One above MAXFILES is error 52, #0 or one that is not open error 59, below 0 or above 255 error 5, below -32768 or above 32767 error 6, a string error 13."
RECORD = "An integer below 0 stands for that number + 65536. Any other number below 0, and 4294967296 and up, is error 6. The rest is split in a multiple of 65536 and what is left, and the "\
    "latter is rounded to six digits. A fraction that is left then is cut off below 32768 and goes up above: 1.9999999 is 2, 32767.9 is 32767, 32768.1 is 32769, 65535.1 is 0. Record 0 is error 5. A string is error 13. "
NAMES = {"pieces": "The pieces", "again": "The pieces", "lives": "The pieces", "place": "The text", "target": "The text", "record": "The record", "end": "The record", "longer": "The record",
         "length": "The record", "random": "The answer", "input": "The answer", "output": "The answer", "keeps": "The answer", "disk": "The answer"}
FUNCTION = {
    "number": CHANNEL,
    "device": "For the screen or the printer {0} is error 5.",
    "form": "The one argument stands in brackets, without a #: other forms are error 2, and so is {0}(1) as a statement.{1}",
}
SET = {
    "place": "{0} A$=x$ writes x$ into the text that A$ already has, at its {1}, and fills the rest with blanks. The length stays. Of a longer x$ the first characters are taken{2}.",
    "target": "This changes only A$, not a variable that was made equal to it. An empty A$ stays empty. An array element will do, and a piece of a record: that is how a record is filled for PUT.",
    "type": "A number on either side is error 13.",
    "form": "Nothing behind the = is error 24, any other wrong form error 2. What stands behind the end gives its error after the work is done. MID$ or brackets on the left are error 2.",
}
TEXT = {
    "FIELD": {
        "pieces": "FIELD #n, w AS A$, … makes each variable a piece of file n's record, w characters long, one behind the other from the first character on. GET changes what they read. 0 is a width too.",
        "again": "Every FIELD starts at the first character again. What an earlier one gave stays, so one record can be cut up in two ways.",
        "lives": "A variable is a piece of the record until it gets a value or another FIELD: B$=A$ makes a copy, A$=\"X\" ends it, SWAP moves it, MID$(A$,…)= writes into the record. CLOSE leaves it as it is.",
        "width": "The widths may add up to LEN= at the most. The piece that goes past it is error 50; those before it are there.",
        "mode": "A file that is not open for random access is error 61, the screen and the printer error 5.",
        "number": CHANNEL + " The width is 0 to 255, by the same rules.",
        "form": "Nothing behind FIELD, or behind a comma, is error 24; other wrong forms are error 2. The # may be left out and blanks may stand in AS. In NAS a name goes on: FIELD #1,NASA$ reads the variable NA$.",
        "order": "First the channel's number, then its mode, then each piece by itself: its width, AS, the variable's type and the room.",
    },
    "LSET": SET, "RSET": SET,
    "GET": {
        "record": "GET #n,r reads record r, from 1 on, into the record that FIELD's variables show. Without r it is the one behind the last GET or PUT.",
        "end": "A record that starts inside the file is read, with zeros behind the file's end. One that starts at or past the end is error 55; the record stays as it was, and LOC is r-1.",
        "length": "Record r starts at byte (r-1) × LEN of the file. LEN is 256 when OPEN gives none.",
        "mode": "A file that is not open for random access is error 61, the screen and the printer error 58.",
        "number": CHANNEL + " " + RECORD,
        "form": "Nothing behind GET, #, or the comma is error 24, other wrong forms are error 2. What stands behind the end gives its error after a record that was named is read; a bare GET reads nothing then.",
        "order": "The channel and its mode are checked before the record's number is worked out.",
    },
    "PUT": {
        "record": "PUT #n,r writes the whole record to the file as record r. Without r it is the one behind the last GET or PUT. The record itself stays as it is.",
        "longer": "A record past the end makes the file longer, up to that record's own end. One inside it leaves the length.",
        "length": "Record r starts at byte (r-1) × LEN of the file, and LEN characters are written, FIELDed or not. LEN is 256 when OPEN gives none.",
        "mode": "A file that is not open for random access is error 61, the screen and the printer error 58.",
        "number": CHANNEL + " " + RECORD + "One that does not fit on the disk is error 66, and LOC is r-1.",
        "form": "Nothing behind PUT, #, or the comma is error 24, other wrong forms are error 2. What stands behind the end gives its error after a record that was named is written; a bare PUT writes nothing then.",
        "order": "The channel and its mode are checked before the record's number is worked out. An error leaves the next PUT as good as ever.",
    },
    "LOC": {
        "random": "For random access it is the record of the last GET or PUT, 0 after OPEN, and one less than the record asked for when that failed. Each channel has its own.",
        "input": "For INPUT it is how many bytes were taken from the disk so far: 256 at a time, or up to the file's end. That starts at OPEN.",
        "output": "For OUTPUT and APPEND it is the place up to which the file is on the disk: PRINT # collects 256 bytes first. An APPEND starts at the last multiple of 256.",
    },
    "LOF": {
        "random": "For random access it is the file's length in bytes, with what PUT made longer.",
        "input": "For INPUT it is the length of the whole file, a ^Z included.",
        "output": "For OUTPUT and APPEND it is the length on the disk: what PRINT # still collects, up to 255 bytes, does not count.",
    },
    "EOF": {
        "end": "EOF(n) is -1 when nothing is left to read, at the file's end or at a ^Z in it, else 0.",
        "keeps": "Asking takes nothing from the file, and reading on after -1 is error 55.",
        "mode": "A file that is not open FOR INPUT is error 61.",
    },
    "FPOS": {"disk": "FPOS gives error 51 for every disk file, in any mode, also for a channel that is not open."},
}
CHANNEL_FPOS = "The channel is cut to a whole number. One above MAXFILES is error 52, below 0 or above 255 error 5, below -32768 or above 32767 error 6, a string error 13. Whether it is open does not matter."
BEHIND = {"FPOS": " A wrong form behind the bracket is seen after error 51."}


def rules(kw):
    text = dict(TEXT[kw])
    if kw in ("LSET", "RSET"):
        text = {k: x.format(kw, "left" if kw == "LSET" else "right", "" if kw == "LSET" else ", as with LSET") for k, x in text.items()}
    elif kw in ("LOC", "LOF", "EOF", "FPOS"):
        text |= {k: x.format(kw, BEHIND.get(kw, "")) for k, x in FUNCTION.items()}
        if kw == "FPOS":
            text["number"] = CHANNEL_FPOS
    order = list(text)
    names = {**NAMES, "end": "The answer"} if kw == "EOF" else NAMES
    out = []
    for law in sorted(order, key=lambda x: (x not in names, order.index(x))):
        head = names.get(law, "Errors")
        out.append(Rule(f"R-{kw}-{law.upper()}", f"{1 + (head == 'Errors')}. {head}", text[law], by(law), ok))
    return out
