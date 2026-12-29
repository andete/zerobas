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
BASIC_ORG:      equ     $2B54
    ELSE
BASIC_ORG:      equ     $2BED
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
; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    21
                include "basic/mcl.asm"
MCL_PART        defl    52
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    4
                include "basic/circle.asm"
    ENDIF
                ds      $4000 - $, $00

; This ROM has no cartridge header, and the byte at $4000 must not be $41 ("A"): a cartridge that looks for its own slot
; takes the first one with an "A" there. Puzzle Panic does. tools/check_reloc.py checks the byte.
; The word at $4002 is where zerobas's disk ROM starts BASIC again (disk/kernel-basent.asm).
                dw      0
                dw      init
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
                call    hrunc
                call    run_reset
                pop     bc
                ld      sp,(SAVSTK)
                push    bc
                ld      hl,(DATPTR)         ; the end byte before the program
                xor     a
                ret

; mem_set: DE = MEMSIZ, HL = STKTOP. Keeps both, and BC. PRMDRV, where the chain of FN calls begins, never changes.
; The files' table goes with them, FILTAB = MEMSIZ + 2; file_tab fills it, once the stack is not where it comes.
mem_set:
                push    hl
                ld      hl,PRMSTK
                ld      (PRMDRV),hl
                ld      h,d
                ld      l,e
                ld      (MEMSIZ),hl
                inc     hl
                inc     hl
                ld      (FILTAB),hl
                pop     hl
                ld      (STKTOP),hl
                ret

; file_tab: a word for each file's block, the first right behind the table and FCH_BLKSZ
; from one to the next, as the CF-3300 has it after MAXFILES=2; NULBUF = 9 into file 0's block. A disk ROM finds the blocks here.
; NEW, RUN and a bare CLEAR leave the table where it is, as on the references: a cartridge has it elsewhere.
; Keeps BC. Out: HL = NULBUF.
; Evidence: evidence/AE_bfiles_tab.out, evidence/cartentry_probe.out.
file_tab:
                push    bc
                ld      a,(MAXF)
                ld      b,a
                ld      l,a
                ld      h,0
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

; --- ex_restore: RESTORE [<line>] --------------------------------------------
; Set the DATA position to the program start, or to a given line. The optional
; line arrives as the $0E line-number reference (branch_lineno tokenises it).
ex_restore:
                jr      z,ers_bare
                cp      LINENO_TOKEN        ; not $0D: the VG-8020 raises 8 for a RESTORE pointer
                ld      bc,0                ; anything else (`RESTORE X`) is line 0, as on the references
                call    z,lref_bc           ; BC = the line
                push    hl                  ; keep the exec cursor
                call    goto_find
                jr      restore_done
ers_bare:
                push    hl
                ld      hl,(TXTTAB)          ; HL = the program start
restore_done:
                dec     hl                  ; the zero in front of the line: READ searches from there
                ld      (DATPTR),hl
                pop     hl
                ret

; --- BEEP: the BIOS's BEEP, which stops the music and resets the PSG and PLAY's settings (GICINI), as on the
; references. On MSX2 it sounds what SET BEEP chose.
; Evidence: evidence/soundreset_probe.out.
ex_beep:
                push    hl
                call    BEEP
                pop     hl
                ret

; relink: every line's link anew, then the variables start behind the program (MS-BASIC's $4253 too). A line's end is found by its tokens, for
; a constant may hold a 0. relink_from: only from the line at HL on.
relink:
                ld      hl,(TXTTAB)
                call    relink_from
                jp      vars_reset

; A field takes the next value. [the format][state][cursor][2 words]
pu_field:
                pop     af
                pop     af
                pop     hl
                dec     hl
                rst     $10                 ; Z: the statement ends here
                jr      z,pu_last
                ld      a,d
                or      a
                jr      z,pu_narrow             ; a string field: any width
                ld      a,e
                add     a,c
                cp      25
                jp      nc,err_illegal
pu_narrow:
                pop     af
                ld      a,c
                ld      c,d
                ld      d,e
                ld      e,a
                push    bc                      ; [the format][what is left, num_fmt's format]
                push    de
                call    eval_any                ; (an integer is in DE)
                pop     bc                      ; the columns and the places
                ex      (sp),hl
                push    hl                      ; [the format][cursor][what is left, num_fmt's format]
                ld      a,l
                or      a
                jr      z,pu_strval
                call    num_fmt
                call    print_string
                jr      pu_sep
pu_strval:
                call    str_only
                ld      e,b
                ld      hl,(STRPTR)
                ld      b,(hl)
                call    pu_deref_body
                ld      a,e
                or      a
                jr      nz,pu_strlp
                ld      e,b
                or      b
                jr      z,pu_strend
pu_strlp:                                       ; E columns, B characters
                ld      a,b
                or      a
                ld      a,' '
                jr      z,pu_strput
                ld      a,(hl)
                inc     hl
                dec     b
pu_strput:
                rst     $18
                dec     e
                jr      nz,pu_strlp
pu_strend:
                call    str_release_top
pu_sep:
                pop     bc
                pop     hl
                dec     hl
                rst     $10                 ; Z: the statement ends here
                ld      c,1
                jr      z,pu_state
                inc     c
                cp      ';'
                jr      z,pu_sepok
                cp      ','
                jp      nz,err_syntax
pu_sepok:
                inc     hl
pu_state:
                ld      a,c
                push    af
                push    hl                      ; [the format][state][cursor]
                ld      a,b
                or      a
                jp      nz,pu_resume
pu_end:                                         ; the format's end
                pop     hl
                pop     af
                or      a
                jp      z,err_illegal
                push    af
                dec     hl
                rst     $10                 ; Z: the statement ends here
                jp      nz,pu_again
pu_last:                                        ; no value left: [the format][state]
                pop     af
                or      a
                jp      z,req_operand           ; there was none at all
                dec     a
                call    z,print_crlf
                ex      (sp),hl
                call    str_drop                ; the format's temporary goes
                pop     hl
                jp      exp_done

; Z: the statement ends at HL.

pu_next:
                inc     hl
                dec     b
; A = the character at HL, 0 when the format is at its end (B = 0).
pu_char:
                ld      a,b
                or      a
                ret     z
                ld      a,(hl)
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    12
                include "basic/mcl.asm"
MCL_PART        defl    50
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    14
                include "basic/mcl.asm"
MCL_PART        defl    42
                include "basic/mcl.asm"
    ENDIF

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
                ld      (STRPTR),hl
                jp      sfi_done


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
                jr      lod_open
lod_run:
                pop     af
                push    af
                jp      z,err_syntax        ; MERGE has no `,R`
                ld      a,'R'
                call    opt_letter
                ld      e,$FF
lod_open:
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

; file_line -- a line of the text in file 0 into LINEBUF, and into the program. A line that is too long goes on as another one. At the end
; the file is closed, and FILNAM's first byte says whether the program runs.
file_line:
                call    H_DSKC
                ld      hl,LINEBUF
fll_byte:
                push    hl
                call    arl_getbyte
                pop     hl
                jr      c,fll_end
                cp      $0A
                jr      z,fll_byte
                cp      $0D
                jr      z,fll_line
                ld      c,a
                ld      a,l
                cp      low (LINEBUF+LINEMAX)
                jr      nz,fll_put
                push    bc
                call    fll_store
                pop     bc
                ld      hl,LINEBUF
fll_put:
                ld      (hl),c
                inc     hl
                jr      fll_byte
fll_line:
                call    fll_store
                jp      repl_quiet
fll_end:
                ld      a,l
                cp      low LINEBUF
                jr      z,fll_close
                call    fll_store           ; the last line has no Return
                call    H_MAIN
fll_close:
                xor     a
                call    fch_do_close_ch
                call    scr_plain           ; no file is in use any more
                ld      a,(FILNAM)
                or      a
                jp      nz,run_prog
                jp      repl

; --- dispatch_line: decide what to do with the freshly read LINEBUF ----------
; Called by the REPL after read_line. Leading digit -> store/replace/delete a
; numbered line; anything else -> direct execution.
; Tail-calls into a handler that returns to the REPL.
dispatch_line:
                ld      hl,LINEBUF
                call    skipsp_test
                ret     z                   ; blank line -> nothing to do, no prompt
                cp      '0'
                jr      c,dl_cmd
                cp      '9'+1
                jr      c,dl_store          ; leading digit -> numbered line
dl_cmd:
                ; direct mode: crunch the whole line and execute it now, RUN and NEW as any other
                ; docs/spec-basic-direct-ctrl.md §3: the typed line runs as a line of its own
                ; through the run loop, so GOTO, RETURN and NEXT work from it.
                call    dl_crunch           ; an error here ends the line before it starts
                xor     a
                ld      (AUTFLG),a          ; a command ends an AUTO, one that is refused does not
                ld      hl,KBFMIN           ; the `:` before the line
                push    hl
                call    H_DIRD              ; a typed line is about to run
                call    isflio              ; (no file is in use here)
                pop     hl
                ld      sp,(SAVSTK)         ; takes back room a CLEAR gave; unwinds to the REPL at end of line
                jp      es_typed
dl_store:
                call    parse_lineno        ; HL -> first digit; BC = number, HL at the
                                            ; body (parse_lineno eats the one separator
                                            ; blank itself, so no skip_spaces here)
                ; A typed line number past 65529 is refused (as both references): `Syntax error`,
                ; nothing stored, ERR reads 2. parse_lineno stops in front of the digit that would
                ; pass it, so a digit is left at HL then and only then.
                ld      a,(hl)
                sub     '0'
                cp      10
                jr      nc,dl_lnok
                call    curlin_direct
                jp      err_syntax
dl_file:                                    ; a line of a text file, HL on its number: what is left
                call    parse_lineno        ; of a number past 65529 begins the body
dl_lnok:
                push    de                  ; [the line's number]
                push    hl
                call    curlin_direct       ; an error in storing the line is a typed line's
                pop     hl
                call    tokenise            ; the rest of the line; DE = behind it
                pop     bc
                push    de
                ld      hl,KBFMIN
                call    H_DIRD              ; the line is crunched, as for one that runs
                ; AUTLIN is the number of the next line, with or without an AUTO, as on the references. An AUTO
                ; ends where there is none, past LINENO_CEIL, and does not store a line without text.
                ; Evidence: evidence/autocells_probe.out.
                ld      hl,(AUTINC)
                add     hl,bc
                jr      c,dl_last
                ld      (AUTLIN),hl
                ld      de,-(LINENO_CEIL+1)
                add     hl,de               ; CF set = past it
dl_last:
                ld      hl,AUTFLG
                ld      a,(hl)
                jr      nc,dl_next
                ld      (hl),0
dl_next:
                pop     de
                or      a
                jr      z,dl_put            ; no AUTO: a number alone deletes the line
                ld      a,(TOKBUF)
                or      a
                ret     z
dl_put:
                jp      store_line          ; (basic/linestore.asm)

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    19
                include "basic/mcl.asm"
MCL_PART        defl    11
                include "basic/mcl.asm"
MCL_PART        defl    6
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    23
                include "basic/mcl.asm"
MCL_PART        defl    24
                include "basic/mcl.asm"
MCL_PART        defl    36
                include "basic/mcl.asm"
    ENDIF
                ds      $8000 - $, $00


