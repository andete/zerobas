<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# FRE(0) against the live stack, per expression shape (D-FREPLUS14)

Status: **as built 2026-12-25**: the evaluator holds on the stack what the references' holds, and `FRE(0)` is the stack
pointer less the end of the variables. [`freshape_probe.py`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/freshape_probe.py) reads the VG-8020's number in all
54 shapes ([result](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/freshape_live.out)).

## The ruling

Joost, 2026-10-16: *"we have to match reference"* — `FRE(0)` must read what the
VG-8020 reads **in every expression shape**, not only at the top of a statement.
The reference counts `FRE(0)` down to the live Z80 stack pointer, so every
construct its evaluator has open when `FRE` runs costs free memory.

## What the reference spends (measured)

[`freshape_probe.py`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/freshape_probe.py) →
[`freshape_run3.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/freshape_run3.out), each reading against a
plain `A=FRE(0)` in the same program, variables created first. The cost is
**additive over what is pending** when `FRE` runs; anything already reduced
costs nothing (`FRE(0)+0` and `0+0+FRE(0)` read like one `+`).

| pending construct | bytes |
|---|---|
| an open `(` | 6 |
| unary minus, `NOT` | 6 |
| an enclosing function call (`ABS(`, `INT(`, `VAL(`, `STR$(` ...) | 10 |
| an arithmetic operator `+ - * / ^` | 8 + width of its left operand |
| a relational `= <> < > <= >=` | 10 + width of its left operand |
| an integer operator `MOD \ AND OR XOR EQV IMP` | 8 |
| a string concatenation `+` | 2 |
| an array subscript `R(` | 18 |
| a `DEF FN` call | 14, and 11 for each argument of the call around it; while an argument is worked out 16, and 12 for each one before it |

Width: integer 2, single 4, double 8 bytes — the left operand is kept at its own
type. And the **statement** sets a base: against a `LET` (which holds its target
variable while the right side runs), a `PRINT` and an `IF` condition read 4 bytes
more free, a `FOR` start 2 bytes less. At the top of a `LET` the VG-8020 reads 18
bytes below zerobas's fixed value, so 14 in a `PRINT`.

Measured for 142 lines on the VG-8020 and the NMS 8250, which agree on 140 ([`frestack_probe.py`](../../probes/basic/frestack_probe.py),
[results](../../evidence/frestack_probe.out)), in bytes more than in a plain `A=FRE(0)`:

| pending construct | bytes |
|---|---|
| a function of one argument, whichever it is | 10 |
| a string comparison | 10 |
| `LEFT$`, `RIGHT$`, `MID$`: in the string, the first number, `MID$`'s length | 8, 12, 14 |
| `STRING$`: in the count, in the character | 8, 8 |
| `INSTR`: in the position, the first string, the second | 6, 6, 10 |
| an array subscript: the first, a later one | 18, 20 |
| `POINT`: x, y | 24, 26 |

## How zerobas does it

The operators and functions of [basic/expr.asm](../../basic/expr.asm) keep on the stack what the references keep, in our own order:

- A waiting operator (`cl_shift`): the operand's return address, the left operand at its own width with its type, the
  routine that reduces it, and the entry with its level. A comparison has one more word.
- A bracket: the return address and the sentinel that ends the inner expression.
- A function of one argument (`ev_f_ff`): the argument is worked out before the function is looked at, so all of them cost the same.
- A `DEF FN` call ([basic/deffn.asm](../../basic/deffn.asm)): the block of the call around it, the link to it, the string temporaries' mark and the evaluator's own words.
- `LEFT$` and its kin, `STRING$` and `INSTR` hold their earlier arguments as words.

So `fn_fre` subtracts `STREND` from `SP`, and nothing in it knows about expressions. The run loop has nothing on the stack
either ([control-stack.md](../control-stack.md)): `PRINT FRE(0)` on a fresh machine is 28815 on both.

`FRE("")` (the string space) does not move: no stack there.

All 142 lines give the reference's number on an MSX1. **Still different** on an MSX2: `VPOKE` and `COLOR` hold 34 bytes more, because
these statements run in the sub-ROM there and read their arguments from it (D-FRESUB).

## Tests

- `make frestack-acceptance`: the 142 lines.
- [`tests/test_evalslope.py`](../../tests/test_evalslope.py): the stack per nested construct, and that a deep expression is right or `Out of memory`.
