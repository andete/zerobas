# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 evidence/sinturns_score.py > evidence/sinturns_score.out
"""D-SINDIGITS: which sine kernel stays within the reference's error bound (docs/keywords/SIN.md, R-SIN-NEAR; the
VG-8020's measured worst is 1.86 units of the 14th digit of sin(2 pi f), f the 14-digit fraction of the turns).

A host model of overflow/fp_sin.asm's kernel in zerobas's own arithmetic (basic/float-arith.asm): a multiply rounds half
up on the 15th digit; an add aligns into a 15-digit window, truncating what falls off, then rounds half up -- an
effective subtraction's exact tie toward zero; the Horner loop as fp_poly_horner. Before the change the model
reproduced zerobas's printed SIN on every measured KTR_run1 case below 0.7 except the 1E-64 underflows.

  A  the kernel before: r := round14(4d) * HALF_PI, sine r*S(r^2), cosine C(r^2)
  D  both branches in turns: sine d*S'(d^2), cosine C'(d^2) (S', C' fitted in turns)
  E  sine in turns, d*S'(d^2); cosine as A          <- built

Samples: the measured special values, 300 per decade 1E-8..1E-1 just past the decade (where r and sin(r) part), and
6000 uniform / log-uniform angles. Coefficients: today's overflow/math-coeffs.inc (S' = SIN_COEF after the change) and,
for D's cosine, a fit of cos(2 pi sqrt w) from tools/gen_math_coeffs.py's fitter."""
import io
import contextlib
import os
import random
import sys
from decimal import Decimal as D, getcontext, ROUND_HALF_UP, ROUND_HALF_DOWN, ROUND_DOWN

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
with contextlib.redirect_stdout(io.StringIO()):
    import gen_math_coeffs as g

getcontext().prec = 60
PI = g.PI


def r14(v):
    v = D(v)
    return v if v == 0 else v.quantize(D(1).scaleb(v.adjusted() - 13), rounding=ROUND_HALF_UP)


def tr(v, q):
    return D(v).quantize(q, rounding=ROUND_DOWN)


def fadd(a, b):
    a, b = D(a), D(b)
    if a == 0 or b == 0:
        return r14(a + b)
    e = max(a.adjusted(), b.adjusted())
    q = D(1).scaleb(e - 14)
    s = tr(a, q) + tr(b, q)
    if s == 0:
        return s
    s = tr(s, D(1).scaleb(s.adjusted() - 14))
    if (a < 0) != (b < 0):
        return s.quantize(D(1).scaleb(s.adjusted() - 13), rounding=ROUND_HALF_DOWN)
    return r14(s)


def horner(u, cs):                       # cs high to low
    acc = cs[0]
    for c in cs[1:]:
        acc = fadd(r14(acc * u), c)
    return acc


def table(name):
    """a 7-term table from overflow/math-coeffs.inc, high to low"""
    import re
    s = open(os.path.join(ROOT, "overflow", "math-coeffs.inc")).read()
    blk = s[s.index(name + ":"):]
    out = []
    for sg, dx, dg in re.findall(r"db (0[08]0h).*?\n\s*dw (\d+).*?\n\s*db ([\d, ]+?)\s*;", blk, re.S)[:7]:
        dx = int(dx) - (65536 if int(dx) > 32767 else 0)
        out.append(D(("-" if sg == "080h" else "") + "0." + "".join(x.strip() for x in dg.split(","))[:14] + "E" + str(dx)))
    return out


SP = table("SIN_COEF")
CA = table("COS_COEF")
with contextlib.redirect_stdout(io.StringIO()):
    W = (D(1) / 8) ** 2 * (1 + D("1e-5"))
    cfit = g.cheb_interp_coeffs(lambda w: g.cos_of_sqrt_u(4 * PI * PI * w), D(0), W, 6)
CP = [r14(x) for x in cfit][::-1]
SA_OLD = [D(x) for x in ("1.5894735016686E-10", "-2.5050716946363E-8", "2.7557313376225E-6", "-1.9841269828650E-4",
                         "8.3333333333204E-3", "-0.16666666666667", "1")]   # the sine table before the change
INV = D("0.15915494309190")
HP = D("1.5707963267949")


def split(f):
    n = int(r14(4 * f) + D("0.5"))
    return n, f - D(n) / 4


def kern(f, sine, cosine):
    n, d = split(f)
    v = sine(d) if n % 2 == 0 else cosine(d)
    return v if n % 4 < 2 else -v


def sin_r(d):
    r = r14(r14(4 * d) * HP)
    return r14(r * horner(r14(r * r), SA_OLD))


def cos_r(d):
    r = r14(r14(4 * d) * HP)
    return horner(r14(r * r), CA)


def sin_t(d):
    return r14(d * horner(r14(d * d), SP))


def cos_t(d):
    return horner(r14(d * d), CP)


def dsin(x):
    s, term, k = D(0), x, 1
    while abs(term) > D("1e-50"):
        s += term
        term = -term * x * x / ((k + 1) * (k + 2))
        k += 2
    return s


random.seed(2)
xs = [D(v) for v in ("1E-6", "-1E-6", ".001", "-.001", ".01", ".1", "-.1", "1E-5", "3.14159", "3.1415926535898",
                     "2.718281828459", "3.3333333333333", "9.5", "1000")]
for k in range(1, 9):
    xs += [r14(D(10 ** -k * random.uniform(0.95, 1.6))) for _ in range(300)]
xs += [r14(D(random.uniform(-7, 7))) for _ in range(3000)] + [r14(D(10 ** random.uniform(-8, 3))) for _ in range(3000)]

print("# command: python3 evidence/sinturns_score.py > evidence/sinturns_score.out")
print(f"{len(xs)} angles; units of the 14th digit of sin(2 pi f); the VG-8020's measured worst is 1.86")
for name, sine, cosine in (("A before", sin_r, cos_r), ("D turns", sin_t, cos_t), ("E built", sin_t, cos_r)):
    for br in (0, 1):
        worst, wx, over, tot = D(0), None, 0, 0
        for x in xs:
            t = r14(abs(x) * INV)
            f = t - int(t)
            if f == 0 or split(f)[0] % 2 != br:
                continue
            tgt = dsin(2 * PI * f)
            u = abs(kern(f, sine, cosine) - tgt) / D(1).scaleb(tgt.adjusted() - 13)
            tot += 1
            over += u > D("1.86")
            if u > worst:
                worst, wx = u, x
        print(f"{name:9} {'sine' if br == 0 else 'cosine'} branch: worst {worst:.2f} at x={wx}; over 1.86: {over} of {tot}")
