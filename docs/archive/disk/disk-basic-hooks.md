<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# How a disk ROM plugs into MSX BASIC through the RAM hooks

A disk ROM adds Disk BASIC to MS-BASIC without any change to the BASIC ROM. The BASIC ROM calls a fixed set of
hooks at the points where a disk verb or a file operation would begin, and the disk ROM answers the ones it
wants. This page is the contract measured on the reference: what BASIC puts in the registers when it calls a hook,
what it expects back, and in which order the hooks fire for each file operation. It is enough to write a disk
ROM's BASIC side without reading anybody's source. The INIT, the memory layout and the boot order are on
[disk-rom-host.md](../../concepts/disk-rom-host.md); this page starts where the INIT ends.

Reference machine for every measurement here: Philips VG-8020 with the Philips NMS 1200 disk interface. Where a
row says "the CF-3300" it is the National CF-3300 disk interface on the same host.

## What a hook is

A hook is a five-byte slot in RAM (page 3). BASIC executes the slot with a CALL. Out of the box the first byte is
$C9 (`ret`), so the call returns at once and BASIC carries on with its own code. A disk ROM claims a hook in its
INIT by writing an inter-slot call there: `rst $30`, the slot byte, the 16-bit address in the disk ROM. The
claimed cell reads $F7 in its first byte.

The NMS 1200 claims these sixteen ([AE_hookclaim.out](../../../evidence/AE_hookclaim.out)): GETP, NOFO, NULO,
NTFL, BINS, BINL, FILE, DGET, FILO, INDS, LOC, LOF, EOF, BAKU, PARD, NODE. It leaves SETF, MERG, SAVE, RSLF,
SAVD, FPOS, DEVN and GEND alone, so on those BASIC's own code runs and a disk ROM has nothing to answer. The
statement and function hooks (H.FILE, H.KILL, H.NAME, H.COPY, H.DSKF, H.DSKI, H.DSKO, H.MKI$, H.CVI ...) are
claimed the same way.

A handler runs in the disk ROM's slot, with page 1 on the disk ROM. Anything it calls in BASIC it reaches through
CALBAS ($0159), and before it leaves it must put page 1 back on BASIC.

## Statement and function hooks

### Entry

- A statement hook (FILE, KILL, NAME, COPY, DSKO): HL is the text pointer just past the keyword, A is the next
  character as CHRGTR returns it.
- A function hook (DSKF, MKI, CVI ...): the argument is already evaluated. VALTYP is 2 with the integer in DAC+2,
  or 3 with the address of the string descriptor in DAC+2.
- H.DSKI is the exception: it fires at the DSKI$ token and the handler reads `(d,s)` from the text itself.

A hook whose handler returns plainly means "not mine": BASIC prints "Illegal function call" for a function hook
and goes on for the others.

Evidence: [AE_fbhook1.out](../../../evidence/AE_fbhook1.out).

### The three exits

The handler is entered through the inter-slot call, so its stack holds the call frame, then BASIC's own return.
How it leaves decides what BASIC does next.

| outcome | what the handler does | evidence |
|---|---|---|
| statement done | SP := (SAVSTK), HL := the text past the statement, page 1 back on BASIC, jump to NEWSTT $4601 | [AE_fbfin_all.out](../../../evidence/AE_fbfin_all.out) |
| function done | result in DAC / VALTYP, drop the call frame (3 words, 7 if this ROM's slot is expanded) plus BASIC's 1, page 1 back on BASIC, `ret` | [AE_fbdskf_all.out](../../../evidence/AE_fbdskf_all.out) |
| error | E := the error code, jump to ERROR $406F | [AE_fbkill_err.out](../../../evidence/AE_fbkill_err.out) |

Notes:

- The statement exit counts nothing on the stack: SAVSTK holds the right SP at every hook, in direct mode and
  inside a program, so a statement in a FOR loop goes on to the next iteration. Any other SP leaves BASIC with a
  broken loop stack ("NEXT without FOR";
  [AE_fbfin_loop.out](../../../evidence/AE_fbfin_loop.out)).
- The function exit needs exactly that frame count. For a slot that is not expanded, other counts give "Illegal
  function call", a hang or a wrong answer.
- Page 1 goes back on BASIC through RDPRIM at $F380 in page 3, entered with A and D holding the primary-slot byte
  that has BASIC in page 1 and the continuation on top of the stack. The same routine serves both exits, so the
  exits do not depend on which BIOS is underneath
  ([AE_fbfin_all.out](../../../evidence/AE_fbfin_all.out), [AE_fbdskf_all.out](../../../evidence/AE_fbdskf_all.out)).
- The error exit may be taken from a statement or a function handler. ERROR resets the stack, so no frame drop is
  needed first. Under `ON ERROR GOTO` ERR and ERL are set and RESUME goes on
  ([AE_fbkill_err.out](../../../evidence/AE_fbkill_err.out), [AE_dskf2_both.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_dskf2_both.out)).

### A string result

A handler builds one through MS-BASIC's own entries, as the NMS 1200's MKI$ / MKS$ / MKD$ do:

1. Call STRINI ($6627) through CALBAS with A = the length. It takes that many bytes of string space, collecting
   first or raising error 14 ("Out of string space") as that BASIC does, and returns DE = the body, with the
   descriptor [length, body] in DSCTMP ($F698).
2. With VALTYP set to the length (2, 4 or 8), CALL $2F10 with HL = the body: it copies VALTYP bytes of DAC there
   (from DAC+2 for an integer).
3. Set VALTYP := 3 and DAC+2 := TEMPPT ($F678), then CALL $2EF3 with DE = DSCTMP and HL = TEMPPT. It copies the
   descriptor and returns HL past it; store that in TEMPPT.
4. Leave by the function exit.

Do not lower FRETOP by hand. Where FRETOP sits relative to the newest string differs between BASICs: the
reference's sits one byte below the body, ours at the body. A body placed by one convention under the other
gets its first byte overwritten by the next string BASIC allocates.
Evidence: [AE_nmscalbas_ref.out](../../../evidence/AE_nmscalbas_ref.out) (the NMS 1200's calls),
[AE_fbmki_fretop.out](../../../evidence/AE_fbmki_fretop.out) (the overwrite, and the fix on three machines).

A string argument is the handler's to free. Call FRESTR ($67D0) through CALBAS: it pops the temporary if it is the
top of the temporary stack and returns HL at the descriptor. Without it a loop of `CVI(A$+"")` ends in "String
formula too complex"
([AE_fbcvi_frestr.out](../../../evidence/AE_fbcvi_frestr.out)).

### Errors and H.ERRP

Codes 60 to 71 are the disk ROM's; BASIC has no text for them and prints "Unprintable error" on a plain return
([AE_errtexts_vg.out](../../../evidence/AE_errtexts_vg.out)). BASIC enters H.ERRP with E = the error code. A disk
ROM that owns the code:

1. prints the text itself (through CHPUT),
2. returns with E unchanged and HL pointing at a zero byte in RAM the disk ROM owns, so BASIC has an empty string
   to print after the text.

Setting E to 0 on return hangs the VG-8020 after the text: no "Ok", no input
([AE_fberr2_bisect.out](../../../evidence/AE_fberr2_bisect.out),
[AE_fberr2_variants.out](../../../evidence/AE_fberr2_variants.out)). For a code that is not the disk ROM's the
handler returns with E and HL untouched and BASIC prints from its own table. The text also appears with the line
number ("Bad drive name in 10") when the error comes from a program.

## File channels

The channel layer belongs to BASIC: file numbers, the file blocks, PRINT # formatting, INPUT # parsing and CLOSE
work the same for the disk, the cassette and the screen. The disk ROM supplies the disk device's operations
through the hooks below. This section lists the order in which BASIC calls them.

### The file block

BASIC keeps one block per open file in FILTAB, and a word at PTRFIL ($F864) that holds the address of the block
of the file being used, or 0 when the screen is current. NULO receives the block's address and fills it:

| offset | content |
|---|---|
| +0 | mode: 1 input, 2 output, 4 random, 8 append, $80 tokenised SAVE |
| +1, +2 | pointer to the disk ROM's own buffer for this file |
| +3 | read-ahead byte (the first data byte of an input file) |
| +4 | device (0 on the traces here) |
| +5 | not yet measured ($FF after SAVE / LOAD opens, 0 after OPEN) |
| +6 | position: counts the bytes written or read, one per FILO / INDS |
| +7 | $80 after NULO opened a tokenised file (the $FF marker read ahead), 0 otherwise: BASIC's LOAD then calls BINL instead of reading through INDS |

Evidence: [AE_chanall_ref.out](../../../evidence/AE_chanall_ref.out),
[AE_chanload_exits.out](../../../evidence/AE_chanload_exits.out).

### Sequence per operation

Every file statement begins with PARD and NODE and then the verb's own hook, then NULO. Rows below show the hooks
in the order they fire. NOFO is OPEN's hook, SAVE and MERG are the hooks of SAVE and of LOAD.

| operation | hooks, in order |
|---|---|
| OPEN FOR INPUT | PARD, NODE, NOFO (C = 1), NULO (E = 1), GETP, SETF |
| LINE INPUT # / INPUT # | INDS once per byte |
| OPEN FOR OUTPUT | PARD, NODE, NOFO (C = 2), NULO (E = 2), GETP, SETF |
| OPEN FOR APPEND | PARD, NODE, NOFO (C = 8), NULO (E = 8), GETP, SETF |
| OPEN random (`AS 1 LEN=n`) | PARD, NODE, NOFO (C = 4), NULO (E = 4), GETP, GETP |
| PRINT # | FILO once per byte, CR and LF included |
| PUT / GET (random) | SETF, DGET each; a GETP sits before each SETF after the first |
| EOF(n) | SAVD, GETP, EOF |
| LOC(n), LOF(n) | SAVD, GETP, LOC (or LOF), GETP again inside, return |
| CLOSE | GETP, NTFL |
| SAVE (tokenised) | PARD, NODE, SAVE, NULO (E = $80), BINS; BINS calls GETP and NTFL itself and returns |
| SAVE ,A | PARD, NODE, SAVE, NULO (E = 2), FILO once per byte of the listing, GETP, NTFL |
| LOAD (tokenised) | PARD, NODE, MERG, NULO (E = 1), BINL; BINL never returns, see below |
| LOAD (ASCII) | PARD, NODE, MERG, NULO (E = 1), GETP, SETF, INDS once per byte, GETP, NTFL |

Notes on the table:

- PARD, NODE and the verb hook come first for every statement that names a file. In the reference they all
  fire for a name with no device prefix as well; a plain return from PARD is "not mine".
- SAVE ,A has no SETF: NULO leaves PTRFIL set to the block and it stays set for the whole statement. OPEN calls
  SETF after NULO and GETP.
- EOF, LOC and LOF are each preceded by SAVD and GETP. LOC and LOF call GETP once more before they return; EOF
  does not. For a 41-byte ASCII file after one LINE INPUT the reference printed EOF 0, LOC 41, LOF 41.
- SAVE and MERG are claimed by no disk ROM measured here; BASIC itself chooses mode $80 (tokenised) or 2 (`,A`)
  for SAVE's NULO, and mode 1 for LOAD's.
- In the random trace the two GETP calls after NULO and the GETP between the two SETF / DGET pairs are shown as
  fired. Which statement (FIELD, LSET, PUT, GET) causes which GETP is not separated in the trace.
- A SAVE ,A listing ends each line with CR LF, byte by byte through FILO.

Evidence for the whole table: [AE_chanall_ref.out](../../../evidence/AE_chanall_ref.out) (OPEN output, input,
random, append; SAVE both ways; tokenised LOAD) and [AE_chanload1.out](../../../evidence/AE_chanload1.out) (ASCII
LOAD).

### Per hook: entry, return

What the trace shows consistently. Registers not listed are not part of the contract; BASIC does not read them
back, or the trace does not show them to be set.

| hook | at entry | on return |
|---|---|---|
| PARD | HL = the file name text, A = its length | a name without a device prefix: plain return, BASIC goes on to NODE. A name with a prefix such as `A:`: HL must be left past the prefix; HL left on the name is "Bad file name" (56) |
| NODE | A = $FF (the name carried no device) | A = the device, 0 for the default drive |
| NOFO | C = the mode (1, 2, 4, 8); HL = the text after the OPEN clauses | for a random OPEN, HL has moved past `LEN=n`; other registers not yet measured |
| NULO | A = the device, E = the mode, HL = the address of a free block | PTRFIL = that block, the block filled as in the table above; BASIC restores HL to the statement text |
| GETP | HL = block + 4, DE = 4; PTRFIL may be 0 | HL = the block, A = the block's mode (+0); flags as after `and a` on it (NZ for an open file, CF clear): a CLOSE that finds CF set goes wrong |
| SETF | A = the mode, HL = the block, PTRFIL already equal to the block | BASIC's own code (no handler claimed it) |
| FILO | HL = the block, PTRFIL = the block; the byte is the high half of the word BASIC pushed with AF (slot 1) | A = the byte written, +6 incremented |
| INDS | HL = the block, PTRFIL = the block | A = the next byte, CF = 0, +3 holds the byte after it, +6 incremented; the closing Ctrl-Z returns with CF = 1 |
| DGET | A = the mode (4), HL = the block, PTRFIL = the block, C = $91 for GET and $06 for PUT (B = 0; in a THEN / ELSE clause too, where SAVTXT names the IF); the text is at the record number's `,` or the statement's end | PTRFIL = 0, A = 0; HL = the text past the record number: the handler parses `,n` itself |
| EOF, LOC, LOF | HL = the block, PTRFIL = 0; A differs per function ($0E, $0A, $0C in one run each) | the result in DAC, typed by VALTYP: EOF an integer (VALTYP 2; 0 here, not at the end), LOC and LOF a double (VALTYP 8; 41 as `42 41 00 ..`); no stack dropped |
| NTFL | A = the block's mode, HL = the block, PTRFIL = the block | PTRFIL = 0, A = 0 |
| BINS | HL = the text after the name, DE = $0080, PTRFIL = the block | returns after its own GETP and NTFL; PTRFIL = 0 |
| BINL | PTRFIL = the block; never returns | see below |
| BAKU | INPUT # or LINE INPUT # read the byte after a CR and it was not an LF: C = that byte, HL = the block | the byte held at +3 for the next INDS; return to $6E41, 8 bytes past the hook's return address, past BASIC's own device code for the byte (none for a disk file: "Internal error" when BAKU is unclaimed). The NMS 1200 goes to $6E41 whatever the caller ([AE_bakuexit_ref.out](../../../evidence/AE_bakuexit_ref.out), [AE_nmscalbas_ref.out](../../../evidence/AE_nmscalbas_ref.out)) |

Evidence for the EOF, LOC, LOF and DGET rows: [AE_chanret_ref.out](../../../evidence/AE_chanret_ref.out); DGET's C: [AE_dget_verb.out](../../../evidence/AE_dget_verb.out).

Notes:

- NODE's A and the device: for a name without a prefix the reference answers 0, and NULO then sees A = 0. How a
  disk ROM passes a parsed `B:` device number on to NULO is not yet measured.
- NULO's handler writes the block: +0, +1/+2, +3, +4, +5, +6 as in the file block table. For an input file the read-ahead byte is already in +3 when
  NULO returns; for tokenised files it is $FF, the identifier byte. For append the reference sets +0 to 2 (output), +3 to $1A and +6
  to the file's last position ($28 for a 41-byte file, whose last byte, the Ctrl-Z, is at offset 40): the next byte
  overwrites the Ctrl-Z ([AE_append_ref.out](../../../evidence/AE_append_ref.out)).
- INDS and FILO: BASIC calls them once per byte (24 entries for the one LINE INPUT in the trace).
- A hook that BASIC does not need to answer (SETF here) still fires; a claimed hook that returns plainly leaves
  BASIC to do what it would have done without a disk ROM.

### How a channel handler returns

Most channel handlers do not return to the instruction after BASIC's `call` to the hook: they drop part of BASIC's
stack and return further out, past BASIC's own code for a device it does not know. Measured as the SP at the hook
cell's `ret` minus the SP at the hook's entry, the same in every trace
([AE_chanall_ref.out](../../../evidence/AE_chanall_ref.out),
[AE_chanload_exits.out](../../../evidence/AE_chanload_exits.out)):

| hook | bytes dropped |
|---|---|
| GETP | 2 |
| NULO, NTFL, DGET | 4 |
| INDS | 6 |
| FILO | 8 |
| PARD, NODE, NOFO, EOF, LOC, LOF, BINS | 0 |

The probe also records, by slot index only, which word BASIC had on its stack at the hook's entry each exit
register equals (s0 is the word at the entry SP, BASIC's own return address; s1 the word above it), and which
entry slot the cell's `ret` pops:

| hook | drop | exit registers | the word the cell's `ret` pops |
|---|---|---|---|
| GETP | 2 | HL = s1 | none of s0..s7 |
| NULO, NTFL | 4 | HL = s2 | none of s0..s7 |
| DGET | 4 | HL = s1 moved past the record number (s1 is the text at its `,`) | none of s0..s7 |
| INDS | 6 | BC = s1, DE = s2, HL = s3 | none of s0..s7 |
| FILO | 8 | BC = s2, DE = s3, HL = s4 | none of s0..s7 |
| PARD, NODE, NOFO | 0 | (HL, DE as at entry or set) | s0, a plain return |
| EOF, LOC, LOF, BINS | 0 | (the result in DAC; BINS: the file written and closed) | none of s0..s7, at the entry SP: the return word is replaced |

So BASIC pushed the registers it wants back before calling the hook, and a handler that takes the call returns
them and leaves past BASIC's own code for the device: the dropped words are replaced by a return word that is
not one BASIC pushed. This ROM does the same with its own means: it drops two bytes more than the table (the
return word included), so the hook cell's `ret` takes the word above the registers, BASIC's next return,
directly. The drop is under the inter-slot call's own frame, so the handler still leaves through that frame;
the exit through RDPRIM that a function hook uses does not serve, because RDPRIM leaves A holding the slot
byte, and GETP and INDS answer in A.

This ROM answers EOF, LOC, LOF and BINS by dropping BASIC's return word only, so the cell's `ret` takes s1
([AE_bins_ref.out](../../../evidence/AE_bins_ref.out) for BINS); a plain return from BINS leaves BASIC to say
Bad file name. The
results agree with the reference's in PRINT lists, arithmetic, STR$ and IF
([AE_outfam_acc.out](../../../evidence/AE_outfam_acc.out), row eofloc).

LOC of an input file is the bytes read into its record so far: 256 after the first line of a 1,293-byte file,
41 after one LINE INPUT of a 41-byte one. LOC and LOF of a file being written count whole records: 1,280 each
after 1,293 bytes written, before CLOSE (row eofbig).

Evidence: [AE_chanret_ref.out](../../../evidence/AE_chanret_ref.out) (evidence/xchanload.py@3934b4f4d `--slots`: slot
indexes only, never the stack values).
The FILO byte's slot: `--byteof`, which reports which slot holds a byte the probe's own line wrote
([AE_filo_ref.out](../../../evidence/AE_filo_ref.out)).

### Hooks that never return

BINL loads a tokenised program, and how it leaves depends on `,R`
([AE_binl_ref.out](../../../evidence/AE_binl_ref.out)):

- The name: at NULO, FILNAM ($F866, 11 bytes) holds the 8.3 name BASIC parsed (`T       BAS`). By BINL, BASIC has
  reused FILNAM+0 as the run flag: $00 for `LOAD`, $FF for `LOAD ,R`.
- NULO's exit for a LOAD also has B = the byte read ahead ($FF for a tokenised file) and DE = the file's length.
- `LOAD ,R`: the handler loads the program at TXTTAB, sets VARTAB to its end, and returns with 2 bytes of BASIC's
  stack dropped (A = $FF, HL = VARTAB - 1). BASIC then closes the file (GETP, NTFL) and runs it.
- `LOAD`: the handler does not return. It closes the file itself (its own GETP and NTFL) and ends in direct mode
  with "Ok"; VARTAB is the program's end there too.
- Which path BASIC takes after NULO: +7 of the block. $80 sends LOAD to BINL; with 0 it reads the file through
  INDS as text, and a tokenised file then stops with "Direct statement in file". A tokenised file with BINL
  unclaimed is "Bad file name".
- Files and variables: a plain `LOAD` closes every open file and clears the variables, as CLEAR does. `LOAD ,R`
  clears the variables and runs the program but keeps other open files open, where RUN closes them. After BINL
  returns for `,R`, BASIC closes file 0 (GETP, NTFL), then fires H.RUNC, then runs; RUN itself fires H.RUNC
  before it closes the files ([AE_loadr_files_ref.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_loadr_files_ref.out),
  [AE_loadplain_files_ref.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_loadplain_files_ref.out),
  [AE_runc_order_ref.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_runc_order_ref.out)).

This ROM leaves BINL the same way for both forms: it closes the file and has BASIC run a tokenised direct-mode line,
`:CLEAR` for `LOAD` and `:RUN` for `LOAD ,R`. The reference drops the hook's return and the AF BASIC pushed under
it (Z set there means MERGE: error 61) and for `,R` goes on at BASIC's $739A, which closes file 0 and runs
([xdiskentries.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xdiskentries.py) runs the programs). Ours goes through RUN, which closes other open files
where the reference keeps them.

Every other hook in the table returns through its inter-slot call.

BINS is the opposite: it returns, after calling GETP and NTFL itself, so BASIC does not close the file again.

## The hand-over at boot

With the disk ROM's INIT done, MS-BASIC finishes its cold start and then hands the screen to the disk ROM through
H.RUNC ($FECB), called once in the cold start, after the cartridge scan. The disk ROM's handler prints its own
banner and then gives control back to BASIC in a fixed state. Measured on the VG-8020, the CF-2000 and the NMS
8250 ([AE_banner_target2_ref.out](../../../evidence/AE_banner_target2_ref.out),
[AE_banner_handback_ref.out](../../../evidence/AE_banner_handback_ref.out)):

1. Write `RUN"AUTOEXEC.BAS` at BUF+10, so BASIC will run the file on its first line. If the file is missing the
   text is cut to `RUN`.
2. TXTTAB-1, (TXTTAB) and (TXTTAB+1) := 0 (an empty program); CURLIN := $FFFF; CNSDFG := $FF.
3. SP := STKTOP.
4. Print CHR$(12) through OUTDO, call $7D31 through CALBAS, then print CR LF and the disk ROM's banner line.
5. Switch the main BASIC ROM back into page 1 with ENASLT.
6. Jump to $4173 with HL = BUF+9, DE = $000C, BC = $00F3, A = 0.

The AUTOEXEC.BAS run itself needs the LOAD chain above: PARD, NODE, MERG, NULO, then BINL for a tokenised file
or GETP, SETF and INDS for an ASCII one. A disk ROM that answers NULO but not the rest stops at "Internal error"
([AE_chanload_zbf.out](../../../evidence/AE_chanload_zbf.out)).

## Addresses BASIC publishes

A disk ROM may rely on these. NEWSTT, ERROR, FRMEVL, FRESTR and CHRGTR were each measured to behave the same on
the reference and on zerobas BASIC; the rest are the standard MSX system addresses.

| name | address | use |
|---|---|---|
| NEWSTT | $4601 | statement exit |
| ERROR | $406F | error exit, E = the code |
| FRMEVL | $4C64 | evaluate an expression at HL; for strings with `FRE("")`, a collection |
| FRESTR | $67D0 | free a string argument |
| CHRGTR | $4666 | next character |
| CALBAS | $0159 | call into BASIC from another slot |
| RDPRIM | $F380 | page 1 back on BASIC at the exits |
| H.RUNC | $FECB | the hand-over hook |
| H.NULO | $FE5D | open a file block |
| H.NTFL | $FE62 | close a file |
| H.FILO | $FE85 | one byte out |
| H.INDS | $FE8A | one byte in |
| FRETOP | $F69B | string-space top |
| TEMPPT | $F678 | temporary-descriptor pointer |
| SAVSTK | $F6B1 | the stack pointer a statement leaves with |
| PTRFIL | $F864 | the current file block, 0 for the screen |

Evidence: [AE_newstt_both.out](../../../evidence/AE_newstt_both.out),
[AE_frmevl_both.out](../../../evidence/AE_frmevl_both.out),
[AE_frestr_both.out](../../../evidence/AE_frestr_both.out),
[AE_chrgtr_both.out](../../../evidence/AE_chrgtr_both.out). The other hook cells' addresses are not stated here.

## DSKI$, DSKO$ and FORMAT

- `DSKI$(d,s)` reads sector s of drive d into the buffer whose address is held at $F351 and returns an empty
  string (LEN 0). `DSKO$ d,s` writes that buffer.
- Errors, the same on all three machines: `DSKI$(0)`, `DSKO$ 0` and `DSKO$ 0,700,1` are "Syntax error"; `DSKO$`
  alone is "Missing operand"; a string drive is "Type mismatch"; drive 2 gives the "Insert diskette for drive B:"
  swap prompt; sector -1 is silent. A floating-point argument of five or more integer digits is "Overflow".
- FORMAT is a statement hook; the menu it prints belongs to the disk interface, not to BASIC: two choices on the
  NMS 1200, four on the CF-3300.

Evidence: [AE_step2_basic.out](../../../evidence/AE_step2_basic.out),
[AE_step2_format.out](../../../evidence/AE_step2_format.out).

## BSAVE and BLOAD

BASIC has no hook for the transfer; its own BSAVE / BLOAD code knows only the cassette. On the reference H.PARD
changes BASIC's stack slot 3 (the word the name's parse returns through) for BSAVE and BLOAD only, and only for a
disk name; OPEN, LOAD, SAVE, FILES and KILL leave it ([AE_pardslot_ref.out](../../../evidence/AE_pardslot_ref.out)).
The parse then returns into the disk ROM with HL on the text past the name, and the disk ROM reads the arguments
itself (FRMQNT), opens file 0 and moves the bytes. Any single character before `:` other than A or B is Bad
drive name, for every file statement. Under the inter-slot call the slot is 3 words above the
handler's entry SP plus the CALLF frame (6 B, or 14 B from an expanded slot).

- BSAVE name, start, end [, exec] [, S]: the file is $FE, start, end, exec (low byte first), then the bytes
  start..end, from VRAM with `,S`. Fewer than two addresses: Syntax error. An end below the start, or a RAM
  save starting below $8000, is Illegal function call before the file is made; a `,S` save may start anywhere
  ([AE_namescout.out](../../../evidence/AE_namescout.out)).
- BLOAD name [, R] [, S] [, offset]: the header's addresses plus the offset; SAVEND ($F87D) := the end, SAVENT
  ($FCBF) := the execution address. A file without the $FE marker: Bad file mode. `,R` runs it with BASIC in
  page 1, then the statement ends.
- Evidence: [AE_binio_ref.out](../../../evidence/AE_binio_ref.out).

## What is not yet measured

- H.DGET's record transfer: where the record lands for GET and how the record number reaches the handler.
- NOFO's exit registers, the meaning of +5 in the block, the rule for +3 and +6 at an append open, and the
  position field's width.
- How a device number from PARD reaches NULO (a `B:` name).
- Which statement causes which GETP in the random file trace.
- MERGE of an ASCII file.
- The hooks the NMS 1200 does not claim: SETF, MERG, SAVE, RSLF, SAVD, FPOS, DEVN, GEND. Only SETF, MERG, SAVE
  and SAVD appear in the traces, as BASIC's own code.
- The error cases of the channel chain (a missing file, a file already open).
