; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas — main.asm
; ===========================================================================
; A clean-room MSX1 BASIC, assembled as one contiguous slot-0 image that starts at
; BASIC_ORG in the reclaimed page-0 low region and runs through page 1 (to $7FFF).
; C-BIOS's source includes it (cbios/src/main.asm). This file
; holds BASIC_ORG, a few small routines in the
; low region, and the include list that fixes the order of every other file in
; basic/. See README.md and PROVENANCE.md.
;
; Clean-room discipline: every constant, address, and algorithm in this repo
; is traceable to an allowed source (MSX2 Technical Handbook, MSX Assembly
; Page, hardware datasheets, C-BIOS sources, or this project's own black-box
; oracle observations). Nothing is derived from an MSX-BASIC / GW-BASIC
; disassembly or a reference ROM disassembly. See PROVENANCE.md.
;
; Runtime model: the BIOS's start-up jumps to `init` (basic/interp.asm), which never returns: it scans
; the slots for extension ROMs, then enters the prompt loop (basic/repl.asm), which tokenises each line and
; has the executor dispatch it.
; ===========================================================================

; --- image base --------------------------------------------------------------
; C-BIOS's code ends below BASIC_ORG in page 0, so BASIC is one image from BASIC_ORG
; up to $7FFF. The interpreter is label-based, so this org is the only base-dependent
; site in the source. It is a constant, not a variant selector.
;
; Defined before sysvars.inc, which sites the string-engine RAM layout (STRMAX /
; STRSCR / the temp ring; see docs/spec-basic-string-engine.md §5).
; Each generation has its own: BASIC follows the end of its C-BIOS. The fixed addresses
; further on (the pins) are the same on all.
    IF VDP = TMS99X8
BASIC_ORG:      equ     $2BA8
    ELSE
BASIC_ORG:      equ     $2BFE
    ENDIF

                include "basic/sysvars.inc"
                include "basic/aliases-early.inc"   ; before any use

    IF $ > BASIC_ORG
                db      CBIOS_CODE_RUNS_PAST_BASIC_ORG__MOVE_BASIC_ORG_UP
    ENDIF
                org     BASIC_ORG

; --- reclaimed low region (BASIC_ORG-$3FFF) ------------------------------------
; Tenants here are reached from page 1 by ordinary in-slot calls/jumps. Space left
; below the header is padded $00.
                include "basic/pubent-math.inc"
                include "basic/str-engine.asm"
; basic/input.asm is in main page 1, not here: the low region is needed for BIOS
; bodies, which must be page 0.
                include "basic/float.asm"
                include "basic/float-arith.asm"
                include "basic/dacmath.asm"
                include "basic/strmake.asm"
                include "basic/strspace.asm"
                include "basic/fileitem.asm"
                include "basic/kwpack.inc"
; The KEY trap's BASIC half (es_latch); its event source is C-BIOS's keyboard scan.
; See basic/keytrap.asm.
                include "basic/keytrap.asm"

; outdo_dest: OUTDO's ($0018) destination, after its hook. With PRTFLG non-zero
; OUTDO prints through the printer arm (bios_outdlp, basic/biosfnk.asm), as the
; VG-8020 (TAB columns tracked in LPTPOS). PRTFLG 0 keeps pchar (the screen, or the
; file PTRFIL names). AF is restored
; before either arm.
; Evidence: evidence/XSCANK_run2.out.
outdo_dest:
                push    af
                ld      a,(PRTFLG)
                or      a
                jr      z,odd_scr
                pop     af
                jp      bios_outdlp
odd_scr:
                ; With no file in use the byte goes to CHPUT itself, in page 0, as the VG-8020's
                ; OUTDO does, with every register and F kept. pchar is main page 1,
                ; which a cartridge calling RST 18h from its init does not have mapped.
                ; PTRFIL is only set with BASIC's page 1 in place.
                push    hl
                ld      hl,(PTRFIL)
                ld      a,h
                or      l
                pop     hl
                jr      nz,odd_chan
                pop     af
                jp      CHPUT
odd_chan:
                pop     af
                jp      pchar

; --- the memory layout ---------------------------------------------------------
; Downward from the ceiling, as on the VG-8020: the file blocks with FILTAB's table, two
; bytes, MEMSIZ (the last byte of the string space), the string space, STKTOP (the stack
; below it), the variables. MEMSIZ and STKTOP are worked out here, when CLEAR, MAXFILES or
; the start-up changes something; everything else reads the two cells.

; mem_layout: A = MAXFILES, BC = the string space, DE = HIMEM -> DE = MEMSIZ, HL = STKTOP;
; CF: below 0. With a disk ROM the ceiling can be lower than a HIMEM that CLEAR raised, so
; that BASIC never writes over the ROM's copy of the FAT: H.PHYD is no longer a RET then.
; MSX-DOS 2 keeps the FAT elsewhere, so there HIMEM is the only limit.
mem_layout:
                push    af
                ld      hl,TXTMAX_NODISK
                ld      a,(H_PHYD)
                cp      $C9
                jr      z,mly_ceil
                ld      a,(DOSVER)
                or      a
                jr      nz,mly_ceil
                ld      hl,TXTMAX
mly_ceil:
                pop     af
                or      a
                sbc     hl,de
                add     hl,de               ; CF iff HL < DE, and A kept
                jr      c,mly_top
                ex      de,hl
mly_top:
                ld      de,-FCH_CTXSZ
mly_lp:
                add     hl,de               ; file 0 has a block too
                dec     a
                jp      p,mly_lp            ; (129 to 255, which a cartridge can ask for at $7E6B: file 0's alone, as on the references)
                dec     hl
                dec     hl
                ld      d,h
                ld      e,l
                or      a
                sbc     hl,bc
                ret

; mem_fit: is there room for BC bytes from the program's end to STKTOP = HL (CF as from
; mem_layout)? Keeps DE and HL. If not, Out of memory, with the GOSUB and FOR stack
; emptied and everything else as it was, as on the VG-8020.
; Evidence: probes/basic/basic_probe_memedge.py.
mem_fit:
                jr      c,mft_no
                push    de
                push    hl
                ld      de,(VARTAB)
                sbc     hl,de               ; (CF is clear)
                jr      c,mft_no
                sbc     hl,bc
                pop     hl
                pop     de
                ret     nc
mft_no:
                jp      out_of_memory

; --- ms_todbl (basic/pubent-math.inc's; it sits here for room) -------------------
; $3042: DAC becomes a double by zeroing its last four bytes; VALTYP 8, A = 8. Measured: a single,
; a double and an integer in DAC alike keep DAC+0..3 and lose DAC+4..7.
ms_todbl:
                ld      hl,0
                ld      (DAC+4),hl
                ld      (DAC+6),hl
                jp      fac_is_dbl

                include "basic/paint.asm"

; Low-region overflow guard: it must not reach the words at $4000.
    IF $ > $4000
                db      LOW_REGION_OVERRAN_4000__TRIM_OR_SPLIT
    ENDIF
; Measurement label: low-region free = $4000 - __MEAS_LOW_END. Emits no bytes.
__MEAS_LOW_END:
ex_lfiles:
                ld      bc,err_illegal
                push    bc
                ld      a,1                 ; (`ld` keeps CHRGTR's flags)
                ld      (PRTFLG),a          ; the disk ROM prints through OUTDO
                jp      H_FILE
; ===========================================================================
; Sequential file channel. Verbs:
;   OPEN "name" FOR INPUT  AS #n       open the named file for sequential read
;   OPEN "name" FOR OUTPUT AS #n       create/truncate the file for sequential write
;   OPEN "name" FOR APPEND AS #n       open it for writing at its end
;   LINE INPUT #n, A$                  read one line (to CR) into a string var
;   INPUT #n, v[,v...]                 read fields (to ',' or CR) into numeric or
;                                      string variables
;   PRINT #n, <items>                  write PRINT-formatted items to the file
;   CLOSE [#n]                         close the channel
; PRINT# reuses the screen PRINT item loop, whose bytes `pchar` (basic/print.asm)
; sends to the file PTRFIL names. Every disk channel's
; bytes live in disk.rom (its FCB, one row per channel).
;
; Clean-room: original code; verb *semantics* + the FCB-by-name / sequential
; read+write model from the public MSX-BASIC language reference and the black-box
; CF-3300 DSKIO trace (file-channel-protocol.md §2/§3); the byte stream reuses
; fat.asm. No disassembly. See basic/PROVENANCE.md §file channel.
;
; Divergences (own design, quarantined; documented in PROVENANCE.md):
;   * up to FCH_CEIL channels open at once (FCH_CEIL is 15, the reference's
;     ceiling). Channel numbers are range-checked to MAXF. MAXFILES charges
;     267 B of FRE(0) a channel, the reference's figure
;     (evidence/fcbs12_chancost.out).
;   * a value longer than STRMAX is truncated (the string layer's own limit).

; --- str_gc: FRETOP as high as it can be. Clobbers everything but IY. Runs with interrupts on, in page 0.
; BC = the lowest string that has been moved, where it was; DE = the highest one found below that, IX = its descriptor's end.
str_gc:
                ld      hl,(MEMSIZ)
                ld      (FRETOP),hl
                inc     hl
sgc_next:
                ld      b,h
                ld      c,l
                ld      hl,(TEMPPT)
                ld      (ARYTA2),hl
                ld      hl,TEMPPOOL
                ld      de,(STKTOP)
                call    sgc_run
                ld      hl,(ARYTAB)
                ld      (ARYTA2),hl
                ld      hl,(VARTAB)
                call    sgc_vars
                ; the arguments of the FN calls that run
                ld      hl,PRMSTK
sgc_fn:                                     ; HL = a call's block: [the next one:2][its length:2][the formals]
                ld      (TEMP9),hl
                inc     hl
                inc     hl
                ld      a,(hl)
                inc     hl
                inc     hl
                push    hl
                add     a,l
                ld      l,a
                jr      nc,sgc_fnend
                inc     h
sgc_fnend:
                ld      (ARYTA2),hl
                pop     hl
                call    sgc_vars
                ld      hl,(TEMP9)
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                or      h
                jr      nz,sgc_fn
                ld      hl,(ARYTAB)
sgc_array:
                push    de
                ld      de,(STREND)
                rst     $20
                jr      nc,sgc_move
                ld      a,(hl)
                inc     hl
                inc     hl
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                push    hl
                add     hl,de
                ld      (ARYTA2),hl          ; the next array
                pop     hl
                ld      e,(hl)              ; the number of dimensions, 2 bytes each
                ld      d,0
                inc     hl
                add     hl,de
                add     hl,de
                pop     de
                cp      3
                call    z,sgc_run
                ld      hl,(ARYTA2)
                jr      sgc_array
sgc_move:
                pop     de
                ld      hl,(STKTOP)
                rst     $20
                ret     z                   ; none was found: done
                push    de                  ; [the string]
                ld      c,(ix-2)
                ld      b,0
                ex      de,hl
                add     hl,bc
                dec     hl
                ld      de,(FRETOP)
                lddr
                ld      (FRETOP),de
                inc     de
                ld      (ix-1),e
                ld      (ix+0),d
                pop     hl
                jp      sgc_next

; =============================================================================
; + - * / ^ and the comparisons
; =============================================================================
; --- op_int: HL = the left operand, DE = the right one, both integers; FACTYP 2. C = the operator's id (3..7 + - * / ^,
; or $10 | the relation bits asked for). Out: the result in DE under FACTYP 2, or in DAC under 4 or 8.
; Clobbers A, B, C, DE, HL.
; Evidence: evidence/loopprof_host.out, evidence/loopprof_host.py@75c35e018.
op_int:
                ld      a,c
                sub     PLUS_TOKEN-GT_TOKEN
                jr      nz,opi_sub
                adc     hl,de               ; CF = 0
                jp      pe,opi_undo
opi_ok:
                ex      de,hl
                ret
opi_undo:                                   ; past the integers: HL = the left operand again
                or      a
                sbc     hl,de
                jp      opi_dbl
opi_sub:
                dec     a
                jr      nz,opi_mul
                sbc     hl,de               ; CF = 0
                jp      po,opi_ok
                ; -32768 on the right: the reference's result wraps (`0-cint(-32768)` is -32768,
                ; `32767-cint(-32768)` is -1), and is a double. With `+` it does not wrap.
                ; Evidence: docs/fixpoint8000-msx1-sweep.md §5.4.
                ld      a,d
                xor     $80
                or      e
                ex      de,hl
                jp      z,fac_to_dbl
                ex      de,hl
                add     hl,de               ; the left operand again
                jp      opi_dbl
opi_mul:
                dec     a
                jp      z,opi_times         ; (page 0, for IMULT)
                bit     4,c
                jp      z,opi_dbl           ; `/` and `^` work on doubles
                jp      cmp16_bits

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    14
                include "basic/mcl.asm"
    ENDIF
                ds      $4000 - $, $00

; This ROM has no cartridge header, and the byte at $4000 must not be $41 ("A"): a cartridge that looks for its own slot
; takes the first one with an "A" there. Puzzle Panic does. tools/check_reloc.py checks the byte.
; exc_tape -- exc_hook's for the tape: B = the function, HL = the block, C = the byte to write.
exc_tape:
                ld      a,b
                cp      8
                jp      z,cas_get           ; the next byte
                cp      6
                jp      z,ext_write
                cp      14
                jp      z,ext_eof2
                cp      2
                jp      z,ext_close
                jp      err_illegal         ; LOC, LOF, FPOS


; Interpreter front-end: defines `init`,
; the tokeniser, and the executor.
                include "basic/interp.asm"

; Keyboard line editor + read/eval loop (defines `repl`, `print_string`).
                include "basic/repl.asm"

; Variables: names, targets, stores and the resets.
                include "basic/vars.asm"

; Minimal string-VALUE layer for PRINT/LET (defines `str_eval`, `print_strval`).
                include "basic/strvar.asm"

; 16-bit integer expression evaluator (defines `eval`).
                include "basic/expr.asm"


; The TIME pseudo-variable's write half (defines `ex_time_assign`); the read half is
; a factor in expr.asm. docs/spec-basic-time.md.
                include "basic/time.asm"

; The VPOKE / OUT statement handlers (defines `do_vpoke`, `do_out`).
                include "basic/vdpio.asm"

; The CLEAR statement handler (defines `ex_clear`).
                include "basic/clear.asm"

; DEF USR statement + USR() function (defines `ex_def`, `ev_usr`).
                include "basic/usr.asm"
; DEF FN / FN. Needs `eval`, `str_eval` and the typed variable store, so it is
; main-resident in page 1.
                include "basic/deffn.asm"

; The PRINT statement (defines `ex_print`, `print_crlf`).
                include "basic/print.asm"

; PRINT USING formatted output (defines `ex_print_using`; uses basic/numtext.asm
; + pchar + the string layer), so it follows print.asm in the include order.
                include "basic/printusing.asm"

; CLS and the end of KEY LIST (ex_cls, key_list).


; The PLAY(n) function; the statement is in basic/mcl.asm.
                include "basic/play.asm"

; Interrupt traps (docs/spec-basic-interrupt-traps.md): the BASIC side. The events
; come from C-BIOS's timer interrupt and keyboard scan (and STOP from rp_break);
; `call trap_init` runs in ier_done + run_prog.

; PSET, PRESET, POINT, the sprites, VDP(n) and BASE(n).
                include "basic/graphics.asm"

; LIST, LLIST and the text of a stored line.
                include "basic/list.asm"

; Loader-side FAT12 engine over the standard DSKIO ($4010) sector interface (defines
; `fat_io_open`/`fat_io_getbyte`/`fat_io_create`/`fat_io_putbyte`/`fat_io_close` + the
; FAT12 substrate). The disk verbs in bload.asm / cload.asm / save.asm call this, so
; it is assembled before them.
                include "basic/fat.asm"

; $629A, "clear as RUN does", for a compiled program in a cartridge: TXTTAB, VARTAB, MEMSIZ and STKTOP are the caller's. The files are
; closed, the variables, strings and frames gone, H.RUNC, H.CLEA, H.LOPD, H.STKE and H.FINP called. Out: SP = STKTOP - 2, HL =
; TXTTAB - 1, A = 0.
; Evidence: evidence/cartentry_probe.out.
                ds      $629A - $, $00
ms_runc:
                call    runc_reset
                pop     bc
                ld      sp,(SAVSTK)
                push    bc
                ld      hl,(DATPTR)         ; the end byte before the program
                xor     a
                ret

; file_tab: a word for each file's block, the first right behind the table and FCH_BLKSZ
; from one to the next, as the CF-3300 has it after MAXFILES=2; NULBUF = 9 into file 0's block. A disk ROM finds the blocks here.
; NEW, RUN and a bare CLEAR leave the table where it is, as on the references: a cartridge has it elsewhere.
; Keeps BC. Out: HL = NULBUF.
; Evidence: evidence/AE_bfiles_tab.out, evidence/cartentry_probe.out.
file_tab:
                push    bc
                ld      hl,(MAXF)           ; a byte
                ld      h,0
                ld      b,l
                inc     hl                  ; how many files, file 0 too
                add     hl,hl
                ld      de,(FILTAB)
                add     hl,de
                ex      de,hl               ; DE = file 0's block, HL = the table
                push    de
ftf_lp:
                xor     a
                ld      (de),a              ; no file is open
                ld      (hl),e
                inc     hl
                ld      (hl),d
                inc     hl
                push    hl
                ld      hl,FCH_BLKSZ
                add     hl,de
                ex      de,hl               ; DE = the next block
                pop     hl
                dec     b
                jp      p,ftf_lp            ; (above 128: file 0's alone)
                pop     de
                ld      hl,9
                add     hl,de
                ld      (NULBUF),hl
                pop     bc
                ret
                include "basic/poke.asm"
                include "basic/soundstmt.asm"  ; SOUND
                include "basic/catalias.asm"    ; V$=V$+X's variable slot

; INPUT.
                include "basic/input.asm"
                include "basic/tape.asm"     ; the tape: a file's header, CSAVE, CLOAD

; RUN.
                include "basic/cload.asm"
                include "basic/tapefile.asm" ; BSAVE and BLOAD on tape, a text file on tape

; The statements of Disk BASIC, and the open files.
                include "basic/files.asm"
                include "basic/basicrom.asm" ; a BASIC-program cartridge at boot

; Random-access record verbs: FIELD / LSET / RSET. Builds on the file-channel manager
; (fch_use / fch_check) in files.asm and the string layer, so it follows files.asm +
; strvar.asm.
; The event-trap statements: ex_on / ex_ff_stmt reach them by `jp`; nothing falls
; into or out of them.
                include "basic/trapstmt.asm"
                include "basic/field.asm"

; CALL FORMAT (defines `ex_call`/`ex_call_us`; the menu is resident, the sector
; build/write bulk has its own write path, see basic/format.asm).
; It reuses fat.asm's resident layer, so it follows fat.asm + files.asm.
                include "basic/format.asm"
                include "basic/extdev.asm"

; Stored numbered-line program: storage, NEW, RUN (defines `dispatch_line`).
                include "basic/program.asm"

; The errors' texts
                include "basic/errtext.asm"

; $7E6B, MAXFILES's layout, for a compiled program in a cartridge: A = the number of files; HIMEM, and MEMSIZ - STKTOP as the size of
; the string space, are the caller's. Out: HL = NULBUF, SP = STKTOP - 2.
; Evidence: evidence/cartentry_probe.out.
                ds      $7E6B - $, $00
ms_maxf:
                call    maxf_set
; lay_files: the stack anew under STKTOP, and only then the files' table: it may come where the stack was. Keeps BC.
lay_files:
                pop     de
                ld      hl,(STKTOP)
                dec     hl
                dec     hl
                ld      sp,hl
                push    de
                jp      file_tab



; exc_hook -- ext_call's (basic/extdev.asm) for a file on GRP:, CRT:, LPT: or CAS:
exc_hook:
                call    H_GEND
                or      a
                jp      z,exc_open
                cp      4
                jp      z,gp_dev            ; GET and PUT: 58
                ld      b,a
                call    blk_dev
                cp      3
                jp      z,exc_tape
                ld      e,a
                ld      a,b
                cp      6
                ret     c                   ; CLOSE
                jp      nz,err_illegal
                jp      exc_write

; --- DSKI$(d,s): read sector s into the buffer; the VALUE is "" ------------------
; Reached from ev_optab; dsk_core is in the
; low region (basic/str-engine.asm). The reference returns the empty string (its
; descriptor points at a ROM constant) and leaves the data in the buffer named by
; DSKBUF_PTR; this does the same with STRSCR at length 0.
; H.DSKI is called as MS-BASIC calls it: at the token, HL on it, A = it. The disk
; ROM reads `(d,s)`, the sector, and returns past this routine's `call` with HL
; past `)` (hk_dski).
; Evidence: evidence/AE_sliceB_hooks2.out.
str_dski:
                call    dski_hook           ; HL = the text past `)`
                ei                          ; a CALLF returns with interrupts OFF
                push    hl                  ; the cursor past the operand
                ld      hl,STR_EMPTY
                jp      str_ptr_done


; --- overflow guard: the image must not overrun the $8000 ceiling ----------
; $8000 is the top of slot-0 page 1. Past it the pad below would be a negative `ds`,
; which pasmo assembles as a warning with exit 0 (a truncated ROM). So assert
; first: on overflow this references an undefined symbol, forcing a clean ERROR
; whose name is the diagnostic. The remedy is to make the code
; smaller. Two checks: a moderate overrun
; leaves $ in $8001-$FFFF (first); a catastrophic one wraps $ past 64 KB back below
; the org (second).
    IF $ > $8000
                db      BASIC_IMAGE_OVERRAN_8000_CEILING__TRIM_IT
    ENDIF
    IF $ < BASIC_ORG
                db      BASIC_IMAGE_WRAPPED_PAST_64K__FEATURE_FAR_TOO_LARGE__SPLIT_IT
    ENDIF

; Measurement label: page-1 free = $8000 - __MEAS_PAGE1_END. Emits no bytes; read
; from the sym by check_reloc.py.
__MEAS_PAGE1_END:

; --- pad to the $8000 page ceiling -----------------------------------------
; The rest of page 1 is $00.
; --- for_push: the value in hand onto the stack in the loop's type, 2 or 8 bytes. Out: A = its sign in bit 7, Z = it is 0,
; HL = the text behind it. Clobbers BC, DE.
for_push:
                call    for_type
                cp      2
                jr      z,fpu_int
                call    vsf_float_coerce    ; a single variable's loop: the limit and the step are rounded to a single too
                call    dac_dbl
                pop     bc
                ld      hl,DAC+7
                ld      a,4
fpu_lp:
                ld      d,(hl)
                dec     hl
                ld      e,(hl)
                dec     hl
                push    de
                dec     a
                jr      nz,fpu_lp
                or      e                   ; the lead byte: 0, or the sign in bit 7
                jr      fpu_end
fpu_int:
                call    fac_to_int_strict
                pop     bc
                push    de
                ld      a,d
                or      e
                ld      a,d
fpu_end:
                push    bc
                ld      hl,(TEMP2)
                ret

; RUN name, LOAD name [,R] and MERGE name.
ex_run_file:                                ; HL = the name
                or      1
                push    af
                call    lod_name
                dec     e                   ; $FF: run it
                jr      lod_opt
ex_merge:
                xor     a                   ; Z = MERGE, NZ = LOAD and RUN
ex_load:
                or      a
                push    af                  ; a disk ROM's loader looks at this word
                call    lod_name
lod_opt:
                call    skip_comma
                jr      z,lod_run
                call    stmt_must_end
                ld      a,1                 ; NLONLY's: file 0 stays open while it is read
                jr      lod_open
lod_run:
                pop     af
                push    af
                jp      z,err_syntax        ; MERGE has no `,R`
                ld      a,'R'
                call    opt_letter
                ld      e,$FF
                ld      a,$81               ; and with ,R the other files too
lod_open:
                ld      (NLONLY),a
                push    de
                ld      e,1
                call    file_open0
                pop     de
                ld      a,e
                ld      (FILNAM),a          ; the mark the end of the file looks at
                ld      hl,(PTRFIL)
                ld      de,7
                add     hl,de
                bit     7,(hl)
                jr      z,lod_lines
                pop     af                  ; a program in tokens: the disk ROM's, which doesn't come back for LOAD and RUN
                jr      z,lod_badmode
                push    af
                call    H_BINL              ; without a disk ROM it is read like any other: a cartridge's device that sets the bit counts on it
                jr      lod_lines
lod_badmode:
                xor     a
                call    fch_do_close_ch
                jp      gp_bfm              ; Bad file mode
lod_lines:
                pop     af
                call    nz,new_prog
                ld      e,0
                call    fch_use
                call    curlin_direct
repl_file:
                jp      repl_quiet          ; the prompt reads the lines

; --- ex_on: ON <expr> GOTO/GOSUB <line>[,<line>...] -------------------------
; Evaluates expr (1-based index N). Finds the Nth branch target in the
; comma-separated $0E list and branches (GOTO) or calls (GOSUB) to it.
; N=0 or N > count of targets falls through to the next statement.
; Source: public MSX-BASIC language reference (ON...GOTO/GOSUB semantics).
ex_on:
                cp      ERROR_TOKEN         ; ON ERROR GOTO / GOTO 0
                jp      z,ex_on_error       ; (not an <expr> ON...GOTO/GOSUB list)
                call    ms_ongotp
                jp      c,ex_on_expr
                ld      a,b                 ; B = how many lines its list may have, C = where in TRPTBL the first goes
                add     a,a
                add     a,b
                add     a,low (ZTRAP+1)
                ld      b,c
                ld      c,a
; ON KEY / STRIG / STOP / SPRITE / INTERVAL GOSUB: each line goes into its event's entry of TRPTBL, and an empty place
; in the list clears one.
; Evidence: docs/spec-traps-t3-key.md, docs/spec-traps-t2-strig.md.
                rst     $10
                rst     $08
                db      GOSUB_TOKEN
one_lp:
                dec     hl
                rst     $10
                push    bc
                ld      de,0
                call    is_lref
                jr      nz,one_put
                call    lref_bc
                push    hl
                call    goto_find
                ex      de,hl
                pop     hl
one_put:
                pop     bc
                push    hl
                ld      h,high ZTRAP
                ld      l,c
                ld      (hl),e
                inc     hl
                ld      (hl),d
                inc     hl
                inc     hl
                ld      c,l
                pop     hl
                call    skip_comma
                ret     nz
                djnz    one_lp
                jp      err_syntax          ; one line too many

; --- ptr_get: the variable or array element named at HL, made if it does not exist ---
; in:  HL = the name's first letter.
; out: DE = its value (a string: its descriptor), A = its type, HL past the reference and the blanks behind it.
; Clobbers BC, IX.
ptr_get:
                call    vnk_paren           ; BC = the name, (FACTYP) = its type; Z: `(` follows
                jr      z,ptg_ary
ptg_scalar:                                 ; FOR's, which takes no element: BC, (FACTYP) as var_name_key leaves them
                push    hl
                call    var_alloc_or_find
                ex      de,hl
                pop     hl
                jr      ptg_type
ptg_ary:
                call    ary_op0_vt          ; makes the array on its first use
ptg_type:
                ld      a,(FACTYP)
                ret

; cas_sel -- A = 0 (1200) / 1 (2400) -> the five bytes of that speed into the active set at $F406, as both references do for SCREEN ,,,n
; and CSAVE ,n. The tables are seeded at boot. HL kept; A, F, BC, DE clobbered.
; Evidence: evidence/cstables.out.
cas_sel:
                push    hl
                ld      hl,CS240_LOW
                or      a
                jr      nz,css_cp
                ld      hl,CS120_LOW
css_cp:
                ld      de,ACT_LOW
                ld      bc,5
                ldir
                pop     hl
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
CIRCLE_PART     defl    7
                include "basic/circle.asm"
MCL_PART        defl    9
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    50
                include "basic/mcl.asm"
MCL_PART        defl    52
                include "basic/mcl.asm"
MCL_PART        defl    43
                include "basic/mcl.asm"
    ENDIF
                ds      $8000 - $, $00


