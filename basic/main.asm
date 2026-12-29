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
BASIC_ORG:      equ     $2B5E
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
CIRCLE_PART     defl    2
                include "basic/circle.asm"
MCL_PART        defl    38
                include "basic/mcl.asm"
MCL_PART        defl    11
                include "basic/mcl.asm"
MCL_PART        defl    25
                include "basic/mcl.asm"
MCL_PART        defl    53
                include "basic/mcl.asm"
MCL_PART        defl    44
                include "basic/mcl.asm"
MCL_PART        defl    2
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    2
                include "basic/circle.asm"
CIRCLE_PART     defl    7
                include "basic/circle.asm"
CIRCLE_PART     defl    6
                include "basic/circle.asm"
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
; OPEN name [FOR INPUT|OUTPUT|APPEND] AS [#]n. The whole statement is read before anything is opened.
ex_open:
                call    file_name
                ld      a,(hl)
                ld      e,4                 ; D stays the device
                cp      FOR_TOKEN
                jr      nz,opn_as
                rst     $10
                ld      e,1
                cp      INPUT_TOKEN
                jr      z,opn_mode
                inc     e
                cp      OUT_TOKEN
                jr      z,opn_out
                ld      e,8
                ld      bc,opn_app
opn_char:
                ld      a,(bc)
                or      a
                jr      z,opn_as
                cp      (hl)
                jr      nz,opn_wrong
                inc     bc
                rst     $10                 ; blanks may stand inside every word here, as on the VG-8020
                jr      opn_char
opn_out:                                    ; OUTPUT is OUT and PUT
                rst     $10
                cp      PUT_TOKEN
                jr      nz,opn_wrong
opn_mode:
                inc     hl
opn_as:
                push    de                  ; [D = the device, E = the mode]
                dec     hl
                rst     $10
                call    upcase
                cp      'A'
                jr      nz,opn_wrong
                rst     $10
                call    upcase
                cp      'S'
opn_wrong:
                jp      nz,err_syntax
                rst     $10
                call    file_num
                jp      z,err_badfnum_raise ; file 0 is BASIC's own
                pop     bc                  ; C = the mode
                push    de
                push    bc                  ; the first word a disk ROM finds: it takes LEN= only when the device there is a drive
                call    H_NOFO
                ei
                call    stmt_must_end
                pop     de                  ; D = the device, E = the mode
                pop     bc                  ; C = the file number
                ld      a,c
                call    file_open
                jp      exp_done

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
                call    tokenise            ; the rest of the line; DE = its last zero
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
MCL_PART        defl    31
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    31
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
; lh_jphl -- the loaded code of a BLOAD ,R (basic/tapefile.asm), with the registers it gets on every generation.
; Evidence: evidence/tapestart_probe.out.
lh_jphl:
                ld      bc,0
                ld      de,7
                ld      a,b
                add     a,b                 ; F = $40
                jp      (hl)
; --- newstt ($4601): the next statement, for code outside BASIC -------------------
; A Disk BASIC handler leaves a statement by SP := (SAVSTK), HL := past the statement (its ':' or the line's end), `jp $4601`
; (measured on the VG-8020). The address and contract are the MSX2 Technical Handbook's (ch.2); the code is our own.
; Such code may have loaded a program first (a disk ROM's H.BINL sets VARTAB and has the lines relinked at $4253). Then the statement
; runs, and what follows it in memory, a typed line's too.
; Evidence: evidence/AE_fbsavstk_vg.out.
newstt_go:
                push    hl
                ld      hl,(ARYTAB)
                ld      de,(VARTAB)
                rst     $20
                call    c,relink            ; one that left that out: the variables still begin inside its text
                pop     hl
                jp      exec_stmt

; --- str_copy: HL = a string, DE = where -> its bytes copied, DE behind them.
; str_copy_n: only its first C bytes, C not 0.
str_copy:
                ld      a,(hl)
                or      a
                ret     z
                ld      c,a
str_copy_n:
                ld      b,0
                call    pu_deref_body
                ldir
                ret

                include "basic/traps.asm"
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

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    13
                include "basic/mcl.asm"
MCL_PART        defl    14
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    41
                include "basic/mcl.asm"
    ENDIF
                ds      $8000 - $, $00


