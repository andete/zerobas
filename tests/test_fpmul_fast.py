# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: fp_mul on packed digits (basic/float-arith.asm), on the host Z80.

CLEAN-ROOM: runs our own image only.

  M1  FAC is the exact product cut to 15 digits (a product below .1 of its scale moves up one
      first) and rounded half-up on the 15th, by Python's integers; FACTYP is 8. Operands: every
      pair of digit counts 1..14, every pair of digit pairs, runs of 9s (the longest carries),
      zeros inside, and a seeded random corpus (FPMUL_RANDOM, default 3000).
  M2  exponents: above 63 is Overflow, below -63 is 0, on the stored exponents before the product
      is known, and again after a rounding carry.
  M3  nothing outside FAC, the operands' records, MULPROD and the conversion's own cells changes.
  M4  T-states (M1 waits included) for named rows, each under its ceiling.
"""
import os
import random
import sys

from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from msxtest import MAIN_BASE, Machine, assemble_main  # noqa: E402
from test_paintcell import _timing  # noqa: E402
from z80 import Z80  # noqa: E402

ROM, SYM = tp("zb_fpmul.rom"), tp("zb_fpmul.sym")
T = {"on": False, "t": 0}
_step = Z80.step


def _counting(self):
    if not T["on"]:
        return _step(self)
    pc = self.pc
    _step(self)
    T["t"] += sum(_timing(self.m, pc, self.pc))


Z80.step = _counting


def rec(digits, dexp=1, sign=0):
    """digits: a string, first one nonzero -> FPNUM's [sign][dexp:2][15 digits]"""
    d = [int(c) for c in digits.ljust(15, "0")]
    return bytes([sign, dexp & 255, dexp >> 8 & 255] + d)


def want(a, b, ea=1, eb=1, neg=False):
    """-> FAC's 8 bytes, or 'overflow'"""
    if ea + eb > 63:
        return "overflow"
    p = int(a.ljust(14, "0")) * int(b.ljust(14, "0"))
    if ea + eb < -63 or p == 0:
        return bytes(1)
    s, e = str(p).rjust(28, "0"), ea + eb
    if s[0] == "0":
        s, e = s[1:], e - 1
    m = (int(s[:15]) + 5) // 10
    if m == 10 ** 14:
        m, e = m // 10, e + 1
    if e > 63:
        return "overflow"
    if e < -63:
        return bytes(1)
    return bytes([e + 64 | (128 if neg else 0)]) + bytes.fromhex(str(m))


def main():
    assemble_main(ROM, SYM)
    m = Machine(ROM, SYM, MAIN_BASE)
    m.trap_raise_now()
    s, fails = m.sym, 0
    lo, hi = 0xF7C5, 0xF858
    r = random.Random(5)
    own = set(range(s["FAC"], s["FAC"] + 8)) | {s["FACTYP"]}
    own |= set(range(s["ARGA"], s["ARGB"] + 18)) | set(range(s["MULPROD"], s["MULPROD"] + 28))
    own |= {s["FP_TMP_B"], s["FP_TMP_B"] + 1, s["WSRC"], s["WSRC"] + 1, s["CVT_MODE"]}
    touched = set()

    def mul(ra, rb, timed=False):
        junk = bytes(r.randrange(256) for _ in range(hi - lo))
        m.mem[lo:hi] = junk
        m.poke(s["ARGA"], ra)
        m.poke(s["ARGB"], rb)
        m.raised = 0
        before = bytes(m.mem[0x8000:0xF200]), bytes(m.mem[lo:hi])
        T.update(on=timed, t=0)
        m.call("fp_mul")
        T["on"] = False
        touched.update(lo + i for i, (x, y) in enumerate(zip(before[1], m.mem[lo:hi])) if x != y)
        if before[0] != bytes(m.mem[0x8000:0xF200]):
            touched.add(0x8000)
        if m.raised:
            return "overflow" if m.raised == 6 else f"ERR {m.raised}"
        return bytes(m.mem[s["FAC"]:s["FAC"] + 8]) if m.mem[s["FACTYP"]] == 8 else "type"

    def group(name, rows):
        nonlocal fails
        n = bad = 0
        for a, b, ea, eb, sa, sb in rows:
            g, w = mul(rec(a, ea, sa), rec(b, eb, sb)), want(a, b, ea, eb, sa != sb)
            n += 1
            if g != w and not (w == bytes(1) and isinstance(g, bytes) and g[0] == 0):
                bad += 1
                if bad < 4:
                    print(f"  {a}E{ea} * {b}E{eb}: {g if isinstance(g, str) else g.hex()}, "
                          f"want {w if isinstance(w, str) else w.hex()}")
        fails += bool(bad)
        print(f"{'PASS' if not bad else 'FAIL'}  {name}: {n - bad} of {n}")

    def digs(n):
        return str(r.randint(1, 9)) + "".join(str(r.randint(0, 9)) for _ in range(n - 1))

    group("M1 digit counts", [(digs(i), digs(j), 1, 1, 0, 0) for i in range(1, 15) for j in range(1, 15)])
    group("M1 digit pairs", [(f"{i}", f"{j}", 1, 1, 0, 0) for i in range(10, 100, 3) for j in range(10, 100)])
    group("M1 nines", [("9" * i, "9" * j, 1, 1, 0, 0) for i in range(1, 15) for j in range(1, 15)])
    group("M1 zeros inside", [("1" + "0" * i + "1", "9" + "0" * j + "9", 1, 1, 0, 0)
                              for i in range(13) for j in range(13)] + [("0", "5", 0, 1, 0, 0), ("5", "0", 1, 0, 0, 0)])
    n = int(os.environ.get("FPMUL_RANDOM", "3000"))
    group("M1 random", [(digs(r.randint(1, 14)), digs(r.choice((14, r.randint(1, 14)))), r.randint(-20, 20),
                         r.randint(-20, 20), r.choice((0, 128)), r.choice((0, 128))) for _ in range(n)])
    group("M2 exponents", [(a, b, ea, t - ea, 0, 0) for t in (-65, -64, -63, -62, 62, 63, 64) for ea in (-1, 0, 1, 30)
                           for a, b in (("1", "1"), ("9", "9"), ("9" * 14, "9" * 14), ("33333333333333", "3"))])
    out = sorted(touched - own)
    fails += bool(out)
    print(f"{'PASS' if not out else 'FAIL'}  M3 cells written outside its own: {[hex(x) for x in out]}")
    for name, a, b, top in (("14 x 14 digits", "31415926535897", "17320508075688", 20000),
                            ("14 x 1 digits", "31415926535897", "2", 8500), ("6 x 6 digits", "123456", "678901", 11500)):
        mul(rec(a), rec(b), timed=True)
        ok = T["t"] <= top
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  M4 {name}: {T['t']} T (at most {top})")
    print("ALL PASS" if not fails else f"FAIL: {fails}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
