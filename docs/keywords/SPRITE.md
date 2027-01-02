<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `SPRITE` — sprite shapes, and the collision switch

> **Compared with the real machines:** the differences are listed [below](#differences-from-the-reference).

## Summary

Sprites are small shapes the video chip draws over the screen by itself. The `SPRITE` keyword has two jobs: `SPRITE$(n)`
holds the *shape* of sprite pattern `n`, and `SPRITE ON` / `SPRITE OFF` / `SPRITE STOP` decide whether a collision
between two sprites calls the `ON SPRITE GOSUB` handler. Sprites are placed on the screen with `PUT SPRITE`, which this
page covers too.

## Syntax

```
SPRITE$(<n>) = <string expression>
<string variable> = SPRITE$(<n>)
SPRITE ON | SPRITE OFF | SPRITE STOP
PUT SPRITE <plane>,[[STEP](<x>,<y>)][,[<colour>][,<pattern>]]
ON SPRITE GOSUB [<line number>]
```

## Details

### `SPRITE$` — the shape

- **A pattern is 8 bytes, or 32 for 16×16 sprites** (`SCREEN 2,2` or `,3`).
  The size set by `SCREEN` stays in force through later `SCREEN` statements
  that leave it out.
- **The string is fitted to that size:** a shorter one is padded with zero
  bytes, a longer one is cut, `""` clears the pattern. Reading it back always
  gives the full 8 or 32 bytes.
- **`n` is 0 to 255** in every sprite size; a fraction is truncated. The table has room for only 64 patterns of 32
  bytes: a higher `n` changes other video memory.
- **`SCREEN` with a sprite size clears all patterns**; without one they stay.
- **Writing works in SCREEN 1 to 3**; in SCREEN 0 it is error 5. Reading is
  allowed in every mode.

### `PUT SPRITE` — the position

- **`plane` 0 to 31** is the sprite's slot; `colour` 0 to 15; `pattern` 0 to
  255 for 8×8 sprites, 0 to 63 for 16×16.
- **x and y are not clipped or checked**; they are stored modulo 256, so a
  sprite can be placed partly off the screen. A negative x is stored as
  x+32, with the "early clock" bit set in the plane's colour byte.
- **Anything left out stays as it was** in that plane: `PUT SPRITE 0,,5`
  changes only the colour.
- **An `@` may stand in front of the position**, `PUT SPRITE 0,@(10,20)`: it changes nothing.
- **`PUT SPRITE` needs no `SPRITE ON`.** In SCREEN 0 it is error 5.

### `SPRITE ON` / `OFF` / `STOP` — collisions

- **`ON SPRITE GOSUB 500` arms the handler; `SPRITE ON` enables it.** Neither
  alone is enough.
- **While two sprites overlap, the handler is called once per frame**, over
  and over, not once per collision. It runs between statements. While the handler runs it is not called again, and a `SPRITE OFF` in it
  still holds after its `RETURN` ([measured](../../probes/basic/answers/sprite_trap.out)).
- **`SPRITE STOP` after `SPRITE ON` remembers one collision** and calls the handler after the next `SPRITE ON`.
  Without `SPRITE ON` before it, a collision is not remembered.
- **A collision after `SPRITE ON` waits for the handler** when `ON SPRITE GOSUB` comes later.
- **`ON SPRITE GOSUB` with no line number** removes the handler without
  disabling the trap; a later `ON SPRITE GOSUB 500` works again without a new
  `SPRITE ON`.
- **The collision flag is not consumed**: `VDP(8)` still shows it while the
  trap is enabled.
- These statements are accepted in every screen mode.

| you write | you get |
|---|---|
| `SPRITE$(256)="A"` or `SPRITE$(-1)` | error 5, `Illegal function call` |
| `SPRITE$(0)="A"` in SCREEN 0 | error 5, `Illegal function call` |
| `SPRITE$(0)=5` | error 13, `Type mismatch` |
| `SPRITE`, `SPRITE ON 1`, `SPRITE FOO` | error 2, `Syntax error` |
| `PUT SPRITE 32,…`, colour 16, pattern 256 (or 64 for 16×16) | error 5 |
| `PUT SPRITE 0` (no position at all) | error 2, `Syntax error` |
| `PUT SPRITE 0,(10,10),` (comma, nothing after) | error 24, `Missing operand` |
| `ON SPRITE GOSUB 777` with no line 777 | error 8, `Undefined line number` |

The number of `SPRITE$(n)` is checked before the closing bracket is looked for, so `SPRITE$(300` without it is
error 5 and not error 2 ([program](../../probes/basic/answers/bracket.bas)).

## Example

```
10 SCREEN 2
20 SPRITE$(0)=STRING$(8,255)
30 A=ASC(SPRITE$(0)):L=LEN(SPRITE$(0))
40 PUT SPRITE 0,(100,50),13,0
50 Y=VPEEK(6912):C=VPEEK(6915)
60 ON SPRITE GOSUB 140
70 PUT SPRITE 1,(104,50),15,0
80 SPRITE ON:T=TIME
90 IF H=0 AND TIME-T<60 THEN 90
100 SPRITE OFF
110 SCREEN 0
120 PRINT A;L;Y;C;H
130 END
140 H=1:RETURN
RUN
 255  8  50  13  1
```

Sprite 0 is a solid 8×8 block; its position and colour are read back from
the sprite attribute table at 6912 (`&H1B00`, as `BASE(13)` reports for
SCREEN 2). Sprite 1 overlaps it, so the handler at line 140 runs.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_sprite.out)).

## Differences from the reference

None known on MSX1. On MSX2 the original machines lose what `PUT SPRITE` leaves out for planes 29 to 31: it becomes bytes of the text typed
last, which are in the keyboard buffer (`PUT SPRITE 31,(10,20)` changes the pattern as well). That is so until the program has given the plane its
colour and pattern once after `SCREEN`. zerobas keeps what the plane had.

## On MSX2 and up

From `SCREEN 4` on a sprite has a colour for each of its 16 lines:

- `PUT SPRITE` writes its colour, 0 to 127, to all 16 lines; `COLOR SPRITE` and `COLOR SPRITE$` ([COLOR](COLOR.md)) set them too.
- **`PUT SPRITE` moves the planes behind it too, when they are combined with it.** A plane with 64 in one of its 16 line colours belongs to the plane before it.
  After any `PUT SPRITE n`, also one that gives only a colour, plane n+1 goes to the same place when it has such a line, then n+2, up to the first plane without
  one ([measured](../../probes/basic/answers/spritegroup.msx2.bas)). Their own colours and patterns stay. zerobas stops after plane 31; the originals go one entry past the table.
- A negative x sets the shift to the left (bit 7) in all 16 lines and keeps the rest of the colour; another x clears it.
- The colours change as soon as the position and the colour are known, the position and the pattern last. An error in the
  pattern leaves the new colour there and the sprite in its old place.
- **A pattern without a position goes wrong**: `PUT SPRITE 0,,,3` puts the 3 in the sprite's y, not in its pattern. Give the position again.
- `SPRITE$` works in the active page (`SET PAGE`).

Measured on the NMS 8250, the FS-A1WSX and the FS-A1GT; zerobas gives the same answers
([results](../../evidence/sprstmt2_probe.out)).
`PUT SPRITE` runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).
The rest of this page is about the MSX1.

## Related concepts

- [Interrupts and traps](../concepts/interrupts-and-traps.md) — what runs between statements
- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## In zerobas

All in [basic/graphics.asm](../../basic/graphics.asm). Everything in video memory goes through the BIOS:

- `ex_sprite` handles `SPRITE$(n)=` and `SPRITE ON/OFF/STOP`, `ev_f_sprite` reads `SPRITE$(n)`: `CALPAT` for the place, then
  `FILVRM` and `LDIRVM`, or `LDIRMV`.
- `ex_put_sprite` is `PUT SPRITE`: `CALATR` for the place of the four bytes, `RDVRM` and `WRTVRM` for each part as it is read, and
  `GSPSIZ` before the pattern.
- `ON SPRITE GOSUB` is read by `ex_on` in [basic/program.asm](../../basic/program.asm); the once-per-frame collision check is
  the BIOS interrupt's ([interrupts-and-traps.md](../concepts/interrupts-and-traps.md)).

The tests are `make spritereg-acceptance prstrfn-acceptance graphics-acceptance sprite-trap-acceptance kwsweep statesweep-acceptance argspace-acceptance`.

## Not measured

- What the sprites look like on the screen, and the four in a row that the VDP can show: that is the VDP's.
- The MSX2 and up: the section on them above has other sources.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/sprite_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/sprite_rules.py --write` -->

**13 rules; 13 hold on the reference. Of the 2870 recorded outputs (the error, V, V$, the last point with the colour and the trap's state, and the changed bytes of the two sprite tables): 2870 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The shape

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-SPRITE-SET** SPRITE$(n)=x$ puts x$ in pattern n: 8 bytes, or 32 when SCREEN's size is 2 or 3. A shorter string is filled up with zeros, a longer one is cut. | 19 | ✓ | ✓ |
| **R-SPRITE-GET** SPRITE$(n) always gives all 8 or 32 bytes, in every screen mode, SCREEN 0 too. | 14 | ✓ | ✓ |
| **R-SPRITE-BEYOND** With 32 bytes the table holds 64 patterns. n goes on to 255 there: the bytes go to, and come from, the address that follows, and behind &H3FFF at 0 again, where SCREEN 2 has its own shapes. | 6 | ✓ | ✓ |
| **R-SPRITE-SIZE** The size stays when SCREEN leaves it out, and the shapes too; SCREEN with a size clears them. Both put each plane's y at 209, give plane n pattern n (4n with 32 bytes) and COLOR's colour, and leave its x. | 12 | ✓ | ✓ |

#### 2. The place

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-SPRITE-PLACE** PUT SPRITE n,(x,y) puts y and x, modulo 256, in the plane's four bytes. A negative x is stored as x+32, with bit 7 of the colour byte set; another x clears that bit. STEP counts from the last point. The place becomes the last point. | 31 | ✓ | ✓ |
| **R-SPRITE-LEFT** What is left out stays. A comma with nothing behind it is error 24, after what stands before it is done; one behind the pattern is error 2. | 12 | ✓ | ✓ |
| **R-SPRITE-PATTERN** The pattern is 0 to 255, or 0 to 63 with 32 bytes: then four times the number is stored. | 7 | ✓ | ✓ |
| **R-SPRITE-MODE** PUT SPRITE and SPRITE$(n)= are error 5 in SCREEN 0, before anything behind them is read. | 10 | ✓ | ✓ |

#### 3. The trap

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-SPRITE-STATE** SPRITE ON makes the trap's state in TRPTBL 1, OFF makes it 0, STOP adds 2. A collision adds 4 when it is ON, STOP behind ON included. ON leaves the 4 there. | 14 | ✓ | ✓ |
| **R-SPRITE-EVENT** The handler of ON SPRITE GOSUB runs when the state is 5: every frame while the sprites touch, but not until the handler's RETURN, and later for a collision that came under STOP or before the trap had a line. After SPRITE ON one more statement runs first. | 15 | ✓ | ✓ |

#### 4. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-SPRITE-NUMBER** Numbers are cut to whole numbers. The plane is 0 to 31, the colour 0 to 15, SPRITE$'s n 0 to 255: others are error 5. x and y take all of -32768 to 32767. Past that every number is error 6. The wrong type is error 13. | 91 | ✓ | ✓ |
| **R-SPRITE-FORM** Wrong forms are error 2; nothing behind PUT SPRITE or behind SPRITE$(n)= is error 24; a line that does not exist is error 8. What stands behind the end gives its error after the work is done. | 45 | ✓ | ✓ |
| **R-SPRITE-ORDER** Each number is checked before the next is read, and each part is stored before the next is read. | 11 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kspr.py`](../../probes/basic/spec/kspr.py) runs all cases in BASIC programs with `ON ERROR`. Each one starts in `SCREEN 2,0`, or with the `SCREEN` that stands in front of it, with 0 as the x of the planes 0, 1, 3 and 31, the last point at 100,50, no handler, the trap off, `A$` = `AB` and `A%` = 3. `GOSUB55` makes two sprites touch, `GOSUB50` waits nine ticks of `TIME`, and line 40 is a handler that counts in H. Afterwards it prints the error, V, V$, the last point, the state of the trap and every byte of the two sprite tables that is not as before the case.
[Its results](../../evidence/KSS_run1.out) are compared with what the model in [`kspr_model.py`](../../probes/basic/spec/kspr_model.py) says must come out.
The cases, `[KSS SPRITE 0]` and on:

- 0: `SPRITE$(0)="ABCDEFGH"`, 1: `SPRITE$(1)="ABCDEFGH"`, 2: `SPRITE$(255)="ABCDEFGH"`, 3: `SPRITE$(1.9)="ABCDEFGH"`, 4: `SPRITE$(0)="AB"`, 5: `SPRITE$(0)="ABCDEFGHIJ"`, 6: `SPRITE$(0)="ABCDEFGH":SPRITE$(0)="AB"`, 7: `SPRITE$(0)="ABCDEFGH":SPRITE$(0)=""`, 8: `SPRITE$(0)=A$`, 9: `SPRITE$(0)=A$+"XYZ"`, 10: `SPRITE$(0)=STRING$(8,255)`, 11: `SCREEN2,1:SPRITE$(1)="ABCDEFGH"`, 12: `SCREEN2,2:SPRITE$(0)="ABCDEFGH"`, 13: `SCREEN2,2:SPRITE$(1)="ABCDEFGH"+"ABCDEFGH"+"ABCDEFGH"+"ABCDEFGH"+"ABCDEFGH"`, 14: `SCREEN2,3:SPRITE$(63)="ABCDEFGH"`, 15: `SCREEN1:SPRITE$(1)="ABCDEFGH"`, 16: `SCREEN3:SPRITE$(1)="ABCDEFGH"`, 17: `SCREEN1,2:SPRITE$(1)="ABCDEFGH"`, 18: `SPRITE$(0)="ABCDEFGH":SPRITE$(3)=SPRITE$(0)`
- 19: `SPRITE$(1)="ABCDEFGH":V$=SPRITE$(1)`, 20: `V$=SPRITE$(9)`, 21: `SPRITE$(1)="AB":V$=SPRITE$(1)`, 22: `SCREEN2,2:V$=SPRITE$(9)`, 23: `SCREEN2,2:SPRITE$(1)="AB":V$=SPRITE$(1)`, 24: `SCREEN2,2:SPRITE$(65)="AB":V$=SPRITE$(1)`, 25: `SPRITE$(1)="AB":V=LEN(SPRITE$(1))`, 26: `SPRITE$(1)="AB":V$=MID$(SPRITE$(1),2,3)`, 27: `SPRITE$(1)="AB":V$=SPRITE$(1)+"X"`, 28: `SCREEN0:V=LEN(SPRITE$(1))`, 29: `SCREEN0,2:V=LEN(SPRITE$(1))`, 30: `SPRITE$(1)="AB":V$=SPRITE$ (1)`, 31: `SPRITE$(1)="AB":V=2+(SPRITE$(1)>"AB")`, 32: `SPRITE$(1)="AB":V=VAL(SPRITE$(1))`
- 33: `SCREEN2,2:SPRITE$(63)="ABCDEFGH":V=VPEEK(&H3FE1)`, 34: `SCREEN2,2:SPRITE$(64)="ABCDEFGH"`, 35: `SCREEN2,2:SPRITE$(64)="ABCDEFGH":V=VPEEK(1)`, 36: `SCREEN2,2:SPRITE$(255)="ABCDEFGH":V=VPEEK(&H17E2)`, 37: `SCREEN2,2:SPRITE$(65)="ABCDEFGH":V$=SPRITE$(65)`, 38: `SCREEN2,3:SPRITE$(66)="ABCDEFGH":V=VPEEK(&H43)`
- 39: `SCREEN2,2:SCREEN2:V=LEN(SPRITE$(1))`, 40: `SCREEN2,2:SPRITE$(1)="AB":SCREEN2:V$=SPRITE$(1)`, 41: `SCREEN2,1:V=LEN(SPRITE$(1))`, 42: `SCREEN2,3:V=LEN(SPRITE$(1))`, 43: `SCREEN1,2:SCREEN3:V=LEN(SPRITE$(1))`, 44: `SCREEN2,2:SCREEN0:SCREEN2:V=LEN(SPRITE$(1))`, 45: `PUTSPRITE0,(10,20),5,3:SCREEN2`, 46: `PUTSPRITE0,(-10,20),5,3:SCREEN2,0`, 47: `COLOR3:SCREEN2:COLOR15`, 48: `SPRITE$(0)="ABCDEFGH":SCREEN2`, 49: `SPRITE$(0)="ABCDEFGH":SCREEN2,0`, 50: `SCREEN2,2`
- 51: `PUTSPRITE0,(10,20),5,3`, 52: `PUTSPRITE31,(10,20),5,3`, 53: `PUTSPRITE0,(10,20)`, 54: `PUTSPRITE0,(0,0),5,3`, 55: `PUTSPRITE0,(0,1),5,3`, 56: `PUTSPRITE0,(255,191),5,3`, 57: `PUTSPRITE0,(256,20),5,3`, 58: `PUTSPRITE0,(300,300),5,3`, 59: `PUTSPRITE0,(-1,20),5,3`, 60: `PUTSPRITE0,(-32,20),5,3`, 61: `PUTSPRITE0,(-33,20),5,3`, 62: `PUTSPRITE0,(-300,20),5,3`, 63: `PUTSPRITE0,(10,-5),5,3`, 64: `PUTSPRITE0,(10,-300),5,3`, 65: `PUTSPRITE0,(10,208),5,3`, 66: `PUTSPRITE0,(10,209),5,3`, 67: `PUTSPRITE0,(32767,-32768),5,3`, 68: `PUTSPRITE0,(-5,20),5,3:PUTSPRITE0,(5,20),5,3`, 69: `PUTSPRITE0,(-5,20),5,3:PUTSPRITE0,,6`, 70: `PUTSPRITE0,(-5,20),5,3:PUTSPRITE0,(5,20)`, 71: `PUTSPRITE0,(5,20),5,3:PUTSPRITE0,(-5,20)`, 72: `PUTSPRITE0,(-5,20),16`, 73: `PUTSPRITE0,(-5,20),`, 74: `PUTSPRITE0,(-5,20),5,3:PUTSPRITE0,(5,20),16`, 75: `PUTSPRITE0,@(10,20),5,3`, 76: `PUTSPRITE0,STEP(3,4),5,3`, 77: `PUTSPRITE0,(10,20):PUTSPRITE1,STEP(3,4)`, 78: `PUTSPRITE0,(10,20),5:LINE-(12,20)`, 79: `PUTSPRITE 0 , ( 10 , 20 ) , 5 , 3`, 80: `PUTSPRITE0,(10.9,20.9),5.9,3.9`, 81: `PUTSPRITE(0),(10,20),(5),(3)`
- 82: `PUTSPRITE0,(10,20),5,3:PUTSPRITE0,(30,40)`, 83: `PUTSPRITE0,(10,20),5,3:PUTSPRITE0,,6`, 84: `PUTSPRITE0,(10,20),5,3:PUTSPRITE0,,,9`, 85: `PUTSPRITE0,(10,20),5,3:PUTSPRITE0,,6,9`, 86: `PUTSPRITE0,(10,20),5,3:PUTSPRITE0,(30,40),,9`, 87: `PUTSPRITE0,,,`, 88: `PUTSPRITE0,(10,20),`, 89: `PUTSPRITE0,(10,20),,`, 90: `PUTSPRITE0,(10,20),5,`, 91: `PUTSPRITE0,`, 92: `PUTSPRITE0`, 93: `PUTSPRITE0,,`
- 94: `PUTSPRITE0,(10,20),5,255`, 95: `PUTSPRITE0,(10,20),5,256`, 96: `SCREEN2,2:PUTSPRITE0,(10,20),5,3`, 97: `SCREEN2,2:PUTSPRITE0,(10,20),5,63`, 98: `SCREEN2,2:PUTSPRITE0,(10,20),5,64`, 99: `SCREEN2,3:PUTSPRITE0,(10,20),5,1`, 100: `SCREEN2,1:PUTSPRITE0,(10,20),5,64`
- 101: `SCREEN1:PUTSPRITE0,(10,20),5,3`, 102: `SCREEN3:PUTSPRITE0,(10,20),5,3`, 103: `SCREEN0:PUTSPRITE0,(10,20),5,3`, 104: `SCREEN0:PUTSPRITE99,(10,20),5,3`, 105: `SCREEN0:PUTSPRITE`, 106: `SCREEN0:SPRITE$(0)="ABCDEFGH"`, 107: `SCREEN0:SPRITE$(300)="ABCDEFGH"`, 108: `SCREEN0:SPRITE$(0)=5`, 109: `SCREEN0:SPRITEON`, 110: `SCREEN0:SPRITE$`
- 111: `SPRITEON`, 112: `SPRITEOFF`, 113: `SPRITESTOP`, 114: `SPRITEON:SPRITEOFF`, 115: `SPRITEON:SPRITESTOP`, 116: `SPRITESTOP:SPRITEON`, 117: `SPRITESTOP:SPRITEOFF`, 118: `SPRITEON:SPRITEON`, 119: `SPRITE ON`, 120: `GOSUB55:SPRITEON:GOSUB50`, 121: `GOSUB55:SPRITESTOP:GOSUB50`, 122: `GOSUB55:GOSUB50`, 123: `GOSUB55:SPRITEON:SPRITESTOP:GOSUB50`, 124: `SPRITEON:GOSUB50`
- 125: `ONSPRITEGOSUB40:SPRITEON:GOSUB55:GOSUB50:V=2+(H>4)`, 126: `ONSPRITEGOSUB40:GOSUB55:GOSUB50:V=H`, 127: `ONSPRITEGOSUB40:SPRITEON:GOSUB50:V=H`, 128: `SPRITEON:GOSUB55:GOSUB50:V=H`, 129: `ONSPRITEGOSUB40:SPRITESTOP:GOSUB55:GOSUB50:V=H`, 130: `ONSPRITEGOSUB40:SPRITEON:SPRITESTOP:GOSUB55:GOSUB50:V=H`, 131: `ONSPRITEGOSUB40:SPRITEON:SPRITESTOP:GOSUB55:GOSUB50:SPRITEON:SPRITEOFF:V=H`, 132: `ONSPRITEGOSUB40:SPRITESTOP:GOSUB55:GOSUB50:SPRITEON:SPRITEOFF:V=H`, 133: `ONSPRITEGOSUB40:SPRITEON:GOSUB55:SPRITEOFF:H=0:GOSUB50:V=H`, 134: `ONSPRITEGOSUB40:ONSPRITEGOSUB:SPRITEON:GOSUB55:GOSUB50:V=H`, 135: `ONSPRITEGOSUB40:SPRITEON:SPRITESTOP:GOSUB55:GOSUB50:PUTSPRITE1,(99,99):GOSUB50:SPRITEON:GOSUB50:V=H`, 136: `ONSPRITEGOSUB40:SPRITEON:SPRITESTOP:GOSUB55:GOSUB50:PUTSPRITE1,(99,99):GOSUB50:SPRITEON:V=H`, 137: `ONSPRITEGOSUB40:SPRITESTOP:GOSUB55:GOSUB50:PUTSPRITE1,(99,99):GOSUB50:SPRITEON:GOSUB50:V=H`, 138: `SPRITEON:GOSUB55:GOSUB50:PUTSPRITE1,(99,99):GOSUB50:ONSPRITEGOSUB40:GOSUB50:V=H`, 139: `SPRITEON:GOSUB55:GOSUB50:PUTSPRITE1,(99,99):GOSUB50:ONSPRITEGOSUB40:SPRITEON:GOSUB50:V=H`
- 140: `SPRITE$(255.9)="ABCDEFGH"`, 141: `SPRITE$(32767)="ABCDEFGH"`, 142: `SPRITE$(32768)="ABCDEFGH"`, 143: `SPRITE$(-32768)="ABCDEFGH"`, 144: `SPRITE$(-32769)="ABCDEFGH"`, 145: `SPRITE$(-1)="ABCDEFGH"`, 146: `SPRITE$(-.9)="ABCDEFGH"`, 147: `SPRITE$(255)="ABCDEFGH"`, 148: `SPRITE$(256)="ABCDEFGH"`, 149: `SPRITE$("A")="ABCDEFGH"`, 150: `SPRITE$(A$)="ABCDEFGH"`, 151: `SPRITE$(1/0)="ABCDEFGH"`, 152: `SPRITE$(A%)="ABCDEFGH"`, 153: `V$=SPRITE$(32767)`, 154: `V$=SPRITE$(32768)`, 155: `V$=SPRITE$(-32768)`, 156: `V$=SPRITE$(-32769)`, 157: `V$=SPRITE$(-1)`, 158: `V$=SPRITE$(-.9)`, 159: `V$=SPRITE$(255)`, 160: `V$=SPRITE$(256)`, 161: `V$=SPRITE$("A")`, 162: `V$=SPRITE$(A$)`, 163: `V$=SPRITE$(1/0)`, 164: `V$=SPRITE$(A%)`, 165: `PUTSPRITE31.9,(9,9),5,3`, 166: `PUTSPRITE32,(9,9),5,3`, 167: `PUTSPRITE32767,(9,9),5,3`, 168: `PUTSPRITE32768,(9,9),5,3`, 169: `PUTSPRITE-32768,(9,9),5,3`, 170: `PUTSPRITE-32769,(9,9),5,3`, 171: `PUTSPRITE-1,(9,9),5,3`, 172: `PUTSPRITE-.9,(9,9),5,3`, 173: `PUTSPRITE255,(9,9),5,3`, 174: `PUTSPRITE256,(9,9),5,3`, 175: `PUTSPRITE"A",(9,9),5,3`, 176: `PUTSPRITEA$,(9,9),5,3`, 177: `PUTSPRITE1/0,(9,9),5,3`, 178: `PUTSPRITEA%,(9,9),5,3`, 179: `PUTSPRITE0,(32767,9),5,3`, 180: `PUTSPRITE0,(32768,9),5,3`, 181: `PUTSPRITE0,(-32768,9),5,3`, 182: `PUTSPRITE0,(-32769,9),5,3`, 183: `PUTSPRITE0,(-1,9),5,3`, 184: `PUTSPRITE0,(-.9,9),5,3`, 185: `PUTSPRITE0,("A",9),5,3`, 186: `PUTSPRITE0,(A$,9),5,3`, 187: `PUTSPRITE0,(1/0,9),5,3`, 188: `PUTSPRITE0,(A%,9),5,3`, 189: `PUTSPRITE0,(9,32767),5,3`, 190: `PUTSPRITE0,(9,32768),5,3`, 191: `PUTSPRITE0,(9,-32768),5,3`, 192: `PUTSPRITE0,(9,-32769),5,3`, 193: `PUTSPRITE0,(9,-1),5,3`, 194: `PUTSPRITE0,(9,-.9),5,3`, 195: `PUTSPRITE0,(9,"A"),5,3`, 196: `PUTSPRITE0,(9,A$),5,3`, 197: `PUTSPRITE0,(9,1/0),5,3`, 198: `PUTSPRITE0,(9,A%),5,3`, 199: `PUTSPRITE0,(9,9),0,3`, 200: `PUTSPRITE0,(9,9),15,3`, 201: `PUTSPRITE0,(9,9),15.9,3`, 202: `PUTSPRITE0,(9,9),16,3`, 203: `PUTSPRITE0,(9,9),32767,3`, 204: `PUTSPRITE0,(9,9),32768,3`, 205: `PUTSPRITE0,(9,9),-32768,3`, 206: `PUTSPRITE0,(9,9),-32769,3`, 207: `PUTSPRITE0,(9,9),-1,3`, 208: `PUTSPRITE0,(9,9),-.9,3`, 209: `PUTSPRITE0,(9,9),255,3`, 210: `PUTSPRITE0,(9,9),256,3`, 211: `PUTSPRITE0,(9,9),"A",3`, 212: `PUTSPRITE0,(9,9),A$,3`, 213: `PUTSPRITE0,(9,9),1/0,3`, 214: `PUTSPRITE0,(9,9),A%,3`, 215: `PUTSPRITE0,(9,9),5,32767`, 216: `PUTSPRITE0,(9,9),5,32768`, 217: `PUTSPRITE0,(9,9),5,-32768`, 218: `PUTSPRITE0,(9,9),5,-32769`, 219: `PUTSPRITE0,(9,9),5,-1`, 220: `PUTSPRITE0,(9,9),5,-.9`, 221: `PUTSPRITE0,(9,9),5,255`, 222: `PUTSPRITE0,(9,9),5,256`, 223: `PUTSPRITE0,(9,9),5,"A"`, 224: `PUTSPRITE0,(9,9),5,A$`, 225: `PUTSPRITE0,(9,9),5,1/0`, 226: `PUTSPRITE0,(9,9),5,A%`, 227: `SPRITE$(0)=5`, 228: `SPRITE$(0)=A%`, 229: `V=SPRITE$(0)`, 230: `SPRITE$(0)=1/0`
- 231: `SPRITE`, 232: `SPRITE$`, 233: `SPRITE$=A$`, 234: `SPRITE$(0)`, 235: `SPRITE$(0)=`, 236: `SPRITE$0=A$`, 237: `SPRITE$()=A$`, 238: `SPRITE$(0,0)=A$`, 239: `SPRITE$(0=A$`, 240: `SPRITE$(0)=A$,`, 241: `SPRITE$(0)=A$X`, 242: `SPRITE$(0)A$`, 243: `SPRITE(0)=A$`, 244: `SPRITEX`, 245: `SPRITE1`, 246: `SPRITEON1`, 247: `SPRITEOFF,`, 248: `SPRITEONOFF`, 249: `V$=SPRITE$`, 250: `V$=SPRITE$()`, 251: `V$=SPRITE$(0`, 252: `V$=SPRITE`, 253: `V$=SPRITE$ 0`, 254: `LETSPRITE$(0)=A$`, 255: `PUTSPRITE`, 256: `PUTSPRITE,(9,9)`, 257: `PUTSPRITE(9,9)`, 258: `PUTSPRITE0(9,9)`, 259: `PUTSPRITE0,9,9`, 260: `PUTSPRITE0,(9)`, 261: `PUTSPRITE0,(9,9`, 262: `PUTSPRITE0,(9,9)5`, 263: `PUTSPRITE0,(9,9),5 3`, 264: `PUTSPRITE0,(9,9),5,3,`, 265: `PUTSPRITE0,(9,9),5,3,1`, 266: `PUTSPRITE0,(9,9),5,3X`, 267: `PUTSPRITE0,(9,9)X`, 268: `PUTSPRITE$0,(9,9)`, 269: `PUTSPRITE0,STEP9,9`, 270: `PUTSPRITE0,(,9)`, 271: `PUTSPRITE0,(9,)`, 272: `ONSPRITEGOSUB777`, 273: `ONSPRITEGOSUB40,50`, 274: `ONSPRITEGOTO40`, 275: `ONSPRITE`
- 276: `PUTSPRITE32,1/0`, 277: `PUTSPRITE32`, 278: `PUTSPRITE0,(99999,1/0)`, 279: `PUTSPRITE0,(9,9),16,1/0`, 280: `PUTSPRITE0,(9,9),1/0,256`, 281: `PUTSPRITE0,(9,9),5,1/0`, 282: `PUTSPRITE0,(9,9),16`, 283: `PUTSPRITE0,(9,9),16,3`, 284: `SPRITE$(256)=1/0`, 285: `SPRITE$(256)`, 286: `SPRITE$(1/0)=5`
