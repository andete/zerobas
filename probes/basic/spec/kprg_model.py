#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of SAVE, LOAD and MERGE (docs/spec-method.md §3a), with the model that says what each of kprg.py's cases must give: what the screen shows after each command, what
the printer got and the files on the disk. The model keeps the program as the bytes in memory, turns words and numbers into their codes and back, and runs simple programs.
A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kfil_model  # noqa: E402
import kopn  # noqa: E402
import kopn_model  # noqa: E402
import kprg  # noqa: E402
from kfil_model import MODE, Cell  # noqa: E402
from kmem_model import FCALL, MISMATCH, SYNTAX, Err, by  # noqa: E402
from kopn_model import IN_USE, MISSING_FILE, NAME, file_name  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kprg.OUTPUTS for k in kprg.CASES}
OUTPUTS_DESC = "what the screen shows after each command, what the printer got, and the files on the disk that are new or changed"
DIRECT = 57
SAYS = {SYNTAX: "Syntax error", FCALL: "Illegal function call", 11: "Division by zero", MISMATCH: "Type mismatch", 24: "Missing operand", MISSING_FILE: "File not found", IN_USE: "File already open", NAME: "Bad file name", DIRECT: "Direct statement in file",
        59: "File not OPEN", MODE: "Bad file mode", 62: "Bad drive name"}
CODES = {"PRINT": 0x91, "END": 0x81, "REM": 0x8F, "BEEP": 0xC0, "CLOSE": 0xB4, "SAVE": 0xBA, "LOAD": 0xB5, "MERGE": 0xB6}
WORDS = {v: k for k, v in CODES.items()}
TOKEN = re.compile(r"SAVE|LOAD|MERGE|NEW|LIST|RUN|CONT|END|ONERRORGOTO|BEEP|" + kfil_model.TOKEN.pattern)
PIECE = re.compile(r'"[^"]*"?|REM.*|&H[0-9A-F]+|[0-9.]+(?: *E *[0-9]*)?|' + "|".join(CODES) + "|.", re.I)
START = 0x8001


class Ready(Exception):
    """back to Ok"""


def number(text):
    """a number as LIST shows it"""
    m, _, e = text.upper().replace(" ", "").partition("E")
    x = float(m) * 10 ** int(e or 0)
    return f"{x:g}" + ("!" if "E" in text.upper() and "." not in f"{x:g}" else "")


def coded(text):
    """a line's text as it is kept, in pieces: the letters big, and the numbers as LIST shows them"""
    out = []
    for x in PIECE.findall(text):
        if x[0] == '"' or x[:3].upper() == "REM":
            out.append(x[:3].upper() + x[3:] if x[0] != '"' else x)
        else:
            out.append(number(x) if x[0].isdigit() else "PRINT" if x == "?" else x.upper())
    return out


def as_bytes(text):
    out = b""
    for x in coded(text):
        if x[:3] == "REM":
            out += b"\x8f" + x[3:].encode()
        elif x in CODES:
            out += bytes([CODES[x]])
        elif x[:2] == "&H":
            out += b"\x0c" + int(x[2:], 16).to_bytes(2, "little")
        elif x.isdigit() and int(x) < 256:
            out += bytes([0x11 + int(x)]) if int(x) < 10 else bytes([15, int(x)])
        else:
            out += x.encode()
    return out


def as_text(data):
    out, i, quoted = "", 0, False
    while i < len(data):
        x = data[i]
        quoted ^= x == 34
        if quoted or 32 <= x < 127:
            out += chr(x)
        elif x == 15:
            i += 1
            out += str(data[i])
        elif 0x11 <= x <= 0x1A:
            out += str(x - 0x11)
        else:
            out += WORDS[x]
        i += 1
    return out


class Model(kopn_model.Model):
    def __init__(self, c, alt):
        super().__init__(c, alt)
        self.disk = {file_name(k): list(v.decode("latin-1")) for k, v in kprg.FILES.items()}
        self.lines, self.memory, self.shown, self.paper = {}, b"", [], ""
        self.numbers = {}

    # the program
    def image(self):
        out = b""
        for n, text in sorted(self.lines.items()):
            body = as_bytes(text) + b"\0"
            out += (START + len(out) + 4 + len(body)).to_bytes(2, "little") + n.to_bytes(2, "little") + body
        return out + b"\0\0"

    def over(self, data):
        """these bytes over what is in the memory, and the lines that are there then"""
        if "clears-first" in self.alt:
            self.memory = bytes(200)
        data = data + self.memory[len(data):]
        self.lines, i = {}, 0
        while data[i:i + 2] not in (b"\0\0", b"\0", b""):
            end = data.index(b"\0", i + 4)
            self.lines[data[i + 2] + 256 * data[i + 3]] = as_text(data[i + 4:end])
            i = end + 1

    def forget(self):
        self.numbers, self.strings = {}, {}

    def close_all(self):
        for n in sorted(self.files, reverse=True):
            self.end_file(n)

    def line(self, text):
        """a line as it is typed or read: into the program, or DIRECT"""
        text = text.lstrip(" ")
        m = re.match(r"\d+", text)
        if not m:
            if "skips-it" in self.alt:
                return
            raise Err(DIRECT)
        digits = m[0]
        while int(digits) > 65529:
            digits = digits[:-1]
        rest = text[len(digits):].removeprefix(" ")
        self.lines.pop(int(digits), None)
        if rest:
            self.lines[int(digits)] = "".join(coded(rest))
        self.close_all()
        self.forget()

    def listing(self):
        return [f"{n} {text}" for n, text in sorted(self.lines.items())]

    def read_text(self, key):
        text = "".join(self.disk[key])
        if "mark-is-text" not in self.alt:
            text = text.partition("\x1a")[0]
        for x in (text.replace("\r\n", "\n").replace("\r", "\n").split("\n") if "lf-ends" in self.alt else text.replace("\n", "").split("\r")):
            if x:
                self.line(x)

    # commands
    def run(self):
        for x in self.c.lines:
            if x[0].isdigit():
                self.line(x)
                self.memory = self.image()
                continue
            self.rows = [x[40:].strip()] if len(x) > 40 else []
            try:
                self.do(x)
            except Ready:
                pass
            except Err as e:
                self.rows.append(SAYS[e.args[0]])
            self.shown.append(self.rows)
            self.memory = self.image() + self.memory[len(self.image()):]
        for f in self.files.values():           # what is still in the buffer is not on the disk
            if f.mode == "OUTPUT":
                f.data[:] = []

    def do(self, text):
        self.t = [m[0] for m in TOKEN.finditer("".join(x if x[0] == '"' else x.replace(" ", "") for x in coded(text)))]
        while self.t:
            x = self.take()
            if x in STATEMENTS:
                STATEMENTS[x](self)
            else:
                self.take("=")
                y = self.value()
                if x[-1] == "$":
                    self.strings[x] = Cell(y)
                else:
                    self.numbers[x] = y
            if not self.next():
                return
            self.take(":")

    def s_run(self):
        for _ in range(3):                      # a program that loads one with ,R starts that; no case does so more than once
            for n in sorted(self.lines):
                before = self.lines
                self.do(self.lines[n])
                if self.lines is not before:
                    break
            else:
                break
        raise Ready

    def s_new(self):
        self.lines, self.memory = {}, b"\0\0" + self.memory[2:]
        self.close_all()
        self.forget()

    def s_end(self):
        raise Ready

    def s_cont(self):
        self.rows.append("Can't CONTINUE")

    def s_list(self):
        self.rows += self.listing()
        raise Ready

    def s_print(self):
        if self.next() == "#":
            return super().s_print()
        line = ""
        while not self.end():
            line += self.text(self.value()) if self.next() != ";" else self.take()[1:]
        self.rows.append(line.strip())

    # the three words
    def file(self):
        name = self.value()
        if not isinstance(name, str):
            raise Err(MISMATCH)
        drive, key = self.device(name)
        return drive, None if key is None else file_name(key, self.alt)

    def option(self, letter):
        if self.end():
            return False
        self.take(",")
        if self.next() != letter:
            raise Err(24 if self.end() and "missing-is-24" in self.alt else SYNTAX)
        self.take()
        if not self.end():
            raise Err(SYNTAX)
        return True

    def not_open(self, key):
        if any(file_name(f.name) == key for f in self.files.values() if f.name) and "twice-is-fine" not in self.alt:
            raise Err(IN_USE)

    def s_save(self):
        drive, key = self.file()
        if "old-goes-first" in self.alt and key in self.disk:
            self.disk[key] = []
        text = self.option("A")
        if key is None:
            if drive == kopn_model.DEVICES["GRP"]:
                raise Err(FCALL)
            if drive == kopn_model.DEVICES["LPT"] and "all-on-the-screen" not in self.alt:
                self.paper += "".join(x + "\r\n" for x in self.listing())
            else:
                self.rows += self.listing()
            raise Ready
        self.not_open(key)
        if text and "always-codes" not in self.alt:
            self.disk[key] = list("".join(x + "\r\n" for x in self.listing()) + "\x1a")
            if "text-goes-on" not in self.alt:
                raise Ready
        else:
            self.disk[key] = [chr(x) for x in (b"" if "no-mark" in self.alt else b"\xff") + self.image()]

    def found(self, key):
        if key is None:
            raise Err(FCALL if "device-is-5" in self.alt else NAME)
        self.not_open(key)
        if key not in self.disk:
            raise Err(MISSING_FILE)

    def s_load(self):
        key = self.file()[1]
        if "disk-first" in self.alt:
            self.found(key)
        run = self.option("R")
        self.found(key)
        files = self.files
        if run and "always-closes" not in self.alt or "never-closes" in self.alt:
            self.files = {}
        else:
            self.close_all()
        self.forget()
        try:
            if self.disk[key][:1] == ["\xff"]:
                self.over("".join(self.disk[key][1:]).encode("latin-1"))
            else:
                self.lines = dict(self.lines) if "adds" in self.alt else {}
                self.read_text(key)
        finally:
            self.files = files if self.files is not files else self.files
        if run and "never-runs" not in self.alt:
            self.s_run()
        if "goes-on" not in self.alt:
            raise Ready

    def s_merge(self):
        key = self.file()[1]
        if "disk-first" in self.alt:
            self.found(key)
        if self.next() == "," and "options" in self.alt:
            self.t = []
        if not self.end():
            raise Err(SYNTAX)
        self.found(key)
        if self.disk[key][:1] == ["\xff"]:
            if "loads-codes" not in self.alt:
                raise Err(MODE)
            self.over("".join(self.disk[key][1:]).encode("latin-1"))
            raise Ready
        self.lines = {} if "replaces-all" in self.alt else dict(self.lines)
        files = self.files
        if "never-closes" in self.alt:
            self.files = {}
        self.read_text(key)
        self.files = files
        if "goes-on" not in self.alt:
            raise Ready


STATEMENTS = {"PRINT": Model.s_print, "OPEN": Model.s_open, "CLOSE": Model.s_close, "SAVE": Model.s_save, "LOAD": Model.s_load, "MERGE": Model.s_merge, "NEW": Model.s_new, "LIST": Model.s_list, "RUN": Model.s_run, "CONT": Model.s_cont,
              "END": Model.s_end, "BEEP": lambda self: None, "ONERRORGOTO": lambda self: self.value()}


def run(c, alt=frozenset()):
    m = Model(c, alt)
    m.run()
    before = {file_name(k): v for k, v in kprg.FILES.items()}
    files = {k: "".join(v).encode("latin-1") for k, v in m.disk.items()} if c.kw == "SAVE" else {}
    return m.shown, m.paper if c.kw == "SAVE" else "", sorted(kopn.line(k, v) for k, v in files.items() if before.get(k) != v)


def ok(c, alt=frozenset()):
    return run(c, alt) == (c.shown, c.paper, c.files)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kprg.load().items()}


NAMES = "The name follows the rules of OPEN. An empty one and one with * or ? are error 56 (Bad file name), a drive that is not there is error 62 (Bad drive name), a number is error 13 (Type mismatch)."
FORM = "Nothing behind the word is error 24 (Missing operand). Other wrong forms are error 2 (Syntax error), also a comma with nothing behind it."
TEXT = {
    "SAVE": {
        "file": ("What it does", "SAVE writes the byte &HFF and then the program as it stands in memory, with the addresses of the lines. A file of that name is replaced. The statements behind it run."),
        "text": ("What it does", "With ,A the file is the text that LIST shows, each line with CR and LF behind it, and &H1A at the end. This ends the program or the typed line; the variables stay."),
        "device": ("What it does", "To CRT: and LPT: SAVE writes the text of the program, with or without ,A, and ends the program as well. GRP: is error 5 (Illegal function call) on a text screen; on a drawing screen the text is drawn."),
        "channels": ("What it does", "Open files and the variables stay as they are. A file that is open is error 54 (File already open)."),
        "name": ("Errors", NAMES),
        "form": ("Errors", FORM + " The only letter behind the comma is A."),
        "order": ("Errors", "First the name is checked, then the rest of the statement. A file of that name stays as it was when there is an error."),
    },
    "LOAD": {
        "program": ("What it does", "LOAD puts the program of the file in the place of the one in memory, clears the variables and ends. Nothing behind it runs. A program file that was cut off lies over the start of the old program: what is behind its last byte is what was there."),
        "text": ("What it does", "A file that does not start with &HFF is read as text, and each line goes in as a typed one does. A CR ends a line, an LF is left out, and an empty line does nothing. The first &H1A ends the file. A line number that would pass 65529 stops before that digit."),
        "direct": ("What it does", "A line without a number ends it with error 57 (Direct statement in file). The lines before it stay. ON ERROR does not get this error."),
        "run": ("What it does", "With ,R the program runs when it is in."),
        "channels": ("What it does", "All open files are closed, but with ,R they stay open. After an error in the statement they stay open too. A file that is open itself is error 54 (File already open)."),
        "name": ("Errors", NAMES + " CRT:, LPT: and GRP: are error 56 too. A file that is not there is error 53 (File not found), and the program and the variables stay."),
        "form": ("Errors", FORM + " The only letter behind the comma is R."),
        "order": ("Errors", "First the name is checked, then the rest of the statement, and last whether the file is there."),
    },
    "MERGE": {
        "lines": ("What it does", "MERGE reads a text file, and each line goes in as a typed one does: a new number adds a line, a number that is there replaces it, and a number alone takes the line away; if there is no such line it ends with error 8 (Undefined line number). The lines are read as LOAD reads them."),
        "ends": ("What it does", "It ends the program or the typed line. The first line that goes in clears the variables; a file without lines leaves them."),
        "kind": ("What it does", "A file that starts with &HFF is error 61 (Bad file mode), and nothing changes. A line without a number ends it with error 57 (Direct statement in file), and the lines before it stay."),
        "channels": ("What it does", "The first line that goes in closes all open files. A file that is open itself is error 54 (File already open)."),
        "name": ("Errors", NAMES + " CRT:, LPT: and GRP: are error 56 too. A file that is not there is error 53 (File not found)."),
        "form": ("Errors", FORM + " MERGE has no options."),
        "order": ("Errors", "First the name is checked, then the rest of the statement, and last whether the file is there."),
    },
}


def rules(kw):
    heads = list(dict.fromkeys(head for head, _ in TEXT[kw].values()))
    return [Rule(f"R-{kw}-{law.upper()}", f"{1 + heads.index(head)}. {head}", text, by(law), ok) for law, (head, text) in TEXT[kw].items()]
