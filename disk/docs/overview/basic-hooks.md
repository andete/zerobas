<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# How a disk ROM plugs into MSX BASIC: the hooks

MSX BASIC knows nothing about disks. It leaves **hooks** in RAM at the points where a disk ROM may want to
step in, and a disk ROM claims the ones it needs when it starts.

## What a hook is

A hook is a five-byte cell in RAM (page 3, $FD9A–$FFC9). BASIC executes it with a CALL. Out of the box it
holds `ret` ($C9), so BASIC carries on with its own code. A disk ROM claims a hook in its INIT by writing an
inter-slot call there: `rst $30`, its slot, the 16-bit address of its handler.

```mermaid
sequenceDiagram
    participant B as MS-BASIC
    participant H as hook cell (RAM)
    participant D as disk ROM handler
    B->>H: CALL H.NULO
    alt unclaimed
        H-->>B: ret: BASIC's own code goes on
    else claimed
        H->>D: rst $30 (inter-slot call)
        D-->>B: the handler's answer, by one of the exits below
    end
```

A handler runs in the disk ROM's slot, with page 1 on the disk ROM. Anything it calls in BASIC, it reaches
through CALBAS ($0159), and before it leaves it puts page 1 back on BASIC.

The NMS 1200 claims sixteen channel hooks: GETP, NOFO, NULO, NTFL, BINS, BINL, FILE, DGET, FILO, INDS, LOC, LOF,
EOF, BAKU, PARD and NODE. It leaves SETF, MERG, SAVE, RSLF, SAVD, FPOS, DEVN and GEND to BASIC. The statement and
function hooks (KILL, NAME, COPY, DSKF, DSKI$, DSKO$, MKI$, CVI, ...) are claimed the same way.

## Statement and function hooks

**On entry:**
- a statement hook (FILES, KILL, NAME, COPY, DSKO$): HL is the text just past the keyword, A the next
  character;
- a function hook (DSKF, MKI$, CVI, ...): the argument is already evaluated, in DAC with its type in VALTYP;
- DSKI$ is the exception: its handler reads `(d,s)` from the text itself.

A handler that returns plainly means "not mine": BASIC prints "Illegal function call" for a function, and goes
on for the others.

**The three exits.** The handler was entered through the inter-slot call, so its stack holds that call's
frame, then BASIC's own return.

| Outcome | What the handler does |
|---|---|
| statement done | SP := SAVSTK ($F6B1), HL := the text past the statement, page 1 back on BASIC, jump to NEWSTT ($4601) |
| function done | the result in DAC and VALTYP; drop the call frame (3 words, 7 from an expanded slot) and BASIC's return word; page 1 back on BASIC; `ret` |
| error | E := the error code, jump to ERROR ($406F) |

SAVSTK holds the right SP at every hook, in direct mode and in a program, so a statement inside a FOR loop
goes on with the next iteration. Page 1 goes back on BASIC through RDPRIM ($F380), which serves both exits on
any BIOS.

## A string result

A function that returns a string (MKI$, MKS$, MKD$) builds it through BASIC's own entries, as the NMS 1200
does:
1. CALBAS STRINI ($6627) with A = the length: it takes the string space (collecting first, or "Out of string
   space") and returns DE = the body, the descriptor in DSCTMP ($F698).
2. With VALTYP = the length, CALL $2F10 with HL = the body: it copies the bytes from DAC.
3. VALTYP := 3, DAC+2 := TEMPPT; CALL $2EF3 with DE = DSCTMP, HL = TEMPPT; store the HL it returns in TEMPPT
   ($F678).
4. Leave by the function exit.

Never lower FRETOP by hand: BASICs differ in where it sits relative to the newest string. A string
**argument** is the handler's to free: CALBAS FRESTR ($67D0). Without it, a loop of `CVI(A$+"")` ends in
"String formula too complex".

## Errors

Codes 60 to 71 are the disk ROM's; BASIC has no text for them. BASIC calls H.ERRP ($FEFD) with E = the code
before it prints an error. For its own codes the disk ROM prints the text (through CHPUT) and returns with E
unchanged and HL at a zero byte in its own RAM. Setting E to 0 instead hangs the VG-8020. For any other code it
returns with E and HL untouched.

## Addresses BASIC publishes

A disk ROM may rely on these; the first five were measured to behave the same on the reference and on
zerobas's BASIC.

| Name | Address | Use |
|---|---|---|
| NEWSTT | $4601 | the statement exit |
| ERROR | $406F | the error exit, E = the code |
| FRMEVL | $4C64 | evaluate an expression at HL |
| FRESTR | $67D0 | free a string argument |
| CHRGTR | $4666 | the next character of the text |
| CALBAS | $0159 | call into BASIC from another slot |
| RDPRIM | $F380 | page 1 back on BASIC at the exits |
| FRETOP | $F69B | the top of string space |
| TEMPPT | $F678 | the temporary-descriptor pointer |
| SAVSTK | $F6B1 | the SP a statement leaves with |
| PTRFIL | $F864 | the current file block; 0 for the screen |

## Evidence

- [The hooks the NMS 1200 claims](https://github.com/andete/zerobas/blob/f3f53e649719/scratchpad/AE_hookclaim.out).
- [The three exits](https://github.com/andete/zerobas/blob/cdd4b610ccdb/scratchpad/AE_fbfin_all.out), [a function's frame](https://github.com/andete/zerobas/blob/cdd4b610ccdb/scratchpad/AE_fbdskf_all.out), [the error exit](https://github.com/andete/zerobas/blob/cdd4b610ccdb/scratchpad/AE_fbkill_err.out), [a FOR loop around a statement](https://github.com/andete/zerobas/blob/cdd4b610ccdb/scratchpad/AE_fbfin_loop.out).
- [A string result: the NMS 1200's calls](https://github.com/andete/zerobas/blob/2ace9dc21cf2/scratchpad/AE_nmscalbas_ref.out), [FRETOP](https://github.com/andete/zerobas/blob/f503827b4026/scratchpad/AE_fbmki_fretop.out), [FRESTR](https://github.com/andete/zerobas/blob/cdd4b610ccdb/scratchpad/AE_fbcvi_frestr.out).
- [H.ERRP](https://github.com/andete/zerobas/blob/f222c7872a58/scratchpad/AE_fberr2_variants.out).
- [NEWSTT](https://github.com/andete/zerobas/blob/4965909948d0/scratchpad/AE_newstt_both.out), [FRMEVL](https://github.com/andete/zerobas/blob/02568ee82635/scratchpad/AE_frmevl_both.out), [FRESTR](https://github.com/andete/zerobas/blob/9f161b336f44/scratchpad/AE_frestr_both.out), [CHRGTR](https://github.com/andete/zerobas/blob/2e97dbe5da7d/scratchpad/AE_chrgtr_both.out).

**See also:** [File channels](file-channels.md) · the hook pages in [hooks/](../hooks/)
