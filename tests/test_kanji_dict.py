# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The kanji dictionary's ROM (cbios/src/kanji_dict.asm) on the Z80 model, no emulator.

Sentences: the phrases and candidates that cbios/tools/kanji_words.py finds with the same words. Letters to kana, and the widths of calls
$40 to $45: what the originals answered (evidence/msxje_probe.out, evidence/kanjiroma_probe.out). Nothing may be written outside the
work area that the caller gives.
"""

import importlib.util
import os
import pathlib
import re
import subprocess
import sys

from _tmp import tp

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "evidence"), str(ROOT / "probes/lib")]
from z80 import Z80  # noqa: E402

spec = importlib.util.spec_from_file_location("kanji_words", ROOT / "cbios/tools/kanji_words.py")
kanji_words = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kanji_words)

WORDS = pathlib.Path(kanji_words.FILE).read_bytes()
WORK, TEXT, OUT1, OUT2, STACK, STOP = 0xC000, 0xD000, 0xD100, 0xD200, 0xF000, 0x1234
KEYBUF, GETPNT, PUTPNT = 0xFBF0, 0xF3FA, 0xF3F8
SENTENCES = ["にほんごをべんきょうしています", "とうきょうにいく", "さくらいさんからでんわがありました", "しごとがいそがしくてやすめない", "ＭＳＸはたのしい", "５ふんまってください", "１９８５ねんのなつ",
             "きのうせんせいに", "がっこう", "か", "さいとうさん", "ａい", "あ　い", "（い）", "ん", "っ", "きー", "３５えん、あります。", "ヴぁいおりん"]


class Machine(Z80):
    part = 0

    def rb(self, a):
        a &= 0xFFFF
        return WORDS[(self.part - 1) * 8192 + a - 0x6000] if 0x6000 <= a < 0x8000 else self.m[a]

    def wb(self, a, v):
        if a == 0x6800:
            self.part = v
            return
        assert a >= 0x8000, f"writes to ${a:04X} at ${self.pc:04X}"
        self.m[a] = v & 255


class Dictionary:
    def __init__(self, code, size=512):
        self.mem, self.size = bytearray(65536), size
        self.mem[0x4000:0x4000 + len(code)] = code
        self.start()

    def start(self):
        self.mem[WORK:WORK + self.size + 64] = bytes([0xA5]) * (self.size + 64)
        self.call(2, self.size)

    def call(self, function, de=0, bc=0):
        c = Machine(self.mem)
        c.a, c.hl, c.de, c.bc, c.sp = function, WORK, de, bc, STACK
        c.push(STOP)
        c.pc = 0x4028
        for _ in range(2_000_000):
            if c.pc == STOP:
                break
            c.step()
        assert c.pc == STOP and c.sp == STACK, f"call ${function:02X} does not come back"
        assert self.mem[WORK + self.size:WORK + self.size + 64] == bytes([0xA5]) * 64, f"call ${function:02X} writes behind its work area"
        return c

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
        """these keys, then F5: the text accepted"""
        self.call(4)
        for part in (keys[i:i + 30] for i in range(0, len(keys), 30)):
            b = part.encode("latin-1")
            self.mem[KEYBUF:KEYBUF + len(b)] = b
            self.mem[GETPNT:GETPNT + 2] = KEYBUF.to_bytes(2, "little")
            self.mem[PUTPNT:PUTPNT + 2] = (KEYBUF + len(b)).to_bytes(2, "little")
            for _ in range(60):
                self.call(6)
                if self.mem[GETPNT] == self.mem[PUTPNT]:
                    break
        a = self.call(7).hl
        return bytes(self.mem[a:self.mem.index(0, a)]).decode("shift_jis")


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
    for keys, text in want.items():
        got = d.typed(keys + "\x015")
        assert got == text, (keys, got, text)
    return len(want)


def main():
    rom = tp("zb_kanji_dict.bin")
    subprocess.run([os.environ.get("PASMO", "pasmo"), "kanji_dict.asm", rom], cwd=ROOT / "cbios/src", check=True, capture_output=True)
    code = pathlib.Path(rom).read_bytes()
    assert len(code) == 8192
    d, part = Dictionary(code), recorded()
    print(f"test_kanji_dict: {sentences(d)} sentences, {widths(d, part)} texts of other widths, {letters(Dictionary(code), part)} runs of letters ok")


if __name__ == "__main__":
    main()
