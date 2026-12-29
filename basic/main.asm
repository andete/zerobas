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
et_words:       db      0
                db      " ",EW_ER,"ror",0                       ; ' error'
                db      "Ou",EW_T,"of ",0                       ; 'Out of '
                db      " withou",EW_T,0                        ; ' without '
                db      "v",EW_ER,"flow",0                      ; 'verflow'
                db      "i",EW_LE," ",0                         ; 'ile '
                db      "tr",EW_IN,"g ",0                       ; 'tring '
                db      "Undef",EW_IN,"ed ",0                   ; 'Undefined '
                db      " function",0                           ; ' function'
                db      "Bad f",EW_ILE,"n",0                    ; 'Bad file n'
                db      "F",EW_ILE,"no",EW_T,0                  ; 'File not '
                db      "irect",0                               ; 'irect'
                db      "umb",EW_ER,0                           ; 'umber'
                db      "er",0                                  ; 'er'
                db      "t ",0                                  ; 't '
                db      "in",0                                  ; 'in'
                db      "al",0                                  ; 'al'
                db      "le",0                                  ; 'le'
                db      "Il",EW_LE,"g",EW_AL,0                  ; 'Illegal'

tap_wordin:                                 ; HL = the next two bytes
                call    tap_in
                ld      l,a
                call    tap_in
                ld      h,a
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
CIRCLE_PART     defl    6
                include "basic/circle.asm"
CIRCLE_PART     defl    1
                include "basic/circle.asm"
    ELSE
MCL_PART        defl    15
                include "basic/mcl.asm"
CIRCLE_PART     defl    1
                include "basic/circle.asm"
    ENDIF
                ds      $4000 - $, $00

; This ROM has no cartridge header, and the byte at $4000 must not be $41 ("A"): a cartridge that looks for its own slot
; takes the first one with an "A" there. Puzzle Panic does. tools/check_reloc.py checks the byte.
evnf_not:
; NOT where an operand of another operator begins: `2*NOT 0`, `2+NOT 0=0`, `-NOT 0=1`. The VG-8020
; takes NOT there as at an expression's start (over a whole comparison-level expression) and its
; result is the operand: -2, 2, 1.
; Evidence: evidence/KOP_run1.out.
                inc     hl                  ; past NOT
                call    evnf_rel            ; DE / FAC = the comparison-level operand
                call    get_int16_checked   ; -> int16 (else Overflow), FACTYP 2
                call    neg_de              ; NOT x = -x - 1
                dec     de
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    16
                include "basic/mcl.asm"
    ENDIF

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
; Evidence: evidence/cartentry_probe.out, probes/basic/answers/run_from_top.out.
                ds      $629A - $, $00
ms_runc:
                pop     bc                  ; a program may come with SP = STKTOP: the way back goes under the zero word
                ld      sp,(STKTOP)         ; that runc_reset writes there
                dec     sp
                dec     sp
                push    bc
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

; et_put: the packed text at HL, written out at DE. A byte below a space is a word of et_words, a keyword's token the keyword.
et_put:
                ld      a,(hl)
                inc     hl
                or      a
                ret     z
                jp      m,et_kw
                cp      ' '
                jr      c,et_word
                ld      (de),a
                inc     de
                jr      et_put
et_kw:
                call    kw_text
                jr      et_put
et_word:
                push    hl
                ld      hl,et_words
                call    et_find
                call    et_put
                pop     hl
                jr      et_put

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

; --- cxt: CHRGTR for code outside BASIC, docs/bios/CHRGTR.md. A number in the text is read as a whole, as on the originals: CONSAV := the
; token, CONTYP := the type, CONLO := the value, CONTXT := the text behind it, A = the token and HL = $46E6. The ROM holds two marks there:
; CON_TOKEN gives CONSAV again, and CONX_TOKEN behind it goes on at CONTXT. BASIC's own RST $10 leaves HL on the token in the text.
cxt:
                rst     $10
                push    af
                cp      CON_TOKEN
                jr      z,cxt_con
                cp      CONX_TOKEN
                jr      z,cxt_on
                sub     OCT_TOKEN
                cp      ' '-OCT_TOKEN
                jr      c,cxt_num
                pop     af
                ret
cxt_on:
                pop     af
                ld      hl,(CONTXT)
                dec     hl
                jr      cxt
cxt_num:
                push    de
                push    bc
                ld      a,(hl)
                ld      (CONSAV),a
                push    hl
                inc     hl
                call    tsk_low
                ld      (CONTXT),hl
                pop     de
                or      a
                sbc     hl,de
                dec     hl                  ; the value's bytes: 0 for a digit, else 1, 2, 4 or 8
                ld      b,h
                ld      c,l
                ex      de,hl
                inc     hl
                ld      a,(CONSAV)
                sub     INT_DIGIT_BASE      ; a digit's value; the others write over it
                ld      de,CONLO
                ld      (de),a
                ld      a,c
                or      a
                jr      z,cxt_int
                ldir
                cp      2
                jr      nc,cxt_type
cxt_int:
                xor     a
                ld      (CONLO+1),a
                ld      a,2
cxt_type:
                ld      (CONTYP),a
                pop     bc
                pop     de
                ld      hl,con_marks
cxt_con:
                pop     af
                ld      a,(CONSAV)
                or      a
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    27
                include "basic/mcl.asm"
CIRCLE_PART     defl    3
                include "basic/circle.asm"
    ELSE
MCL_PART        defl    37
                include "basic/mcl.asm"
SCREEN_PART     defl    6
                include "basic/screenmsx1.asm"
MCL_PART        defl    3
                include "basic/mcl.asm"
    ENDIF
                ds      $8000 - $, $00


