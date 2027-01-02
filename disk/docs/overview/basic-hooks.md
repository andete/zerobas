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

After boot, 35 cells on the CF-3300 hold such a stub (`F7 87 <addr> C9`); on the diskless VG-8020 the same
cells hold `ret` ([the comparison](https://github.com/andete/zerobas/blob/7ea04f5a72e2/scratchpad/hookdiff_probe.py)).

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
| statement done | BASIC's return word, above the call frame (3 words, 7 from an expanded slot), := the address of a `RET` ($F38B, the end of WRPRIM); HL := the text past the statement; `ret` through the frame, and so on to whoever called the statement: BASIC's loop, or a program in machine code |
| function done | the result in DAC and VALTYP; the same way back |
| error | E := the error code, jump to ERROR ($406F) |

LOAD ends differently: its last step is a line that BASIC has to run, `CLEAR` or `RUN`. For that the frame's own return word becomes
NEWSTT ($4601), with HL = the line. BLOAD does the same with $6EF4, BASIC's end of a BLOAD.

**The subslots.** A program that wants RAM in all four pages may set the subslot register itself, with `POKE -1`, and expects its value to
stay. The inter-slot call puts the register back as it was, but only when the handler returns through it. A handler that drops the frame
and switches page 1 by hand leaves page 1 on the disk ROM's subslot, and the program that is loaded next finds the disk ROM where its RAM
should be. After an error, and after a `LOAD` at the prompt, the register is not kept on the originals either
([subslot_probe.py](https://github.com/andete/zerobas/blob/main/probes/bios/subslot_probe.py)).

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
zerobas's BASIC. [BASIC's fixed addresses](https://github.com/andete/zerobas/blob/da23227c76cd/docs/concepts/basic-entries.md) has all the routines that disk ROMs call.

| Name | Address | Use |
|---|---|---|
| NEWSTT | $4601 | run the text at HL |
| ERROR | $406F | the error exit, E = the code |
| FRMEVL | $4C64 | evaluate an expression at HL |
| FRESTR | $67D0 | free a string argument |
| CHRGTR | $4666 | the next character of the text |
| CALBAS | $0159 | call into BASIC from another slot |
| WRPRIM | $F385 | its last byte, $F38B, is a `RET` in page 3 |
| FRETOP | $F69B | the top of string space |
| TEMPPT | $F678 | the temporary-descriptor pointer |
| PTRFIL | $F864 | the current file block; 0 for the screen |

## Our implementation

`install_basic_hooks` walks `hook_tab` in [disk/kernel-rdblk.asm](../../kernel-rdblk.asm): one row per cell,
the cell's index from H.TIMI ($FD9F) and its handler; `hookrow` refuses at assembly a cell off the 5-byte step.
`install_hook` writes the stub with the slot byte INIT took from A (`HOOK_SLOT`).

| Cells | Handlers |
|---|---|
| H.NAME, H.KILL, H.COPY, H.FILE (FILES and LFILES) | `hk_name`, `hk_kill`, `hk_copy`, `hk_files` |
| H.DSKF, H.DSKO, H.DSKI | `hk_dskf`, `hk_dsko`, `hk_dski` |
| H.MKI, H.MKS, H.MKD, H.CVI, H.CVS, H.CVD | `ms_mki` .. `ms_cvd` |
| H.LSET, H.RSET, H.FIELD, H.DGET (GET and PUT) | `ms_lset`, `ms_rset`, `ms_fiel`, `ms_dget` |
| H.PARD, H.NODE, H.NOFO, H.NULO, H.GETP, H.NTFL | `ms_pard`, `ms_node`, `ms_nofo`, `ms_nulo`, `ms_getp`, `ms_ntfl` |
| H.FILO, H.INDS, H.BAKU, H.EOF, H.LOC, H.LOF | `ms_filo`, `ms_inds`, `ms_baku`, `ms_eof`, `ms_loc`, `ms_lof` |
| H.BINS, H.BINL | `ms_bins`, `ms_binl` |
| H.ERRP, H.FORM | `hk_errp`, `hk_format_gate` |
| H.PHYD, H.RUNC | DSKIO itself, `hrunc_h` |
| [H.TIMI](../hooks/H.TIMI.md) | `ms_timi`, the motor's switch-off; INIT keeps the cell's old bytes for it to run after |

That is 36 cells. One more holds code instead of a stub: INIT copies the NMS 1200's `inc sp / inc sp / jp $6F1D`
into [H.POSD](../hooks/H.POSD.md), so a name that starts with `*` goes on to H.NODE. SETF, SAVD, MERG and SAVE are
left to BASIC, as on every disk ROM measured. A `CALL` name
reaches the ROM through the expansion-ROM STATEMENT entry ($4004, the name in PROCNM), as on the reference.

A channel handler drops the words BASIC pushed before the call with `ch_drop`, `ch_drophl` or `ch_dropall`
(IY = the bytes); `chd_top` finds them under the inter-slot frame, 6 bytes up, or 14 from an expanded slot. Two
calls that are not BASIC's, the start-up screen in `hrunc_h` and CHGET, go through `calbak`
([disk/kernel-console.asm](../../kernel-console.asm)).

The hook arrives with interrupts off. A handler that does sector work enables them, and the driver restores the
caller's state around each sector command, so TIME, PLAY and the traps keep running through a long load.

## Evidence

- [The hooks the NMS 1200 claims](https://github.com/andete/zerobas/blob/f3f53e649719/scratchpad/AE_hookclaim.out).
- [The three exits](https://github.com/andete/zerobas/blob/cdd4b610ccdb/scratchpad/AE_fbfin_all.out), [a function's frame](https://github.com/andete/zerobas/blob/cdd4b610ccdb/scratchpad/AE_fbdskf_all.out), [the error exit](https://github.com/andete/zerobas/blob/cdd4b610ccdb/scratchpad/AE_fbkill_err.out), [a FOR loop around a statement](https://github.com/andete/zerobas/blob/cdd4b610ccdb/scratchpad/AE_fbfin_loop.out).
- [A string result: the NMS 1200's calls](https://github.com/andete/zerobas/blob/2ace9dc21cf2/scratchpad/AE_nmscalbas_ref.out), [FRETOP](https://github.com/andete/zerobas/blob/f503827b4026/scratchpad/AE_fbmki_fretop.out), [FRESTR](https://github.com/andete/zerobas/blob/cdd4b610ccdb/scratchpad/AE_fbcvi_frestr.out).
- [H.ERRP](https://github.com/andete/zerobas/blob/f222c7872a58/scratchpad/AE_fberr2_variants.out).
- [NEWSTT](https://github.com/andete/zerobas/blob/4965909948d0/scratchpad/AE_newstt_both.out), [FRMEVL](https://github.com/andete/zerobas/blob/02568ee82635/scratchpad/AE_frmevl_both.out), [FRESTR](https://github.com/andete/zerobas/blob/9f161b336f44/scratchpad/AE_frestr_both.out), [CHRGTR](https://github.com/andete/zerobas/blob/2e97dbe5da7d/scratchpad/AE_chrgtr_both.out).

**See also:** [File channels](file-channels.md) · [The FAT engine](fat-engine.md) · the hook pages in [hooks/](../hooks/)
