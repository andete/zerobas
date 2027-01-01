<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `BASE` — where each screen mode keeps its tables in video memory

> **Compared with the real machines:** no difference known.

## Summary

`BASE(n)` is the video-memory (VRAM) address of one of the tables a screen mode uses — the name table, the colour table,
the pattern table and the two sprite tables. It can be read, and assigned to move a table.

## Syntax

```
BASE(<n>)
BASE(<n>) = <address>
```

`n` is 0 to 19. The assignment must be a statement of its own.

## Details

- **`BASE(n)` is a single-precision number.**
- **Twenty slots, five per screen mode:** `n \ 5` is the mode (0 to 3) and
  `n MOD 5` the table: 0 name, 1 colour, 2 pattern generator, 3 sprite
  attributes, 4 sprite patterns.
- **The starting values are:**

  | n | SCREEN | values (decimal) |
  |---|---|---|
  | 0–4 | 0 | 0, 0, 2048, 0, 0 |
  | 5–9 | 1 | 6144, 8192, 0, 6912, 14336 |
  | 10–14 | 2 | 6144, 8192, 0, 6912, 14336 |
  | 15–19 | 3 | 2048, 0, 0, 6912, 14336 |

- **Reading never depends on the current mode**; every slot can be read from
  any screen.
- **An assigned address must be below 16384 and a multiple of the table's
  step**: &H400 for a name table, &H40 for a colour table, &H80 for sprite
  attributes, &H800 for pattern tables — except SCREEN 2's colour and pattern
  tables, which only take multiples of &H2000. A fraction is cut off first. Anything else is `Illegal
  function call` (error 5).
- **A wrong number is refused before the address is read**: `BASE(20)="A"` and
  `BASE(20)=` are error 5.
- **Assigning to a slot of another mode only stores the value.** Assigning
  to the current mode's slot also reprograms the video chip — and in SCREEN 1 and SCREEN 2 it is programmed from the *next* mode's slots, on the original machines and here. A plain `SCREEN` statement programs the chip with the mode's own addresses, the assigned ones, again. Until then `PRINT` in `SCREEN 0` goes on writing to the old name table, and `PUT SPRITE` to the old
  place of the attributes ([measured](../../probes/basic/answers/drawedges.bas)).
- **Errors:**

| you write | you get |
|---|---|
| `BASE(20)`, `BASE(-1)`, `BASE(20)=0` | error 5, `Illegal function call` |
| `BASE(5)=-1`, `BASE(5)=&H1C01` | error 5, `Illegal function call` |
| `BASE(5)=70000` | error 6, `Overflow` |
| `BASE("A")`, `BASE(5)="A"` | error 13, `Type mismatch` |
| `BASE(5)=` | error 24, `Missing operand` |
| `A=BASE`, `LET BASE(0)=…` | error 2, `Syntax error` |

The number is checked before the closing bracket is looked for, so `BASE(300` without it is error 5 and not
error 2 ([program](../../probes/basic/answers/bracket.bas)).

## Example

```
10 FOR I=5 TO 9:PRINT BASE(I);:NEXT
20 PRINT
30 V=BASE(5):BASE(5)=&H1C00
40 PRINT BASE(5):BASE(5)=V
50 ON ERROR GOTO 90
60 PRINT BASE(20)
70 BASE(5)=70000
80 END
90 PRINT "Error";ERR:RESUME NEXT
RUN
 6144  8192  0  6912  14336
 7168
Error 5
Error 6
```

The program runs in SCREEN 0 and moves a SCREEN 1 table, so the display is not
disturbed; line 40 puts the old value back.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_base.out)).

## Differences from the reference

None known.

It takes as much memory as on the original machine.

## On MSX2 and up

- Reading goes to `BASE(44)`: five numbers for each mode, `SCREEN 0` to `SCREEN 8`. On an MSX2+ and a turbo R `BASE(50)` to
  `BASE(64)` are there too, for `SCREEN 10` to `12`; `BASE(45)` to `(49)` are error 5, as there is no `SCREEN 9`
  ([`modes_probe.out`](../../evidence/modes_probe.out)). [Screen modes](../concepts/screen-modes.md#the-modes-of-the-msx2-and-up) has the addresses.
- Writing stays at `BASE(0)` to `BASE(19)`, the four MSX1 modes. If the mode is on the screen, it uses the new address at once.
- In 80 columns `BASE(2)` is always 4096.

Measured on the NMS 8250, the FS-A1WSX and
the FS-A1GT; zerobas gives the same answers ([results](../../evidence/vdpstmt2_probe.out)).
The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).
The rest of this page is about the MSX1.

## Related concepts

- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## In zerobas

`ev_f_base` and `ex_base_assign` (`g8_assign`) in
[basic/graphics.asm](../../basic/graphics.asm), dispatched from
[basic/expr.asm](../../basic/expr.asm) and
[basic/interp.asm](../../basic/interp.asm). The table
is the published work-area cells at `&HF3B3`, two bytes per slot; the video chip gets it from the BIOS's `SETTXT`, `SETGRP` or
`SETMLT`.

The tests are `make spritereg-acceptance graphics-acceptance kwsweep statesweep-acceptance`.

## Not measured

- The screen itself: only the registers' values, as the work area has them, were read.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/base_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/base_rules.py --write` -->

**6 rules; 6 hold on the reference. Of the 1516 recorded outputs (each case's error, V, V's type, and TIME or the video registers with the changed addresses): 1516 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The value

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-BASE-READ** BASE(n) is the address of table n MOD 5 of screen mode n \ 5, as a single-precision number, whatever mode is on. n is cut to a whole number, 0 to 19; other numbers from -32768 to 32767 are error 5, those outside error 6, a string error 13. | 40 | ✓ | ✓ |

#### 2. Setting it

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-BASE-STORE** The address is cut to a whole number and is a multiple of the table's step below 16384: 1024 for the names, 64 for the colours, 2048 for the patterns, 128 for the sprites' places, 2048 for their patterns, and 8192 for SCREEN 2's colours and patterns. Any other number from -32768 to 32767 is error 5, one outside error 6, a string error 13. | 58 | ✓ | ✓ |

#### 3. The screen

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-BASE-OTHER** An address of a mode that is not on the screen is only kept. | 24 | ✓ | ✓ |
| **R-BASE-OWN** An address of the mode on the screen sets the video chip's registers 2 to 6 at once: in SCREEN 0 and 3 from that mode's five addresses, in SCREEN 1 from SCREEN 2's and as SCREEN 2 does, in SCREEN 2 from SCREEN 3's. | 26 | ✓ | ✓ |

#### 4. What is missing or too much

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-BASE-FORM** Nothing behind `BASE(n)=` is error 24. No brackets or none in them, no `=`, two numbers in the brackets and LET are error 2; so is a second value, after the first is stored. | 14 | ✓ | ✓ |

#### 5. Which error

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-BASE-ORDER** n is checked before anything behind the brackets is read. | 6 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kclock.py`](../../probes/basic/spec/kclock.py) runs all cases in BASIC programs with `ON ERROR`. It switches the frame interrupt off, so that TIME stands still. Each case starts with the machine's own addresses, in SCREEN 0 or the mode it names. Afterwards it prints the error, `V` (-1 before) and the type of what `USR` was given; then registers 2 to 6 of the video chip as the work area has them (`&HF3E1`-`&HF3E5`), and each number whose address changed. The variables are `A$="A"`, `B%=8` and `D%=2048`.
[Its results](../../evidence/KCL_run1.out) are compared with what the model in [`kclock_model.py`](../../probes/basic/spec/kclock_model.py) says must come out.
The cases, `[KCL BASE 0]` and on:

- 0: `V=BASE(0)`, 1: `V=BASE(1)`, 2: `V=BASE(2)`, 3: `V=BASE(3)`, 4: `V=BASE(4)`, 5: `V=BASE(5)`, 6: `V=BASE(6)`, 7: `V=BASE(7)`, 8: `V=BASE(8)`, 9: `V=BASE(9)`, 10: `V=BASE(10)`, 11: `V=BASE(11)`, 12: `V=BASE(12)`, 13: `V=BASE(13)`, 14: `V=BASE(14)`, 15: `V=BASE(15)`, 16: `V=BASE(16)`, 17: `V=BASE(17)`, 18: `V=BASE(18)`, 19: `V=BASE(19)`, 20: `V=BASE(4.9)`, 21: `V=BASE(19.9)`, 22: `V=BASE(-.9)`, 23: `V=BASE(20)`, 24: `V=BASE(-1)`, 25: `V=BASE(32767)`, 26: `V=BASE(32768)`, 27: `V=BASE(-32769)`, 28: `V=BASE(99999)`, 29: `V=BASE("A")`, 30: `V=BASE(1/0)`, 31: `V=BASE(B%)`, 32: `V=BASE(A$)`, 33: `V=USR(BASE(5))`, 34: `V=-BASE(5)`, 35: `V=BASE(5)+1`, 36: `V=BASE(BASE(0)+5)`, 37: `SCREEN 1: V=BASE(5)+BASE(2)`, 38: `SCREEN 2: V=BASE(5)+BASE(2)`, 39: `SCREEN 3: V=BASE(5)+BASE(2)`
- 40: `BASE(5)=1024`, 41: `BASE(5)=1536`, 42: `BASE(5)=15360`, 43: `BASE(6)=64`, 44: `BASE(6)=96`, 45: `BASE(6)=16320`, 46: `BASE(7)=2048`, 47: `BASE(7)=3072`, 48: `BASE(7)=14336`, 49: `BASE(8)=128`, 50: `BASE(8)=192`, 51: `BASE(8)=16256`, 52: `BASE(9)=2048`, 53: `BASE(9)=3072`, 54: `BASE(9)=14336`, 55: `BASE(10)=1024`, 56: `BASE(10)=1536`, 57: `BASE(10)=15360`, 58: `BASE(11)=8192`, 59: `BASE(11)=12288`, 60: `BASE(11)=8192`, 61: `BASE(12)=8192`, 62: `BASE(12)=12288`, 63: `BASE(12)=8192`, 64: `BASE(13)=128`, 65: `BASE(13)=192`, 66: `BASE(13)=16256`, 67: `BASE(14)=2048`, 68: `BASE(14)=3072`, 69: `BASE(14)=14336`, 70: `BASE(15)=1024`, 71: `BASE(15)=1536`, 72: `BASE(15)=15360`, 73: `BASE(16)=64`, 74: `BASE(16)=96`, 75: `BASE(16)=16320`, 76: `BASE(17)=2048`, 77: `BASE(17)=3072`, 78: `BASE(17)=14336`, 79: `BASE(18)=128`, 80: `BASE(18)=192`, 81: `BASE(18)=16256`, 82: `BASE(19)=2048`, 83: `BASE(19)=3072`, 84: `BASE(19)=14336`, 85: `BASE(5)=0`, 86: `BASE(5)=1024.9`, 87: `BASE(5)=1025`, 88: `BASE(5)=-1`, 89: `BASE(5)=-.9`, 90: `BASE(5)=16384`, 91: `BASE(5)=32767`, 92: `BASE(5)=32768`, 93: `BASE(5)=-32769`, 94: `BASE(5)=70000`, 95: `BASE(5)="A"`, 96: `BASE(5)=1/0`, 97: `BASE(5)=D%`
- 98: `BASE(0)=3072`, 99: `BASE(1)=8192`, 100: `BASE(2)=8192`, 101: `BASE(3)=7040`, 102: `BASE(4)=4096`, 103: `SCREEN 1: BASE(5)=3072`, 104: `SCREEN 1: BASE(6)=8192`, 105: `SCREEN 1: BASE(7)=8192`, 106: `SCREEN 1: BASE(8)=7040`, 107: `SCREEN 1: BASE(9)=4096`, 108: `SCREEN 2: BASE(10)=3072`, 109: `SCREEN 2: BASE(11)=8192`, 110: `SCREEN 2: BASE(12)=8192`, 111: `SCREEN 2: BASE(13)=7040`, 112: `SCREEN 2: BASE(14)=4096`, 113: `SCREEN 3: BASE(15)=3072`, 114: `SCREEN 3: BASE(16)=8192`, 115: `SCREEN 3: BASE(17)=8192`, 116: `SCREEN 3: BASE(18)=7040`, 117: `SCREEN 3: BASE(19)=4096`, 118: `BASE(5)=1024:BASE(0)=3072`, 119: `SCREEN 1: BASE(10)=3072:BASE(5)=1024`, 120: `SCREEN 1: BASE(11)=0:BASE(12)=8192:BASE(5)=1024`, 121: `SCREEN 2: BASE(15)=1024:BASE(10)=3072`, 122: `SCREEN 2: BASE(16)=64:BASE(17)=2048:BASE(11)=0`, 123: `SCREEN 3: BASE(10)=1024:BASE(15)=3072`
- 124: `BASE(5)=3072`, 125: `BASE(7)=8192`, 126: `BASE(10)=3072`, 127: `BASE(12)=8192`, 128: `BASE(15)=3072`, 129: `BASE(17)=8192`, 130: `SCREEN 1: BASE(0)=3072`, 131: `SCREEN 1: BASE(2)=8192`, 132: `SCREEN 1: BASE(10)=3072`, 133: `SCREEN 1: BASE(12)=8192`, 134: `SCREEN 1: BASE(15)=3072`, 135: `SCREEN 1: BASE(17)=8192`, 136: `SCREEN 2: BASE(0)=3072`, 137: `SCREEN 2: BASE(2)=8192`, 138: `SCREEN 2: BASE(5)=3072`, 139: `SCREEN 2: BASE(7)=8192`, 140: `SCREEN 2: BASE(15)=3072`, 141: `SCREEN 2: BASE(17)=8192`, 142: `SCREEN 3: BASE(0)=3072`, 143: `SCREEN 3: BASE(2)=8192`, 144: `SCREEN 3: BASE(5)=3072`, 145: `SCREEN 3: BASE(7)=8192`, 146: `SCREEN 3: BASE(10)=3072`, 147: `SCREEN 3: BASE(12)=8192`
- 148: `BASE(5)`, 149: `BASE(5)=`, 150: `BASE(5)1024`, 151: `BASE()=0`, 152: `BASE=0`, 153: `BASE 5=0`, 154: `BASE(5)=0,1`, 155: `BASE(5,1)=0`, 156: `LET BASE(5)=0`, 157: `V=BASE`, 158: `V=BASE 5`, 159: `V=BASE()`, 160: `V=BASE(5,1)`, 161: `V$=BASE(5)`
- 162: `BASE(20)="A"`, 163: `BASE(20)=`, 164: `BASE(20)=1/0`, 165: `BASE(99999)=1/0`, 166: `BASE(20)`, 167: `BASE(-1)=70000`
