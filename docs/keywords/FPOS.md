<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `FPOS` — the position in a cartridge's file

> **Status (2026-12-24):** every error ✓. The only value it can have comes from
> a cartridge.

## Summary

`FPOS(n)` asks the device behind open file channel `n` where it is. MSX-BASIC
has the word and the check of its argument, but no answer of its own: only a
cartridge that brings its own device (`OPEN "NAME:"`) can give one. For a disk
file it is always `Internal error`, on the Philips VG-8020 and the National
CF-3300 alike. [`LOC`](LOC.md) is the function that works on disk files.

## Syntax

```
FPOS(<channel number>)
```

## Details

- **A cartridge's file:** the cartridge is called with function 16 and what it
  leaves in `DAC`, with its type in `VALTYP`, is the value
  ([how a cartridge is called](../concepts/files-and-devices.md#devices)).
- **Any other file** first calls the hook `H.FPOS` (`&HFEA8`) with `HL` at the
  file's block; when nothing takes it, the answer is `Internal error`.

### Errors

| situation | error |
|---|---|
| a disk file, a channel that is not open, channel 0 | 51 `Internal error` |
| the screen, the printer, `GRP:` | 5 `Illegal function call` |
| a channel above `MAXFILES` | 52 `Bad file number` |
| below 0 or above 255 | 5 `Illegal function call` |
| a string | 13 `Type mismatch` |

## Differences from the reference

None is known.

## What we found, and how

- **`FPOS` was not a word here** (fixed 2026-12-24, D-FPOS): `PRINT FPOS(1)`
  printed the variable `F` and then `POS(1)`. Found while measuring how BASIC
  calls a cartridge's device
  ([`devcart_probe.out`](../../evidence/devcart_probe.out)).

## Where it lives

`ev_ff_fpos` in [`extdev.asm`](../../basic/extdev.asm).

## Related concepts

- [Files and devices](../concepts/files-and-devices.md)

## Tests that cover it

- `make devcart-acceptance` — the cartridge, the errors and the listing, against
  the VG-8020 and the CF-3300.
