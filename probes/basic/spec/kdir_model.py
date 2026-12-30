#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of KILL, NAME, COPY, FILES and LFILES (docs/spec-method.md §3a), with the model that says what each of kdir.py's cases must give: what the screen shows after each
command, what the printer got and the disk's directory. A rule holds when the model gives what was recorded; `alt` switches one law off, for the controls."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kdir  # noqa: E402
import kopn  # noqa: E402
import kopn_model  # noqa: E402
import kprg_model  # noqa: E402
from kfil_model import Cell  # noqa: E402
from kmem_model import FCALL, MISMATCH, OVERFLOW, SYNTAX, Err, by  # noqa: E402
from kopn_model import DRIVE, MISSING_FILE, NAME, file_name  # noqa: E402
from kprg_model import Ready  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kdir.OUTPUTS for k in kdir.CASES}
OUTPUTS_DESC = "what the screen shows after each command, what the printer got, and the disk's directory in its order: the name of a file that is as it was, `-` for a free place, and with a new or changed file its length, contents, attributes and hour"
STILL_OPEN, EXISTS, ACROSS = 64, 65, 71
SAYS = {**kprg_model.SAYS, OVERFLOW: "Overflow", STILL_OPEN: "File still open", EXISTS: "File already exists", ACROSS: "Rename across disk"}
TOKEN = re.compile(r"KILL|NAME|COPY|LFILES|FILES|LPRINT|WIDTH|DSKF|LPOS|POS|" + kprg_model.TOKEN.pattern)
WILD, UNSEEN = "\ue010", 0x1E               # hidden, system, label, directory


def pattern(text):
    """the eleven characters of a name as typed, with ? for * and ?"""
    stem, dot, ext = text.partition(".")
    for size in (8, 3):
        part = stem if size == 8 else ext
        if "*" in part:
            at = part.index("*")
            part = part[:at] + WILD * (size - at)
        stem, ext = (part, ext) if size == 8 else (stem, part)
    return file_name((stem + dot + ext).replace("?", WILD), {"lower-case-stays"}).replace(WILD, "?")


def fits(form, name):
    return all(a in ("?", b) for a, b in zip(form.upper(), name.upper()))


def filled(form, name):
    return "".join(b if a == "?" else a for a, b in zip(form, name))


class Entry:
    def __init__(self, name, data, attributes=0, hour="new"):
        self.name, self.data, self.attributes, self.hour = name, data, attributes, hour
        self.blocks = max(1, -(-len(data) // 1024))

    def seen(self):
        return not self.attributes & UNSEEN


class Directory(list):
    """the places of the directory, None for a free one, as the model of OPEN wants its files"""
    alt = frozenset()

    def entry(self, name):
        return next((e for e in self if e and e.seen() and e.name == name), None)

    def __contains__(self, name):
        return self.entry(name) is not None

    def make(self, name):
        e = Entry(name, [])
        if any(x is None for x in self) and "always-behind" not in self.alt:
            self[self.index(None)] = e
        else:
            self.append(e)
        return e

    def setdefault(self, name, data):
        return (self.entry(name) or self.make(name)).data


class Model(kprg_model.Model):
    TOKEN = TOKEN

    def __init__(self, c, alt):
        super().__init__(c, alt)
        Directory.alt = alt
        self.disk = Directory(Entry(file_name(k), list(v.decode("latin-1")), kdir.ATTRIBUTES.get(k, 0), i) for i, (k, v) in enumerate(kdir.FILES.items()))
        self.screen, self.width, self.typed = "", 40, c.lines

    def run(self):
        for x in self.typed:
            if x[0].isdigit():
                self.line(x)
                continue
            self.screen = ""
            try:
                self.do(x)
            except Ready:
                pass
            except Err as e:
                self.fresh()
                self.screen += SAYS[e.args[0]]
            rows = [y.strip() for y in self.screen.split("\n") if y.strip()]
            self.shown.append(([x[40:].strip()] if len(x) > 40 else []) + rows[self.width < 40:])

    def do(self, text):
        parts = re.split(r'("[^"]*")', text.replace("T O", "T?O"))
        self.t = [m[0] for m in self.TOKEN.finditer("".join(x if x[:1] == '"' else x.replace(" ", "") for x in parts))]
        while self.t:
            x = self.take()
            if x in self.STATEMENTS:
                self.STATEMENTS[x](self)
            else:
                self.take("=")
                y = self.value()
                if (x[-1] == "$") != isinstance(y, str):
                    raise Err(MISMATCH)
                if x[-1] == "$":
                    self.strings[x] = Cell(y)
                else:
                    self.numbers[x] = y
            if self.next():
                self.take(":")

    # the screen
    def fresh(self):
        if self.screen and self.screen[-1] != "\n":
            self.screen += "\n"

    def column(self):
        return len(self.screen) - self.screen.rfind("\n") - 1

    def factor(self):
        x = self.next()
        if x not in ("DSKF", "POS", "LPOS"):
            return super().factor()
        self.take()
        self.take("(")
        self.value()
        self.take(")")
        return self.column() if x == "POS" else 0 if x == "LPOS" else 713 - sum(e.blocks for e in self.disk if e)

    def s_print(self, paper=False):
        if self.next() in ("#", "?"):
            return super().s_print()
        line = "\r\n"
        while not self.end():
            if self.next() == ";":
                line = self.take()[1:]
                continue
            x, line = self.text(self.value()), "\r\n"
            if paper:
                self.paper += x
            else:
                if self.column() + len(x) > self.width:
                    self.fresh()
                self.screen += x
        if paper:
            self.paper += line
        elif line:
            self.screen += "\n"

    def s_width(self):
        self.width = int(self.value())

    # names
    def name(self, alone=False):
        """the drive (0 or 1; 2 is B:) and the eleven characters as typed; `alone`: a drive without a name is every file"""
        x = self.value()
        if not isinstance(x, str):
            raise Err(MISMATCH)
        head, colon, rest = x.partition(":")
        if not colon:
            head, rest = "@", x
        if head.upper() in kopn_model.DEVICES:
            raise Err(NAME if "device-is-56" in self.alt else DRIVE)
        if len(head) != 1:
            raise Err(NAME)
        if head.upper() not in "@AB":
            raise Err(DRIVE)
        if alone and x and not rest.strip() and (colon or x.strip() == ""):
            return head.upper(), "?" * 11
        return head.upper(), pattern(rest)

    def not_open(self, form):
        for f in self.files.values():
            if all(a in ("?", b) for a, b in zip(*((form.upper(), f.name.upper()) if "any-spelling" in self.alt else (form, f.name)))) and "open-is-fine" not in self.alt:
                raise Err(STILL_OPEN)

    def found(self, form):
        hits = [e for e in self.disk if e and (e.seen() or "sees-hidden" in self.alt) and fits(form, e.name)]
        if not hits:
            raise Err(MISSING_FILE)
        return hits[:1] if "only-the-first" in self.alt else hits

    def ends(self):
        if not self.end():
            raise Err(SYNTAX)

    # the words
    def s_kill(self):
        _, form = self.name()
        if "disk-first" in self.alt:
            self.found(form)
        self.ends()
        self.not_open(form)
        for e in self.found(form):
            self.disk[self.disk.index(e)] = None

    def s_name(self):
        _, old = self.name()
        if "disk-last" not in self.alt:
            self.not_open(old)
            self.found(old)
        self.take("AS")
        drive, new = self.name()
        if drive == "B":
            raise Err(ACROSS)
        if "end-first" in self.alt:
            self.ends()
        self.not_open(old)
        for e in self.found(old):
            name = filled(new, e.name).upper()
            if any(x and x.name == name and (x.seen() or "hidden-is-free" not in self.alt) for x in self.disk) and "name-twice" not in self.alt:
                raise Err(EXISTS)
            e.name = name
        self.ends()

    def s_copy(self):
        _, form = self.name(alone=True)
        self.not_open(form)
        to = "?" * 11
        if "disk-first" in self.alt:
            self.found(form)
        if not self.end():
            self.take("TO")
            _, to = self.name(alone=True)
            self.not_open(to)
            self.ends()
        self.found(form)
        i, once = 0, "walks-the-old-list" in self.alt and len(self.disk)
        while i < (once or len(self.disk)):
            e = self.disk[i]
            i += 1
            if not e or not e.seen() or not fits(form, e.name):
                continue
            name = filled(to, e.name)
            if (name.upper() if "small-is-the-same" in self.alt else name) == e.name and "onto-itself" not in self.alt:
                raise Err(FCALL)
            data, hour = e.data[:], e.hour
            made = self.disk.entry(name.upper()) or self.disk.make(name.upper())
            made.data, made.attributes, made.hour = data, 0, hour if data and "date-is-new" not in self.alt else "new"
            made.blocks = -(-len(data) // 1024)
            if "only-the-first" in self.alt:
                break

    def entries(self):
        if self.end():
            form = "?" * 11
        else:
            _, form = self.name(alone=True)
        if "end-first" in self.alt:
            self.ends()
        return [f"{e.name[:8]}{'.' if e.name[8:].strip() or 'always-a-dot' in self.alt else ' '}{e.name[8:]} " for e in self.found(form)]

    def s_files(self):
        got = self.entries()
        if "same-row" not in self.alt:
            self.fresh()
        for x in got:
            if self.column() + 12 > self.width or "one-a-row" in self.alt:
                self.fresh()
            self.screen += x
        self.ends()

    def s_lfiles(self):
        for x in self.entries():
            self.paper += x + ("" if "rows-as-files" in self.alt else "\r\n")
        self.ends()


STATEMENTS = {**kprg_model.STATEMENTS, "PRINT": Model.s_print, "?": Model.s_print, "LPRINT": lambda self: self.s_print(True), "WIDTH": Model.s_width, "KILL": Model.s_kill, "NAME": Model.s_name, "COPY": Model.s_copy, "FILES": Model.s_files,
              "LFILES": Model.s_lfiles, "LINEINPUT": Model.s_lineinput}
Model.STATEMENTS = STATEMENTS


def run(c, alt=frozenset()):
    m = Model(c, alt)
    m.run()
    was = {file_name(k): (list(v.decode("latin-1")), kdir.ATTRIBUTES.get(k, 0), i) for i, (k, v) in enumerate(kdir.FILES.items())}
    return m.shown, m.paper, ["-" if not e else e.name.rstrip() if was.get(e.name) == (e.data, e.attributes, e.hour)
                              else f"{kopn.line(e.name, ''.join(e.data).encode('latin-1'))}\t{e.attributes}\t{e.hour}" for e in m.disk]


def ok(c, alt=frozenset()):
    return run(c, alt) == (c.shown, c.paper, c.files)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kdir.load().items()}


NAMES = "A name is at most eight characters, a dot and three more, in capitals or small letters; what is too long for the first part goes on in the second, and the rest is left out. A dot behind the first or second character of the second part is error 56, as in A.B.C and in ABCDEFGHI.T, where the I stands there already; A..B is A.B. An empty name, one with nothing in front of the dot, with a blank in front of a character of the same part or with one of `\" + , / ; = [ ] \\` is error 56 (Bad file name). A drive that is not there is error 62 (Bad drive name), and so are CRT:, LPT: and GRP:. A number is error 13 (Type mismatch)."
UNSEEN_FILES = "Hidden and system files are not seen."
FORM = "Nothing where a name must come (behind the word, AS or TO) is error 24 (Missing operand), other wrong forms are error 2 (Syntax error)."
MANY = "A ? stands for any character, or for none behind the end of the name, and * for all that is left of its part of the name, whatever is written behind it."
OPEN = "is error 64 (File still open), and nothing changes. The name is compared as it was typed at OPEN, so a.txt is not A.TXT here."
LISTS = {
    "list": ("What it does", "It lists the files that fit the name, in the order of the directory. " + MANY + " Without a name, with a drive alone or with only blanks it lists all files. " + UNSEEN_FILES),
    "name": ("Errors", NAMES + " When no file fits it is error 53 (File not found)."),
    "form": ("Errors", "Other forms are error 2 (Syntax error). What is wrong behind the name is found after the list."),
    "order": ("Errors", "First the name is checked, then whether a file fits, and last the rest of the statement."),
}
TEXT = {
    "KILL": {
        "one": ("What it does", "KILL takes a file out of the directory. Its place there and its room on the disk are free at once. A read-only file goes too. " + UNSEEN_FILES),
        "many": ("What it does", MANY + " Every file that fits goes."),
        "open": ("Errors", "A name that fits an open file " + OPEN),
        "name": ("Errors", NAMES + " A drive alone is error 56. When no file fits it is error 53 (File not found)."),
        "form": ("Errors", FORM),
        "order": ("Errors", "First the name is checked, then the rest of the statement, and last whether a file fits."),
    },
    "NAME": {
        "one": ("What it does", "NAME gives a file another name. It stays at its place in the directory, with its contents, date and attributes. " + UNSEEN_FILES),
        "taken": ("Errors", "A new name that is there already is error 65 (File already exists), its own too, and that of a hidden or system file."),
        "many": ("What it does", MANY + " Every file that fits gets a new name, one after the other. A ? or * in the new name takes the characters of the old one. The first new name that is there already ends it with error 65, and the files before it keep their new names."),
        "open": ("Errors", "An old name that fits an open file " + OPEN + " This comes before everything behind the old name."),
        "name": ("Errors", NAMES + " This holds for both names. The other drive in the new name is error 71 (Rename across disk). When no file fits the old name it is error 53 (File not found)."),
        "form": ("Errors", FORM + " What is wrong behind the new name is found when the files have their new names."),
        "order": ("Errors", "First the old name is checked, then whether a file fits it, then AS and the new name, then whether that is free, and last the rest of the statement."),
    },
    "COPY": {
        "one": ("What it does", "COPY makes a file with the contents and the date of the other one. It goes to the first free place of the directory. A copy of an empty file gets the date of the moment. A read-only file gives a copy that is not. " + UNSEEN_FILES),
        "over": ("What it does", "A file that has the new name gets the contents, the date and no attributes, and keeps its place. The name of a hidden file is free: there are two files of that name then."),
        "itself": ("Errors", "A file onto itself is error 5 (Illegal function call): the same name behind TO in capitals, a drive alone there, or no TO at all."),
        "small": ("Errors", "With a small letter in the name behind TO there is no error 5, and the file is written over itself. A small file is as before then."),
        "many": ("What it does", MANY + " The files that fit are copied one after the other. A ? or * in the new name takes the characters of the old one. A copy that fits the first name itself has its turn too."),
        "open": ("Errors", "A name that fits an open file, on either side, " + OPEN),
        "name": ("Errors", NAMES + " This holds for both names. When no file fits the first it is error 53 (File not found)."),
        "form": ("Errors", FORM),
        "order": ("Errors", "First the names are checked, each with whether it is open, then the rest of the statement, then whether a file fits, and last whether it is the same file."),
    },
    "FILES": {**LISTS, "place": ("What it does", "The list starts on a new row when the cursor is not at the start of one. Each name takes thirteen columns: eight, a dot, three and a blank; without a second part there is a blank for the dot. A name goes to the next row when its twelve characters do not fit. The cursor stays behind the last one.")},
    "LFILES": {**LISTS, "place": ("What it does", "Each name goes to the printer on a line of its own, with a blank behind it. The first one goes on where the printer is. The statements behind it write to the screen again.")},
}


def rules(kw):
    heads = sorted(dict.fromkeys(head for head, _ in TEXT[kw].values()), reverse=True)
    laws = sorted(TEXT[kw].items(), key=lambda x: heads.index(x[1][0]))
    return [Rule(f"R-{kw}-{law.upper()}", f"{1 + heads.index(head)}. {head}", text, by(law), ok) for law, (head, text) in laws]
