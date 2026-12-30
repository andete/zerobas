<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# SFIRST ($11) — find the first matching file

Searches the directory for the first entry whose name matches the FCB's, and copies it to the DTA.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $11.

## In / Out

| | In | Out |
|---|---|---|
| C | $11 | — |
| DE | an [FCB](../overview/fcb.md) holding the name to look for; `?` matches any character | kept |
| A | — | 0 found · $FF none |
| the [DTA](../overview/fcb.md#the-dta) | — | the entry found (see below) |

**The DTA after a match:** byte 0 is the drive searched (1 = A:, 2 = B:): the FCB's, or the current drive
when the FCB's drive byte is 0 — so with B: current, an FCB naming A: gives 1. Bytes 1..11 the name and extension.
Byte 12 is 0, 13 the attribute, 14 is 0, 15 the number of 128-byte records (at most 128), and bytes 16..32 are bytes 15..31 of the
directory entry (time, date, first cluster, size).

The DTA may lie in page 1, but the bytes 0 and 12..15 don't reach the RAM there: byte 0 keeps what it was, and bytes 12..15 are
bytes 11..14 of the directory entry. For a DTA that begins below $4000 this goes for each of the five that falls in page 1
([measured on five machines](https://github.com/andete/zerobas/blob/f60b1db3395a/evidence/page1dta_probe.out)).

## Behaviour

SFIRST starts at the first directory entry; [SNEXT](SNEXT.md) carries on from the one after the last match.
Deleted entries never match. The FCB is left as it was.

```mermaid
sequenceDiagram
    participant P as program
    participant D as BDOS
    P->>D: SFIRST "????????.TXT"
    D-->>P: A = 0, DTA = TEST.TXT
    P->>D: SNEXT
    D-->>P: A = 0, DTA = SECOND.TXT
    P->>D: SNEXT
    D-->>P: A = $FF (no more)
```

A hidden, system or directory entry, or the volume label, is found only when the drive byte has bit 7 set; otherwise it is skipped ([the rule](../overview/fcb.md#hidden-system-and-directory-entries)).

## Errors

| Condition | A | Carry |
|---|---|---|
| no entry matches | $FF | set |

The DTA is left alone when nothing matches.

| Condition | What happens |
|---|---|
| drive B: on a one-drive machine | MSX-DOS prints a prompt to put in the disk for drive B:, waits for a key, then searches |
| the drive is empty | the disk-error handler is called with C = $02 (not ready), again after each Ignore |

## Our implementation

**Device names** (CON, AUX, NUL, LST, PRN) are answered without the disk: see [Device names in FCB calls](../overview/devices.md).

`sfirst_body` in [disk/kernel-dirsearch.asm](../../kernel-dirsearch.asm): it resets the search position and
falls into `snext_body`.

**Kernel entry:** $4FB8, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Measured on the NMS 1200 and the CF-3300; every rule above holds on both, and on ours.

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, the FCB, the DTA's first
13 bytes), the reference's line first; the record layout is in the probe's header comment.
- One file, then none: [NMS 1200](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbfile1.asm)
- Two files in order: [NMS 1200](https://github.com/andete/zerobas/blob/c8a043d86983/scratchpad/XBFILE2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/c8a043d86983/scratchpad/XBFILE2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbfile2.asm)

Gated rows of `make bdos-acceptance`, against the CF-3300: BDOSX9 (both DTAs, all 33 bytes), DOSL-D4 (a
DIR of `*.COM`), BDOSXB (drive B).

**See also:** [SNEXT](SNEXT.md) · [The FCB and the DTA](../overview/fcb.md)
