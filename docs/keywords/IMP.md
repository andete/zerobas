<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `IMP` — bitwise implication

> **Spec:** DRAFT 1 (2026-11-24) — 75 cases measured on the Philips VG-8020 (BASIC's reference) and on
> zerobas, by typed BASIC ([`kops.py`](../../probes/basic/spec/kops.py)); every rule is executable and
> every recorded output is read by one. Goldfish pass 1 (2026-11-24) acted on ([the keyword plan](spec-plan.md)).
>
> **Status (2026-11-24):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. No known divergence.
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`a IMP b` combines two numbers bit by bit as 16-bit integers and is exactly
`(NOT a) OR b`: a result bit is 0 only where `a` has a 1 and `b` has a 0. On
truth values (−1 and 0) it reads "if a then b": it is false only when `a` is
true and `b` is false. It is the loosest of the logical operators. zerobas
behaves exactly like the Philips VG-8020 for every case we have measured,
errors included.

The operand rules and the precedence order are shared by all the logical
operators and are described on the [`AND`](AND.md) page.

## Syntax

```
<numeric expression> IMP <numeric expression>
```

## Details

- **Measured results:**

  | expression | result | expression | result |
  |---|---|---|---|
  | `0 IMP 0` | −1 | `-1 IMP -1` | −1 |
  | `0 IMP -1` | −1 | `-1 IMP 0` | 0 |
  | `5 IMP 3` | −5 | `12 IMP 10` | −5 |
  | `1 IMP 0` | −2 | `&HF0F0 IMP &H0FF0` | 4095 |

- **Order matters.** Unlike the other logical operators, `IMP` is not
  commutative: `0 IMP -1` is −1 but `-1 IMP 0` is 0.
- **A chain groups left to right**, and `IMP` is the one operator where you
  can see it: `0 IMP 0 IMP 0` is `(0 IMP 0) IMP 0`, which is 0 (grouping
  from the right would give −1).
- **Lowest precedence.** Everything else binds tighter: arithmetic
  (`1 IMP 2 + 3` is `1 IMP 5`), comparisons (`1 = 1 IMP 1 = 0` is
  `(1=1) IMP (1=0)`, which is 0), and `NOT`, `AND`, `OR`, `XOR`, `EQV`.
- **Operands are truncated toward zero to an integer** first; the range is
  −32768 to 32767. `32767 IMP 0` is −32768, `32768 IMP 0` is `Overflow`
  (error 6). See [`AND`](AND.md#details).

| you write | you get |
|---|---|
| `5 IMP 3` | −5 |
| `70000 IMP 1`, `1 IMP 70000` | error 6, `Overflow` |
| `1 IMP "A"` | error 13, `Type mismatch` |
| `PRINT 1 IMP` | error 24, `Missing operand` |

The whole set of errors `IMP` can raise is {6, 13, 24}, the same on both
machines.

## Example

```
10 PRINT 5 IMP 3;1 IMP 0
20 PRINT 0 IMP -1;-1 IMP 0
30 PRINT 0 IMP 0 IMP 0
40 PRINT &HF0F0 IMP &H0FF0
50 ON ERROR GOTO 80
60 PRINT 32768 IMP 0
70 END
80 PRINT "Error";ERR:RESUME NEXT
RUN
-5 -2
-1  0
 0
 4095
Error 6
```

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_imp.out`](../../evidence/kwdoc_imp.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## The specification

Reference: the Philips VG-8020's MSX BASIC. Ours: zerobas on the diskless machine
(`zerobas_MSX1_EU`).

**How to read the rules below.** Every rule is a sentence AND a check
([`probes/basic/spec/imp_rules.py`](../../probes/basic/spec/imp_rules.py), model in
[`kops_model.py`](../../probes/basic/spec/kops_model.py), run by
[`tools/spec_rules.py`](../../tools/spec_rules.py); [docs/spec-method.md](../spec-method.md) §3a,
[the keyword plan](spec-plan.md)) over the measured cases it names.
- **reference:** ✓ means the check holds on EVERY case it selects of the VG-8020's run.
- **zerobas:** the cases where zerobas fails it, which are its differences.

The tables are generated from the checks, so a sentence here cannot say more than the data does.

**Evidence.** One probe, [`probes/basic/spec/kops.py`](../../probes/basic/spec/kops.py) (the operators region's first,
on the shared RAM-record harness [`ramrec.py`](../../probes/basic/spec/ramrec.py) and the USR type readout of
[`kmath.py`](../../probes/basic/spec/kmath.py)), typed on both machines; run file
[`evidence/KOP_run1.out`](../../evidence/KOP_run1.out) (2026-11-24; zerobas's side on that day's build). Both
operands are `READ` into variables of the group's type and their own bytes recorded first; each case is evaluated as
`R=x IMP y` (R a double, its 8 bytes) and as `Q=USR(x IMP y)`, whose routine copies the result's TYPE and own bytes;
before every case R holds -12345 and the type cell 255.
- **[KOP OI IMP *x* *y*]** integers: 0 / 0, 1 / 0, 0 / 1, -1 / 0, 12 / 10, 5 / 3, -1 / -1, -1 / 255, 255 / -256, 32767 / 1, -32768 / -1, -32768 / 32767, -5 / 3, 5 / -3, -5 / -3, 7 / 0, 0 / 7, 32767 / 32767, -32768 / 2, 1234 / -4321.
- **[KOP OS IMP *x* *y*]** singles: 2.5 / 1, -2.5 / 1, 2.7 / 3, -2.7 / 3, .5 / .5, -.5 / -.5, 3.5 / 7, 32767.9 / 1, -32768.9 / 1, 32768 / 1, 1 / 32768, -32769 / 1, 65535 / 1, 1E10 / 1, 1E-64 / 1, 5.9 / 2.9, -5.9 / 2.9, 7 / .9, 7 / -.5, 12345.6 / 255.
- **[KOP OD IMP *x* *y*]** doubles: 2.5 / 1, -2.5 / 1, 2.7 / 3, -2.7 / 3, 32767.99999999 / 1, -32768.99999999 / 1, 32768 / 1, -32769 / 1, 65535 / 1, 5.9 / 2.9, -5.9 / 2.9, 7 / .99999999999999, 1D20 / 1, .49999999999999 / -.5.
- **[KOP FX *i*]**: fixed expressions (`FX` in the probe): for every ordered pair of AND, OR, XOR, EQV and IMP two
  three-operand chains (some of them give the same value under both groupings; FY adds rows that separate); NOT before each; each operator twice in a row; NOT against `=`,
  `<` and `+`; `-NOT 0`; MOD against `*`, `+`, unary minus and `\`; literal types (`&HFFFF`, `65535`, `7.9`, `2.5!`,
  `1#`); a string on either side and nothing after the operator, for each operator.
- **[KOP FY *i*]** (goldfish pass 1, 2026-11-24): expressions that SEPARATE the groupings FX could not -- `1<2 AND 1`, `1+2 AND 0`, `1=2 OR 3`, `1+2 XOR 3`, `1 EQV 2+3`, `1=1 IMP 1=0`, `6 OR 1 IMP 0`; MOD's own grouping (`100 MOD 7 MOD 3`) and its place against `/` and `^`; `-32768 MOD 5`; Overflow against Division by zero (`32768 MOD 0` ...); two bad operands (`70000 AND "A"`, `"A" AND 70000`, `"A" MOD 0`); NOT after `-`, `*` and `+`; twenty NOTs; `5 AND * 3`, `1 AND )`; and for each two-operand operator a right operand of -32769, 32768# and 1D20.

**Controls** ([`kops_controls.py`](../../probes/basic/spec/kops_controls.py)): each is a rival rule run over the
reference's cases: “operands rounded half away from zero (not truncated)” is FALSE on 13 of the 45 cases R-IMP-VALUE selects (e.g. KOP OS IMP -2.5 1); “operands floored (as INT)” is FALSE on 7 of the 45 cases R-IMP-VALUE selects (e.g. KOP OS IMP -2.5 1); “operands read as unsigned 16-bit (32768 .. 65535 accepted)” is FALSE on 6 of the 12 cases R-IMP-RANGE selects (e.g. KOP OS IMP 32768 1); “IMP tighter than EQV” is FALSE on 3 of the 20 cases R-IMP-PREC selects (e.g. KOP FX 30).

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/imp_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/imp_rules.py --write` -->

**5 rules; 5 hold on the reference. Of the 400 recorded outputs (each case's error from `R=<expr>` and from `Q=USR(<expr>)`, R's 8 bytes, the result's type as USR saw it and the result's own bytes): 400 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The value

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-IMP-VALUE** Each operand is made an integer by CINT's rule first -- the fraction dropped toward zero (2.7 -> 2, -2.7 -> -2, 32767.9 -> 32767, -32768.9 -> -32768) -- and then where x's is clear or y's is set ((NOT x) OR y); on 16 bits, two's complement. The result is an INTEGER in every case. | 45 | ✓ | ✓ |
| **R-IMP-RANGE** An operand whose truncated value is outside -32768..32767 -- 32768, -32769, 65535, 1E10, 1D20 -- is error 6 (Overflow), whichever side it is on. | 12 | ✓ | ✓ |

#### 2. Precedence and forms

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-IMP-PREC** In an expression the operators bind in this order, tightest first: `^`; unary minus; `*` `/`; `\`; MOD; `+` `-`; the comparisons; NOT; AND; OR; XOR; EQV; IMP -- each group left to right (XOR and EQV cannot be told apart: every grouping of the two agrees). So NOT 1+2 is NOT 3 (-4), NOT 1<2 is 0, 7 MOD 4+2 is 5, -7 MOD 4 is -3, 7\2 MOD 2 is 1; a minus may stand before NOT (-NOT 0 is 1). A literal's own type counts (&HFFFF the integer -1; 65535 a single: error 6). | 20 | ✓ | ✓ |
| **R-IMP-ERRORS** A string on either side is error 13 (Type mismatch) -- unless the left operand is out of range: it is made an integer as soon as the operator is met, so `70000 AND "A"` is error 6; nothing after the operator is error 24 (Missing operand); an operator or `)` where an operand belongs is error 2. | 3 | ✓ | ✓ |

#### 3. The result stored

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-IMP-ASSIGN** `R=x IMP y` with R a double stores the integer result by its value; after an error R keeps its sentinel -12345. Read in every case. | 80 | ✓ | ✓ |

<!-- RULES END -->

## Differences from the reference

None known.

The one rung not yet proven is **RAM usage**: `IMP` uses the same amount of free
memory on both machines, but the VG-8020 writes some work-area cells that
zerobas does not.

## On MSX2, MSX2+ and turbo R

The same. All 4 checks of `IMP` in the keyword list give the VG-8020's answer on the NMS 8250, FS-A1WSX and FS-A1GT too
([`genlist_probe.out`](../../evidence/genlist_probe.out)). The longer lists of cases on this page were measured on MSX1 only.

## Open (not measured)

- [A] Direct mode: every case ran inside a program.
- [A] Which work-area cells the operation writes (the RAM-usage rung).
- [A] An operand's own error other than a string (13) and a missing operand (24).
- [A] DAC's bytes beyond the integer result (DAC+0/+1: the reference leaves an operand's bytes there, zerobas zeros) are not evidence -- a USR routine reading them is outside the contract.
- [A] The error set's closure: the nesting limit (error 7 in a very deep chain) and other structure errors beyond `5 AND * 3` / `1 AND )` are not tried.

## What we found, and how

- **The spec probe** (D-KWSPEC, 2026-11-24): every operand made an integer by CINT's rule (toward zero, -32768..32767 strictly: 65535 is Overflow, not -1), the result an integer, and the precedence the pages give, NOT below the comparisons and arithmetic -- each against a rival the controls refute. zerobas agrees in every case.
- **`IMP` was missing, and silently wrong** (added 2026-07-27). zerobas read
  `IMP` as a variable name, so `PRINT 5 IMP 3` printed three separate values
  with no error. Its meaning, `(NOT a) OR b`, and the fact that it is not
  commutative were measured on the VG-8020 before it was written:
  [logicops-vg8020-characterization.md](../logicops-vg8020-characterization.md),
  [spec-basic-logicops-eqv-imp.md](../spec-basic-logicops-eqv-imp.md).
- **Its place in the order needed both directions measured.** `x IMP y OR z`
  gives the same answer under either grouping, so it says nothing; only
  `x OR y IMP z` shows that `OR` binds tighter. Testing one direction per pair
  would have left that hole unnoticed.
- **Several "obvious" test rows measured nothing.** `IMP n -1` is always −1,
  and `NOT 0 IMP 0` gives the same value under both groupings; such rows were
  replaced by ones whose groupings disagree, so a pass means something.
- **`PRINT "A" IMP 1` printed `A` and then `-1`** instead of `Type mismatch`
  (fixed 2026-07-27): [spec-basic-relational-chain.md](../spec-basic-relational-chain.md).

## Where it lives

The operator-precedence loop in [basic/expr.asm](../../basic/expr.asm) looks
the token up in `cl_lvtab` ([basic/island-0160.asm](../../basic/island-0160.asm)), where
`IMP` has the loosest level; the leaf `lg_imp` (complement, then `or`) does the work.

## Related concepts

- [Numbers](../concepts/numbers.md) — integers, single and double precision

## Tests that cover it

- `make logicops-acceptance` — the truth table, every precedence pair, the
  left-to-right grouping, the integer range.
- `make kwsweep` — the everyday row (`5 IMP 3`), the error rows for
  {6, 13, 24}, and the deliberately-broken-build check.
- `make kwram` — the RAM-usage comparison.
