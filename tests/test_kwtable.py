# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: the two readers of the packed keyword table, against the list basic/kwtable.inc.

match_kw (basic/keyword.asm) finds each keyword, in capitals and small letters, with a letter behind it; nothing at another
letter, a digit or a character above $7F. kw_text puts the first keyword of every token byte at DE.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
import gen_kwtable  # noqa: E402
from _tmp import tp  # noqa: E402
from msxtest import MAIN_BASE, Machine, assemble_main  # noqa: E402

SRC, OUT = 0xC000, 0xF55E


def main():
    rom, sym = tp("zb_kwtable.rom"), tp("zb_kwtable.sym")
    assemble_main(rom, sym)
    m = Machine(rom, sym, rom_base=MAIN_BASE)
    ents = [(n, gen_kwtable.packed(t, n)) for _o, _k, n, t in gen_kwtable.entries(gen_kwtable.equates())[0]]
    bad = []

    def match(text):
        m.poke(SRC, text + b"\0")
        cpu = m.call("match_kw", hl=SRC, de=0x1234)
        assert cpu.de == 0x1234, "match_kw keeps DE"
        return (cpu.a if cpu.f & 1 else None), cpu.hl - SRC

    for n, _t in ents:
        for text in (n, n.lower(), n + "Z1"):
            want = next((t, len(m)) for m, t in ents if text.upper().startswith(m))
            if match(text.encode()) != want:
                bad.append(f"match_kw {text!r}: {match(text.encode())}, not {want}")
    words = ["A", "Z", "J1", "QQ", "1PRINT", " PRINT", "PRIN", "PRIN" + chr(0xD4), "P" + chr(0xD2), "[X", "@", ""]
    for x in words:
        if match(x.encode("latin1")) != (None, 0):
            bad.append(f"match_kw {x!r}: {match(x.encode('latin1'))}, not nothing")
    first = {}
    for n, t in ents:
        # the list's order, but a letter's keywords stand together
        first.setdefault(t, []).append(n)
    for t in range(256):
        cpu = m.call("kw_text", a=t, de=OUT, hl=0x1234, bc=0x5678)
        got = m.peek(OUT, cpu.de - OUT).decode("latin1")
        want = min(first.get(t, [""]), key=lambda n: n[:1])
        if got != want or (cpu.hl, cpu.bc) != (0x1234, 0x5678):
            bad.append(f"kw_text ${t:02X}: {got!r}, not {want!r}")
    for x in bad:
        print("FAIL  " + x)
    print(f"{'FAIL' if bad else 'PASS'}  {len(ents)} keywords found, {len(words)} other words not, 256 token bytes printed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
