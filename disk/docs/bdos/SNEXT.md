<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# SNEXT ($12) — find the next matching file

Carries on the search [SFIRST](SFIRST.md) started: the next directory entry matching the same name.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $12.

## In / Out

| | In | Out |
|---|---|---|
| C | $12 | — |
| DE | the FCB given to SFIRST (see below) | kept |
| A | — | 0 found · $FF no more |
| the [DTA](../overview/fcb.md#the-dta) | — | the entry found, as SFIRST's |

## Behaviour

Each SNEXT returns the next match in directory order, until there is none. See [SFIRST](SFIRST.md) for the
DTA's layout and a diagram of the sequence.

There is one place in the directory where the search goes on, whichever FCB is used. Which name it looks for depends
on how the call is made:

- through `$F37D`, SNEXT goes on with the FCB of the last SFIRST. DE is not looked at.
- under MSX-DOS (`CALL $0005`), SNEXT looks for the name in the FCB at DE.

Other calls in between (opening, closing, reading, making or deleting a file) do not end the search. Without an SFIRST
first, SNEXT finds nothing. BASIC's `FILES` and `COPY` search too, so they end a search the program had going.

A hidden, system or directory entry, or the volume label, is found only when the search FCB's drive byte has bit 7 set ([the rule](../overview/fcb.md#hidden-system-and-directory-entries)).

## Errors

| Condition | A | Carry |
|---|---|---|
| no more matches | $FF | set |

The DTA is left alone.

## Our implementation

`snext_body` in [disk/kernel-dirsearch.asm](../../kernel-dirsearch.asm). The search position is kept in the
disk ROM's own RAM (`BDOS_SRCHIDX`), not in the FCB. The found entry is written straight into the DTA, so the root
sector stays held ([the held sector](../overview/fat-engine.md)) and a walk reads each sector once; only a DTA in page 1
goes through a scratch in the directory buffer, which gives the held sector up. BASIC's FILES searches with SFIRST and
SNEXT too.

SNEXT does not check the disk again. SFIRST mounts as every call does: after a second without a sector command it
reads the media sector and the FAT. SNEXT keeps the mount SFIRST left, however long the program takes between calls,
as the CF-3300 and the VG-8020 do: a DIR whose screen scrolls calls SNEXT seconds apart and reads only its root
sectors ([every command of two DIRs](https://github.com/andete/zerobas/blob/df285ffaec19/evidence/AE_dirsnext.out)).

**Kernel entry:** $5006, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

[Two searches, other calls in between, from BASIC and under MSX-DOS](https://github.com/andete/zerobas/blob/02db6c303428/evidence/bdosprot_probe.out). Measured on the NMS 1200 and the CF-3300; holds on both, and on ours.

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, the FCB, the DTA's first
13 bytes), the reference's line first; the record layout is in the probe's header comment.
- No more after one: [NMS 1200](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbfile1.asm)
- Two files, then no more: [NMS 1200](https://github.com/andete/zerobas/blob/c8a043d86983/scratchpad/XBFILE2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/c8a043d86983/scratchpad/XBFILE2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbfile2.asm)

## Differences from the reference

BASIC's `OPEN`, `SAVE`, `BSAVE` and `NAME` also end or move the search on the original machines; on ours it goes on. A
program that opens each file it finds with BASIC works on ours only.

**See also:** [SFIRST](SFIRST.md) · [The FCB and the DTA](../overview/fcb.md)
