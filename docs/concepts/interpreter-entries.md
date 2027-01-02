<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# BASIC's helpers in the BIOS table

Four BIOS calls are not about the hardware. They are small helpers of the BASIC interpreter, published so that a cartridge with its own `CALL` statements can read
BASIC text and values as BASIC does. Each can be called with a one-byte `RST`.

| Call | `RST` | Does |
|---|---|---|
| [`SYNCHR`](../bios/SYNCHR.md) | `RST $08` | checks that the next character is the expected one, else `Syntax error` |
| [`CHRGTR`](../bios/CHRGTR.md) | `RST $10` | goes to the next character of the text |
| [`DCOMPR`](../bios/DCOMPR.md) | `RST $20` | compares HL with DE, without sign |
| [`GETYPR`](../bios/GETYPR.md) | `RST $28` | the type of the current value |

## Reading the text

HL points into a program line [as BASIC stores it](program-text.md), with keywords as tokens. `CHRGTR` goes to the next character, skipping blanks, and returns
it in A. Z is set at the end of a statement (0 or `:`), the carry on a digit.

A number in a program is a token from `$0B` to `$1F` and its value. The original ROMs read the whole number at once:

| Address | Name | Holds after a number |
|---|---|---|
| `$F666` | `CONTXT` | the address of the text behind it |
| `$F668` | `CONSAV` | the token |
| `$F669` | `CONTYP` | the type: 2 integer, 4 single, 8 double |
| `$F66A` | `CONLO` | the value |

HL is then `$46E6`, which is no text address. The next `CHRGTR` goes on behind the number, and the evaluator (`FRMEVL` at `$4C64`, `FRMQNT` at `$542F`, `GETBYT` at `$521C`) starts with that number's value
([measured](../../evidence/chrgtrnum_probe.out)).

zerobas does this at `$4666`, the address a disk ROM or a program in RAM calls through `CALBAS`. **At `$0010` it does not yet**: that call returns the token as an ordinary character.

`SYNCHR` compares the character at HL with the byte behind the call, and then goes on as `CHRGTR`. When they differ it does not return; BASIC stops with `Syntax error`.

## The current value

BASIC keeps the value it is working on in `DAC` (`$F7F6`) and its type in `VALTYP` (`$F663`): 2 integer, 3 string, 4 single, 8 double. `GETYPR` returns the type less 3 in A, and in the flags:
S for an integer, Z for a string, carry for a single, no carry for a double.

## What a cartridge's `CALL` statement is given

BASIC looks for the cartridge that knows the name and calls the routine in its header with:

| Register | Holds |
|---|---|
| HL | the text behind the name, blanks skipped |
| A and the flags | the character there, as from `CHRGTR` |
| DE | the address of the routine itself |
| BC | the slot: B = 0, C = the primary slot, for a cartridge in slot 1 or 2 |

At least one commercial cartridge needs BC. The VG-8020 and the NMS 8250 give the same values, and so does zerobas ([measured](../../evidence/callregs_probe.out)). BASIC calls the hook
`H.DIRD` (`$FF11`) before it runs a line typed at the prompt, with HL on the byte in front of the line.

## Calling them from a cartridge

On the VG-8020 these routines go on in `$4000`–`$7FFF`, the BASIC part of the ROM. While a cartridge is shown there, `GETYPR` gave a wrong answer on that machine and then hung. So
call them from RAM with the main ROM in that page. zerobas's `GETYPR` works either way.

## Differences from the reference

`CHRGTR`, and `SYNCHR` where it goes on as `CHRGTR`, with numbers in the text, as described above.

## Where this comes from

The addresses and names come from the published MSX2 Technical Handbook. What a call does with them was measured by calling it on the
original machines in openMSX and on zerobas; the original is the VG-8020. Each call's own page has the measurements.

See also [BASIC's fixed addresses](basic-entries.md), [the BIOS](bios.md), [adding to BASIC](extension-hooks.md), [numbers](numbers.md) and [errors](errors.md).
