<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# WRABS ($30) — write sectors

Writes whole sectors, by number, from the DTA.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $30.

## In / Out

| | In | Out |
|---|---|---|
| C | $30 | — |
| DE | the first logical sector | — |
| H | the number of sectors | — |
| L | the drive: 0 = A:, 1 = B:, .. | — |
| A | — | 0 written · $FF not |
| HL | — | 0 |

## Behaviour

WRABS writes H × 512 bytes from the DTA to logical sectors DE onward, and no other sector: the BIOS's own
PHYDIO reads them back as written, and the sectors around them keep their bytes. The DTA is left as it was.

## Errors

| Condition | What happens |
|---|---|
| the disk is write-protected | the disk-error handler is called (A = 0 the drive, C = $01 write / write-protect); after Ignore, WRABS answers A = $FF |

From BASIC, through $F37D, a failed transfer is BASIC's error, for `ON ERROR` to catch: write-protected 68, no disk 70, a
sector past the end of the disk 69 ([diskphys_probe.py](https://github.com/andete/zerobas/blob/4cd99c9341b0/evidence/diskphys_probe.py)).

### How the handler is entered

The handler is entered with **every page on RAM, page 1 included**: the disk ROM puts page 1 on RAM first, and puts
itself back after the handler returns. That matters because the handler prints its question and reads the key in
the middle of a BDOS call. Microsoft's handler does it through $F1C9 and the disk ROM's console entry. An MSX-DOS of
one's own may switch page 1 through $F368 / $F36B for each console call. Both of those may leave page 1 on RAM when
the handler returns. After the key, Microsoft's handler calls two disk-ROM entries directly: $5445 (CONIN) and
[$5183](../fixed/5183.md), which ends the answer's row.

```mermaid
sequenceDiagram
    participant K as disk ROM (page 1)
    participant R as $F36B / $F368 (page-3 RAM)
    participant H as the handler (RAM)
    K->>R: $F36B: page 1 to RAM
    R->>H: enter the handler
    H->>H: print, read the key (may switch page 1)
    H->>R: RET to $F368: page 1 to the disk ROM
    R->>K: back, C = the answer
```

### Retry

The handler answers in C: 0 Ignore, 1 Retry, 2 Abort. On both references a Retry does not repeat the
transfer as it was. The kernel calls DSKIO again with the media byte C = $00. DSKIO refuses that
before touching the disk (code 12, [DSKIO](../bios/DSKIO.md)), so the handler is called again with
C = $0C, or $0D for a write. That happens even when the cause is gone: a disk put in, or the
write-protect taken off. On the references a Retry never succeeds.

zerobas repeats the real transfer, so a Retry after the cause is fixed succeeds.

## Our implementation

`wrabs_body` in [disk/fat.asm](../../fat.asm).

**Kernel entry:** $4720, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Differences from the reference

- Retry repeats the transfer, so it can succeed; on the references it never does, and the handler's
  second call gets C = $0C | write (see [Retry](#retry)). A deliberate difference.

## Evidence

Raw logs: one hex record per call (the registers after it, the work-area cells the case reads), the reference's line first; the cases are listed in the probe's header comment.
- Write, read back with RDABS: [NMS 1200](https://github.com/andete/zerobas/blob/0bdee5525aa9/scratchpad/XBABS1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/0bdee5525aa9/scratchpad/XBABS1_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbabs1.asm)
- On the medium: read back with PHYDIO; the neighbours untouched: [NMS 1200](https://github.com/andete/zerobas/blob/95fa33d6cec5/scratchpad/XBABS2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95fa33d6cec5/scratchpad/XBABS2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbabs2.asm)
- Gated: `make bdos-acceptance` (BDOSXE, BDOSXE-R: write protect with Ignore, and Retry first).
- Retry on the references and on ours, registers at DSKIO and the handler: [trace](https://github.com/andete/zerobas/blob/8c57c78bc91f/evidence/DISKVERETRY_trace.out) · [tracer](https://github.com/andete/zerobas/blob/8c57c78bc91f/evidence/diskveretry_trace.py) · [probe](https://github.com/andete/zerobas/blob/58079a1e20f8/probes/disk/bdosxv.asm). Gated: `make bdos-acceptance` (BDOSXV, the three second-call C bytes excused).

## Not yet measured

Nothing.

**See also:** [RDABS](RDABS.md) · [WRABS](WRABS.md) · [VERIFY](VERIFY.md) · [SETDTA](SETDTA.md)
