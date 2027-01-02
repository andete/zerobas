# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The kanji dictionary's ROM (cbios/src/kanji_dict.asm) on the Z80 model, no emulator.

Sentences: the phrases and candidates that cbios/tools/kanji_words.py finds with the same words. Letters to kana, and the widths of calls
$40 to $45: what the originals answered (evidence/msxje_probe.out, evidence/kanjiroma_probe.out). The battery memory: a choice stands
alone the next time, a full memory loses the oldest ones, and it stays sound when the power goes off at any write. Nothing may be
written outside the work area that the caller gives.
"""

import importlib.util
import os
import pathlib
import re
import subprocess
import sys

from _tmp import tp

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "probes/kanji"), str(ROOT / "probes/lib")]
from z80 import Z80  # noqa: E402

spec = importlib.util.spec_from_file_location("kanji_words", ROOT / "cbios/tools/kanji_words.py")
kanji_words = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kanji_words)

WORDS = pathlib.Path(kanji_words.FILE).read_bytes()
WORK, TEXT, OUT1, OUT2, STACK, STOP = 0xC000, 0xD000, 0xD100, 0xD200, 0xF000, 0x1234
KEYBUF, GETPNT, PUTPNT = 0xFBF0, 0xF3FA, 0xF3F8
SENTENCES = ["にほんごをべんきょうしています", "とうきょうにいく", "さくらいさんからでんわがありました", "しごとがいそがしくてやすめない", "ＭＳＸはたのしい", "５ふんまってください", "１９８５ねんのなつ",
             "きのうせんせいに", "がっこう", "か", "さいとうさん", "ａい", "あ　い", "（い）", "ん", "っ", "きー", "３５えん、あります。", "ヴぁいおりん"]


SRAM, WRSLT = 64, 0x0014


class Machine(Z80):
    """the ROM in page 1 with its parts; the memory can be written in page 2 only, through WRSLT"""
    part = high = 0

    def rb(self, a):
        a &= 0xFFFF
        if self.part == SRAM and 0x6000 <= a < 0x8000:
            return self.sram[a - 0x6000]
        return WORDS[(self.part - 1) * 8192 + a - 0x6000] if 0x6000 <= a < 0x8000 else self.m[a]

    def wb(self, a, v):
        if a == 0x6800:
            self.part = v
            return
        if a == 0x7000:
            self.high = v
            return
        assert a >= 0x8000, f"writes to ${a:04X} at ${self.pc:04X}"
        self.m[a] = v & 255


class PowerOff(Exception):
    pass


LABELS = {}


class Dictionary:
    def __init__(self, code, size=512):
        self.mem, self.size, self.sram, self.off = bytearray(65536), size, bytearray(b"\xff" * 8192), None
        self.mem[0x4000:0x4000 + len(code)] = code
        self.initialise()
        self.start()

    def initialise(self):
        """what the ROM does with its memory when the machine starts"""
        c = Machine(self.mem)
        c.sram, c.part, c.high = self.sram, SRAM, SRAM
        if c.rb(0x6000) != ord("J"):
            self.run(c, "no_records")
            self.run(c, "set_mark")

    def start(self):
        self.mem[WORK:WORK + self.size + 64] = bytes([0xA5]) * (self.size + 64)
        self.call(2, self.size)

    def call(self, function, de=0, bc=0):
        c = Machine(self.mem)
        c.sram = self.sram
        c.a, c.hl, c.de, c.bc = function, WORK, de, bc
        self.run(c, 0x4028)
        assert c.pc == STOP and c.sp == STACK, f"call ${function:02X} does not come back"
        assert self.mem[WORK + self.size:WORK + self.size + 64] == bytes([0xA5]) * 64, f"call ${function:02X} writes behind its work area"
        return c

    def run(self, c, at):
        """to the end, or to the moment that the power goes off: self.off writes from now"""
        c.sp = STACK
        c.push(STOP)
        c.pc = at if isinstance(at, int) else LABELS[at]
        for _ in range(9_000_000):
            if c.pc == STOP:
                break
            if c.pc == WRSLT:
                assert c.high == SRAM and 0x8000 <= c.hl < 0xA000, f"writes to ${c.hl:04X} of part {c.high}"
                if self.off is not None:
                    if not self.off:
                        raise PowerOff
                    self.off -= 1
                self.sram[c.hl - 0x8000] = c.de & 255
                c.a = c.bc = c.hl = 0xEE
                c.pc = c.pop()
                continue
            c.step()

    def text(self, t):
        b = t.encode("shift_jis")
        self.mem[TEXT:TEXT + 1 + len(b)] = bytes([len(b)]) + b

    def answer(self, at):
        return bytes(self.mem[at + 1:at + 1 + self.mem[at]]).decode("shift_jis")

    def convert(self, t):
        self.call(0x46)
        self.text(t)
        return self.call(0x47, TEXT).a

    def typed(self, keys):
        """these keys, then F5: the text accepted; it has to be what the line showed before that"""
        self.call(4)
        self.cells, self.column, shown = [""] * 32, 1, ""
        for part in (keys[i:i + 30] for i in range(0, len(keys), 30)):
            b = part.encode("latin-1")
            self.mem[KEYBUF:KEYBUF + len(b)] = b
            self.mem[GETPNT:GETPNT + 2] = KEYBUF.to_bytes(2, "little")
            self.mem[PUTPNT:PUTPNT + 2] = (KEYBUF + len(b)).to_bytes(2, "little")
            for _ in range(60):
                c = self.call(6)
                if c.a & 1:
                    self.draw(c.hl)
                if not c.a & 2:
                    shown = "".join(self.cells)
                if self.mem[GETPNT] == self.mem[PUTPNT]:
                    break
        a = self.call(7).hl
        text = bytes(self.mem[a:self.mem.index(0, a)]).decode("shift_jis")
        assert shown == text, f"{keys!r}: the line shows {shown}, the text is {text}"
        return text

    def draw(self, at):
        """the drawing codes of call 6 on a line of cells"""
        while b := self.mem[at]:
            at += 1
            if b == 5:
                self.cells[self.column - 1:] = [""] * (33 - self.column)
            elif b in (24, 25, 26):
                if b == 24:
                    self.column = self.mem[at]
                    assert 1 <= self.column <= 29, f"column {self.column}"
                at += 1
            else:
                wide = 0x81 <= b < 0xA0 or b >= 0xE0
                assert b >= 32, f"code {b}"
                self.cells[self.column - 1] = bytes(self.mem[at - 1:at + wide]).decode("shift_jis")
                if wide:
                    self.cells[self.column] = ""
                at += wide
                self.column += 1 + wide


def recorded():
    part = {}
    for x in (ROOT / "evidence/msxje_probe.out").read_text().split("== ")[1:]:
        k, *part[k] = x.rstrip("\n").split("\n")
    return part


def sentences(d):
    model = kanji_words.Dictionary(WORDS)
    for t in SENTENCES:
        want = model.convert(t)
        n = d.convert(t)
        got = []
        for i in range(min(n, 5)):
            assert d.call(0x48, OUT1, OUT2).a == i + 1, t
            got.append(d.answer(OUT1))
        assert "".join(want[1:]) == d.answer(OUT2), (t, want, d.answer(OUT2))
        first = model.candidates(0, (model.split() + [len(t)])[1])
        assert len(first) == n or n == 50, (t, len(first), n)
        assert got == first[:5], (t, got, first[:5])
    return len(SENTENCES)


def widths(d, part):
    import msxje_probe
    n = 0
    for f, texts in msxje_probe.WIDTHS.items():
        for t, row in zip(texts, part[f"call ${f:02X}"]):
            d.text(t)
            got = d.call(f, TEXT, OUT1).a
            assert row.replace(" ", "") == f"{got}{msxje_probe.show([0, self_hex(d)])}".replace(" ", ""), (hex(f), t, row, got, self_hex(d))
            n += 1
    return n


def self_hex(d):
    return bytes(d.mem[OUT1 + 1:OUT1 + 1 + d.mem[OUT1]]).hex() + "00"


def letters(d, part):
    want = {}
    for k, rows in part.items():
        if k.startswith("letters"):
            for row in rows[:-1]:
                m = re.match(r"(\w+) \{(.*)\}$", row)
                want[bytes.fromhex(m[1]).decode("latin-1")[:-2]] = m[2]
    table = [x.split(":", 1) for line in (ROOT / "evidence/kanjiroma_probe.out").read_text().split("\n")[6:] for x in line.split(" ") if re.match(r"[a-z]+:.", x)]
    assert len(want) > 70 and len(table) > 2000, (len(want), len(table))
    want.update(table[::25])
    want.update(x for x in table if x[0] in ("nn", "nna", "nnk", "nx", "kka"))      # letters that become fewer kana
    for keys, text in want.items():
        got = d.typed(keys + "\x015")
        assert got == text, (keys, got, text)
    return len(want)


def records(sram):
    """what the battery memory holds, newest first for each kana: {code: [record without its link]}; checks that it is sound"""
    assert sram[0] == ord("J")
    free, found = sram[2] | sram[3] << 8, {}
    assert 0x60B0 <= free <= 0x8000, hex(free)
    for code in range(1, 87):
        at = sram[2 + 2 * code] | sram[3 + 2 * code] << 8
        while at:
            assert 0x60B0 <= at < free, (code, hex(at))
            end = sram.index(0xFF, at - 0x6000 + 2)
            r = bytes(sram[at - 0x6000 + 2:end])
            assert r[0] == 0 or r[1] == code and 0 not in r[1:1 + r[0]], (code, r)
            if r[0]:
                found.setdefault(code, []).append(r)
            older = sram[at - 0x6000] | sram[at - 0x5FFF] << 8
            assert older < at, (code, hex(at), hex(older))
            at = older
    return found


def accept(d, text, number):
    """convert, take that candidate for the first phrase -> it"""
    n = d.convert(text)
    number = min(number, n)
    for _ in range(number):
        d.call(0x48, OUT1, OUT2)
    word = d.answer(OUT1)
    length = d.call(0x4D, number, OUT2).a
    assert d.answer(OUT2) == word, (text, number, word, d.answer(OUT2))
    return word, length // 2


def user_word(d, function, reading, word, kind=1):
    d.text(word)
    n = d.mem[TEXT] + 1
    d.mem[OUT1:OUT1 + n + 1] = bytes(d.mem[TEXT:TEXT + n]) + bytes([kind])
    d.text(reading)
    return d.call(function, TEXT, OUT1).a


def first(d, text):
    """how many candidates the first group has, and the first of them"""
    n = d.convert(text)
    d.call(0x48, OUT1, OUT2)
    return n, d.answer(OUT1)


def remembering(code):
    d, n = Dictionary(code), 0
    for text in ["かんじ", "きしゃ", "はしをわたる", "こうえん", "たいせつな", "しんぶんを", "かいた", "さくらいさん", "あめ"]:
        for number in (3, 1, 2):
            word, length = accept(d, text, number)
            assert first(d, text[:length]) == (1, word), (text, number, word, first(d, text[:length]))
            assert d.call(0x4A).a > 0
            n += 1
    accept(d, "２かい", 2)
    assert first(d, "２かい")[0] > 1            # with a digit: not remembered, as on the originals
    d.start()
    d.initialise()
    assert first(d, "あめ")[0] == 1
    assert user_word(d, 0x4F, "ヌネヌネ", "亜亜") == 0
    assert user_word(d, 0x4F, "ヌ" * 31, "亜" * 31) == 0 and user_word(d, 0x4F, "ヌ" * 32, "亜") == 4
    assert first(d, "ぬ" * 31)[1] == "亜" * 31 and first(d, "ぬ" * 31 + "は")[1] in ("亜" * 31 + "は", "亜" * 31), first(d, "ぬ" * 31 + "は")
    assert user_word(d, 0x50, "ヌ" * 31, "亜" * 31) == 0
    # full, more than once: the newest choices and the word that was added stay
    kana = "あいうえおかきくけこさしすせそたちつてと"
    turns = 0
    for turn in range(3):
        fill(d, 0x7FD0)
        readings = [kana[turn] + kana[i] + "んん" for i in range(12)]
        for r in readings:
            before = free(d)
            accept(d, r, 9)
            turns += free(d) < before
        assert sum(map(len, records(d.sram).values())) > 300
        for r in readings:
            assert first(d, r)[0] == 1, r
    assert turns == 3, turns
    assert first(d, "ぬねぬね")[1] == "亜亜" and user_word(d, 0x50, "ヌネヌネ", "亜亜") == 0 and user_word(d, 0x50, "ヌネヌネ", "亜亜") == 1
    # the power goes off at any write
    for top, step in (0x7000, 1), (0x7FF8, 1499):
        fill(d, top)
        saved, held, k = bytes(d.sram), sum(map(len, records(d.sram).values())), 0
        while True:
            d.sram[:] = saved
            d.off = k
            try:
                assert user_word(d, 0x4F, "ヌネヌネヌネ", "亜亜亜亜") == 0
                break
            except PowerOff:
                pass
            d.off = None
            whole = d.sram[0] == ord("J")
            d.initialise()
            assert not whole or sum(map(len, records(d.sram).values())) >= held * 2 // 3, (k, whole)
            k += 1 if k < 20 else step
        d.off = None
        assert records(d.sram) and k > 20, k
    return n


def free(d):
    return d.sram[2] | d.sram[3] << 8


def fill(d, top):
    """old choices, each other than the ones before, until the free place is at top"""
    i = 0
    while free(d) + 12 <= top:
        at, i = free(d), i + 1
        code = 40 + i % 30
        r = bytes([4, code, 1 + i % 80, 1 + i // 80, 83, 8, 0xB0 - 0x80, 0xA1 + i % 90, 0xFF])
        d.sram[at - 0x6000:at - 0x5FFE] = d.sram[2 + 2 * code:4 + 2 * code]
        d.sram[at - 0x5FFE:at - 0x5FFE + len(r)] = r
        d.sram[2 + 2 * code:4 + 2 * code] = at.to_bytes(2, "little")
        d.sram[2:4] = (at + 2 + len(r)).to_bytes(2, "little")


def main():
    rom, symbols = tp("zb_kanji_dict.bin"), tp("zb_kanji_dict.sym")
    subprocess.run([os.environ.get("PASMO", "pasmo"), "kanji_dict.asm", rom, symbols], cwd=ROOT / "cbios/src", check=True, capture_output=True)
    code = pathlib.Path(rom).read_bytes()
    LABELS.update((m[1], int(m[2], 16)) for m in re.finditer(r"(\w+)\s+EQU 0?([0-9A-F]+)H", pathlib.Path(symbols).read_text()))
    assert len(code) == 8192
    d, part = Dictionary(code), recorded()
    print(f"test_kanji_dict: {sentences(d)} sentences, {widths(d, part)} texts of other widths, {letters(Dictionary(code), part)} runs of letters, {remembering(code)} choices ok")


if __name__ == "__main__":
    main()
