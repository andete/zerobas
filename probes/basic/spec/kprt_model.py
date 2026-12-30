#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The rules of PRINT, LPRINT and KEY (docs/spec-method.md §3a), with the model that says what each of kprt.py's cases must give: the error, V, the columns and the row, and every
character on the screen and on paper. The numbers and their errors are kmem_model.py's. A rule holds when the model gives what was recorded; `alt` switches one law off, for
the controls."""
import os
import re
import sys
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kmem_model  # noqa: E402
import kprt  # noqa: E402
from kmem_model import FCALL, MISMATCH, MISSING, SYNTAX, Err  # noqa: E402
from spec_rules import Rule  # noqa: E402

OUTPUTS = {k: kprt.OUTPUTS for k in kprt.CASES}
OUTPUTS_DESC = "each case's error, V, the columns and the row, the paper, and the screen"
VARS = {"A$": "AB", "A": 5, "A%": 3, "X": 0, "TAB": 0}
WORDS = ["LPRINT", "PRINT", "USING", "TAB(", "SPC(", "TAB", "SPC", "LPOS", "STRING$", "CHR$", "KEY", "LIST", "ON", "OFF", "STOP", "CLS", "WIDTH", "LOCATE", "SCREEN", "TO", "&B[01]+"]
TOKEN = re.compile(r'\s*(&H[0-9A-F]+|(?:\d+\.?\d*|\.\d+)(?:E[+-]?\d+)?!?|"[^"]*"?|' + "|".join(w if w[0] == "&" else re.escape(w) for w in WORDS) + r"|[A-Z][%$#!]?|.)")


def number(x, top=13):
    """a number as PRINT writes it, without the blanks"""
    d = Decimal(repr(x))
    if not d:
        return "0"
    e = d.adjusted()
    d = d.quantize(Decimal(1).scaleb(e - 13), ROUND_HALF_UP)
    sign, digits, e = "-" if d < 0 else "", "".join(map(str, d.as_tuple().digits)).rstrip("0"), d.adjusted()
    if e > top or e < -2:
        return f"{sign}{digits[0]}{'.' + digits[1:] if digits[1:] else ''}E{'-' if e < 0 else '+'}{abs(e):02d}"
    if e < 0:
        return f"{sign}.{'0' * (-e - 1)}{digits}"
    digits = digits.ljust(e + 1, "0")
    return f"{sign}{digits[:e + 1]}{'.' + digits[e + 1:] if digits[e + 1:] else ''}"


class Field:
    """a field for a number at position i of a format; .size 0: there is none"""
    def __init__(self, f, i):
        self.size, j = 0, i
        self.plus = f[j:j + 1] == "+"
        j += self.plus
        self.stars, self.money = f.startswith("**", j), False
        self.columns = 2 if self.stars else 0
        j += self.columns
        if self.stars and f[j:j + 1] == "$":
            self.money, self.columns, j = True, 3, j + 1
        elif f.startswith("$$", j):
            self.money, self.columns, j = True, 2, j + 2
        if not self.columns and not re.match(r"\.?#", f[j:]):
            return
        n = re.match(r"[#,]*", f[j:])[0]
        self.comma, self.columns, j = "," in n, self.columns + len(n), j + len(n)
        self.point = f[j:j + 1] == "."
        d = re.match(r"#*", f[j + 1:])[0] if self.point else ""
        self.decimals, j = len(d), j + self.point + len(d)
        self.power = f.startswith("^^^^", j)
        j += 4 * self.power
        self.after = "" if self.plus or f[j:j + 1] not in ("+", "-") else f[j]
        self.size = j + len(self.after) - i

    def width(self):
        return self.plus + self.columns + self.point + self.decimals

    def write(self, x, alt):
        x = Decimal(repr(x))
        minus, x, tail = x < 0, abs(x), ""
        half = ROUND_HALF_EVEN if "half-even" in alt else ROUND_HALF_UP
        if self.power:
            before = self.columns - (not self.plus and not self.after and "no-sign-column" not in alt)
            e = x.adjusted() + 1 if x else before
            n = int(x.scaleb(before + self.decimals - e).quantize(Decimal(1), half))
            if n == 10 ** max(0, before + self.decimals) and x:
                n, e = n // 10, e + 1
            tail = f"E{'-' if e < before else '+'}{abs(e - before):02d}"
        else:
            n = int(x.scaleb(self.decimals).quantize(Decimal(1), half))
        digits = str(n).rjust(self.decimals + 1, "0")
        whole, part = digits[:len(digits) - self.decimals], digits[len(digits) - self.decimals:]
        whole = f"{int(whole):,}" if self.comma else whole
        sign = "-" if minus and not self.after else "+" if self.plus else ""
        body = sign + "$" * self.money + whole + "." * self.point + part
        if whole == "0" and self.decimals and len(body) > self.width():
            body = sign + "$" * self.money + "." + part
        over = "%" if len(body) > self.width() and "no-percent" not in alt else ""
        end = "" if not self.after else "-" if minus else "+" if self.after == "+" else " "
        return over + body.rjust(self.width(), "*" if self.stars else " ") + tail + end


class Model(kmem_model.Model):
    def __init__(self, c, alt):
        super().__init__("", alt)
        self.t, self.word = TOKEN.findall(c.text), c.kw
        self.columns, self.y, self.x, self.pos, self.lpos, self.paper, self.line = 40, 0, 0, 0, 0, "", False   # pos: POS(0), x: the cursor
        self.keys = [f"a{i}".ljust(16, "\0") for i in range(1, 11)]
        self.empty()

    # the text
    def end(self):
        return self.next() in ("", ":", "'")

    def operand(self):
        if self.end():
            raise Err(SYNTAX if "missing-is-syntax" in self.alt else MISSING)

    def value(self):
        x = self.sum()
        while self.next() == "=":
            self.take()
            x = -int(x == self.sum())
        return x

    def sum(self):
        x = self.product()
        while self.next() in ("+", "-"):
            op = self.take()
            y = self.product()
            if isinstance(x, str) != isinstance(y, str):
                raise Err(MISMATCH)
            x = x + y if op == "+" else x - y
        return x

    def factor(self):
        x = self.next()
        if x in VARS:
            return VARS[self.take()]
        if x[:2] == "&B":
            return int(self.take()[2:], 2)
        if x[:1] == '"':
            return self.take().strip('"')
        if x and re.fullmatch(r"[\d.]+(E[+-]?\d+)?!?", x) and x != ".":
            return float(self.take().rstrip("!"))
        if x in ("STRING$", "CHR$", "LPOS"):
            self.take()
            self.take("(")
            y = self.value()
            if x == "STRING$":
                self.comma()
                y = chr(int(self.value())) * int(y)
            self.take(")")
            return self.lpos if x == "LPOS" else chr(int(y)) if x == "CHR$" else y
        return super().factor()

    # the screen
    def empty(self):
        self.grid = [[" "] * 40 for _ in range(24)]
        self.show_keys()

    def rows(self):
        return 23 if self.line else 24

    def cell(self, y, x, ch):
        self.grid[y][(41 - self.columns) // 2 + x] = ch

    def up(self):
        self.grid[:self.rows()] = self.grid[1:self.rows()] + [[" "] * 40]

    def new_line(self, printer):
        if printer:
            self.paper, self.lpos = self.paper + "\n", 0
            return
        self.x = self.pos = 0
        if self.y == self.rows() - 1:
            self.up()
        else:
            self.y += 1

    def put(self, text, printer):
        for ch in text:
            if printer:
                n = 8 - self.lpos % 8 if ch == "\t" else 1
                self.paper += " " * n if ch == "\t" else ch
                self.lpos = (self.lpos + n * (ch == "\t" or ch >= " ")) % 256
            else:
                self.cell(self.y, self.x, ch)
                self.x += 1
                self.pos = self.x
                if self.x == self.columns:
                    self.new_line(False)

    def show_keys(self):
        if not self.line:
            return
        self.grid[23] = [" "] * 40
        pitch = (self.columns + 1) // (10 if "narrow" in self.alt else 5)
        for i, text in enumerate(self.keys[:5]):
            text = "".join(" " if c < " " or c == "\x7f" else c for c in re.sub("\1([@-_])", lambda m: chr(ord(m[1]) + 0x1000), text.rstrip("\0"))[:max(0, pitch - 1)])
            for j, ch in enumerate(text):
                self.cell(23, i * pitch + j, chr(ord(ch) - 0x1040) if ord(ch) >= 0x1000 else ch)

    # the statements
    def print(self, printer):
        stay = False
        if self.next() == "#" and not printer:
            self.take()
            self.operand()
            self.value()
            self.comma()
            raise Err(59)                                     # no file is open
        while not self.end():
            at = self.lpos if printer else self.pos
            stay = self.next() in (";", ",", "TAB(", "SPC(") and "gap-ends" not in self.alt or self.next() in (";", ",")
            word = self.take() if stay or self.next() in ("USING", "TAB(", "SPC(") else ""
            if word == ",":
                last = 238 if printer and "paper-as-wide" not in self.alt else 256 if "zones-wrap" in self.alt else (self.columns // 14 * 14 - 14) % 256
                if at >= last:
                    self.new_line(printer)
                else:
                    self.put(" " * (14 - at % 14), printer)
            elif word in ("TAB(", "SPC("):
                n = self.byte(self.value())
                self.take(")")
                self.put(" " * (n - at if word == "TAB(" and "tab-is-spc" not in self.alt else n), printer)
            elif word == "USING":
                stay = self.using(printer)
                break
            elif not word:
                x = self.value()
                if not isinstance(x, str):
                    x = number(x, 14 if "long-numbers" in self.alt else 13)
                    x = x if x[0] == "-" else " " + x
                    if not printer and at + len(x) > self.columns and "numbers-wrap" not in self.alt:
                        self.new_line(False)
                    x += "" if "no-blank" in self.alt else " "
                self.put(x, printer)
                if "needs-separator" in self.alt and self.next() not in (";", ",") and not self.end():
                    raise Err(SYNTAX)
        if not stay:
            self.new_line(printer)

    def using(self, printer):
        self.operand()
        f = self.value()
        if not isinstance(f, str):
            raise Err(MISMATCH)
        self.take(";")
        if not f:
            raise Err(FCALL)
        i, used, more = 0, False, True
        while True:
            if i == len(f):
                if not used:
                    raise Err(FCALL)
                if not more:
                    return False
                i, used = 0, False
            text = re.match(r"\\ *\\", f[i:])
            field = Field(f, i)
            if not (f[i] in "!&" or text or field.size):
                self.put(f[i], printer)
                i += 1
                continue
            if not more:
                return False
            if self.end():
                raise Err(MISSING)
            x = self.value()
            if isinstance(x, str) != (not field.size):
                raise Err(MISMATCH)
            if field.size:
                if field.width() > 24:
                    raise Err(FCALL)
                self.put(field.write(x, self.alt), printer)
                i += field.size
            else:
                n = len(text[0]) if text else 1
                self.put(x if f[i] == "&" else x[:n].ljust(0 if "no-blanks" in self.alt else n), printer)
                i += n
            used, more = True, False
            if self.next() in (";", ","):
                self.take()
                if self.end():
                    return True
                more = True
            elif not self.end():
                raise Err(SYNTAX)

    def key(self):
        self.operand()
        word = self.next()
        if word in ("ON", "OFF", "LIST"):
            self.take()
            if "end-first" in self.alt and not self.end():
                raise Err(SYNTAX)
            if word == "LIST":
                for k in self.keys:
                    self.put("".join(" " if c < " " or c == "\x7f" else c for c in (k.rstrip("\0") if "list-short" in self.alt else k)), False)
                    self.new_line(False)
                return
            if word == "ON" and not self.line and self.y == 23:
                self.up()
                self.y = 22
            self.line = word == "ON"
            self.grid[23] = [" "] * 40
            self.show_keys()
            return
        if word == "(":
            raise Err(SYNTAX)
        n = self.value() if "checks-late" in self.alt else self.byte(self.value())
        if "checks-late" not in self.alt and not 1 <= n <= 10:
            raise Err(FCALL)
        self.comma()
        self.operand()
        x = self.value()
        if not isinstance(x, str):
            raise Err(MISMATCH)
        n = self.byte(n)
        if not 1 <= n <= 10:
            raise Err(FCALL)
        if "end-first" in self.alt and not self.end():
            raise Err(SYNTAX)
        x = x[:16 if "sixteen" in self.alt else 15]
        old, stop = self.keys[n - 1], x.find("\0")
        self.keys[n - 1] = (x if stop < 0 else x[:stop] + ("" if "clears-the-rest" in self.alt else old[stop:])).ljust(16, "\0")
        if stop >= 0:
            raise Err(FCALL)
        if "waits" not in self.alt:
            self.show_keys()

    def statement(self):
        word = self.take()
        printer = word == "LPRINT"
        if word in ("PRINT", "LPRINT", "?"):
            self.print(printer)
        elif word == "KEY":
            self.key()
        elif word in ("V", "X"):
            self.take("=")
            x = self.number(self.value())
            self.v = x if word == "V" else self.v
        elif word == "CLS":
            self.empty()
            self.y = self.x = 0
            self.pos = 0 if "cls-resets" in self.alt else self.pos
        elif word == "WIDTH":
            n = int(self.value())
            if n != self.columns:
                self.columns = n
                self.empty()
                self.y = self.x = self.pos = 0
        elif word == "SCREEN":
            self.value()
            self.empty()
            self.y = self.x = 0
        elif word == "LOCATE":
            self.x = self.pos = int(self.value())
            self.comma()
            self.y = min(int(self.value()), self.rows() - 1)
        else:
            raise Err(SYNTAX)
        if not self.end():
            raise Err(SYNTAX)

    def run(self):
        while self.t and self.next() != "'":
            self.statement()
            if self.t and self.next() != "'":
                self.take(":")

    def screen(self):
        text = lambda rows: "".join("".join(self.grid[y]) for y in rows)
        return text(range(11)) + text([23]) + "".join(self.keys) if self.word == "KEY" else text(range(1 if self.word == "LPRINT" else 4))


def run(c, alt=frozenset()):
    m, e = Model(c, alt), 0
    try:
        m.run()
    except Err as x:
        e = x.args[0]
        if m.lpos and "line-stays" not in alt:
            m.new_line(True)
    return e, m.v, [m.pos, m.y, m.lpos], m.paper.split("\n"), m.screen()


def ok(c, alt=frozenset()):
    return run(c, alt) == (c.err, c.value, c.place, c.printer, c.screen)


def load(kw):
    return {who: [c for c in cs if c.kw == kw] for who, cs in kprt.load().items()}


by = kmem_model.by


VALUE = "A number is written with up to 14 digits, a blank or `-` in front and a blank behind; below .01 and from 1E+14 on with an exponent of two digits and its sign. A text is written as it "\
    "is; its closing quote may be left out at the end of the line."
JOIN = "Items follow each other with `;` or with nothing in between, and more than one `;` is allowed. {} ends the line, unless its last item is `;`, `,`, TAB( or SPC(."
GAP = "TAB(n) writes blanks up to column n, counted from {}, and none when that is passed already. SPC(n) writes n blanks. Both numbers are cut to a whole number."
FORM = "Nothing behind an operator is error 24. A wrong character is error 2, once the items before it are written. TAB( and SPC( stand only between the items: in an expression they are error 2. TAB "\
    "without its bracket is a variable. {}"
USING = "Text of the format is written as it is, up to the first field that has no value left; with more values than fields the format starts again. Between values stands `;` or `,`, and one at the end "\
    "keeps the line open."
NUMBER_FIELD = ("A number is rounded to the field's decimals, a half away from 0, and stands at the right of the field, with a 0 in front of the point if there is room. A number that is too wide is "
                "written in full with `%` in front. `+` in front or behind and `-` behind the field give the sign its own place; `**` fills with stars, `$$` writes a `$`, a comma in front of the point "
                "groups by three. With `^^^^` the number has an exponent of two digits, and one column in front of the point is kept for the sign, unless the field has a `+` or `-`.")
RULES = {
    "PRINT": [
        ("VALUE", "1. The items", VALUE), ("JOIN", "1. The items", JOIN.format("PRINT")),
        ("ZONE", "2. Columns", "`,` goes to the next column that is a multiple of 14, or to a new line from the last such zone that fits in the WIDTH on. A line of less than 14 columns has no last zone: "
         "the blanks go on in the next lines."),
        ("PLACE", "2. Columns", GAP.format("POS(0), which CLS does not reset")),
        ("WRAP", "2. Columns", "A text goes on in the next line when the line is full. A number that does not fit, without its last blank, starts on a new line, also when the line is empty; past the last row "
         "everything moves up."),
        ("NUMBER", "3. Errors", "The number of TAB( and SPC( is 0 to 255; other numbers from -32768 to 32767 are error 5, those outside error 6, a string error 13."),
        ("FORM", "3. Errors", FORM.format("PRINT# alone is error 24, a number behind it without a comma error 2, and one of no open file error 59.")),
        ("USING", "4. USING: numbers", NUMBER_FIELD), ("TEXT", "5. USING: texts", "`!` writes the first character, two `\\` with n blanks in between n+2 characters, both filled up with blanks; `&` writes the whole text. " + USING),
        ("BAD", "6. USING: errors", "No format or no value is error 24, no `;` behind the format error 2. A format without a field is error 5, after its text is written. A number for a text's field, the "
         "other way round, and a number as the format are error 13. A field of more than 24 columns is error 5.")],
    "LPRINT": [
        ("VALUE", "1. The items", VALUE), ("JOIN", "1. The items", JOIN.format("LPRINT")),
        ("ZONE", "2. Columns", "`,` goes to the next column that is a multiple of 14, counted from LPOS(0)."), ("PLACE", "2. Columns", GAP.format("LPOS(0)")),
        ("LINE", "2. Columns", "The WIDTH of the screen does not count, and a line of paper has no end: only `,` starts a new line from column 238 on. A TAB code becomes blanks up to the next multiple of 8. An "
         "error ends a line that is open."),
        ("FORM", "3. Errors", FORM.format("LPRINT# is error 2.")), ("USING", "4. USING", "It writes what PRINT USING writes.")],
    "KEY": [
        ("TEXT", "1. The text", "KEY n,text keeps the first 15 characters as the text of function key n, and shows it at once when the line with the keys is on. A CHR$(0) in those 15 is error 5: what stands before it "
         "is written over the old text, whose rest stays."),
        ("NUMBER", "1. The text", "n is cut to a whole number and is 1 to 10; other numbers from -32768 to 32767 are error 5, those outside error 6, a string error 13."),
        ("LINE", "2. The line with the keys", "KEY ON shows the texts of keys 1 to 5 in the last row and KEY OFF empties it, also when the line is off already. Each text gets (WIDTH + 1) \\ 5 columns, one of them a blank; codes below 32 and 127 are blanks. The "
         "cursor goes up with the rest when it is in that row. In SCREEN 2 the setting counts from the next text screen on."),
        ("LIST", "3. KEY LIST", "It writes the ten texts, each as 16 characters and a new line, with a blank for codes below 32 and for 127."),
        ("FORM", "4. What is missing or too much", "Nothing behind KEY or behind the comma is error 24, no comma or no number error 2. Anything behind the text, ON, OFF or LIST is error 2, after the statement is done."),
        ("ORDER", "5. Which error", "n is checked before the text is worked out: KEY 11,1/0 is error 5.")],
}


def rules(kw):
    return [Rule(f"R-{kw}-{name}", section, text, by(name.lower()), ok) for name, section, text in RULES[kw]]
