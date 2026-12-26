<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Adding to BASIC through its hooks

← [Concept pages](README.md) · [Slots](slots.md) · [The BIOS](bios.md)

A hook is five bytes of RAM that BASIC or the BIOS calls at a fixed moment.
At the start each holds `RET`, so nothing happens. A cartridge or a program can
put a jump or an inter-slot call there and do something of its own.

This page has the hooks for words of BASIC that wait for an extension, and those
for the screen. `CALL` has a way of its own, through the header of a cartridge.

## Words that wait for an extension

| Word | Hook | Without an extension |
|---|---|---|
| [`CMD`](../keywords/CMD.md) | H.CMD, `$FE0D` | `Illegal function call` |
| [`IPL`](../keywords/IPL.md) | H.IPL, `$FE03` | `Illegal function call` |
| [`SET`](../keywords/SET.md) | H.SETS, `$FDF4` | MSX1: `Illegal function call`; from MSX2 on BASIC's own `SET` |
| `ATTR$` | H.ATTR, `$FE1C` | `Illegal function call` |

**A statement** (`CMD`, `IPL`, `SET`) gets `HL` on the first character behind the
word and that character in `A`, with the flags of `CHRGTR` (`Z`: the statement
ends there). To do the statement itself, the extension:

1. drops one word from the stack (`POP AF`);
2. reads what follows with BASIC's own routines, such as `GETBYT` (`$521C`) for a
   number from 0 to 255;
3. returns with `HL` at the end of the statement: the `:` or the 0 that ends the
   line. Anything else there is a `Syntax error`.

After a plain `RET`, with the stack as it was, BASIC goes on as without an
extension. On an MSX2 the hook comes before BASIC's own `SET`, so an extension can
add a form and leave the others alone.

**`ATTR$`** gets `HL` on the word itself. The extension drops one word from the
stack, puts its value in `DAC` (`$F7F6`) and the type in `VALTYP` (`$F663`), and
returns with `HL` behind what it read. An integer (type 2) goes in `DAC+2`; for a
string (type 3) `DAC+2` points to its descriptor. The value may be a number, in
spite of the `$`.

```
; CMD n prints the letter n: CMD 3 prints C
cmd:    POP  AF         ; this statement is ours
        CALL $521C      ; GETBYT: A = n
        PUSH HL
        ADD  A,64
        CALL $00A2      ; CHPUT
        POP  HL
        RET
```

A program can install it with `POKE`: `&HC3` and the address of `cmd` at `&HFE0D`.
Write the address first and the `&HC3` last.

## The screen

| Hook | Address | Called |
|---|---|---|
| H.DSPC | `$FDA9` | before the cursor is drawn |
| H.ERAC | `$FDAE` | before the cursor is taken away |
| H.DSPF | `$FDB3` | at the start of `DSPFNK`, the function key line on |
| H.ERAF | `$FDB8` | at the start of `ERAFNK`, the function key line off |
| H.INIP | `$FDC7` | before the font is copied to video memory |
| H.ISFL | `$FEDF` | for each character BASIC prints, behind H.OUTD; and at the start of `ISFLIO` |

From MSX2 on, H.INIP is called while the sub-ROM is in page 0, the others with the
main ROM there.

## Differences from the reference

The Philips VG-8020 and NMS 8250 and zerobas agree on the words, in 27 cases on
each of the four generations. zerobas does not call H.ISFL and H.OUTD for the
characters the line editor shows while you type; the references do.

## Evidence

[`hookadd_probe.out`](../../evidence/hookadd_probe.out) (an extension of our own on
the VG-8020, NMS 8250, HB-F700P and FS-A1GT) ·
[`hookset_probe.out`](../../evidence/hookset_probe.out) (which hooks 90 typed lines
call)
