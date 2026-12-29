# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: FOR / NEXT and + - * on every type of operand, against a model in Python.

  L  a loop over each type of variable with start, limit and step taken from hand values
     and a seeded random set: how often the body runs, the variable afterwards, and the
     Overflow. The model is the measured behaviour (docs/keywords/FOR.md): a `%` loop cuts
     all three toward zero at the FOR and raises Overflow for what it cannot hold; the body
     runs at least once; STEP 0 never ends; a single is rounded at the FOR, and NEXT cuts it off
     after six digits.
  A  `X op Y` with X and Y of every pair of types: the exact decimal answer to 14 digits.

LOOPS_RANDOM sets the number of random cases of each kind (default 150).
"""

import os
import random
import sys
from decimal import ROUND_DOWN, ROUND_HALF_UP, Context, Decimal as D

from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from msxtest import MAIN_BASE, Machine, assemble_main  # noqa: E402
from test_control_flow import setup  # noqa: E402

ROM, SYM = tp("zb_loops.rom"), tp("zb_loops.sym")
GUARD = 12                      # a loop is stopped in its GUARD-th run
OVERFLOW = 6
SIZE = {"": 8, "#": 8, "!": 4, "%": 2}
HALF_UP = {n: Context(prec=n, rounding=ROUND_HALF_UP) for n in (6, 14)}
CUT = Context(prec=6, rounding=ROUND_DOWN)


class Overflow(Exception):
    pass


def stored(v, suffix):
    """v as a variable of this type holds it."""
    if suffix == "%":
        v = v.to_integral_value(rounding=ROUND_DOWN)
        if not -32768 <= v <= 32767:
            raise Overflow
        return v
    return HALF_UP[6 if suffix == "!" else 14].plus(v)


def decoded(raw):
    if len(raw) == 2:
        return D(int.from_bytes(raw, "little", signed=True))
    if raw[0] & 0x7F == 0:
        return D(0)
    v = D("0." + raw[1:].hex()).scaleb((raw[0] & 0x7F) - 64)
    return -v if raw[0] & 0x80 else v


def model(suffix, start, limit, step):
    """-> (runs, the variable or None if it was never set, the error)"""
    v, runs = None, 0
    try:
        v = stored(start, suffix)
        if suffix == "%":
            limit, step = stored(limit, suffix), stored(step, suffix)
        while True:
            runs += 1
            if runs == GUARD:
                return runs, v, 0
            v = CUT.plus(HALF_UP[14].plus(v + step)) if suffix == "!" else stored(v + step, suffix)
            if step > 0 and v > limit or step < 0 and v < limit:
                return runs, v, 0
    except Overflow:
        return runs, v, OVERFLOW


def text(v):
    return format(v, "f")


def main():
    assemble_main(ROM, SYM)
    m = Machine(ROM, SYM, rom_base=MAIN_BASE)
    m.trap_raise_now()
    fails = 0

    def run(lines):
        setup(m, lines)
        m.raised = 0
        m.call("run_prog", max_steps=5_000_000)
        return {(n.rstrip(b"\0").decode(), t): raw for n, t, _, raw in m.variables()}, m.raised

    def report(what, cases, bad):
        nonlocal fails
        fails += bool(bad)
        print(f"{'FAIL' if bad else 'PASS'}  {what}: {cases - len(bad)}/{cases}")
        for b in bad[:12]:
            print("      ", b)

    rnd = random.Random(20261223)
    count = int(os.environ.get("LOOPS_RANDOM", "150"))
    hand = [(1, 3, 1), (3, 1, 1), (3, 1, -1), (1, 3, -1), (1, 3, 0), (3, 1, 0), (1, 1, 0), (1, 1, 1),
            ("1.7", 3, 1), ("-1.6", 1, 1), (1, "3.7", 1), (1, 3, ".5"), (1, 5, "1.5"), (0, 1, ".1"), (1, 0, "-.25"),
            (32760, 32767, 5), (32766, 32767, 1), (-32766, -32768, -1), (1, 40000, 1), (40000, 40002, 1),
            (1, 3, 40000), (1, -40000, -1), (-32768, 32767, 32767), (32767, -32768, -32767), (99998, 100001, 1),
            (999998, 1000001, 1), ("999.999", 1000, ".0004"), (-1, 1, ".333333"), (0, 0, "-.5"), (9, 101, 10)]
    whole = [0, 1, 2, 9, 10, 99, 100, 255, 256, 9999, 10000, 32766, 32767, 32768, 65535, 65536, 99999]

    def value():
        v = D(rnd.choice(whole) if rnd.random() < .5 else rnd.randrange(0, 40000))
        if rnd.random() < .3:
            v = D(rnd.randrange(1, 9999)).scaleb(-rnd.randrange(1, 5))
        return -v if rnd.random() < .4 else v

    loops = [tuple(map(D, h)) for h in hand]
    for _ in range(count):
        step = value() if rnd.random() < .5 else D(rnd.randrange(-30, 30)) / 10
        start = value()
        loops.append((start, HALF_UP[6].plus(start + step * rnd.randrange(-1, 8)), step))
    for suffix in SIZE:
        bad = []
        for start, limit, step in loops:
            tail = "" if step == 1 else " STEP " + text(step)
            line = f"FOR A{suffix}={text(start)} TO {text(limit)}{tail}"
            got, err = run([(10, line), (20, f"N%=N%+1:IF N%={GUARD} THEN END"), (30, "NEXT")])
            runs = int(decoded(got.get(("N", 2), b"\0\0")))
            raw = got.get(("A", SIZE[suffix]))
            want = model(suffix, start, limit, step)
            if (runs, raw and decoded(raw), err) != (want[0], D(0) if want[1] is None else want[1], want[2]):
                bad.append(f"{line}: {(runs, raw and str(decoded(raw)), err)}, not {tuple(map(str, want))}")
        report(f"L  FOR A{suffix or ' '}", len(loops), bad)

    bad, cases = [], 0
    for _ in range(count * 4):
        sx, sy, op = rnd.choice("%!#"), rnd.choice("%!#"), rnd.choice("+-*")
        x, y = value(), value()
        try:
            x, y = stored(x, sx), stored(y, sy)
        except Overflow:
            continue
        if sx == sy == "%" and op == "-" and y == -32768:
            continue                # wraps: basic/float-arith.asm op_int's `-` has its own rule
        cases += 1
        exact = {"+": x + y, "-": x - y, "*": x * y}[op]
        line = f"X{sx}={text(x)}:Y{sy}={text(y)}:A#=X{sx}{op}Y{sy}"
        got, err = run([(10, line)])
        if err or decoded(got[("A", 8)]) != HALF_UP[14].plus(exact):
            bad.append(f"{line}: {decoded(got[('A', 8)])} ERR {err}, not {exact}")
    report("A  X op Y", cases, bad)
    return fails


if __name__ == "__main__":
    f = main()
    print("ALL PASS" if not f else f"{f} FAILED")
    sys.exit(1 if f else 0)
