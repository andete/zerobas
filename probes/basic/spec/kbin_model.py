#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of BLOAD and BSAVE (docs/spec-method.md §3a), with the model that says what each of kbin.py's cases must give: the errors, V, V$, the bytes at &HD000 and &HD100
and the case's own files on the disk. A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls."""
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kbin  # noqa: E402
import kopn  # noqa: E402
import kopn_model  # noqa: E402
from kfil_model import Cell  # noqa: E402
from kmem_model import FCALL, MISMATCH, OVERFLOW, SYNTAX, Err, by  # noqa: E402
from kopn_model import IN_USE, MISSING_FILE, MODE, NAME, OWN, file_name  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kbin.OUTPUTS for k in kbin.CASES}
OUTPUTS_DESC = "the errors' numbers one after the other, V, V$, the bytes at &HD000-&HD00F and &HD100-&HD107, and the case's own files on the disk"
TOKEN = re.compile(r"&H[0-9A-F]+|VPEEK|VPOKE|BLOAD|BSAVE|XY|Q5|" + kopn_model.TOKEN.pattern)
MEMORY = 0xD000


class Model(kopn_model.Model):
    WORDS = {**kopn_model.Model.WORDS, "BLOAD": "bload", "BSAVE": "bsave", "VPOKE": "vpoke"}

    def __init__(self, c, alt):
        super().__init__(c, alt)
        parts = re.sub(r"(&H[0-9A-F]+) (?=\w)", r"\1?", c.text).split('"')          # a blank ends a hexadecimal number
        self.t = [m[0] for m in TOKEN.finditer('"'.join(p.replace(" ", "").upper() if i % 2 == 0 else p for i, p in enumerate(parts)))]
        self.disk = {file_name(k): list(v.decode("latin-1")) for k, v in kbin.FILES.items()}
        if '"@C"' in c.text:
            self.disk[file_name(OWN + "C")] = list("OLD\r\n")
        self.numbers |= {"Q": 256, "F": 4, "R": 1, "S": 2}
        self.memory, self.video = {MEMORY + i: 46 for i in range(512)}, {0x1000 + i: 46 for i in range(8)}

    def factor(self):
        x = self.next()
        if x[:2] == "&H":
            y = int(self.take()[2:], 16)
            return y - 65536 * (y > 32767)
        if x in ("XY", "Q5"):
            self.take()
            return 0.
        if x in ("PEEK", "VPEEK"):
            self.take()
            self.take("(")
            at = int(self.value()) % 65536
            self.take(")")
            return self.memory[at] if x == "PEEK" else self.video[at]
        return super().factor()

    def address(self):
        x = self.number(self.value())
        if not -32768 <= x < 65536:
            raise Err(FCALL if "one-error" in self.alt else OVERFLOW)
        if x > 32767 and "fraction-goes" not in self.alt:
            x -= 65536
        return int(x) % 65536

    def file(self):
        name = self.value()
        if not isinstance(name, str):
            raise Err(MISMATCH)
        drive, key = self.device(name.replace("@", OWN))
        if key is None:
            if "device-is-file" in self.alt:
                return ""
            raise Err(NAME)
        return file_name(key)

    def s_vpoke(self):
        at = int(self.value())
        self.take(",")
        self.video[at] = int(self.value())

    def s_bload(self):
        key, flag, offset = self.file(), "", 0
        if "disk-first" in self.alt and key not in self.disk:
            raise Err(MISSING_FILE)
        if self.next() == ",":
            self.take()
            comma = True
            if self.next()[0:1] in ("R", "S"):
                flag = self.take()
                if flag[1:]:
                    raise Err(SYNTAX)
                comma = self.next() == ","
                if comma:
                    self.take()
            if comma:
                offset = self.address()
        if not self.end():
            raise Err(SYNTAX)
        if any(f.name == key for f in self.files.values()):
            raise Err(IN_USE)
        if key not in self.disk:
            raise Err(MISSING_FILE)
        data = [ord(x) for x in self.disk[key]]
        if data[:1] != [254] and "any-file" not in self.alt:
            raise Err(MODE)
        start, end, go = (sum(x << 8 * i for i, x in enumerate(data[n:n + 2])) for n in (1, 3, 5))
        data = data[7:] if "whole-file" in self.alt else data[7:7 + max(0, end - start + 1)]
        for i, x in enumerate(data):
            at = (start + i + ("one-further" in self.alt) + (0 if "bytes-stay" in self.alt else offset)) % 65536
            if flag == "S" and "no-wrap" not in self.alt:
                at = 0x1000 + (at - 0x1000) % 16384
            (self.video if flag == "S" else self.memory)[at] = x
        at = start if "runs-the-start" in self.alt else (go + offset) % 65536
        if flag == "R" and [self.memory.get(at + i) for i in range(5)] == list(kbin.COUNT):
            self.memory[0xD100] += 1

    def s_bsave(self):
        key = self.file()
        self.take(",")
        start = self.address()
        self.take(",")
        end = self.address()
        if end < start and "range-last" not in self.alt:
            raise Err(FCALL)
        video, go = False, start
        if self.next() == ",":
            self.take()
            if self.next()[:1] == "S":
                if self.take()[1:]:
                    raise Err(SYNTAX)
                video = True
            else:
                go = self.address()
        if not self.end():
            raise Err(SYNTAX)
        if (end < start or not video and start < 0x8000) and "any-range" not in self.alt:
            raise Err(FCALL)
        if any(f.name == key for f in self.files.values()):
            raise Err(IN_USE)
        if "start-is-run" in self.alt:
            go = start
        data = [254, start % 256, start >> 8, end % 256, end >> 8, go % 256, go >> 8]
        for at in range(start, end + ("without-the-last" not in self.alt)):
            data.append(self.video.get(0x1000 + (at - 0x1000) % 16384, 0) if video and "always-memory" not in self.alt else self.memory.get(at, 0))
        self.disk[key] = [chr(x) for x in data]


def run(c, alt=frozenset()):
    m = Model(c, alt)
    e = m.run()
    for n in list(m.files):
        m.end_file(n)
    memory = "".join(f"{m.memory[MEMORY + i]:02X}" for i in range(16)) + " " + "".join(f"{m.memory[0xD100 + i]:02X}" for i in range(8))
    return e, m.v, m.strings.get("V$", Cell()).get().encode("latin-1").hex().upper(), memory, sorted(
        kopn.line("@" + k[2:], "".join(v).encode("latin-1")) for k, v in m.disk.items() if k.startswith(OWN))


def ok(c, alt=frozenset()):
    e, v, text, memory, files = run(c, alt)
    return (e, text, memory, files) == (c.err, c.string, c.memory, c.files) and math.isclose(v, c.value, rel_tol=1e-12)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kbin.load().items()}


ADDRESS = "An address is -32768 to 65535, past that it is error 6; a string is error 13. A negative one stands for that number + 65536. It is rounded to six digits, and a fraction that is left is cut off, above 32767 it goes up: 53248.1 is 53249."
NAMES = "The name follows the rules of OPEN. An empty one, one with * or ?, and CRT:, LPT: or GRP: are error 56, a drive that is not there is error 62, a number is error 13."
TEXT = {
    "BLOAD": {
        "place": ("What it does", "BLOAD puts the bytes of the file at the start address that the file names, and the program goes on. Files that are open stay open; one that is open itself is error 54."),
        "length": ("What it does", "It loads up to the end address in the file. What the file has behind that is left out, a file that ends sooner is no error, and an end below the start loads nothing."),
        "offset": ("What it does", "The number behind the comma is added to the start, the end and the run address, and the sum goes round at 65536."),
        "run": ("What it does", "With ,R the code at the run address is called when the file is in. The program goes on after it. An offset may follow the R behind another comma."),
        "video": ("What it does", "With ,S the bytes go to video memory. The addresses go round at 16384. An offset may follow here too."),
        "head": ("Errors", "A file whose first byte is not &HFE, and an empty one, is error 61, with ,R and ,S too."),
        "name": ("Errors", NAMES + " A file that is not on the disk is error 53."),
        "number": ("Errors", ADDRESS),
        "form": ("Errors", "Nothing behind BLOAD or behind a comma is error 24, other wrong forms are error 2. An R or S right behind the first comma is always the option, so a variable R needs brackets there. Behind an offset there is no option."),
        "order": ("Errors", "First the name is checked, then the rest of the statement, and last whether the file is there."),
    },
    "BSAVE": {
        "file": ("What it does", "BSAVE makes a file of &HFE, the start, end and run addresses with the low byte first, and the bytes from start up to end, that one too. A file of that name is replaced; one that is open is error 54."),
        "exec": ("What it does", "The third address is the run address. Without it the file gets the start address there. R is a variable here."),
        "video": ("What it does", "With ,S the bytes come from video memory, where the addresses go round at 16384. The file keeps the addresses as they were given."),
        "range": ("Errors", "An end below the start is error 5, and so is a start below &H8000 without ,S."),
        "number": ("Errors", ADDRESS),
        "name": ("Errors", NAMES),
        "form": ("Errors", "Nothing behind BSAVE or behind a comma is error 24, other wrong forms are error 2. An S right behind the third comma is always the option, and nothing may follow it."),
        "order": ("Errors", "First the name is checked, then the two addresses, then whether the end is below the start, then the rest of the statement. A file of that name stays as it was when there is an error."),
    },
}


def rules(kw):
    heads = list(dict.fromkeys(head for head, _ in TEXT[kw].values()))
    return [Rule(f"R-{kw}-{law.upper()}", f"{1 + heads.index(head)}. {head}", text, by(law), ok) for law, (head, text) in TEXT[kw].items()]
