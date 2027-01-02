<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The BIOS calls of the turbo R

The turbo R has the calls of [the MSX1](../bios/index.md) and [the MSX2 and MSX2+](../msx2/index.md), and four of its own:

| address | call | |
|---|---|---|
| `$0180` | [CHGCPU](main/CHGCPU.md) | switches between the Z80 and the R800 |
| `$0183` | [GETCPU](main/GETCPU.md) | which processor is it? |
| `$0186` | [PCMPLY](main/PCMPLY.md) | plays samples |
| `$0189` | [PCMREC](main/PCMREC.md) | records samples |

A program sees that it runs on a turbo R from the byte `$002D` in the main ROM, which is 3 there.

## What else is different

- **The cassette is gone.** The calls are still there, but return at once with the carry set. [STMOTR](../bios/STMOTR.md) does nothing and keeps the flags.
- **No paddles, touch pad or light pen.** [GTPDL](../bios/GTPDL.md) always gives 0, and so do the functions 0 to 11 of [GTPAD](../bios/GTPAD.md). Mouse and track ball work.
- **The reset register** has its bit the other way round ([RDRES](../msx2/main/RDRES.md)). It has to be 1 before a jump to `$0000`, and it is 1 after start-up; [WRRES](../msx2/main/WRRES.md) with A = `$80` sets it.
- **There are two processors.** Cartridges are started on the Z80, and BASIC normally runs on the R800. [CHGCPU](main/CHGCPU.md) has the exceptions; a program can meet either.

The other calls give the results of an MSX2+; they were called on the Z80. The full comparison is on [its own page](remeasured.md).

## MIDI

The FS-A1GT has MIDI built in; the FS-A1ST doesn't. There are no BIOS calls for it, but the interrupt routine has two hooks, called before `H.KEYI`:

| hook | called when | A |
|---|---|---|
| `H.MDIN` (`$FF75`) | a byte has come in | 2 |
| `H.MDTM` (`$FF93`) | the MIDI timer has gone off | `$80` |

The handler of `H.MDIN` has to read the byte, at port `$E8`, and that of `H.MDTM` has to write to port `$EA`, any value. Without that the interrupt comes again at once.
When both have something to say, `H.MDIN` comes first, and then `H.MDTM`. `H.KEYI` follows each time. A handler may change all registers: they have been saved.

Bit 0 of the byte `$002E` in the main ROM says whether MIDI is built in.

## C-BIOS

C-BIOS has the four calls and the MIDI hooks. What differs is on the pages of the calls.

## How it was measured

On the Panasonic FS-A1GT and FS-A1ST in openMSX, by [biosl_run.py](../../probes/bios/biosl_run.py) with `--row turbor`. It starts both models with the same cartridge. In its output "ref" is the FS-A1GT and "ours" the FS-A1ST; it also
reports which processor is active. The MIDI hooks were measured with [xmidi.asm](../../probes/bios/xmidi.asm) ([AE_xmidi.out](../../evidence/AE_xmidi.out)) and by [turbor_calls_probe.py](../../probes/bios/turbor_calls_probe.py). C-BIOS is tested by `make msxtr-acceptance`.

The names and addresses are from the MSX Assembly Page (`map.grauw.nl/resources/msxbios.php`), and the description of MIDI from the MSX Datapack, volume 3 (`map.grauw.nl/resources/midi/msx-midi.php`). ASCII's turbo R Technical Handbook was
not read. Two cells in the work area were found by measuring: `$FCB1` holds what CHGCPU last wrote to port `$A7`, and `$FFFD` its stack pointer.
