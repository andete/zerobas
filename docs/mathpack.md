<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The transcendental math pack

`SQR`, `ATN`, `EXP`, `LOG`, `^`, `SIN`, `COS`, `TAN` and `RND`: how they are built and what they promise. How the pack was
specified and measured is in [archive/spec-basic-mathpack-slice2.md](archive/spec-basic-mathpack-slice2.md). What a
BASIC program sees (results, errors, digit differences) is on the keyword pages
[SQR](keywords/SQR.md), [ATN](keywords/ATN.md), [EXP](keywords/EXP.md), [LOG](keywords/LOG.md), [SIN](keywords/SIN.md),
[COS](keywords/COS.md), [TAN](keywords/TAN.md) and [RND](keywords/RND.md), and is not repeated here.

"ulp" below is one unit of the 14th significant digit of the result.

## 1. Design rules

**Bounded deviation, not bit-exactness.** Each function returns a value within a stated bound of the true value
(trigonometry: of the reference's reduced angle, see §6). It is not bit-exact to the reference. The last digits of
the reference's results come from its own coefficients and evaluation order, which only its ROM code holds. The
resident BCD primitives (`fp_add`, `fp_sub`, `fp_mul`, `fp_div`) round to 14 digits at every step and give a chain no
usable guard digits, so a chain of about fifteen operations accumulates one to a few ulp. Correct rounding would need an
extended-precision layer the primitives do not have. Two parts are reference-identical by construction because they
are exact integer arithmetic or a pinned loop shape: `RND` (§7) and the positive-exponent integer path of `^` (§5).

**One routine per kind of work.** The references build every function from a short row of their published
add, subtract, multiply and divide, with one way of working out a polynomial, and `SIN`, `COS` and `TAN` share one
polynomial. That is what their calls of the published entries show
([evidence/mathcalls_probe.out](../evidence/mathcalls_probe.out): names only). Ours has the same build.

**Clean-room coefficients.** Every constant is this project's own. [tools/gen_math_coeffs.py](../tools/gen_math_coeffs.py)
works them out in 60-digit `Decimal` arithmetic and writes the committed
[overflow/math-coeffs.inc](../overflow/math-coeffs.inc): 42 numbers, 336 bytes. A polynomial, or for `EXP` and `LOG` a
quotient of two, is fitted at Chebyshev nodes of its range, which is close to the best fit there is. The tool compares
each fit with the true function on a grid and stops when one is off by more than 2E-14. No reference ROM coefficient,
table or code was read, and no constant here is derived from one. What is known of the reference was observed through
`PRINT` output and the entries it calls. The Makefile rule `overflow/math-coeffs.inc` regenerates the file when the
generator changes, and the file is a prerequisite of the overflow ROM's build.

**One number format.** Everything is the packed double a variable holds: a byte with the sign (bit 7) and the exponent
plus 64, then 14 digits, two a byte. The value is `0.d0d1..d13 x 10^e`; a first byte of 0 is the number 0. A constant is
those 8 bytes.

**The two operands.** Every operation works on the published pair `DAC` ($F7F6) and `ARG` ($F847), as the BIOS's own
number routines do: `fp_add`, `fp_sub`, `fp_mul` and `fp_div` ([basic/dacmath.asm](../basic/dacmath.asm)) leave
`DAC op ARG` in `DAC`, rounded to 14 digits through the guard digits kept in the byte behind each operand. So the result of
one step is already the operand of the next, with nothing converted in between. They set `FACTYP` to 8 and return the
integer part in `DE`, which the reductions below use; `fp_cmp` compares and changes neither operand. An Overflow is
raised at once, and a result below the range is 0.

**Steps.** A function in [overflow/mathfn.asm](../overflow/mathfn.asm) is a row of one-byte steps behind
`call math_steps`, up to a 0. The top three bits say what to do and the rest names a number: one of the three passing
doubles `MATH_T`, `MATH_A`, `MATH_X`, or a constant.

| step | does |
|---|---|
| `M_LD`, `M_ST` | `DAC` := the number; the number := `DAC` |
| `M_ADD`, `M_SUB`, `M_MUL`, `M_DIV` | `DAC` := `DAC` op the number |
| `M_POLY`+n, c | `DAC` := the polynomial of `MATH_T` with the n constants from c on, the highest power first |

**Decimal reductions.** The numbers are decimal, so scaling by a power of ten is an exact change of the first byte.
`EXP` and `LOG` take off or add `n` times `LOG(10)/2` in two parts (`K_LN1`, `K_LN2`). The first has 11 digits, so its
product with `n` is exact.

## 2. Home and dispatch

**Tenants.** Each function is a page-1 tenant of the overflow ROM ([overflow/overflow.asm](../overflow/overflow.asm)). The page-1 jump table
`ovf_p1_table` starts at `OVF_ENTRY_BASE_P1` ($4010), three bytes per index, append-only:

| index | symbol | body |
|---|---|---|
| 1 to 5 | `OVF_IDX_SQR`, `_ATN`, `_EXP`, `_LOG`, `_POW` | `fp_sqrt`, `fp_atan`, `fp_exp`, `fp_log`, `fp_pow` |
| 6, 7, 8 | `OVF_IDX_SIN`, `_COS`, `_TAN` | `fp_sin`, `fp_cos`, `fp_tan` |
| 9 | `OVF_IDX_RND` | `fp_rnd`, in [overflow/fp_rnd.asm](../overflow/fp_rnd.asm) |

All but `RND` are in [overflow/mathfn.asm](../overflow/mathfn.asm). `^` uses `fp_log` and `fp_exp`, `TAN` uses the other two.

**Calling context.** A page-1 tenant runs with main-ROM page 1 switched out and slot-0 page 0 (BIOS and the float core)
mapped. It can call the resident float core through the generated [overflow/basic-resident-abi.inc](../overflow/basic-resident-abi.inc)
and cannot call main page-1 code. The generator's list is the pack's resident surface; `make ovf-abi-check` and
`make ovf-closure-check` hold it.

**Wrapper.** All nine rows go to `math_wrap`, which finds the body from the entry's address in `IX`, runs it with
interrupts enabled and returns with `DI`. Nothing is
saved around a function: its scratch lies in cells that hold nothing while an expression runs (**RAM** below), so an FN
call or a PRINT USING in progress is safe.

**Results and errors.** A tenant leaves the result in `DAC`; `Overflow` is raised where it is found (`raise_now`).
`cpow_tail` in [basic/float-arith.asm](../basic/float-arith.asm) calls the tenant, and sets `FACTYP` to 8 and `DE` from
the result (`fac_is_dbl`). Every result is a double. `CF` back from the call means "no overflow ROM".

**In the main ROM** ([basic/expr.asm](../basic/expr.asm)). `ev_f_ff` works out `( argument )` for every function of one
argument: a missing parenthesis, an empty argument or an error inside it is raised there and the overflow ROM is not
called, so `RND`'s seed is never touched by a rejected call. `fn_math` then makes the argument a double in `DAC` (`dac_dbl`;
a string is `Type mismatch`), and `fn_tenant` guards `IX`, calls the entry at `OVF_ENTRY_BASE_P1 + 3*index` through
`cpow_tail`, and raises `ovf_absent_error` on `CF`.

- `fn_log`: a negative argument (sign tested first, so `-0` too) or zero is `Illegal function call`, raised at once.
- `fn_exp`: a coarse magnitude test, `|x| >= 1000`. A positive argument is `Overflow` at once, a negative
  one returns 0 with no error. Otherwise the tenant runs. This guarantees the tenant's `|x| < 1000` precondition.
- `ATN`, `SIN`, `COS`, `TAN` and `RND` are total (no domain check): each is one load of its entry's low byte. All
  eight entries share one 256-byte page.

**Tokens.** The functions are `$FF`-prefixed: `RND` $88, `SIN` $89, `LOG` $8A, `EXP` $8B, `COS` $8C, `TAN` $8D, `ATN`
$8E (`SQR` $87). The equates are in [basic/sysvars.inc](../basic/sysvars.inc) and the crunch entries in
[basic/kwtable.inc](../basic/kwtable.inc). `^` is the single-byte operator `POW_TOKEN` ($F5): one table,
`op_chars` in [basic/tokenise.asm](../basic/tokenise.asm), serves the crunch and `LIST`.

**How `^` is parsed.** There is one precedence climber in `expr.asm`. `^` is its tightest level (`CL_POW`) and every binary
level is left-associative, so `2^3^2` is 64. Unary minus is the next level down: `ev_f_neg` parses its operand through
`ev_pw`, an entry that admits only `^`. That gives `-2^2` = -4 and `2^-3^2` = `2^-(3^2)`. The `cl_leaf` entry for `^` is
`op_pow` ([basic/float-arith.asm](../basic/float-arith.asm)), always float; it classifies the exponent and
dispatches (§5).

**RAM.** The pack claims no cells of its own except `RND_SEED`. Its scratch ([basic/sysvars.inc](../basic/sysvars.inc)) is
the number formatter's output buffer and the spare bytes behind the divide's remainder. The nine functions never run at the
same time, except that `^` calls LOG and EXP, and it keeps its own value in `MATH_X`, which they leave alone.

| cell | where | bytes | role |
|---|---|---|---|
| `MATH_T` | `FOUTBUF` | 8 | a passing double; the polynomial's argument |
| `MATH_A` | `FOUTBUF+8` | 8 | the reduced argument |
| `MATH_X` | `FOUTBUF+16` | 8 | TAN's other half; `^`'s `y` while LOG runs |
| `MATH_N` | `DIVREM+12` | 2 | `^`'s `n`; the argument's sign in ATN |
| `MATH_J` | `DIVREM+14` | 1 | half of SQR's scale; `^`'s mode; the coefficients left in a polynomial |

## 3. SQR and ATN

### SQR

`fp_sqrt`, index 1. The scale is halved, which leaves `x` from .1 up to 10; half of the scale is added back at the end.
From `y = (x + 1)/2`, five Newton steps `y := y + (x/y - y)/2`. Written this way each step adds a small
correction to `y`, so its rounding hardly counts and a square's root comes out exact. A zero goes to `fat_zero` (below).

Accuracy: a square's root is exact, any other within 1 in the 14th digit of the true root (average .3 of a unit, the
VG-8020's .8).

### ATN

`fp_atan`, index 2, with `a = |x|` and the sign put back at the end.

1. `x = 0` (`fat_zero`), the double the VG-8020 returns, read from the argument's bytes: a single with exponent
   byte 0 keeps its three digit bytes (00 12 34 56 gives 00 12 34 56 00 00 00 00); a single with exponent byte &H80 (a
   signed zero, whatever its digits) gives 00 10 00 00 00 00 00 00; every other zero gives 8 zero bytes.
2. `a >= 1`: `a := 1/a`, and in the end `pi/2` less the result.
3. `a >= .27`: `a := (a*SQR(3) - 1)/(a + SQR(3))`, and `pi/6` more.
4. `a*P(a*a)`, `P` with 8 constants (`K_ATN`; the last is the 1 that others use too).

Accuracy: the gate asserts at most 2 ulp from the true value and at least 40 correctly rounded results over its ATN
battery.

Deviation: the last digit differs from the reference on some arguments, and neither side is always the closer
([ATN](keywords/ATN.md)).

## 4. EXP and LOG

### EXP

`fp_exp`, index 3. Input `|x| < 1000`.

1. `n := ` the whole number nearest to `x*2/LOG(10)`; `r := x - n*LOG(10)/2`, at most .58 either way.
2. `a := r*P(r*r)`, `EXP(r) = 1 + 2a/(Q(r*r) - a)`: 3 constants each (`K_EXPP`, `K_EXPQ`).
3. An odd `n` multiplies by `SQR(10)`, and the rest of `n` is a change of the scale, with no multiplication whose own range
   check could refuse a result that fits (`EXP(145.062)`). Above the range it is `Overflow`. One decade below the range
   (`e^x` in `[1E-65, 1E-64)`) the exponent byte is 0 with the digits behind it, as on the VG-8020 (a zero to every
   reader). Below that, 8 zero bytes.

`EXP(0)` = 1 exactly with no special case. Results `EXP(145.062)` finite and `EXP(145.063)` `Overflow` follow from the
float core's range. Underflow returns 0 without an error.

Deviation: the reference raises `Overflow` for results in `[1E-129, 1E-65)` (argument about -149.668 down to -297.033)
and returns 0 on both sides of that band. zerobas returns 0 throughout. The band edges are rows of the gate
([EXP](keywords/EXP.md)).

Accuracy: at most 2 ulp from the true value on the gate's battery (at least 23 correctly rounded). Over a grid of 72
arguments the average is .6 of a unit and the worst 3.1; the VG-8020's average is 1517
([evidence/mathulp_probe.out](../evidence/mathulp_probe.out)).

### LOG

`fp_log`, index 4. Input `x > 0`.

1. `x = m * 10^e` with `m` from .32 up to 3.2.
2. `s := (m - 1)/(m + 1)`; `s*P(s*s)/Q(s*s)`, 5 constants each (`K_LOGP`, `K_LOGQ`).
3. Add `2e` times `LOG(10)/2`, in the same two parts and by the same routine (`math_scale`) as `EXP`.

`LOG(1)` = 0 exactly with no special case.

Accuracy: at most 4 ulp from the true value on the gate's battery (at least 21 correctly rounded); just below a power of
ten, where the unit is ten times smaller, no worse than the reference. Over the grid the average is .6 of a unit and
the worst 3.1; the VG-8020's are 1.7 and 5.0.

## 5. `^`

`op_pow` classifies and every error is raised main-side. Evaluation order:

1. `y = 0`: result 1.0, including `0^0`.
2. `x = 0`: `y > 0` gives 0 (also for fractional `y`); `y < 0` is `Division by zero`, raised at once.
3. `y` integer-valued and `-32768 <= y <= 32767`: the integer path. `y` is converted to an int16 and compared with itself;
   equal digits mean it was one. `n := |y|` rides to the
   tenant in `DE`, `j` in `L` (bit 0 = `y` negative, bit 7 clear).
4. Otherwise (fractional `y`, or integer-valued outside int16): `x < 0` is `Illegal function call` (raised at once),
   `x > 0` runs the fractional path (`j = $80`).

The tenant receives `x` in `DAC`, `y` in `ARG`, and stores `n` and `j` in `MATH_N` and `MATH_J`.

**Integer path** (`fp_pow`). LSB-first square-and-multiply with a real 1.0 accumulator: `acc := 1; s := x`; while `n <> 0`,
if `n` is odd `acc := acc*s`; `n >>= 1`; if `n <> 0` `s := s*s`. `s` lives in `MATH_T`; `acc`
waits in `MATH_A` while `s` is squared. For `y < 0` the reciprocal is taken
after the power: `p = 0` (an underflowed product) is `Overflow`, otherwise `1/p` by `fp_div` as a tail call.

The `fp_mul` pre-check (exponent sum above 63 is `Overflow`, below -63 a silent 0, before normalisation) is a property
of the float core and gives the integer path its overflow surface.

**Fractional path.** `EXP(y*LOG(x))`. `y` waits in `MATH_X` while `fp_log` runs. Then `t := ln(x)*y`. `|t| >= 1000` does as `fn_exp` does: `t > 0` is `Overflow`,
`t < 0` returns 0. Otherwise `fp_exp`; a zero from it is made 8 zero bytes, as `^` returns on the VG-8020.

Accuracy: the positive-`y` integer path is bit-identical to the reference on the gate's anchor rows; its error against
the true value is the squaring chain's own, held by the gate to `3*2^bitlen(n)` ulp. A negative `y` adds one correctly
rounded `fp_div`. The fractional path is held to `12*max(1,|t|) + 10` ulp with
`t = y*ln x`.

Deviations: a fractional `y` whose result falls in the EXP underflow band is 0 here (`10^-70.5`) where the reference
raises `Overflow` (§4, [EXP](keywords/EXP.md)).

## 6. SIN, COS, TAN

The reduction is the reference's measured rule, and like the reference one polynomial serves all three.

- `t := round14(x * K_TURN)`, `K_TURN = 0.15915494309190`: the angle in turns.
- `SIN(x) = sin(2*pi*frac t)`. `COS(x) = sin(2*pi*frac s)` with `s = round14(0.25 - |t|)` (the
  difference is rounded before the fraction).
- `TAN(x) = SIN(x)/COS(x)`, each with its own reduction; `MATH_X` keeps `x` and then `COS(x)`. A `COS` of exactly 0 is
  `Overflow`.

`fsn_turns` does the rest (`DAC` = turns, either sign):

1. `f` := the part behind the point. From about 1E13 turns on nothing is left there and the result is 0, so `TAN` is
   `Overflow`.
2. While `|f|` is .26 or more: `f := 1/2 - f`, or `-1/2 - f` for a negative one. The sine is the same, and the difference
   is exact, so a result near a half or whole turn keeps `f`'s last digits as the reference does.
3. `f*S(f*f)`, `S` with 8 constants (`K_SIN`), the last of them `2*pi`. The angle stays in turns: a radian angle rounded to
   14 digits would lose up to 5 units of the result's 14th digit. The fit's nodes lie a little closer together near .26,
   where the sine is largest.

An exact zero (a whole or half turn) becomes the VG-8020's trig zero,
exponent byte 0 with 2 pi's digits, 00 62 83 18 53 07 17 96; `fp_tan` returns the same zero when its
SIN is 0 and its COS is not.

Accuracy: the reference's reduction is reproduced, so the oracle is the reference. The gate holds `SIN` and `COS` within
4E-14 of it and `TAN` within 2 ulp of it, with floors on how many rows must be equal to it.

Deviations: near a half or a whole turn the leading digits of a small result differ, elsewhere the last digit or two, and
`TAN`'s quotient is correctly rounded ([SIN](keywords/SIN.md), [COS](keywords/COS.md), [TAN](keywords/TAN.md)).

## 7. RND

`fp_rnd`, index 9. Reference-identical: the recurrence is exact integer arithmetic mod 10^14. `A`, `C` and `S0` were
recovered by observing the reference's output and fitting the recurrence.

- State `S`, a 14-digit integer. `advance(S) = (A*S + C) mod 10^14`, with `A = 21132486540519`, `C = 14389820420821`,
  `S0 = 40649651372358`.
- `RND(x > 0)`: `S := advance(S)`, return `S*1E-14` (the value of `x` is ignored). `RND(0)`: return `S*1E-14`, no advance.
  `RND(x < 0)`: `S := advance(mant14)`, where `mant14` is `x`'s 14 digits read as an integer (sign and exponent
  ignored, so `RND(-1)`, `RND(-.001)` and `RND(-1E9)` agree), return `S*1E-14`.
- The value is a double in [0, 1). No domain errors.

**Persistent state.** `RND_SEED` ([basic/sysvars.inc](../basic/sysvars.inc)) is 7 bytes of packed BCD, most significant digit
first, at `RNDX+1`; `RNDX` is the published 8-byte seed cell, byte 0 reading 0. It is reset to `S0` (`RND_S0_PACKED`) by
`rnd_reset` ([basic/vars.asm](../basic/vars.asm)), called from `clear_vars` (cold boot, `NEW`, `CLEAR`, `RUN`) and from
`store_line` (a typed program line). It is the only persistent cell the pack owns.

**Arithmetic.** The product is `mul_digits`' ([basic/dacmath.asm](../basic/dacmath.asm)), the digit multiply inside
`fp_mul`: all 28 digits, packed. `fp_mul` keeps the high 14; `RND` takes the low 14, adds `C` packed and drops the final
carry, and that is the new `RND_SEED`. For `x > 0` the seed's digits go to `DAC` first.

**Output.** `rnd_seed_fac` puts the 14 digits in `DAC` with the exponent of 0.d0d1..d13; while the first digit is 0 the digits
move one place up and the exponent drops by one. After 14 of those `S` was 0 and so is the result.

Deviations: none known ([RND](keywords/RND.md)).

## 8. Gates

- `make math-acceptance` runs [probes/basic/basic_probe_math_conv.py](../probes/basic/basic_probe_math_conv.py) against the
  reference machine and the repack build (it needs the reference ROM and openMSX, and runs `ovf-abi-check` first;
  `ONLY=` scopes it). It checks: the token bytes against the reference's crunch; per-function value batteries with the
  bounds named in §3 to §6 (`ATN_MAX_ULP`, `EXP_MAX_ULP`, `LOG_MAX_ULP`, the trig reference tolerances, the `^` per-row caps) plus
  correctly-rounded floors that catch a uniform drift; the error and overflow rows; the `^` grammar rows and integer anchors
  (bit-identical to the reference); the FACTYP-leak rows (function over a float, a typed store, `PEEK`); `check_rnd`, a
  bit-for-bit comparison of stateful `RND` sequences including the resets; and `check_malformed`, which checks that a
  malformed call leaves no value and the `RND` seed untouched.
- [evidence/mathulp_probe.py](../evidence/mathulp_probe.py) prints each function's error over a grid of 72 arguments, for the
  VG-8020 and ours; [evidence/floatspeed_probe.py](../evidence/floatspeed_probe.py) their speed.
- [tests/test_dacmath.py](../tests/test_dacmath.py) checks `SQR` against whole-number roots on the host.
- `make ovf-closure-check`, `make ovf-abi-check` and `make basic-reloc` hold the resident surface of §2.
- `make kwsweep` and `make kwram` run each keyword's test program and compare RAM use; the keyword pages hold the measured
  rules. The rules for these keywords were measured by [probes/basic/spec/ktrans.py](../probes/basic/spec/ktrans.py)
  (`RND`: [krnd_model.py](../probes/basic/spec/krnd_model.py)).
