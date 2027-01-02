<!-- CLEAN-ROOM: black-box measurement of the VG-8020 with our own BASIC lines, and our own source. -->
# How a sum and a difference are rounded

Adding and subtracting give the VG-8020's digits exactly, the last one included. The code is `fp_add` in
[basic/dacmath.asm](../../basic/dacmath.asm). What counts is whether the operands' signs differ, not the `+` or `-` typed.

## The rule

1. The operand with the smaller exponent is shifted right to the other's scale. 16 digits are kept: the 14 of a number
   and two guard digits. The digits behind those are dropped, not rounded.
2. In a difference, a shifted operand whose guard digits are exactly 50 counts as 51.
3. The digits are added or subtracted, and leading zeros are shifted out.
4. The result is rounded half up to 14 digits.

## What it gives

| Expression | Result | Why |
|---|---|---|
| `1+5E-14` | 1.0000000000001 | a half in a sum goes up |
| `2-5E-14` | 1.9999999999999 | step 2: a half in a difference goes down |
| `2-4E-14` | 2 | below a half |
| `1E14-.6` | 99999999999999 | the second guard digit: 99999999999999.4 |
| `1E14-.59999` | 1E+14 | only the 5 is kept: 99999999999999.5, up |
| `X#=99999999999985`: `X#-1E14` | -14.9 | step 2, with the leading zeros shifted out |

## Evidence

305 sums and differences, the same on both machines: [addsub_digit.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/addsub_digit.out) (every distance
between the operands), [addsub_edge.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/addsub_edge.out) and
[addsub_edge2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/addsub_edge2.out) (around a power of ten). `make float-acceptance` holds the halves, and
[tests/test_dacmath.py](../../tests/test_dacmath.py) the rule over all distances and digit counts.
