<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# Numbers — integers, single and double precision

> **Compared with the real machines:** number types, literals, arithmetic, conversions and printed output agree, but
> for the last digit or two of some divisions and functions ([below](#differences-from-the-reference)).

## Summary

MSX BASIC has three kinds of number: **integers** (`A%`, −32768 to 32767),
**single precision** (`A!`, 6 significant digits) and **double precision**
(`A#`, 14 significant digits). Single and double are decimal floating point:
the digits are stored in BCD, so `0.1` is exactly 0.1 and there is no binary
rounding noise. A variable without a suffix is **double precision**, and every
calculation with a fraction in it is done in double precision. Integers
truncate, single precision rounds: `A%=1.7` stores 1, `A!=1234567` stores
1234570.

zerobas follows the Philips VG-8020 in all of this. Where it does not, it is in the last digits, where zerobas is mostly the more exact one; those differences are listed below.

## How it works

### The three types

| type | suffix | holds | bytes | example |
|---|---|---|---|---|
| integer | `%` | −32768 to 32767, whole numbers | 2 | `A%=-5` |
| single precision | `!` | 6 significant digits | 4 | `A!=1.5` |
| double precision | `#`, or none | 14 significant digits | 8 | `A=1/3` |

Both float types reach from 1E-64 up to just below 1E+63. They share one
published layout — the bytes a variable holds (`PEEK(VARPTR(A!))` onward), a
literal in a stored line, and [`MKS$`](../keywords/MKS$.md) /
[`MKD$`](../keywords/MKD$.md):

- **byte 0**: bit 7 is the sign, bits 0–6 the decimal exponent plus 64; a
  byte 0 of 0 means zero, whatever follows;
- **bytes 1–3 (single) or 1–7 (double)**: the mantissa, two decimal digits per
  byte (packed BCD), normalised to lie between .1 and 1.

So 1.5, which is .15 times 10, is 65, `&H15`, 0, 0. An integer is two bytes, low byte
first, two's complement.

### How a literal is typed

The type is decided when the line is typed, by counting digits (leading zeros
excluded, trailing zeros included):

| you type | type | why |
|---|---|---|
| `5`, `32767` | integer | no point, no exponent, at most 5 digits and ≤ 32767 |
| `40000`, `999999` | single | too big for an integer, at most 6 digits |
| `1000000` | double | 7 or more digits |
| `3.14159`, `1E6` | single | a point or an `E` exponent, at most 6 digits |
| `3.141592` | double | 7 or more digits |
| `1D6`, `1#` / `1!` / `5%` | double / single / integer | a `D` exponent or a suffix decides |
| `&HFF`, `&O17` | integer | hexadecimal and octal, 16 bits |

- **Rounding to the type is half-up**: `1234567!` is stored as 1234570. A carry
  through all six digits of a single is not renormalised, so `9999995!` becomes
  1000000, not 10000000. That is a fault of the original BASIC, kept here.
- **`&H` and `&O` are 16-bit patterns**: `&HFF` is 255; `&H8000` and above read
  as negative (`&HD000` is −12288).
- **`&B` numbers** are kept in the program as you typed them and read when the line
  runs. `PRINT &B101` is 5, `&B1111111111111111` is −1 and a bare `&B` is 0. The number stops at the first
  character that is not 0 or 1 (`PRINT &B12` prints 1 and 2), and a
  seventeenth significant digit is `Overflow`. `VAL` and `DATA` take them too.
- **Out of range**: `1E63` and `65535%` are `Overflow` (error 6) before
  anything on the typed line runs; `1E-65` becomes 0 without an error, but `1E-66` and smaller are `Overflow` too. A suffix after an exponent (`1E10#`) is a `Syntax error` in a program; `VAL("1E10#")` takes it ([measured](../../probes/basic/answers/edges4.bas)).

### Arithmetic

- **Integer `+`, `-` and `*` stay integer**, and a result that leaves the
  integer range is promoted, exactly: `32767*32767` is 1073676289.
- **Everything else is double precision**: with one single or double operand,
  both are widened and the result is a double. `2!/3!` prints
  `.66666666666667`, and `/` is always real division (`7/2` is 3.5).
- **`\` and `MOD` are integer operations**: operands are truncated toward zero
  and must pass the integer test below (−32769 < x < 32768), else `Overflow`.
  `-7\2` is −3, and `MOD` takes the dividend's sign (`-7 MOD 2` is −1).
  `AND`, `OR`, `XOR`, `NOT`, `EQV` and `IMP` convert their operands the same
  way. The one `\` result outside the integer range is `-32768\-1`: it is
  promoted and prints 32768.
- **`^`** gives a double and binds tighter than a leading minus (`-2^2` is −4).
  **Comparisons** give −1 or 0, floats compared as floats; `IF .5 THEN` is taken.
- **Rounding** is half-up on the 15th digit, except that a subtraction exactly
  halfway rounds toward zero (`2-5E-14` is 1.9999999999999). A sum and a
  difference keep two digits more than they show, so `1E14-.6` is
  99999999999999.
- **Overflow** (error 6) is decided from the operands' exponents before
  normalising, their sum for `*` and their difference for `/`: `2E62*4` is
  `Overflow` although 8E62 would fit. A result too small to hold becomes 0 without an error. A power is different: `10^-70.5` and `2^-300` are `Overflow` (see [`EXP`](../keywords/EXP.md)).
- **Division by zero** (error 11) for `/`, `\` and `MOD` at every precision,
  and for `0^-1`. A numeric error stops the statement: `PRINT "[";1/0;"]"`
  prints the `[`, then the error.

### Conversions: truncation and rounding

| conversion | rule | example |
|---|---|---|
| store into `%`, `CINT`, `FIX` | truncate toward zero | `A%=-1.7` → −1 |
| `INT` | round down | `INT(-1.7)` → −2 |
| store into `!`, `CSNG` | round half-up to 6 digits | `A!=2/3` → .666667 |
| store into `#`, `CDBL` | exact; widening adds no digits | `CDBL` of a single 1/3 → .333333 |
| addresses and 16-bit numbers (`POKE`, `PEEK`, `HEX$`) | a positive double is rounded to six digits first; −32768 to 65535, then truncate | `POKE 40000.5,1` writes address 40001 |

An integer store outside −32768 to 32767 is `Overflow`, as is `CINT(32768)`;
a string into a numeric variable, or the reverse, is `Type mismatch` (error 13).
In the address range a value of 32768 or more is wrapped negative before it is
truncated, so a fraction there rounds up: `HEX$(40000.1)` is `9C41`. The rounding to six digits comes before that: `HEX$(9.99999999#)` is `A`, `POKE 49999.99#,1` writes address 50000, and `HEX$(65535.95#)` is `Overflow` ([measured](../../probes/basic/answers/edges4.bas)).

Both integer conversions test the value before truncating, with the end points
excluded: −32769 < x < 32768 for `%` stores, `CINT`, `\`, `MOD` and the logical
operators, −32769 < x < 65536 for addresses. So `32767.5\1` is 32767 and
`HEX$(65536.)` is `Overflow`. A store or conversion to single renormalises a carry out of the
sixth digit (`A!=1.9999999` holds 2); a single-precision literal does not (see
How a literal is typed).

### How numbers print

`PRINT` (and [`STR$`](../keywords/STR$.md), without the trailing space) writes:

- **a leading space or `-`**, the digits, **one trailing space**: `PRINT 1;-2`
  shows ` 1 -2 `;
- **no leading zero, no trailing zeros, no point for whole numbers**: `.5`,
  `1` (typed as `1.0`); up to 6 significant digits for a single, 14 for a
  double;
- **plain form from .01 up to below 1E14** (`.01`, `10000000000000`), **`E`
  notation outside it** with a signed two-digit exponent: `.001` prints
  `1E-03`, `6.023E23` prints `6.023E+23`. `D` is never printed.

A number that would not fit at the end of the line moves whole to the next
line; [`PRINT USING`](../keywords/PRINT.md) formats through a template.

## Example

```
10 PRINT 1/3;7/2;7\2
20 A!=1/3:A%=-1.7:PRINT A!;A%;INT(-1.7)
30 PRINT 32767*32767;&HFF;&O17
40 PRINT .01;.001;1E13;1E14
50 B!=1.5:V=VARPTR(B!)
60 FOR I=0 TO 3:PRINT PEEK(V+I);:NEXT
70 PRINT:ON ERROR GOTO 100
80 PRINT 1/0
90 PRINT 1E62*9
95 END
100 PRINT "Error";ERR:RESUME NEXT
RUN
 .33333333333333  3.5  3
 .333333 -1 -2
 1073676289  255  15
 .01  1E-03  10000000000000  1E+14
 65  21  0  0
Error 11
Error 6
```

Line 60 reads the four bytes of the single 1.5; line 90 is `Overflow` because
the exponents of 1E62 and 9 add up to more than 63.
The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_numbers.out)).

## Differences from the reference

- **Division: the last digit.** zerobas rounds it correctly. The VG-8020 is often one or more too low in the 14th digit: `2/1.4142135623731` ends in 731 here and
  in 729 there. A negative power is a division too, on both, so `.5^-23` prints `8388608.0000001` here and `8388608` there: the divisor `.5^23` is already
  rounded to 14 digits. Of 191 powers that differ, zerobas is nearer to the true value in 182 ([list](../../evidence/powneg_measure.out)).
- **The last digits of functions.** [`SQR`](../keywords/SQR.md) is correctly rounded. [`EXP`](../keywords/EXP.md) is within 3 units of the last digit, where the VG-8020 can be thousands off (`EXP(-2)` has nine good digits there). In [`LOG`](../keywords/LOG.md), [`SIN`](../keywords/SIN.md),
  [`COS`](../keywords/COS.md), [`TAN`](../keywords/TAN.md) and [`ATN`](../keywords/ATN.md) both are a few units off, and not always the same ones.
- **Digits that are none.** Bytes poked into a variable can hold digits from A to F. What a product makes of them differs
  ([`badbcd_probe.out`](../../evidence/badbcd_probe.out)).

## In zerobas

Numbers are read by [basic/number.asm](../../basic/number.asm), for program lines, `VAL`, `INPUT` and `READ` alike. The sums are in [basic/dacmath.asm](../../basic/dacmath.asm), on
the published `DAC` (`&HF7F6`) and `ARG` (`&HF847`), with one digit more than is shown to round on. `USR` finds its argument in `DAC`. The functions and `^` are in
`basic/math-*.asm` ([how](../mathpack.md)), and the text of a number is made by [basic/numtext.asm](../../basic/numtext.asm).

The tests are `make float-acceptance math-acceptance prnumwrap-acceptance expwrap-acceptance`.

## Related pages

- Keywords: [`CINT`](../keywords/CINT.md), [`CSNG`](../keywords/CSNG.md),
  [`CDBL`](../keywords/CDBL.md), [`INT`](../keywords/INT.md),
  [`FIX`](../keywords/FIX.md), [`MOD`](../keywords/MOD.md),
  [`VAL`](../keywords/VAL.md), [`STR$`](../keywords/STR$.md),
  [`PRINT`](../keywords/PRINT.md), [`READ`](../keywords/READ.md).
- Concepts: [variables.md](variables.md), [program-text.md](program-text.md),
  [errors.md](errors.md).
- More keywords: [`AND`](../keywords/AND.md), [`EQV`](../keywords/EQV.md), [`IMP`](../keywords/IMP.md), [`NOT`](../keywords/NOT.md), [`OR`](../keywords/OR.md), [`XOR`](../keywords/XOR.md), [`ATN`](../keywords/ATN.md), [`COS`](../keywords/COS.md), [`EXP`](../keywords/EXP.md), [`LOG`](../keywords/LOG.md), [`SIN`](../keywords/SIN.md), [`SQR`](../keywords/SQR.md), [`TAN`](../keywords/TAN.md), [`MKD$`](../keywords/MKD$.md), [`MKS$`](../keywords/MKS$.md), [`HEX$`](../keywords/HEX$.md).
