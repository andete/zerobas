# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: PRINT USING (basic/printusing.asm) and a number's text (basic/numtext.asm, basic/numwrite.asm), no emulator.

The statement runs whole, from the tokeniser's output; what it sends to the screen is compared with the VG-8020's recorded answers in
evidence/usingmany_probe.out. The string fields' answers were read on the VG-8020 too (evidence/pufout_probe.py@3934b4f4d's session).
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from _tmp import tp  # noqa: E402
from msxtest import MAIN_BASE, Machine, assemble_main  # noqa: E402

ROM = tp("zb_printusing.rom")
SYM = tp("zb_printusing.sym")
SRC, TOK = 0xC100, 0xF41F
STRINGS = [('"&";"HELLO"', "HELLO"), ('"!";"HELLO"', "H"), ('"!";""', " "), ('"\\  \\";"HELLO"', "HELL"), ('"\\   \\x";"abc"', "abc  x"),
           ('"\\\\";"xyzzy"', "xy"), ('"a!b!c";"xy"', "axb"), ('"##a";1;2;3', " 1a 2a 3a"), ('"_#";1', "_1"), ('"+-#";1', "+-1"),
           ('"$a**";1', "$a*1"), ('"***";1', "*1*"), ('"..#";1', ".%1.0"), ('"#.#.#";1;2', "1.0%2.0")]


def rows():
    for ln in open(os.path.join(ROOT, "evidence", "usingmany_probe.out")):
        m = re.match(r"(.+), (\S+): \[([^|]*)\|([^|]*)\|([^\]]*)\]", ln)
        if m and "!" not in m[5]:         # (`!`: the statement raised an error)
            yield m[1], m[2], m[5].split("/")[0]


def main():
    assemble_main(ROM, SYM)
    m = Machine(ROM, SYM, rom_base=MAIN_BASE)
    m.poke(m.sym["LINLEN"], 255)
    m.poke_w(m.sym["MEMSIZ"], 0xF000)
    m.poke_w(m.sym["STKTOP"], 0xE000)
    m.call("heap_reset")
    fails = n = 0

    def run(text):
        m.poke(SRC, b"PRINTUSING" + text.encode("ascii") + b";\0")
        m.call("tk_state0", hl=SRC, de=TOK)
        m.poke_w(m.sym["TEMPPT"], m.sym["TEMPPOOL"])
        out = m.capture_chput()
        m.call("ex_print_using", hl=TOK + 1)
        return bytes(out).decode("latin1")

    cases = [(f'"{f}";{v}#' if re.fullmatch(r"-?[\d.]+", v) else f'"{f}";{v.replace("E", "D")}', want) for f, v, want in rows()][::4] + STRINGS
    for text, want in cases:
        got = run(text)
        n += 1
        if got != want:
            fails += 1
            print(f"FAIL  PRINT USING {text}: {got!r}, want {want!r}")
    print(f"{n - fails}/{n} as the VG-8020")
    return 1 if fails or n < 200 else 0


if __name__ == "__main__":
    sys.exit(main())
