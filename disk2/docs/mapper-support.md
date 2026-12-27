<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Mapper support (EXTBIO device 4)

Lets programs share the segments of the memory mapper. Program Interface Specification 2.20, chapter 5.

## EXTBIO ($FFCA)

Bit 0 of `HOKVLD` (`$FB20`) says that the hook is valid. The stack must be in page 3. Interrupts are off on return.

| D, E | Out |
|---|---|
| 4, 1 | A = the primary mapper's slot · HL = the variable table |
| 4, 2 | A = the primary mapper's segments · B = its slot · C = free segments · HL = the jump table |
| anything else | goes to the hook's former owner; the registers are unchanged when there is none |

## The variable table

Eight bytes per mapper, the primary first; a 0 ends it. Programs only read it.

| Offset | Content |
|---|---|
| +0 | slot |
| +1 | segments, at most 255 |
| +2 | free |
| +3 | in use by the system: 6 at the start, 10 on a turbo R |
| +4 | in use by programs |

## The jump table

| Offset | Routine | In | Out | Interrupts on return |
|---|---|---|---|---|
| +0 | ALL_SEG | A = 0 a user segment, else a system segment · B = 0 or a slot and where to look | A = segment, B = slot (0 when called with 0) · carry: none | on |
| +3 | FRE_SEG | A = segment · B = 0 or the slot | carry: not there, or free already | on |
| +6 | RD_SEG | A = segment, HL = address | A = the byte | off |
| +9 | WR_SEG | A = segment, HL = address, E = the byte | A changed | off |
| +C | CAL_SEG | IYh = segment, IX = address | as the routine returns | unchanged |
| +F | CALLS | the segment and the address behind the CALL | as the routine returns | unchanged |
| +12, +15 | PUT_PH, GET_PH | HL = an address in the page | GET: A = segment | unchanged |
| +18 to +2D | PUT_Pn, GET_Pn | A = segment | GET: A = segment | unchanged |

- User segments are given out from the lowest number, system segments from the highest.
- RD_SEG and WR_SEG work through page 2: the mapper's slot must be there, the stack must not.
- ALL_SEG and FRE_SEG work in any slot and segment state, with the stack in page 1 or 3.
- PUT_P3 does nothing. The other PUT routines check nothing.
- FRE_SEG also frees segments of the basic 64 KB, as kernel 2.20 does.

## Our implementation

The routines are in [resident.asm](../resident.asm); the choice of a segment is in [mapper.asm](../mapper.asm), in the kernel, with one byte per segment in the data segment.
Only the mapper in page 3's slot is in the table so far.

Evidence: 84 rows, [dos2k_map_220_zb.out](../../evidence/dos2k_map_220_zb.out), compared by `probes/dos2/dos2map.py --rom`.
