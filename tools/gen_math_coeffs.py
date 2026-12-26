#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The constants of the math functions (basic/math-steps.asm), worked out here.

    python3 tools/gen_math_coeffs.py [--emit]      with --emit: write basic/math-consts.inc and basic/math-coeffs.inc

CLEAN-ROOM: every value is a mathematical constant or our own fit against the true function, worked out with 60 digits. None comes from a
reference ROM.

A polynomial is fitted at Chebyshev nodes of its range, which is close to the best fit there is; for EXP and LOG it is a quotient
P/Q, as that needs fewer constants. Each fit is then compared with the true function on a grid, and the tool stops when it is off
by more than its limit. Ranges (the functions bring the argument into them):
  SIN  sin(2 pi d) = d * S(d*d), d a part of a turn, up to .26
  ATN  atan(a) = a * A(a*a), a up to .27
  EXP  tanh(r/2) = r * P(r*r)/Q(r*r), r up to LOG(10)/4 and a little; EXP(r) = 1 + 2rP/(Q - rP)
  LOG  log((1+s)/(1-s)) = s * P(s*s)/Q(s*s), s up to .524, for numbers from .32 to 3.2
"""
import decimal
import sys
from decimal import Decimal as D

decimal.getcontext().prec = 60
PI = D("3.14159265358979323846264338327950288419716939937510582097494")
LN10 = D(10).ln()
ROUND14 = decimal.Context(prec=14, rounding=decimal.ROUND_HALF_UP)


def r14(v):
    return ROUND14.plus(v)


def series(term, ratio):
    s, k = D(0), 0
    while abs(term) > D("1e-58"):
        s += term
        k += 1
        term *= ratio(k)
    return s


def cos(x):
    return series(D(1), lambda k: -x * x / ((2 * k - 1) * (2 * k)))


def sin_turns(w):                               # sin(2 pi d)/d of w = d*d
    u = 4 * PI * PI * w
    return 2 * PI * series(D(1), lambda k: -u / ((2 * k) * (2 * k + 1)))


def atan_over(g):
    return sum((-g) ** k / (2 * k + 1) for k in range(60))


def tanh_over(z):                               # tanh(r/2)/r of z = r*r
    r = z.sqrt()
    e = r.exp()
    return (e - 1) / (e + 1) / r


def log_over(g):
    s = g.sqrt()
    return ((1 + s) / (1 - s)).ln() / s


def solve(A, b):
    n = len(b)
    M = [row + [y] for row, y in zip(A, b)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]
        for r in range(n):
            if r != c:
                f = M[r][c] / M[c][c]
                M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    return [M[i][n] / M[i][i] for i in range(n)]


def poly(c, x):                                 # c: the highest power first
    v = D(0)
    for k in c:
        v = v * x + k
    return v


def fit(name, f, top, np, nq, lead, limit, bend=D(1)):
    """P of np constants, Q of nq more and a 1: at the highest power (lead) or at the lowest.
    bend below 1 moves the nodes to the top, where SIN is largest and its last digit counts most."""
    n = np + nq
    at = [top * ((1 + cos(D(2 * i + 1) * PI / (2 * n))) / 2) ** bend for i in range(n)]
    qp = range(nq) if lead else range(1, nq + 1)
    A = [[z ** j for j in range(np)] + [-f(z) * z ** j for j in qp] for z in at]
    c = solve(A, [f(z) * (z ** nq if lead else 1) for z in at])
    P, Q = [r14(x) for x in reversed(c[:np])], [r14(x) for x in reversed(c[np:])]
    Q = ([D(1)] + Q if lead else Q + [D(1)]) if nq else [D(1)]
    worst = max(abs(poly(P, z) / poly(Q, z) / f(z) - 1) for z in (top * (i + D("0.001")) / 400 for i in range(400)))
    print(f"{name}: {np} + {nq} constants, off by {worst:.1e} at most")
    assert worst < D(limit), name
    return P, Q


S, _ = fit("SIN", sin_turns, D(".26") ** 2, 8, 0, 0, "2e-14", D(".93"))
A, _ = fit("ATN", atan_over, D(".27") ** 2, 8, 0, 0, "2e-14")
EP, EQ = fit("EXP", tanh_over, (LN10 / 4 * D("1.01")) ** 2, 3, 2, 1, "2e-14")
LP, LQ = fit("LOG", log_over, D(".524") ** 2, 5, 4, 0, "2e-14")
LN1 = (LN10 / 2).quantize(D("1e-10"))           # 11 digits, so a whole number to 999 times it is exact
assert A[-1] == 1 and S[-1] == r14(2 * PI) and LQ[-1] == 1 and EQ[0] == 1

# the first name of a row is its first constant; A ends in the 1 that EQ begins with
ROWS = [("K_HALF", [D("0.5")], ""), ("K_QUARTER", [D("0.25")], ""), ("K_TURN", [1 / (2 * PI)], "1/(2 pi)"), ("K_SQR3", [D(3).sqrt()], "SQR(3)"),
        ("K_PI6", [PI / 6], "pi/6"), ("K_PI2", [PI / 2], "pi/2"), ("K_LN1", [-LN1], "-LOG(10)/2, 11 digits"),
        ("K_LN2", [LN1 - LN10 / 2], "and the rest of it"), ("K_EXPN", [2 / LN10], "2/LOG(10)"), ("K_1000", [D("1000.5")], ""),
        ("K_SQR10", [D(10).sqrt()], "SQR(10)"), ("K_SIN", S, "SIN: the highest power first"), ("K_ATN", A[:-1], "ATN; its last is the 1 that follows"),
        ("K_ONE", [D(1)], ""), ("K_EXPQ", EQ[1:], "EXP: Q, from the 1 on"), ("K_EXPP", EP, "P"), ("K_LOGP", LP, "LOG: P"), ("K_LOGQ", LQ, "Q")]


def record(v):
    v = r14(v)
    e = v.adjusted() + 1
    d = str(int(abs(v).scaleb(14 - e))).rjust(14, "0")
    b = [(128 if v < 0 else 0) | (e + 64)] + [int(d[i:i + 2], 16) for i in range(0, 14, 2)]
    return "                db      " + ",".join(f"${x:02X}" for x in b) + f"   ; {'-' if v < 0 else ''}.{d}E{e}\n"


HEAD = """; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; GENERATED by tools/gen_math_coeffs.py; do not edit. %s
; Clean-room: mathematical constants and our own fits; none comes from a reference ROM.
; Doubles as BASIC stores them, 8 bytes: lead byte (sign, exponent + 64), 14 packed digits.

"""
P = [r[0] for r in ROWS].index("K_SIN")         # from here on the polynomials
equ, const, poly, n = "", "", "", 3             # numbers 0 to 2 are the passing doubles
for name, vals, note in ROWS[:P] + [("K_ONE", [D(1)], "")]:
    equ += f"{name:16}equ     {n}\n"
    const += f"; {name}{': ' + note if note else ''}\n" + "".join(record(v) for v in vals)
    n += len(vals)
at = 0
for name, vals, note in ROWS[P:]:
    if name != "K_ONE":
        equ += f"{name:16}equ     MATH_P+{at - 8 * (name == 'K_EXPQ')}\n"
    poly += f"; {name}{': ' + note if note else ''}\n" + "".join(record(v) for v in vals)
    at += 8 * len(vals)
print(f"{n - 3} constants, {at // 8} coefficients")
assert n <= 32 and at <= 256                    # what a step names is below 32, a coefficient one byte of its address
if "--emit" in sys.argv:
    with open("basic/math-consts.inc", "w") as f:
        f.write(HEAD % "The constants of the math functions, by number (basic/math-steps.asm)," + equ + "\nMATH_K:\n" + const)
    with open("basic/math-coeffs.inc", "w") as f:
        f.write(HEAD % "The coefficients of their polynomials, within one page (basic/math-steps.asm)." + "MATH_P:\n" + poly)
