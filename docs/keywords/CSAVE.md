<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no run='CSAVE "HI"' verify=no reason="needs a cassette" -->

# `CSAVE` — save the program to cassette

> **Compared with the real machines:** no difference known.

## Summary

`CSAVE "name"` writes the program in memory to the cassette in its tokenised (compact, internal) form, under a name, so
that [`CLOAD`](CLOAD.md) can find it again. The tape is the same to the byte as an original machine's, and each loads the other's. The reference is the Philips VG-8020.

## Syntax

```
CSAVE <name>[,<speed>]
```

The name is a string expression and is required. The optional speed is 1 or
2 and chooses the recording speed.

## Details

- **The tape gets two blocks.** A header — ten bytes `&HD3`, which mark a
  tokenised BASIC program, and the name in a six-character field padded with
  blanks — then the program itself, its end marker, and seven zero bytes.
- **`CSAVE` is the tokenised save; `SAVE "CAS:name"` is the ASCII one.** On an
  MSX1 a `SAVE` to cassette always writes the program as text (file type
  `&HEA`), with or without `,A` — see [`SAVE`](SAVE.md). `CLOAD` reads only
  what `CSAVE` writes, and `LOAD "CAS:"` only what `SAVE "CAS:"` writes.
- **Nothing appears on the screen** while saving: there is no `Found:`-style
  message.
- **A program goes on after it**: the statement behind `CSAVE`, on the same line or
  the next, runs, and so does a `RETURN`. (`SAVE "CAS:name"` ends the program.)
- **The name is not optional.** `CSAVE` and `CSAVE:` are `Missing operand`;
  `CSAVE,2` is `Syntax error`.
- **An unterminated name is accepted**, as for any string: `CSAVE"P` saves under `P`.
- **Ctrl-STOP** while the data is written is `Device I/O error` (19).

### Errors

| situation | error |
|---|---|
| a number instead of a name (`CSAVE 5`) | 13 `Type mismatch` |
| no name (`CSAVE`, `CSAVE:`) | 24 `Missing operand` |
| a speed but no name (`CSAVE,2`) | 2 `Syntax error` |
| a speed other than 1 or 2 (`CSAVE "X",3`) | 5 `Illegal function call` |
| anything after the speed (`CSAVE "X",1,2`) | 2 `Syntax error` |

## Example

With a blank tape in the recorder:

```
10 PRINT "HELLO"
CSAVE "HI"
```

The screen shows nothing but the next prompt; rewound, the tape can be read
back with `CLOAD "HI"`. This example
needs a cassette, so it is not run by the example checker; `make kwsweep`
covers `CSAVE` by recording onto a blank tape on the VG-8020 and on zerobas
and comparing the decoded recordings byte for byte.

## Differences from the reference

**Ctrl-STOP held after it broke the save.** The VG-8020 runs the `ON ERROR`
handler at once and breaks it if the key is still down about 0.7 s later;
zerobas waits for the key to come up and then runs the handler, so a key held
that long does not break it here. A short press gives the same screen on both.

## On a turbo R

A turbo R has no cassette port: `CSAVE` is a `Syntax error` there, on the FS-A1GT and on zerobas
([the turbo R's own statements](../concepts/turbor-statements.md)).

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them

## In zerobas

`ex_csave` in [basic/csave.asm](../../basic/csave.asm). The name and the speed are read in [basic/tapename.asm](../../basic/tapename.asm), the header is written by `cas_head` in
[basic/tapehead.asm](../../basic/tapehead.asm). The tape signal is the BIOS's ([cbios/src/tape.asm](../../cbios/src/tape.asm)).

The tests are `make kwsweep cassave-acceptance tapetail-acceptance caswbrk-acceptance castail-acceptance kwram`.
