<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.PARD ($FEB2) — parse a device name

Lets the disk ROM take a file name that starts with a drive, such as `A:`.

**Called by:** MS-BASIC, at the start of every statement that names a file (OPEN, LOAD, SAVE, BSAVE, BLOAD, FILES, KILL, NAME, ...).

## In / Out

| | In | Out |
|---|---|---|
| HL | the file name text | past the drive prefix, if it took one |
| A | the name's length | — |

**Returns:** plain (0 bytes dropped).

## Behaviour

A name without a drive prefix: a plain return, and BASIC goes on to H.NODE. A name with one (`A:`): the
handler moves HL past it, and BASIC does not call H.NODE; [H.NULO](H.NULO.md) gets the drive as its device, 1 for `A:` and 2 for `B:`. Any single character before `:` other than A or B is "Bad drive name".

For **BSAVE and BLOAD** only, the NMS 1200's handler also changes one word on BASIC's stack, so that BASIC's
name parse returns into the disk ROM, which then reads the statement's arguments itself and moves the bytes
(BASIC's own BSAVE and BLOAD know only the cassette).

## Errors

| Condition | Error |
|---|---|
| HL left on a prefixed name | Bad file name (56) |
| a drive letter other than A or B | Bad drive name (62) |

## Our implementation

`ms_pard` in [disk/kernel-errtext.asm](../../kernel-errtext.asm).

KILL, NAME, COPY and FILES take their names through BASIC's own routine at $6A0E, which calls this hook, [H.POSD](H.POSD.md) for a `*`
and [H.NODE](H.NODE.md). An extension that takes a device name in OPEN therefore gets it in these four as well.
BSAVE and BLOAD open and close their file through BASIC ($6AFA and $6B24, for BLOAD $6EF4), so [H.NULO](H.NULO.md),
[H.GETP](H.GETP.md) and [H.NTFL](H.NTFL.md) are called for them.

## Differences

None measured. BSAVE writes its header in one WRBLK and the RAM in a second, straight from the start address;
BSAVE ,S copies VRAM into the free RAM first, as BLOAD ,S reads through it. A 4 KB BSAVE takes 2.26 s (the
CF-3300 4.23 s), BSAVE ,S 1.79 s (4.00 s) ([the times](https://github.com/andete/zerobas/blob/59b41eec9dc1/evidence/AE_savespeed.out)); BLOAD is as fast as
the CF-3300's ([the times](https://github.com/andete/zerobas/blob/5379f3899cd6/evidence/AE_loadspeed.out)). A BSAVE that
fills the disk raises 66 (Disk full) and leaves the 7-byte header and $1A, on both
([the files left](https://github.com/andete/zerobas/blob/59b41eec9dc1/evidence/AE_diskfullstamp.out)).

## Evidence

[The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out) · [the stack word for BSAVE and BLOAD](https://github.com/andete/zerobas/blob/e2cc6c17eda4/scratchpad/AE_pardslot_ref.out) · [the drive errors](https://github.com/andete/zerobas/blob/0ac6b8b09d52/scratchpad/AE_namescout.out) · [BSAVE and BLOAD speeds, against the CF-3300](https://github.com/andete/zerobas/blob/a9f0e3e80b29/scratchpad/AE_chanspeed.out)


**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
