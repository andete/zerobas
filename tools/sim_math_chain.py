#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Simulate the math-pack transcendental op chains in exact 14-digit BCD and measure their accuracy.

Simulate the math-pack transcendental op chains at EXACT 14-digit BCD
precision and measure end-to-end accuracy vs high-precision truth
(docs/archive/spec-basic-mathpack-slice2.md §12 -- the slice-2a lesson §11.10: the
FIT error is not the story, the CHAIN accumulation is; 2a only discovered
that after the asm was written, so 2b proves it BEFORE).

Model: every resident fp_add/fp_sub/fp_mul/fp_div is exact-then-round-to-14-
significant-digits HALF_UP (Decimal localcontext prec=14) -- the model that
reproduced fp_atan's emitted digits bit-for-bit in the 2a investigation.
Known modelling limit: the real core keeps 14+1 guard digits through
alignment and drops the rest (no sticky digit), which can differ from
exact-then-round by 1 ulp when an add/sub aligns operands with a large
exponent gap. For EXP/LOG/POW this is rare (the +1 EXP_MAX_ULP margin
absorbs it). For the TRIG chain it is NOT measure-zero: the slice-2d
adversarial review (2026-07-14) measured ~23% of the 6026-input SIN/COS
battery differing from real hardware by exactly 1 ulp (small-u Horner adds
constantly drop shifted-out digits), and a faithful digit-level core model
reproduced all 111 live gate values bit-for-bit. This does NOT break the
ASSERTED BOUNDS -- the review re-measured the whole §14.2 envelope under
real-core semantics and every bound held (SIN/COS worst abs 1.0E-14, TAN
11 ulp) -- but this sim is a bounds/envelope proof, NOT a bit-exact
hardware oracle. The on-hardware gate (basic_probe_math_conv.py) is the
final per-input arbiter; its truth-bound tolerances carry that 1-ulp
margin. (Promoting the review's faithful-core model here is a 2e follow-up.)

Constants/coefficients are PARSED FROM overflow/math-coeffs.inc -- the sim
validates the artifact that actually ships, not a recomputation.

Run: python3 tools/sim_math_chain.py            (report + assert bounds)
     python3 tools/sim_math_chain.py --verbose  (also list every deviation)
"""
from __future__ import annotations
import decimal, re, sys, os
from decimal import Decimal as D

decimal.getcontext().prec = 60

INC = os.path.join(os.path.dirname(__file__), "..", "overflow", "math-coeffs.inc")

# Bounds asserted by this sim (and mirrored by the gate probe): measured on
# the batteries below, they are the DOCUMENTED bounded-deviation envelopes
# (§12; ATN precedent §11.10). Measured 2026-07-13: EXP worst 1 ulp / 92.0%
# correctly-rounded (the implicit-1 E(r) reconstruction); LOG worst 4 ulp /
# 87.3% correctly-rounded, every >2-ulp case in the j=8 FOLD path
# (x in [0.866,1)) where den=m'+1 needs 15 digits and dr/ds=2 doubles the
# division rounding -- irreducible without extended precision (the same
# clean-room wall as §11.10/division). EXP bound carries +1 margin over the
# measured worst for the sim's known no-sticky-digit modelling limit.
EXP_MAX_ULP = 2
LOG_MAX_ULP = 4

# POW (`^`, §13): the positive-y int path is REFERENCE-IDENTICAL by
# construction (square-and-multiply over the reference-identical fp_mul; the
# POW_REF_ANCHORS assert it bit-for-bit), so vs TRUTH it inherits the
# structure's squaring amplification: each s := s*s DOUBLES the accumulated
# relative error, so the truth deviation grows ~2^bitlen(n) -- that is the
# reference's own error, not ours to fix (bug-for-bug principle). The sim
# asserts a PER-ROW structural tripwire d <= POW_INT_ROW_K * 2^bitlen(n)
# instead of a flat bound. The frac path (EXP(y*LOG(x))) deviation scales
# with |t| = |y*log x| (result rel err ~= Delta t = t * rel-err(LOG)):
# per-row cap POW_FRAC_T_K * max(1, |t|) + POW_FRAC_T_C. Measured worst
# 2026-07-14: 7.2 ulp per unit t (835 ulp @ t=117); caps carry ~1.7x margin.
POW_INT_ROW_K = 3
POW_FRAC_T_K = 12
POW_FRAC_T_C = 10

# SIN/COS (§14): sin/cos in [-1,1], so ABSOLUTE error is the uniform, bounded
# accuracy metric (relative ulp blows up near the result-zeros -- inherent to
# every reduction incl. the reference's catastrophic COS-near-pi/2, §1.1).
# Reduction: n := round(x*2/pi) as a float integer, r := x - n*(pi/2) via the
# 2-part Cody-Waite split (SIN_C1 5-sig 1.5708 -> n*C1 EXACT for |n|<=1e9, so
# the only reduction error is n*C2's rounding, ~|x|*1e-14) + own minimax
# S/C polys. Measured 2026-07-14 vs Decimal truth on the moderate battery
# (|x|<=~1000, the realistic range): worst abs error <= 3e-14 (~a few ulp at
# magnitude 1); correctly-rounded (abs<=1 ulp) for the vast majority. Beyond
# the exact-n range the abs error grows as ~|x|*1e-14 (n*C2 rounding) -- still
# 3-6 ORDERS better than the reference (weak ~13-digit pi: sin(1000) 1649 ulp,
# sin(1e5) 2.9M ulp off truth). TAN = SIN/COS: near pi/2 the small COS makes
# it large + relatively imprecise (inherent; the reference too) -- bounded by
# a relative-ulp cap away from pi/2 and captured (not asserted tight) at it.
SIN_ABS_TOL = D("3E-14")            # abs-error bound over the moderate battery
SIN_CR_FLOOR_PCT = 85              # correctly-rounded (abs<=1 ulp) floor, |val|>=.1
TAN_MAX_ULP = 16                   # rel-ulp bound in the well-conditioned band
                                    # 0.1<=|tan|<=10 (measured worst 11: at the
                                    # band edge |sin| or |cos| ~ 0.1 amplifies
                                    # their 1e-14 abs error; ~1.5x margin). The
                                    # reference TAN is 4e4+ ulp off here.

# Correctly-rounded floors (drift tripwires, ATN_EXACT_FLOOR precedent):
# a uniform 1-2 ulp degradation would pass the bounds silently without these.
EXP_EXACT_FLOOR_PCT = 90        # measured 92.0%
LOG_EXACT_FLOOR_PCT = 85        # measured 87.3%

MAXV = D("9.9999999999999E+62")     # FPNUM magnitude ceiling (dexp +63)
MINV = D("1E-64")                   # smallest positive normal (dexp -63)


# ---- parse overflow/math-coeffs.inc ----------------------------------------------
def parse_inc(path=INC):
    """Return {label: Decimal | [Decimal, ...]} from the generated include.
    Count-prefixed coefficient tables come back as ASCENDING c[0..deg]."""
    labels = {}
    cur = None            # (name, kind) kind: 'coef' (count-prefixed) | 'recs'
    pend_sign = pend_dexp = None
    counts = {}
    with open(path) as f:
        for line in f:
            line = line.rstrip()
            m = re.match(r"^(\w+):\s*(db\s+(\d+)\s*;\s*term count.*|;.*)?$", line)
            if m and not line.lstrip().startswith(";"):
                name = m.group(1)
                if m.group(3):                       # count-prefixed coef table
                    cur = (name, "coef")
                    counts[name] = int(m.group(3))
                    labels[name] = []
                else:
                    cur = (name, "recs")
                    labels[name] = []
                continue
            t = line.strip()
            if re.match(r"^db\s+0[0-9A-Fa-f]{2}h", t):
                pend_sign = -1 if int(t.split()[1].rstrip(";h"), 16) & 0x80 else 1
            elif re.match(r"^dw\s+\d+", t):
                v = int(t.split()[1])
                pend_dexp = v - 65536 if v >= 32768 else v
            elif re.match(r"^db\s+\d+\s*,", t) and pend_sign is not None:
                digs = [int(x) for x in re.findall(r"\d+", t.split(";")[0])]
                assert len(digs) == 15 and digs[14] == 0, line
                mant = sum(D(d) * D(10) ** (-i) for i, d in enumerate(digs[:14]))
                val = pend_sign * mant * D(10) ** (pend_dexp - 1)
                if mant == 0:
                    val = D(0)
                labels[cur[0]].append(val)
                pend_sign = pend_dexp = None
    out = {}
    for name, vals in labels.items():
        if name in counts:
            assert len(vals) == counts[name], name
            out[name] = list(reversed(vals))         # emitted c[deg]..c[0]
        elif len(vals) == 1:
            out[name] = vals[0]
        else:
            out[name] = vals
    return out


# ---- the 14-digit BCD op model ----------------------------------------------
def fp14(v):
    if v == 0:
        return D(0)
    with decimal.localcontext() as c:
        c.prec = 14
        c.rounding = decimal.ROUND_HALF_UP
        return +v

def op(a, b, kind):
    with decimal.localcontext() as c:
        c.prec = 14
        c.rounding = decimal.ROUND_HALF_UP
        if kind == "+": return a + b
        if kind == "-": return a - b
        if kind == "*": return a * b
        if kind == "/": return a / b
    raise AssertionError(kind)

def horner14(x, coeffs_asc):
    """acc := c[top]; acc := acc*x + c[i] -- each step rounded to 14, exactly
    fp_poly_horner's fp_mul/fp_add sequence."""
    acc = coeffs_asc[-1]
    for c in reversed(coeffs_asc[:-1]):
        acc = op(op(acc, x, "*"), c, "+")
    return acc


# ---- EXP chain (§12) ---------------------------------------------------------
def exp_chain(K, x):
    """x: 14-digit Decimal. Returns Decimal result, 'Overflow', or D(0)."""
    if abs(x) >= 1000:                     # main-side coarse dexp>=4 disposition
        return "Overflow" if x > 0 else D(0)
    q = op(x, K["EXP_RC"], "*")
    # nearest-int, HALF-AWAY on the magnitude (the tenant reads the digit at
    # the dexp boundary -- identical to floor(|q|+0.5) with the sign restored)
    n8 = int((abs(q) + D("0.5")).to_integral_value(rounding=decimal.ROUND_FLOOR))
    if q < 0:
        n8 = -n8
    if n8 > 552:
        return "Overflow"
    if n8 < -552:
        return D(0)
    n, m = n8 >> 3, n8 & 7
    n8fp = D(n8)
    r = op(x, op(n8fp, K["EXP_C1"], "*"), "-")
    r = op(r, op(n8fp, K["EXP_C2"], "*"), "-")
    if m:
        r = op(r, K["EXP_TCOR"][m - 1], "-")
    # exp(r) = 1 + r*E(r) with the leading 1 implicit-exact; reconstruct as
    # T-hat + T-hat*(r*E) so the poly error is amplified by T*r (~1.1x), not
    # by T (up to 7.5x) -- see gen_math_coeffs.expm1_over_r.
    e_val = horner14(r, K["EXP_COEF"])
    w = op(r, e_val, "*")
    if m:
        t = K["POW8_TBL"][m]
        p = op(t, op(t, w, "*"), "+")
    else:
        p = op(D(1), w, "+")
    res = op(p, D(10) ** n, "*")           # exact decimal scaling
    if abs(res) > MAXV:
        return "Overflow"
    if res != 0 and abs(res) < MINV:
        return D(0)
    return res

def exp_truth(x):
    t = fp14(x.exp())
    if t > MAXV:
        return "Overflow"
    if t != 0 and abs(t) < MINV:
        return D(0)
    return t


# ---- LOG chain (§12) ---------------------------------------------------------
def log_chain(K, x):
    """x: positive 14-digit Decimal (x<=0 rejected main-side)."""
    e = x.adjusted()                       # e' = dexp-1, read off the record
    mant = x.scaleb(-e)                    # m in [1,10), exact
    j = sum(1 for bp in K["LOG_BP"] if mant > bp)
    if j == 8:
        mant = mant.scaleb(-1)             # m/10, exact (dexp decrement)
        e += 1
        j = 0
    k = K["POW8_TBL"][j]
    s = op(op(mant, k, "-"), op(mant, k, "+"), "/")
    g = op(s, s, "*")
    r = op(s, horner14(g, K["LOG_COEF"]), "*")
    if e == -1:
        # the e'=-1 decade: ONE merged scale-matched add (ln(K-hat)-ln10) --
        # the split e'*C1 + LNK path cancels a decade above the result and
        # costs up to 10 result-ulps per intermediate rounding.
        return op(r, K["NEGLNK_TBL"][j], "+")
    if e:
        r = op(r, op(D(e), K["LN10_C2"], "*"), "+")
    if j:
        r = op(r, K["LNK_TBL"][j - 1], "+")
    if e:
        r = op(r, op(D(e), K["LN10_C1"], "*"), "+")
    return r

def log_truth(x):
    return fp14(x.ln())


# ---- POW (`^`) chain (§13) ---------------------------------------------------
# Integer path: the black-box-pinned reference structure (char_pow rounds 1-5,
# 2026-07-14): acc := 1; per SET bit of n=|y| acc := fp_mul(acc, s); n >>= 1;
# if n != 0, s := fp_mul(s, s).  Every fp_mul carries the E1+E2 >= 64
# PRE-normalisation Overflow gate (E = offset exponent of 0.m*10^E == our
# dexp) -- the same check_preexp_bounds our fp_mul already has, CONFIRMED in
# the reference's own `*` (1D61*10 / 1D31*1D31 / 2D62*4 all Overflow though
# 2D62*4's product fits; 9D61*9 fine).  This makes the reference's odd
# overflow surface (10^62 Overflow yet 2^207=2.06e62 fine, 1D62^1 Overflow)
# an emergent property we reproduce for free.  Negative y: p := x^|y| FIRST,
# then reciprocal -- p==0 (underflow) => Overflow error (.5^-2000), else 1/p.
# Fractional path: EXP(y*LOG(x)) (bit-for-bit the reference's own derivation,
# math-pack spec 5.1); x<0 => Illegal function call; zero-base and y==0
# dispositions precede everything (0^0=1, 0^neg => Division by zero).

def fpE(v):
    """Offset decimal exponent: v = 0.m * 10^E (== the FPNUM dexp field)."""
    return v.adjusted() + 1

def mul_chk(a, b):
    """fp_mul with the pre-normalisation E-sum gate + underflow-to-zero."""
    if not isinstance(a, D) or not isinstance(b, D):
        return "Overflow"                      # propagate
    if a == 0 or b == 0:
        return D(0)
    if fpE(a) + fpE(b) >= 64:
        return "Overflow"
    p = op(a, b, "*")
    if p != 0 and abs(p) < MINV:
        return D(0)
    return p

def pow_int_core(x, n):
    """x^n for n in 0..32768 via the pinned LSB-first square-and-multiply."""
    acc, s = D(1), x
    while n:
        if n & 1:
            acc = mul_chk(acc, s)
            if acc == "Overflow":
                return "Overflow"
        n >>= 1
        if n:
            s = mul_chk(s, s)
            if s == "Overflow":
                return "Overflow"
    return acc

def pow_chain(K, x, y):
    """Full `^` model. Returns Decimal, 'Overflow', 'Division by zero',
    or 'Illegal function call'."""
    if y == 0:
        return D(1)                            # incl. 0^0 = 1
    if x == 0:
        return D(0) if y > 0 else "Division by zero"
    if y == y.to_integral_value() and -32768 <= y <= 32767:
        p = pow_int_core(x, int(abs(y)))
        if y > 0 or p == "Overflow":
            return p
        if p == 0:
            return "Overflow"                  # reciprocal of underflowed 0
        r = op(D(1), p, "/")                   # our fp_div: correctly rounded
        if abs(r) > MAXV:
            return "Overflow"
        return r
    if x < 0:
        return "Illegal function call"
    lg = log_chain(K, x)
    t = mul_chk(y, lg)
    if t == "Overflow":
        return "Overflow"
    return exp_chain(K, t)

# ---- SIN / COS / TAN chain (§14) ---------------------------------------------
PI = D("3.14159265358979323846264338327950288419716939937510582097494")

def _round_int(q):
    """nearest-integer of the 14-digit float q (HALF_UP on the magnitude), the
    value the tenant hand-extracts from q's own dexp/digit fields."""
    return int((abs(q)).to_integral_value(rounding=decimal.ROUND_HALF_UP))

def sincos_chain(K, x, fn):
    """fn in {'sin','cos'}. n := round(|x|*2/pi) (float int); r := |x| - n*C1 -
    n*C2 (2-part Cody-Waite); quadrant q=(n+off)&3 selects +-sin(r)/+-cos(r);
    sin(r)=r*S(r^2), cos(r)=C(r^2). SIN applies the |x| sign (odd); COS is even."""
    a = abs(x)
    xs = -1 if x < 0 else 1
    q = op(a, K["TWO_OVER_PI"], "*")
    # sck_floor (§14.5): the asm bails when q'=q+0.5 has dexp'>=15 (the units
    # digit falls off the 14-digit array, |x| >= ~1.57E14) -> designed floor
    # sv=0/cv=1 (SIN=0, COS=1, TAN=0). Mirror it so the sim and asm agree past
    # 1E14 (the moderate/large batteries stop well below, so this only guards
    # the boundary and keeps tan_chain from a 0/0 there).
    if op(q, D("0.5"), "+") >= D("1E14"):
        return fp14(D(1)) if fn == "cos" else fp14(D(0))
    n = _round_int(q)
    nf = fp14(D(n))
    r = op(a, op(nf, K["SIN_C1"], "*"), "-")
    r = op(r, op(nf, K["SIN_C2"], "*"), "-")
    off = 0 if fn == "sin" else 1
    qq = (n + off) & 3
    u = op(r, r, "*")
    sv = op(r, horner14(u, K["SIN_COEF"]), "*")        # sin(r) = r*S(r^2)
    cv = horner14(u, K["COS_COEF"])                     # cos(r) = C(r^2)
    v = {0: sv, 1: cv, 2: -sv, 3: -cv}[qq]             # fp negate: exact
    if fn == "sin" and xs < 0:
        v = -v
    return fp14(v)

def sincos_truth(x, fn):
    with decimal.localcontext() as c:
        c.prec = 60
        k = (x / (PI / 2)).to_integral_value(rounding=decimal.ROUND_HALF_EVEN)
        r = x - k * (PI / 2)
        sv = _series_sin(r); cv = _series_cos(r)
        q = int(k) % 4
        v = ({0: sv, 1: cv, 2: -sv, 3: -cv}[q] if fn == "sin"
             else {0: cv, 1: -sv, 2: -cv, 3: sv}[q])
    return fp14(v)

def _series_sin(r):
    acc = D(0); term = r; t2 = r * r; k = 1; sg = 1
    for _ in range(60):
        acc += sg * term; term = term * t2 / ((k + 1) * (k + 2)); k += 2; sg = -sg
    return acc

def _series_cos(r):
    acc = D(0); term = D(1); t2 = r * r; k = 0; sg = 1
    for _ in range(60):
        acc += sg * term; term = term * t2 / ((k + 1) * (k + 2)); k += 2; sg = -sg
    return acc

def tan_chain(K, x):
    """TAN(x) = SIN(x)/COS(x) bit-for-bit (§1.2). cos==0 -> reference returns a
    large finite (no error); the tenant's own fp_div dispositions it."""
    s = sincos_chain(K, x, "sin")
    c = sincos_chain(K, x, "cos")
    if c == 0:
        return "Overflow"
    return op(s, c, "/")

def tan_truth(x):
    with decimal.localcontext() as c:
        c.prec = 60
        s = sincos_truth(x, "sin"); cc = sincos_truth(x, "cos")
        if cc == 0:
            return "Overflow"
        return fp14(D(s) / D(cc))


def pow_truth(x, y):
    """14-digit-rounded true x^y with the FPNUM range mapping."""
    if y == 0:
        return D(1)
    if x == 0:
        return D(0) if y > 0 else "Division by zero"
    if y == y.to_integral_value():
        with decimal.localcontext() as c:
            c.prec = 80
            t = x ** int(y)
    else:
        if x < 0:
            return "Illegal function call"
        with decimal.localcontext() as c:
            c.prec = 60
            t = (y * x.ln()).exp()
    t = fp14(t)
    if abs(t) > MAXV:
        return "Overflow"
    if t != 0 and abs(t) < MINV:
        return D(0)
    return t


# The captured reference outputs (char_pow rounds 1-5, VG-8020 2026-07-14):
# positive-y integer-path rows are asserted BIT-FOR-BIT -- our fp_mul is
# reference-identical, so the composition must be too; this pins the loop
# structure. Negative-y and fractional rows are NOT asserted against the
# reference (our correctly-rounded div / own EXP+LOG deviate by design).
POW_REF_ANCHORS = [
    ("2",      40,     D("1099511627776")),
    ("3",      20,     D("3486784401")),
    ("2",      50,     D("1.1258999068426E+15")),
    ("3",      33,     D("5.5590605665554E+15")),
    ("7",      19,     D("1.1398895185373E+16")),
    ("1.1",    20,     D("6.7274999493256")),
    ("1.01",   100,    D("2.7048138294216")),
    ("5",      27,     D("7.4505805969238E+18")),
    ("5",      88,     D("3.2311742677853E+61")),
    ("2",      127,    D("1.7014118346047E+38")),
    ("2",      207,    D("2.0568806966517E+62")),
    ("10",     31,     D("1E+31")),
    ("10",     32,     D("1E+32")),
    ("10",     47,     D("1E+47")),
    ("0.1",    63,     D("1E-63")),
    ("-2",     3,      D("-8")),
    ("-2",     10,     D("1024")),
    ("-1",     32767,  D("-1")),
    ("-1",     32768,  "Illegal function call"),   # past int16 -> frac path
    ("10",     62,     "Overflow"),    # acc(10^30)*s5(10^32): E 31+33 = 64
    ("10",     63,     "Overflow"),
    ("2",      210,    "Overflow"),    # true overflow (1.6e63 > ceiling)
    ("-10",    63,     "Overflow"),
    ("1E62",   1,      "Overflow"),    # acc=1*x: E 1+63 = 64
    ("1E31",   3,      "Overflow"),    # square chain: E 32+32 = 64
    ("1E12",   5,      D("1E+60")),
    ("0.5",    2000,   D(0)),
    ("0.5",    -2000,  "Overflow"),    # reciprocal of underflowed 0
    ("2",      -32768, "Overflow"),    # 2^32768 overflows first
    ("10",     -63,    "Overflow"),    # 10^63 overflows before the reciprocal
    ("10",     -31,    D("1E-31")),
    ("10",     -32,    D("1E-32")),
]


def battery_pow_int():
    """(x, n) truth battery for the integer path (chain-error growth ~log2 n)."""
    pairs = []
    seed = 0x77
    for i in range(3000):
        seed = (seed * 6364136223846793005 + 1442695040888963407) % (1 << 64)
        u = D(seed % 10 ** 14) / D(10 ** 14)
        mant = fp14(u * 9 + 1)                     # [1,10) 14-digit
        ex = (seed >> 24) % 7 - 3                  # modest decades
        x = fp14(mant * D(10) ** ex)
        n = (seed >> 40) % 300 + 2
        if i % 3 == 0:
            n = -n
        # keep the pair inside the representable envelope (with margin for
        # the square chain: it reaches x^(2^ceil(log2 n)))
        span = abs(D(n) * x.ln() / D(10).ln())
        if span > 55:
            continue
        pairs.append((x, D(n)))
    pairs += [(D("0.99999999999999"), D(32767)),
              (D("1.0000000000001"), D(32767)),
              (D("1.0000000000001"), D(-32768)),
              (D("2"), D(-40)), (D("3"), D(-5)), (D("2"), D(-10))]
    return pairs

def battery_pow_frac():
    """(x, y) truth battery for the EXP(y*LOG(x)) path."""
    pairs = [(D("2"), D("0.5")), (D("7"), D("2.5")), (D("10"), D("-2.5")),
             (D("123.456"), D("7.89")), (D("10"), D("62.5")),
             (D("1.0000000000001"), D("1234.5")), (D("0.5"), D("-100.25"))]
    seed = 0x5C
    for i in range(3000):
        seed = (seed * 6364136223846793005 + 1442695040888963407) % (1 << 64)
        u = D(seed % 10 ** 14) / D(10 ** 14)
        x = fp14((u * 9 + 1) * D(10) ** ((seed >> 20) % 11 - 5))
        v = D((seed >> 32) % 10 ** 8) / D(10 ** 8)
        y = fp14((v - D("0.5")) * 40)              # [-20, 20)
        if y == y.to_integral_value():
            y += D("0.5")
        span = abs(y * x.ln() / D(10).ln())
        if span > 62:
            continue
        pairs.append((x, y))
    return pairs


# ---- ulp + batteries ----------------------------------------------------------
def ulp_dist(val, truth):
    if truth == 0:
        return None if val == 0 else 10 ** 9
    if not isinstance(val, D) or not isinstance(truth, D):
        return None if val == truth else 10 ** 9
    return abs(val - truth) / D(10) ** (truth.adjusted() - 13)

def battery_exp():
    xs = ["0", "1", "-1", "2", "-2", "0.5", "-0.5", "0.001", "-0.001",
          "1e-9", "-1e-9", "1e-13", "-1e-13", "10", "-10", "20", "-20",
          "88", "100", "142.7", "145", "145.06", "145.062", "145.063",
          "146", "-147", "-147.3", "-147.4", "-148",
          "0.14391156831213", "0.14391156831214", "-0.14391156831213",
          "6.28", "8.8", "2.3025850929940", "-2.3025850929940",
          "4.6051701859881", "23.025850929940"]
    seed = 0x2B
    for i in range(4000):
        seed = (seed * 6364136223846793005 + 1442695040888963407) % (1 << 64)
        u = D(seed % 10 ** 14) / D(10 ** 14)
        if i % 2:
            v = (u - D("0.5")) * 10                       # uniform [-5,5)
        else:
            ex = int(u * 100) % 145                        # log-uniform-ish
            v = (u * 9 + 1) * D(10) ** (ex % 3) * (1 if i % 4 < 2 else -1)
            if v < -147 or v > 145:
                v = v % 100
        xs.append(str(fp14(v)))
    return [fp14(D(x)) for x in xs]

def battery_log():
    xs = ["1", "2", "3", "10", "0.5", "0.1", "0.99", "1.01",
          "2.7182818284590", "9.9999999999999E62", "1E-64", "1E62",
          "1.0676350345268E-64", "0.001", "1000", "7", "0.25"]
    for kk in range(1, 14):                       # 1 +- 10^-k (near-1 accuracy)
        xs += [str(fp14(1 + D(10) ** -kk)), str(fp14(1 - D(10) ** -kk))]
    for ee in range(-64, 63, 7):                  # exact decades
        xs.append(f"1E{ee}")
    seed = 0x10
    for i in range(4000):
        seed = (seed * 6364136223846793005 + 1442695040888963407) % (1 << 64)
        u = D(seed % 10 ** 14) / D(10 ** 14)
        mant = u * 9 + 1                          # [1,10)
        ex = (seed >> 32) % 127 - 64              # dexp-1 in [-64,62]
        if i % 2:
            ex = (seed >> 32) % 5 - 2             # half the draws near 1
        xs.append(str(fp14(mant * D(10) ** ex)))
    return [fp14(D(x)) for x in xs]

def battery_log_breakpoints(K):
    """BP straddles (both scan outcomes) + exact K-hat hits (s=0 fast rail)."""
    xs = []
    for bp in K["LOG_BP"]:
        u = bp.adjusted() - 13
        xs += [bp, bp - D(10) ** u, bp + D(10) ** u]
    xs += [k for k in K["POW8_TBL"]]
    return [fp14(x) for x in xs]


def battery_trig():
    """Moderate-range x (the realistic SIN/COS/TAN domain): dense small angles,
    quadrant boundaries, negatives, up to ~1000. Large-x floor sampled
    separately (battery_trig_large) since abs error there grows with |x|."""
    xs = ["0", "0.0001", "0.5", "-0.5", "1", "-1", "1.5", "2", "3", "-3",
          "3.1415926535898", "1.5707963267949", "0.78539816339745",
          "-0.78539816339745", "6.2831853071796", "4.7123889803847",
          "100", "-100", "628.31853071796", "1000", "-1000", "3.14159",
          "0.7853981633974", "12.566370614359", "355", "6.28"]
    seed = 0x9A
    for i in range(6000):
        seed = (seed * 6364136223846793005 + 1442695040888963407) % (1 << 64)
        u = D(seed % 10 ** 14) / D(10 ** 14)
        if i % 3 == 0:
            v = (u - D("0.5")) * 8                        # dense near 0, few periods
        elif i % 3 == 1:
            v = (u - D("0.5")) * 2000                     # up to ~1000
        else:
            v = (u - D("0.5")) * 20                       # a handful of periods
        xs.append(str(fp14(v)))
    return [fp14(D(x)) for x in xs]

def battery_trig_large():
    """Large-|x| samples: abs error grows ~|x|*1e-14 (n*C2 rounding), still far
    below the reference. Returns (x, expected_abs_bound) rows."""
    rows = []
    seed = 0x3D
    for _ in range(2000):
        seed = (seed * 6364136223846793005 + 1442695040888963407) % (1 << 64)
        u = D(seed % 10 ** 14) / D(10 ** 14)
        ex = seed % 7 + 4                                 # 1e4 .. 1e10
        x = fp14((u - D("0.5")) * 2 * D(10) ** ex)
        rows.append(x)
    return rows


def run(name, xs, chain, truth, bound, verbose, floor_pct=0):
    worst, worst_x, exact, total, dev = D(0), None, 0, 0, []
    hist = {}
    for x in xs:
        got, want = chain(x), truth(x)
        d = ulp_dist(got, want)
        if d is None:
            exact += 1
            total += 1
            continue
        total += 1
        b = int(d.to_integral_value(rounding=decimal.ROUND_CEILING)) \
            if isinstance(d, D) else d
        hist[b] = hist.get(b, 0) + 1
        if b == 0:
            exact += 1
        else:
            dev.append((d, x, got, want))
        if isinstance(d, D) and d > worst:
            worst, worst_x = d, x
    dev.sort(reverse=True)
    print(f"\n--- {name}: {total} inputs ---")
    print(f"worst {worst} ulp @ x={worst_x}; correctly-rounded {exact}/{total} "
          f"({100.0 * exact / total:.1f}%)")
    print(f"ulp histogram: " + ", ".join(f"{k}:{v}" for k, v in sorted(hist.items())))
    if verbose:
        for d, x, got, want in dev[:40]:
            print(f"  {d} ulp  x={x}  got={got}  truth={want}")
    assert worst <= bound, f"{name} worst {worst} ulp exceeds bound {bound}"
    assert 100.0 * exact / total >= floor_pct, \
        f"{name} correctly-rounded {100.0 * exact / total:.1f}% under floor {floor_pct}%"
    return worst, exact, total


# ---- RND (§15): EXACT decimal LCG, reference-IDENTICAL --------------------
# UNLIKE the transcendentals, RND is not an approximation with a deviation
# envelope -- it is a pseudo-random generator whose entire contract is that a
# fixed-seed program reproduces the reference's sequence bit-for-bit. The
# recurrence is EXACT integer arithmetic mod 10^14, so reference-identity is
# both ACHIEVABLE (no coefficients-in-ROM wall; A/C/S0 are constants recovered
# purely black-box, admissible §4.2) and REQUIRED. Characterized on the
# Philips VG-8020 2026-07-14 (evidence/char_rnd*.py, ~15 transitions + the
# reseed battery, all exact):
RND_A = 21132486540519      # multiplier
RND_C = 14389820420821      # increment
RND_S0 = 40649651372358     # power-on seed (cold RND(0) reads it; step->cold S1)
RND_M = 10 ** 14            # modulus (14-digit BCD state)


def rnd_advance_ref(S):
    """The exact recurrence, as a Python big-int (the oracle)."""
    return (RND_A * S + RND_C) % RND_M


def _digits14(n):
    """14-element little-endian decimal digit list (d[0]=units) of n mod 1e14."""
    n %= RND_M
    return [(n // 10 ** i) % 10 for i in range(14)]


def _from_digits(d):
    return sum(d[i] * 10 ** i for i in range(len(d)))


def rnd_advance_bcd(S):
    """MODEL OF THE INTENDED ASM ALGORITHM (proven here BEFORE asm): 14-digit
    BCD schoolbook multiply-add keeping ONLY the low 14 digits (mod 1e14) --
    fp_mul is the WRONG tool (it keeps the HIGH 14 significant digits of
    A*S ~ 2e27; we need the LOW 14). Multiply S by A one A-digit at a time with
    a running BCD carry, accumulate shifted, and DROP every partial-product
    digit at position >=14 (they cannot affect the result mod 1e14). Then add C
    with a 14-digit BCD ripple carry. This must equal rnd_advance_ref exactly."""
    sd = _digits14(S)
    ad = _digits14(RND_A)
    acc = [0] * 14                       # 14-digit accumulator (the low window)
    for j in range(14):                  # for each digit of A at weight 10^j
        if ad[j] == 0:
            continue
        carry = 0
        # partial = sd * ad[j], written starting at digit position j; any digit
        # that would land at position >=14 is dropped (mod 1e14).
        for i in range(14 - j):
            p = sd[i] * ad[j] + acc[i + j] + carry
            acc[i + j] = p % 10
            carry = p // 10
        # remaining carry falls off the top (>= position 14) -> dropped.
    # + C with a 14-digit ripple-carry BCD add
    cd = _digits14(RND_C)
    carry = 0
    for i in range(14):
        s = acc[i] + cd[i] + carry
        acc[i] = s % 10
        carry = s // 10
    return _from_digits(acc)


def rnd_output(S):
    """The FAC value the state produces: S * 10^-14 in [0,1), 14-sig BCD."""
    return (D(S) / D(RND_M))


def rnd_mant14(coef_digits):
    """mant14 for RND(x<0): the FAC's 14 mantissa-digit slots of the argument
    (normalized coefficient, exponent & sign ignored) as an integer. `coef_digits`
    is that 14-char digit string (a double fills 14; a single 6 + trailing 0s)."""
    return int(coef_digits.ljust(14, "0"))


# Reference anchors captured black-box (evidence/char_rnd*.py). Every value is
# the EXACT 14-digit state; the model must reproduce each bit-for-bit.
RND_COLD = [40649651372358, 59521943994623, 10658628050158,
            76597651772823, 57756392935958]                 # S0 then 4 advances
RND_AFTER_M1 = [4389820420821, 9624868166920, 21069655852301,
                32651736305040, 47775124336581, 34091470846360,
                12971184081661]                             # RND(-1) seed + 6 adv
# RND(-arg): (mant14 digit string, resulting seed state)
RND_RESEED = [
    ("10000000000000", 4389820420821),   # -1  (also -0.001, -1E9: same mantissa)
    ("50000000000000", 64389820420821),  # -.5
    ("15000000000000", 99389820420821),  # -1.5
    ("32767000000000", 462820420821),    # -32767
    ("25600000000000", 789820420821),    # -256
    ("65536000000000", 67573820420821),  # -65536
    ("33333333333333", 7345658240648),   # -1/3 (double: 14 threes)
    ("66666666666667", 21433982600994),  # -2/3 (double: rounds 14th up)
    ("33333300000000", 96372520420821),  # -A! where A!=1/3 (single: 6 + zeros)
]


def rnd_validate():
    """Assert the exact model AND the intended BCD algorithm reproduce every
    captured reference anchor bit-for-bit, and that the BCD algorithm equals the
    reference recurrence over a large deterministic battery."""
    # 1) advance reproduces the cold sequence and the post-reseed sequence
    for seq, tag in ((RND_COLD, "cold"), (RND_AFTER_M1, "after-(-1)")):
        S = seq[0]
        for k in range(1, len(seq)):
            r = rnd_advance_ref(S)
            b = rnd_advance_bcd(S)
            assert r == seq[k], f"RND {tag} step {k}: ref {r} != captured {seq[k]}"
            assert b == seq[k], f"RND {tag} step {k}: BCD {b} != captured {seq[k]}"
            S = r
    # 2) reseed: advance(mant14) == captured seed (both ref and BCD algorithm)
    for digs, seed in RND_RESEED:
        m = rnd_mant14(digs)
        assert rnd_advance_ref(m) == seed, f"RND reseed {digs}: ref != {seed}"
        assert rnd_advance_bcd(m) == seed, f"RND reseed {digs}: BCD != {seed}"
    # 3) BCD algorithm == exact recurrence over a big deterministic battery
    #    (Weyl-ish spread of states; no RNG so the run is reproducible)
    S = RND_S0
    mism = 0
    for _ in range(20000):
        if rnd_advance_bcd(S) != rnd_advance_ref(S):
            mism += 1
        S = (S + 3141592653589) % RND_M         # deterministic sweep of states
    assert mism == 0, f"BCD algorithm diverged from recurrence on {mism} states"
    # 4) output is exactly S*10^-14 in [0,1)
    assert rnd_output(4389820420821) == D("0.04389820420821")
    assert D(0) <= rnd_output(RND_S0) < D(1)
    print("\n--- RND (§15): exact LCG reference-IDENTITY ---")
    print(f"  A={RND_A} C={RND_C} S0={RND_S0} M=1e14")
    print(f"  {len(RND_COLD)-1 + len(RND_AFTER_M1)-1} advance anchors + "
          f"{len(RND_RESEED)} reseed anchors reproduced bit-for-bit "
          f"(ref AND intended-BCD algorithm)")
    print(f"  intended-BCD multiply-add == exact recurrence over 20000 states")


if __name__ == "__main__":
    verbose = "--verbose" in sys.argv
    K = parse_inc()
    # identity anchors the asm relies on (§12): EXP(0)=1 and LOG(1)=0 EXACT
    assert exp_chain(K, D(0)) == 1, "EXP(0) must be exactly 1"
    assert log_chain(K, D(1)) == 0, "LOG(1) must be exactly 0"
    # range-end dispositions match the characterized reference (task-1 capture)
    assert exp_chain(K, fp14(D("145.063"))) == "Overflow"
    assert isinstance(exp_chain(K, fp14(D("145.062"))), D)
    assert exp_chain(K, fp14(D("-147.4"))) == 0
    assert isinstance(exp_chain(K, fp14(D("-147.3"))), D)
    assert exp_chain(K, D(1000)) == "Overflow" and exp_chain(K, D(-1000)) == 0

    run("EXP", battery_exp(), lambda x: exp_chain(K, x), exp_truth,
        EXP_MAX_ULP, verbose, EXP_EXACT_FLOOR_PCT)
    run("LOG", battery_log() + battery_log_breakpoints(K),
        lambda x: log_chain(K, x), log_truth, LOG_MAX_ULP, verbose,
        LOG_EXACT_FLOOR_PCT)

    # --- POW (§13) -----------------------------------------------------------
    # 1) the reference anchors, BIT-FOR-BIT (positive-y int path + the whole
    #    disposition surface): this is the loop-structure proof.
    bad = []
    for xs_, n_, want in POW_REF_ANCHORS:
        got = pow_chain(K, fp14(D(xs_)), D(n_))
        if isinstance(want, D):
            okrow = isinstance(got, D) and got == want
        else:
            okrow = got == want
        if not okrow:
            bad.append((xs_, n_, got, want))
    for xs_, n_, got, want in bad:
        print(f"POW ANCHOR MISS: {xs_}^{n_}: got {got}, reference {want}")
    assert not bad, f"{len(bad)} POW reference anchors missed"
    print(f"\nPOW: all {len(POW_REF_ANCHORS)} reference anchors reproduced "
          f"bit-for-bit")
    # 2) int-path truth battery: PER-ROW structural tripwire (see bound notes)
    pairs = battery_pow_int()
    worst_ratio, worst_pair, worst_d, total = D(0), None, D(0), 0
    for x_, y_ in pairs:
        got = pow_chain(K, x_, y_)
        want = pow_truth(x_, y_)
        d = ulp_dist(got, want)
        if d is None:
            total += 1
            continue
        total += 1
        cap = D(POW_INT_ROW_K * (1 << int(abs(y_)).bit_length()))
        assert d <= cap, \
            f"POW-int {x_}^{y_}: {d} ulp exceeds structural cap {cap}"
        if isinstance(d, D):
            ratio = d / cap
            if ratio > worst_ratio:
                worst_ratio, worst_pair, worst_d = ratio, (x_, y_), d
    print(f"\n--- POW-int: {total} inputs, per-row caps HELD "
          f"(K={POW_INT_ROW_K} * 2^bitlen(n)) ---")
    if worst_pair:
        print(f"worst cap-fraction {worst_ratio:.2f} "
              f"({worst_d} ulp) @ {worst_pair[0]}^{worst_pair[1]}")
    # 3) frac-path truth battery: per-row t-scaled cap (see bound notes)
    fpairs = battery_pow_frac()
    worst_ratio, worst_pair, worst_d, total = D(0), None, D(0), 0
    for x_, y_ in fpairs:
        got = pow_chain(K, x_, y_)
        want = pow_truth(x_, y_)
        d = ulp_dist(got, want)
        total += 1
        if d is None:
            continue
        with decimal.localcontext() as c:
            c.prec = 30
            t_ = abs(y_ * x_.ln())
        cap = D(POW_FRAC_T_K) * max(D(1), t_) + POW_FRAC_T_C
        assert d <= cap, \
            f"POW-frac {x_}^{y_} (t={t_:.1f}): {d} ulp exceeds cap {cap:.0f}"
        if isinstance(d, D):
            ratio = d / cap
            if ratio > worst_ratio:
                worst_ratio, worst_pair, worst_d = ratio, (x_, y_), d
    print(f"\n--- POW-frac: {total} inputs, per-row t-scaled caps HELD "
          f"({POW_FRAC_T_K}*max(1,|t|)+{POW_FRAC_T_C}) ---")
    if worst_pair:
        print(f"worst cap-fraction {worst_ratio:.2f} "
              f"({worst_d} ulp) @ {worst_pair[0]}^{worst_pair[1]}")
    # --- SIN / COS / TAN (§14) ----------------------------------------------
    # exactness anchors the asm relies on: SIN(0)=0, COS(0)=1, TAN(0)=0
    assert sincos_chain(K, D(0), "sin") == 0, "SIN(0) must be exactly 0"
    assert sincos_chain(K, D(0), "cos") == 1, "COS(0) must be exactly 1"
    assert tan_chain(K, D(0)) == 0, "TAN(0) must be exactly 0"
    # sck_floor anchors (§14.5, |x| >= ~1.57E14 -> designed 0/1/0)
    for fv in (D("1E15"), D("-1E15"), D("2E14")):
        assert sincos_chain(K, fv, "sin") == 0, f"floor SIN({fv}) must be 0"
        assert sincos_chain(K, fv, "cos") == 1, f"floor COS({fv}) must be 1"
        assert tan_chain(K, fv) == 0, f"floor TAN({fv}) must be 0"
    # oddness / evenness (exact structural identities)
    for xv in ("1", "2.5", "100"):
        xx = fp14(D(xv))
        assert sincos_chain(K, xx, "sin") == -sincos_chain(K, -xx, "sin"), xv
        assert sincos_chain(K, xx, "cos") == sincos_chain(K, -xx, "cos"), xv

    trig_xs = battery_trig()
    for name, fn in (("SIN", "sin"), ("COS", "cos")):
        worst_abs, wx, cr, tot = D(0), None, 0, 0
        for x in trig_xs:
            got = sincos_chain(K, x, fn); want = sincos_truth(x, fn)
            ae = abs(got - want)
            if ae > worst_abs:
                worst_abs, wx = ae, x
            if abs(want) >= D("0.1"):
                tot += 1
                if ulp_dist(got, want) in (None, D(0)) or (
                        isinstance(ulp_dist(got, want), D)
                        and ulp_dist(got, want) <= 1):
                    cr += 1
        pct = 100.0 * cr / tot
        print(f"\n--- {name}: {len(trig_xs)} inputs ---")
        print(f"worst abs error {worst_abs:.2e} @ x={wx}; "
              f"correctly-rounded (|val|>=.1) {cr}/{tot} ({pct:.1f}%)")
        assert worst_abs <= SIN_ABS_TOL, \
            f"{name} worst abs {worst_abs} exceeds {SIN_ABS_TOL}"
        assert pct >= SIN_CR_FLOOR_PCT, \
            f"{name} correctly-rounded {pct:.1f}% under floor {SIN_CR_FLOOR_PCT}%"

    # TAN in the WELL-CONDITIONED band 0.1<=|tan|<=10 (bounded away from both
    # tan's zeros at k*pi -- near-0 relative blowup -- AND its poles at pi/2+k*pi
    # -- near-inf; BOTH inherent to sin/cos, the reference too, captured not
    # asserted): relative-ulp bound.
    worst_t, wtx, tot_t = D(0), None, 0
    for x in trig_xs:
        got = tan_chain(K, x); want = tan_truth(x)
        if not isinstance(got, D) or not isinstance(want, D):
            continue
        if not (D("0.1") <= abs(want) <= D("10")):
            continue
        tot_t += 1
        d = ulp_dist(got, want)
        if isinstance(d, D) and d > worst_t:
            worst_t, wtx = d, x
    print(f"\n--- TAN: {tot_t} inputs (0.1<=|tan|<=10) ---")
    print(f"worst {worst_t} ulp @ x={wtx}")
    assert worst_t <= TAN_MAX_ULP, f"TAN worst {worst_t} exceeds {TAN_MAX_ULP}"

    # large-|x| floor: abs error grows ~|x|*1e-14 but must stay well under the
    # reference (weak ~13-digit pi). Assert abs <= |x|*1e-13 (a generous
    # structural tripwire) and report the worst cap fraction.
    worst_frac, wlx, wld = D(0), None, D(0)
    for x in battery_trig_large():
        for fn in ("sin", "cos"):
            got = sincos_chain(K, x, fn); want = sincos_truth(x, fn)
            ae = abs(got - want)
            cap = abs(x) * D("1E-13")
            assert ae <= cap, f"{fn}({x}): abs {ae} exceeds floor cap {cap}"
            frac = ae / cap if cap else D(0)
            if frac > worst_frac:
                worst_frac, wlx, wld = frac, x, ae
    print(f"\n--- SIN/COS large-|x| floor: caps HELD (abs <= |x|*1e-13) ---")
    print(f"worst cap-fraction {worst_frac:.2f} (abs {wld:.2e}) @ x={wlx}")

    # --- RND (§15): exact decimal LCG, reference-IDENTICAL -------------------
    rnd_validate()

    print("\nsim_math_chain: ALL BOUNDS HELD")
