<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `PAD` — read a touch pad

> **Compared with the real machines:** no difference known.

## Summary

`PAD(n)` reads a touch pad (a drawing tablet) plugged into a joystick port: is it being touched, where, and is its
button pressed. `n` runs from 0 to 7, four numbers per port; an MSX2 or later goes on to 19, for a light pen and a
mouse.

## Syntax

```
PAD(<numeric expression>)
```

One argument, 0 to 7; 0 to 19 on MSX2 and up.

## Details

- **Four questions per port** — 0 to 3 for port 1, 4 to 7 for port 2:

  | `n` | answers | value |
  |---|---|---|
  | 0 / 4 | is the pad being touched? | −1 yes, 0 no |
  | 1 / 5 | the X position | 0 to 255 |
  | 2 / 6 | the Y position | 0 to 255 |
  | 3 / 7 | is the pad's button pressed? | −1 yes, 0 no |

- **Ask 0 (or 4) first**, then read the position: that question takes a new position reading, and `PAD(1)` and `PAD(2)` return what it found.
- **The position is remembered.** When the pen is lifted, the X and Y
  questions keep answering the last position.
- **Nothing plugged in reads 0**, for all eight.
- **The argument is truncated toward zero**, then checked: `PAD(7.5)` is
  `PAD(7)`.

| you write | you get |
|---|---|
| `PAD(0)` … `PAD(7)`, nothing plugged in | 0 |
| `PAD(8)`, `PAD(-1)`, `PAD(9)` | error 5, `Illegal function call` |
| `PAD("A")` | error 13, `Type mismatch` |
| `PAD` (no parentheses), `PAD(1,1)` | error 2, `Syntax error` |

## Example

```
10 ON ERROR GOTO 60
20 FOR I=0 TO 7:PRINT PAD(I);:NEXT
30 PRINT
40 PRINT PAD(8)
50 END
60 PRINT "Error";ERR:RESUME NEXT
RUN
 0  0  0  0  0  0  0  0
Error 5
```

No touch pad is plugged in, so every question reads 0. A program would
normally wait for a touch with `10 IF PAD(0)=0 THEN 10` and then read
`PAD(1)` and `PAD(2)`.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_pad.out)).

## Differences from the reference

None known.

## On MSX2 and up

Twelve more numbers, the same on a Philips NMS 8250, Sony HB-F700P, Panasonic
FS-A1WSX and FS-A1GT, and in zerobas
([`padrange2.out`](../../evidence/padrange2.out)):

| `n` | answers | nothing plugged in |
|---|---|---|
| 8 to 11 | a light pen: touched, X, Y, switch | 0 |
| 12 / 16 | reads the mouse or trackball in port 1 / 2 | −1 |
| 13 / 17 | how far it moved sideways, 0 to 255; above 127 is to the other side | 1 |
| 14 / 18 | how far it moved up or down, the same way | 1 |
| 15 / 19 | 0 | 0 |

Ask 12 (or 16) first: that reads the mouse, and 13 and 14 return what it found.
The mouse's buttons are `STRIG(1)` and `STRIG(3)`. `PAD(20)` and above is
error 5. A machine without a light pen, such as zerobas, answers 0 to 8 to 11.

## In zerobas

- `fn_pad` in [basic/expr.asm](../../basic/expr.asm) checks the argument,
  calls the BIOS entry `GTPAD`, and turns the yes/no answers
  into −1 and 0.
- `gtpad` in [cbios/src/main.asm](../../cbios/src/main.asm) is that BIOS routine.

The tests are `make input-devices-acceptance kwsweep`.
