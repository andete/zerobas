# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How far the results of EXP, LOG, SIN, COS, TAN, ATN, SQR and ^ are from the true value, in units of the 14th digit.

    python3 evidence/mathulp_probe.py [MACHINE...]

CLEAN-ROOM: a typed program prints the results; the true values are worked out here with 50 digits. 72 arguments a function.
"""
import math
import os
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal as D
from decimal import getcontext

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import omsx_repl  # noqa: E402

getcontext().prec = 60
PI = D("3.141592653589793238462643383279502884197169399375105820974945")


def sin(x):
    x = x % (2 * PI)
    s = t = x
    n = 1
    while abs(t) > D("1e-55"):
        t *= -x * x / ((n + 1) * (n + 2))
        n += 2
        s += t
    return s


def cos(x):
    return sin(x + PI / 2)


def atn(x):
    k = 0
    while abs(x) > D("0.05"):
        x = x / (1 + (1 + x * x).sqrt())
        k += 1
    s, t, n = D(0), x, 1
    while abs(t) > D("1e-57"):
        s += t / n
        t *= -x * x
        n += 2
    return s * 2 ** k


F = {"EXP(X)": (lambda x: x.exp(), (-2, 2), (-90, 90)), "LOG(X)": (lambda x: x.ln(), (.5, 2), (.001, 9999)),
     "SIN(X)": (sin, (-3, 3), (-90, 90)), "COS(X)": (cos, (-3, 3), (-90, 90)), "TAN(X)": (lambda x: sin(x) / cos(x), (-1.5, 1.5), (-90, 90)),
     "ATN(X)": (atn, (-1, 1), (-90, 90)), "SQR(X)": (lambda x: x.sqrt(), (.1, 10), (.001, 9999)), "X^1.7": (lambda x: (x.ln() * D("1.7")).exp(), (.1, 10), (.001, 9999))}
PER = 18


def args():
    r = random.Random(14)
    out = {}
    for n, (_, a, b) in F.items():
        v = [r.uniform(*a) for _ in range(2 * PER)] + [r.uniform(*b) for _ in range(2 * PER)]
        out[n] = [("%.4f" % x).rstrip("0").replace("0.", ".") if abs(x) < 1 else "%.4g" % x for x in v]
    return out


ARGS = args()
CASES = []
for _n, _v in ARGS.items():
    for _i in range(0, len(_v), PER):
        _p = _v[_i:_i + PER]
        CASES.append((f"{_n} {_i}", ["10 CLS:FORI=1TO%d:READX:PRINT%s:NEXT" % (PER, _n), "20 DATA" + ",".join(_p[:9]), "30 DATA" + ",".join(_p[9:]), "RUN"]))


def run(m):
    return omsx_repl.run_cases(m, CASES, batch=False, run_gap=6.0, timeout=600)


def errors(got):
    res = {}
    for (name, _), text in zip(CASES, got):
        n, i = name.rsplit(" ", 1)
        nums = [x for x in re.split(r"Ok|ZB", text or "")[0].split() if re.fullmatch(r"-?[\d.]+(?:E[+-]\d+)?", x)]
        if len(nums) != PER:
            res.setdefault(n, []).extend([None] * PER)
            continue
        for a, g in zip(ARGS[n][int(i):], nums):
            t = F[n][0](D(a))
            res.setdefault(n, []).append((abs(float((D(g) - t) / D(10) ** (t.adjusted() - 13))), a, g))
    return res


if __name__ == "__main__":
    ms = sys.argv[1:] or ["Philips_VG_8020", "zerobas_MSX1_EU"]
    with ThreadPoolExecutor(3) as ex:
        got = [errors(g) for g in ex.map(run, ms)]
    print("# command: python3 evidence/mathulp_probe.py " + " ".join(ms))
    print("# the error in units of the 14th digit: average size, the size nine in ten stay under, the largest and where")
    for n in F:
        print(n)
        for m, g in zip(ms, got):
            w = sorted(x for x in g[n] if x is not None)
            e = [x[0] for x in w]
            lost = sum(x is None for x in g[n])
            print(f"  {m:18} {len(e):3} results  {sum(e) / max(len(e), 1):8.2f} {e[len(e) * 9 // 10] if e else 0:8.2f} {e[-1] if e else 0:8.2f} at X={w[-1][1]}: {w[-1][2]}" + (f"  UNREAD {lost}" if lost else ""))
