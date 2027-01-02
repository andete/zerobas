# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: + - * / and compare on DAC and ARG (basic/dacmath.asm) and SQR (basic/math-steps.asm), on the
host Z80.

CLEAN-ROOM: runs our own image only. The expected values are Python's integers.

  A  add, subtract, multiply, divide: DAC is the exact result by the documented rule: the smaller
     operand cut at the 16th digit of the larger's scale; in a difference, 50 there counts as 51; the
     result cut to 15 digits and rounded half up. Every pair of digit
     counts, every exponent difference, runs of 9s, near-equal operands, the ends of the range,
     signs, zeros, and a seeded random corpus (DACMATH_RANDOM, default 3000 an operation).
  B  compare: against Python's.
  C  only DAC, ARG, the listed scratch and FACTYP change.
  S  SQR: a square's root is exact, any other within 1 in the 14th digit of Python's integer square root: squares, their
     neighbours, near ties, every exponent, a random corpus.
  D  T-states (M1 waits included) for named rows, each under its ceiling; the VG-8020 takes about 61000 for the division and
     480000 for SQR (evidence/mathspeed_probe.out@a5bdd1314).
"""
import concurrent.futures
import math
import os
import random
import sys

from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from msxtest import MAIN_BASE, Machine, assemble_main  # noqa: E402
from z80timing import timing  # noqa: E402
from z80 import Z80  # noqa: E402

T = {"t": 0}
_step = Z80.step


def _counting(self):
    pc = self.pc
    _step(self)
    T["t"] += sum(timing(self.m, pc, self.pc))


def count(on):
    """Count T-states from here on, or stop: the counting step replaces the plain one only while it is wanted."""
    if on:
        T["t"] = 0
    Z80.step = _counting if on else _step


ZERO = bytes(8)
OVF = "overflow"


def num(digits, e=1, neg=False):
    """digits (first nonzero), exponent -> the double 0.digits x 10^e"""
    return bytes([e + 64 | (128 if neg else 0)]) + bytes.fromhex(digits.ljust(14, "0"))


def split(b):
    return (b[0] >> 7, (b[0] & 127) - 64, int(b[1:].hex()))


def finish(neg, m15, e):
    """15 digits -> a double, rounded"""
    m = m15 // 10 + (m15 % 10 >= 5)
    if m == 10 ** 14:
        m, e = 10 ** 13, e + 1
    if m == 0 or e < -63:
        return ZERO
    if e > 63:
        return OVF
    return bytes([e + 64 | neg << 7]) + bytes.fromhex(f"{m:014d}")


def w_add(a, b):
    if b == ZERO:
        return a
    if a == ZERO:
        return b
    (sa, ea, ma), (sb, eb, mb) = split(a), split(b)
    if ea < eb:
        sa, ea, ma, sb, eb, mb = sb, eb, mb, sa, ea, ma
    x, y = ma * 100, mb * 100 // 10 ** (ea - eb)
    if sa == sb:
        r = x + y
        if r >= 10 ** 16:
            r, ea = r // 10, ea + 1
        return finish(sa, r // 10, ea)
    r = x - y - (y % 100 == 50)
    if r == 0:
        return ZERO
    if r < 0:
        r, sa = -r, sb
    while r < 10 ** 15:
        r, ea = r * 10, ea - 1
    return finish(sa, r // 10, ea)


def w_sub(a, b):
    return w_add(a, b if b == ZERO else bytes([b[0] ^ 128]) + b[1:])


def w_mul(a, b):
    if ZERO in (a, b):
        return ZERO
    (sa, ea, ma), (sb, eb, mb) = split(a), split(b)
    e = ea + eb
    if e > 63:
        return OVF
    if e < -63:
        return ZERO
    p = ma * mb
    if p < 10 ** 27:
        p, e = p * 10, e - 1
    return finish(sa ^ sb, p // 10 ** 13, e)


def w_div(a, b):
    if b == ZERO:
        return "ERR 11"
    if a == ZERO:
        return ZERO
    (sa, ea, ma), (sb, eb, mb) = split(a), split(b)
    e = ea - eb + 1
    if e > 63:
        return OVF
    if e < -63:
        return ZERO
    if ma < mb:
        ma, e = ma * 10, e - 1
    return finish(sa ^ sb, ma * 10 ** 14 // mb, e)


def val(b):
    s, e, m = split(b)
    return (0 if b == ZERO else (-1 if s else 1) * m * 10 ** (e + 64))


OPS = {"fp_add": w_add, "fp_sub": w_sub, "fp_mul": w_mul, "fp_div": w_div}


SQR_PARTS = 3


def part(rom, what):
    """One part of the test on a machine of its own: an operation's three groups, a share of the square roots, or the times.
    Returns (lines to print, failures)."""
    m = Machine(*rom, MAIN_BASE)
    m.trap_raise_now()
    s, fails, r, junk_r, lines = m.sym, 0, random.Random(9), random.Random(10), []

    def print(line):
        lines.append(line)

    dac, arg = s["DAC"], s["ARG"]
    lo, hi = 0xF7C5, 0xF858
    own = set(range(dac, dac + 9)) | set(range(arg, arg + 9)) | {s["FACTYP"]}
    own |= set(range(s["HOLD8"], s["HOLD8"] + 48)) | {s["FPD_N"]}
    touched = set()

    def run(op, a, b, timed=False):
        m.mem[lo:hi] = junk_r.randbytes(hi - lo)
        m.poke(dac, a)
        m.poke(arg, b)
        junk = bytes(m.mem[lo:hi])
        m.raised = 0
        count(timed)
        cpu = m.call(op)
        count(False)
        touched.update(lo + i for i, (x, y) in enumerate(zip(junk, m.mem[lo:hi])) if x != y)
        if op == "fp_cmp":
            return cpu.a
        if m.raised:
            return OVF if m.raised == 6 else f"ERR {m.raised}"
        return bytes(m.mem[dac:dac + 8]) if m.mem[s["FACTYP"]] == 8 else "type"

    def show(x):
        return x if isinstance(x, (str, int)) else x.hex()

    def group(op, name, rows):
        nonlocal fails
        n = bad = 0
        for a, b in rows:
            g = run(op, a, b)
            w = OPS[op](a, b) if op != "fp_cmp" else (1 if val(a) < val(b) else 4 if val(a) > val(b) else 2)
            n += 1
            if g != w:
                bad += 1
                if bad < 4:
                    print(f"  {op} {a.hex()} {b.hex()}: {show(g)}, want {show(w)}")
        fails += bool(bad)
        print(f"{'PASS' if not bad else 'FAIL'}  {op} {name}: {n - bad} of {n}")

    def digs(n):
        return str(r.randint(1, 9)) + "".join(str(r.randint(0, 9)) for _ in range(n - 1))

    def rnd(span):
        return num(digs(r.choice((14, 14, r.randint(1, 14)))), r.randint(-span, span), r.random() < .5)

    n = int(os.environ.get("DACMATH_RANDOM", "3000"))
    lens = [(num(digs(i), 1, i & 1), num(digs(j), 1, j & 1)) for i in range(1, 15) for j in range(1, 15)]
    nines = [(num("9" * i, 1), num("9" * j, 1 - k)) for i in range(1, 15) for j in range(1, 15) for k in (0, 1, i)]
    near = []
    for _ in range(300):
        k, x = r.randint(1, 13), digs(14)
        near.append((num(x, 3), num(str(min(int(x) + r.randint(-10 ** k, 10 ** k), 10 ** 14 - 1)).rjust(14, "1")[-14:].replace("0", "1", 1), 3)))
    scale = [(num(digs(14), 5, r.random() < .5), num(digs(14), 5 - k, r.random() < .5)) for k in range(-18, 19) for _ in range(12)]
    ends = [(num(x, i, sx), num(y, j, sy)) for i in (-63, -62, -1, 0, 1, 62, 63) for j in (-63, -62, 0, 1, 62, 63)
            for x, y in (("1", "1"), ("9" * 14, "9" * 14), ("9" * 14, "1"), ("1", "3"), ("10000000000001", "1")) for sx in (0, 1) for sy in (0, 1)]
    zeros = [(ZERO, ZERO), (num("5"), ZERO), (ZERO, num("5")), (num("5", 1, 1), ZERO), (ZERO, num("5", 1, 1))]
    same = [(x, x) for x in (num(digs(i), 2) for i in range(1, 15))]
    tie = [(num(digs(14), 14), num("5", k)) for k in (0, 1, -1) for _ in range(20)]
    if what in OPS or what == "fp_cmp":
        op = what
        r.seed(op)
        group(op, "shapes", lens + nines + near + same + tie)
        group(op, "scales", scale + ends + zeros)
        group(op, "random", [(rnd(r.choice((2, 9, 30))), rnd(r.choice((2, 9, 30)))) for _ in range(n)])

    def w_sqr(a):
        e, d = a[0] - 64, int(a[1:].hex())
        d, h = (d, (e + 1) // 2)
        root = math.isqrt(d * 10 ** (16 if e % 2 == 0 else 15))       # 15 digits, cut
        q = (root + 5) // 10
        return bytes([h + 64]) + bytes.fromhex(str(q)) if q < 10 ** 14 else bytes([h + 65, 0x10]) + bytes(6)

    def sqr(a, timed=False):
        m.poke(dac, a)
        m.poke(s["FACTYP"], 8)
        count(timed)
        m.call(s["fn_sqr"])
        count(False)
        return bytes(m.mem[dac:dac + 8])

    if what.startswith("SQR"):
        r.seed("SQR")
        roots = [num(str(k * k), len(str(k * k))) for k in (*range(1, 60), 999, 1024, 9999999)]
        roots += [num(str(k * k + j), len(str(k * k + j))) for k in (12, 3440, 9999999, 1234567) for j in (-1, 1)]
        roots += [num("9999998", 2), num("99999999999999"), num("1"), num("10000000000001"), num("11833599999919", 8)]
        roots += [num(digs(14), e) for e in range(-63, 64) for _ in range(3)] + [num(digs(r.randint(1, 14)), r.randint(-9, 9)) for _ in range(n)]
        roots = roots[int(what[3:])::SQR_PARTS]

        def units(b):                                   # in units of the 14th digit of the smaller scale in use
            return int(b[1:].hex()) * 10 ** (b[0] - 1)
        wrong = []
        for a in roots:                                 # a square's root is exact, any other within 1 in the 14th digit
            g, w = sqr(a), w_sqr(a)
            d = int(a[1:].hex()) * 10 ** ((a[0] - 64) % 2)
            square = math.isqrt(d) ** 2 == d
            if abs(units(g) - units(w)) > (0 if square else 10 ** (w[0] - 1)):
                wrong.append((a.hex(), g.hex(), w.hex()))
        fails += bool(wrong)
        print(f"{'PASS' if not wrong else 'FAIL'}  S SQR: {len(roots) - len(wrong)} of {len(roots)} {wrong[:3]}")
    out = sorted(touched - own)
    fails += bool(out)
    print(f"{'PASS' if not out else 'FAIL'}  C {what}: cells written outside its own: {[hex(x) for x in out]}")
    if what == "times":
        pi, sq = num("31415926535897"), num("17320508075688")
        for op, name, a, b, top in (("fp_add", "same scale", pi, sq, 4000), ("fp_add", "5 places apart", pi, num("17320508075688", -4), 4500),
                                    ("fp_sub", "same scale", pi, sq, 4000), ("fp_sub", "nothing left", pi, pi, 4000), ("fp_mul", "14 x 14 digits", pi, sq, 19000),
                                    ("fp_mul", "6 x 6 digits", num("123456"), num("678901"), 9700), ("fp_div", "14 / 14 digits", pi, sq, 58000),
                                    ("fp_cmp", "equal", pi, pi, 1000)):
            run(op, a, b, timed=True)
            ok = T["t"] <= top
            fails += not ok
            print(f"{'PASS' if ok else 'FAIL'}  D {op} {name}: {T['t']} T (at most {top})")
        sqr(pi, timed=True)
        fails += T["t"] > 400000
        print(f"{'PASS' if T['t'] <= 400000 else 'FAIL'}  D SQR 14 digits: {T['t']} T (at most 400000)")
    return lines, fails


def main():
    rom = os.environ["DACMATH_ROM"].split(",") if "DACMATH_ROM" in os.environ else image()
    parts = [*OPS, "fp_cmp", *(f"SQR{i}" for i in range(SQR_PARTS)), "times"]
    fails = 0
    with concurrent.futures.ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        for lines, bad in pool.map(part, [rom] * len(parts), parts):
            print("\n".join(lines))
            fails += bad
    print("ALL PASS" if not fails else f"FAIL: {fails}")
    return 1 if fails else 0


def image():
    rom, sym = tp("zb_dacmath.rom"), tp("zb_dacmath.sym")
    assemble_main(rom, sym)
    return rom, sym


if __name__ == "__main__":
    sys.exit(main())
