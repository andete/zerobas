<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# Variables — names, types, arrays, and where they live

> **Compared with the real machines:** names, types, the `DEF` type statements, arrays, what clears variables, and
> every byte of the table agree in every case measured.

## Summary

A variable name starts with a letter and may go on with letters and digits,
but **only the first two characters count**: `ZQ9` and `ZQ7` are the same
variable. The **suffix** gives the type — `%` integer, `!` single, `#`
double, `$` string — and a name without one is double precision unless a
`DEFINT`, `DEFSNG`, `DEFDBL` or `DEFSTR` says otherwise for its first letter.
A variable that has never been assigned reads as 0, or as an empty string.

**Arrays** are made with `DIM`, or on first use with 11 elements (0 to 10) in
every dimension. Simple variables and arrays sit in RAM right after the
program, simple variables first, and everything is thrown away by `RUN`,
`NEW`, `CLEAR` and by editing the program.

zerobas behaves like the Philips VG-8020 in all of this, down to the bytes of
each entry.

## How it works

### Names

- **Letters and digits, first character a letter.** Lowercase is stored as
  uppercase. A name may be longer than two characters, but only the first two
  are kept.
- **Spaces inside a name are ignored**: after `AB=7`, `PRINT A B` prints 7, on
  both machines.
- **A reserved word is recognised anywhere, even inside a name.** `SCORE` is
  stored as `SC`, the keyword `OR`, and `E` — on the VG-8020 too — so a name
  must not contain a keyword.
- **A `.` is not part of a name when the program runs**: `B.5=7` is
  `Syntax error` (error 2).
- **A suffix is part of the variable's identity.** `A%`, `A!`, `A#` and `A$`
  are four different variables; while the default type is double, `A` and `A#`
  are the same one. Arrays have names of their own: `B` and `B(3)` do not
  share a value.

### Types by first letter: `DEFINT`, `DEFSNG`, `DEFDBL`, `DEFSTR`

`DEFINT A-C,N` makes every unsuffixed name starting with `A`, `B`, `C` or `N`
an integer. The rules, shared by all four statements (see
[`DEFINT`](../keywords/DEFINT.md)):

- a suffix always wins; the last `DEF` for a letter wins;
- **the type is looked up at every use**, not when the variable was created:
  `A=7:DEFINT A:PRINT A` prints 0, because the `A` you now name is a new
  integer and the double that holds 7 is no longer reachable by that name;
- after `DEFSTR S`, `S` and `S$` are one string variable, and a number stored
  into it is `Type mismatch`.

The 26-letter table is the published work-area variable `DEFTBL` (`&HF6CA`),
one byte per letter holding the type code (2, 3, 4 or 8 for integer, string,
single, double). `RUN`, `NEW`, `CLEAR` and typing a program line set every letter back to double.

### Storing a value

An assignment converts the value to the variable's type: to an integer by
truncating toward zero (`A%=-1.7` stores −1), to single precision by rounding
to six digits, to double exactly. An integer store outside −32768 to 32767 is
`Overflow`; a string into a numeric variable or the reverse is
`Type mismatch`, and nothing is stored. See [numbers.md](numbers.md).

### Arrays

- **`DIM A(10,5)`** declares an array; subscripts start at 0, so that one has
  11 by 6 elements. There is no limit on the number of dimensions.
- **Use without `DIM` creates the array with bound 10** in every dimension
  used, so `A(11)` on an undeclared `A` is `Subscript out of range` (error 9).
- **The elements may not need more than 65535 bytes** (2 per integer, 4 per
  single, 8 per double, 3 per string); past that `DIM` is
  `Subscript out of range`, and below it but past free memory `Out of memory`.
- **`DIM` an existing array again is `Redimensioned array`** (error 10);
  [`ERASE`](../keywords/ERASE.md) removes one so it can be declared anew.
- **A string array element holds a 3-byte descriptor** (length and address);
  the characters themselves are in the string space
  ([strings-and-string-space.md](strings-and-string-space.md)).

### Where variables live

MSX BASIC keeps its data in one block above the program, described by
published pointers in the work area:

```
TXTTAB (&HF676) -> program text, ended by two zero bytes
VARTAB (&HF6C2) -> simple variables, in order of creation
ARYTAB (&HF6C4) -> arrays, in order of creation
STREND (&HF6C6) -> free memory ...
                   ... the stack, then the string space, up to the top set by CLEAR
```

- **A simple variable takes 3 bytes plus its value**: 5 for an integer, 6 for a
  string (its 3-byte descriptor), 7 for a single and 11 for a double.
- **An array takes a header of 6 bytes plus 2 per dimension, then its
  elements**: `DIM B(5)` moves `STREND` by 56 bytes, an 8-byte header and 6
  doubles.
- **There is no end mark.** `ARYTAB` ends the simple variables and `STREND` the
  arrays.
- **Creating a simple variable moves every array up** by the new entry's size,
  because the arrays sit above the simple variables. An address from
  [`VARPTR`](../keywords/VARPTR.md) is therefore only good until the next new
  variable — the example shows it. Creating a variable can be `Out of memory`.
- **An assignment creates its variable before it works out the value** — `LET`
  (with or without the word) and `FOR` alike: `X=FRE(0)`
  with `X` new already counts X's entry, and an error in the right-hand side
  leaves the new variable behind, at 0. Merely *reading* a variable that does not exist creates nothing; reading an element of an array that does not exist does create the array, as `DIM` with 10 would.

Inside the entries:

| entry | bytes, in order |
|---|---|
| simple variable | type, first letter, second character (or 0), value |
| array | type, first letter, second character (or 0), length (2 bytes, counted from the next byte on), number of dimensions, the size of each dimension (2 bytes each, the **last** dimension first), elements |

The type is the number of bytes in the value: 2 integer, 3 string, 4 single, 8
double. A dimension's size is its highest subscript plus one. The first
subscript varies fastest: `A(1,0)` lies right after `A(0,0)`.
[`VARPTR`](../keywords/VARPTR.md) points at the value, so `PEEK(VARPTR(A)-3)`
is the type of `A`.

### What clears variables

| action | variables and arrays | `DEF` types | string-space size | `ERR` / `ERL` |
|---|---|---|---|---|
| `RUN` | cleared | reset to double | kept | kept |
| `NEW` | cleared, with the program | reset to double | kept | kept |
| `CLEAR` | cleared, `DEF FN` too | reset to double | set, or kept | kept |
| `MAXFILES=n` | as `CLEAR` | reset to double | kept | kept |
| typing a program line | cleared | reset to double | kept | kept |
| `ERASE A` | only the array `A` | kept | kept | kept |

`RUN`, `NEW` and `CLEAR` also switch off `ON ERROR`; `RUN` and `CLEAR` reset the `DATA` pointer. All three close open files.

## Example

```
10 A=1:A%=2:A!=3:A#=4
20 PRINT A;A%;A!;A#
30 ZQ9=5:PRINT ZQ7
40 DEFINT N:N=7/2:N$="HI":PRINT N;N$
50 B=2:B(10)=6:PRINT B;B(10)
60 X=0:DIM C(3):X=VARPTR(C(0))
70 Y=1:PRINT VARPTR(C(0))-X
80 ON ERROR GOTO 110
90 B(11)=1
100 END
110 PRINT "Error";ERR:RESUME NEXT
RUN
 4  2  3  4
 5
 3 HI
 2  6
 11
Error 9
```

`A` and `A#` are one variable, so `A#=4` overwrites `A=1`; `ZQ7` is `ZQ9`.
`B(10)` creates an array beside the simple variable `B`, with bound 10, so
`B(11)` is error 9. Line 70 creates `Y`, which moves the array `C` up 11 bytes.
The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_variables.out)).

## Differences from the reference

An array can take the memory to within 128 bytes of its end, 126 on the VG-8020. The free memory and the addresses `VARPTR` returns are the VG-8020's too
([`freemem_probe.out`](../../evidence/freemem_probe.out)).

## In zerobas

Names are read by `var_name_key` in [basic/vars.asm](../../basic/vars.asm). [basic/varwalk.inc](../../basic/varwalk.inc) finds a variable and
[basic/varfind.asm](../../basic/varfind.asm) makes a new one; arrays are in [basic/arrays.asm](../../basic/arrays.asm). The arguments of a running `FN` are found first, so they hide a variable
of the same name.

`make vartab-acceptance` compares every byte of the table for 57 programs. The other tests are `make float-acceptance array-acceptance arrdim-acceptance namspc-acceptance`.

## Related pages

- Keywords: [`LET`](../keywords/LET.md), [`DIM`](../keywords/DIM.md),
  [`ERASE`](../keywords/ERASE.md), [`DEFINT`](../keywords/DEFINT.md),
  [`DEFSNG`](../keywords/DEFSNG.md), [`DEFDBL`](../keywords/DEFDBL.md),
  [`DEFSTR`](../keywords/DEFSTR.md), [`VARPTR`](../keywords/VARPTR.md),
  [`SWAP`](../keywords/SWAP.md), [`CLEAR`](../keywords/CLEAR.md),
  [`NEW`](../keywords/NEW.md), [`RUN`](../keywords/RUN.md),
  [`FRE`](../keywords/FRE.md), [`FOR`](../keywords/FOR.md),
  [`READ`](../keywords/READ.md), [`INPUT`](../keywords/INPUT.md).
- Concepts: [numbers.md](numbers.md), [strings-and-string-space.md](strings-and-string-space.md),
  [memory-map.md](memory-map.md), [program-text.md](program-text.md).
