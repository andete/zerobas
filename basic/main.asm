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
BASIC_ORG:      equ     $2C15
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

; outdo_dest: OUTDO's ($0018) destination, after its hook: the file PTRFIL names; else the printer (bios_outdlp,
; basic/biosfnk.asm, TAB columns tracked in LPTPOS) when PRTFLG is not 0; else the screen. A file comes first: LFILES
; can leave PRTFLG set, and the PRINT # behind it goes to its file all the same, as on the references.
; AF is restored before each arm.
; Evidence: evidence/XSCANK_run2.out, probes/basic/answers/prtflg.out.
outdo_dest:
                push    af
                push    hl
                ld      hl,(PTRFIL)         ; only set with BASIC's page 1 in place
                ld      a,h
                or      l
                pop     hl
                jr      nz,odd_chan
                ld      a,(PRTFLG)
                or      a
                jr      nz,odd_prt
                pop     af
                ; CHPUT itself, in page 0, as the VG-8020's OUTDO does, with every register and F kept. pchar is main
                ; page 1, which a cartridge calling RST 18h from its init does not have mapped.
                jp      CHPUT
odd_prt:
                pop     af
                jp      bios_outdlp
odd_chan:
                pop     af
                jp      pchar

; --- the memory layout ---------------------------------------------------------
; Downward from the ceiling, as on the VG-8020: the file blocks with FILTAB's table, two
; bytes, MEMSIZ (the last byte of the string space), the string space, STKTOP (the stack
; below it), the variables. MEMSIZ and STKTOP are worked out here, when CLEAR, MAXFILES or
; the start-up changes something; everything else reads the two cells.

; mem_layout: A = MAXFILES, BC = the string space, DE = HIMEM -> DE = MEMSIZ, HL = STKTOP;
; CF: below 0. With a disk ROM (H.PHYD is no RET then) a HIMEM of TXTMAX to TXTMAX_ALL - 1 counts as TXTMAX, so that
; BASIC stays below the ROM's copy of the FAT and the disk goes on working, as on the references. From TXTMAX_ALL on
; the program gets all of it, and the disk ROM refuses the disk statements. MSX-DOS 2 keeps the FAT elsewhere.
; Evidence: evidence/clearhigh_ref.out.
mem_layout:
                push    af
                ld      hl,TXTMAX_NODISK
                ld      a,d
                cp      TXTMAX_ALL / 256
                jr      nc,mly_ceil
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

; tap_ins -- B bytes (0 = 256) from the tape to HL. HL is behind them.
tap_ins:
                call    tap_in
                ld      (hl),a
                inc     hl
                djnz    tap_ins
                ret

; INSTR([p,]a$,b$) -> the 1-based place of b$ in a$, from place p (1) on; 0 if it is not there. The first argument's
; type tells the forms apart. a$ is held as one word (str_hold) while b$ is evaluated. Entered with HL on the token.
ev_f_instr:
                rst     $10
                rst     $08
                db      '('
                call    ev_logic
                rst     $28
                jr      nz,efi_place
                ld      de,1
                push    de                  ; [p]
                jr      efi_have_a
efi_place:
                call    get_byte_arg
                call    err_ill_0
                push    de                  ; [p]
                rst     $08
                db      ','
                call    ev_arg
                call    str_only
efi_have_a:
                push    hl
                call    str_hold            ; HL = the word that keeps a$
                ex      (sp),hl             ; [p][a$]
                rst     $08
                db      ','
                call    ev_arg
                rst     $08
                db      ')'                 ; before the look at the type
                call    str_only
                ; Nothing is evaluated after b$, so its descriptor is used where it is.
                ex      (sp),hl
                pop     de                  ; the text
                pop     bc                  ; C = p
                push    de
                call    str_two             ; HL = a$'s descriptor, DE = b$'s
                call    instr_search        ; HL = the 1-based match, or 0
                ex      de,hl
                pop     hl
                jp      set_factyp2

; ===========================================================================
; String compare: the six relational operators on two string
; operands (spec-basic-string-compare.md). ev_rel (expr.asm) factors a comparison
; into "requested bits" (relop_bit + the compound-form merge) AND'd against an
; "actual bit" (1=less/2=equal/4=greater) from the two operands, as cmp16_bits
; does. This substitutes one thing: an unsigned-byte string comparator
; (str_cmp_bits) producing that same 1/2/4 encoding, plus a type-mismatch signal
; when a string meets a non-string.
;
; Clean-room: original code. Comparison semantics (unsigned byte-by-byte,
; shorter-is-less, case-sensitive, §2) are the standard MSX-BASIC string-ordering
; contract (public language reference), checked black-box on the Philips VG-8020
; (probes/basic/basic_probe_str_cmp.py). The relation-bit encoding is zerobas's own
; (matches cmp16_bits, expr.asm). No disassembly.
; ===========================================================================

; --- DSKO$ d,s: write the sector buffer to sector s --------------------------
; (docs/spec-basic-dskio.md.)
; H.DSKO is called as MS-BASIC calls it (HL past DSKO$, A = its byte): the disk ROM
; parses, writes and leaves through NEWSTT, as KILL (ex_kill). Unclaimed (no disk
; ROM): Illegal function call, before any argument is read.
                ; Evidence: evidence/AE_sliceB_hooks.out.

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
CIRCLE_PART     defl    7
                include "basic/circle.asm"
MCL_PART        defl    48
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    11
                include "basic/circle.asm"
MCL_PART        defl    9
                include "basic/mcl.asm"
MCL_PART        defl    33
                include "basic/mcl.asm"
    ENDIF
                ds      $4000 - $, $00

; This ROM has no cartridge header, and the byte at $4000 must not be $41 ("A"): a cartridge that looks for its own slot
; takes the first one with an "A" there. Puzzle Panic does. tools/check_reloc.py checks the byte.
; out_scr without its hook
scr_plain:
                xor     a
                ld      (PRTFLG),a
; out_scr's end: PRINT goes to no file
out_nofile:
                xor     a
                ld      (PTRFIL),a
                ld      (PTRFIL+1),a
                ret

; --- op_rel2: FACTYP := 2; DE := -1 when the relation A (1 <, 2 =, 4 >) is one of those asked for in C, else 0.
; Clobbers A, B. A comparison's op_int, op_dbl or str_cmp_bits returns here.
op_rel2:
                ld      b,a
                call    set_factyp2
                ld      a,b
                ld      de,0
                and     c
                ret     z
                dec     de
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
; fch_use -- file E in use: PTRFIL := HL = its block; A = its mode. Not open: ERR 59.
fch_use:
                ld      a,e
                call    ms_blkptr
                jp      z,err_notopen_raise
                jp      H_SETF              ; A = the mode, HL = the block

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

; --- print_comma_zone: pad with spaces to the next 14-column tab zone -------
; From a column on, a new line comes instead: CLMLST on the screen (the last zone that fits; 242 below WIDTH 14), 238 on the printer. A file has
; no limit, whatever the width. Clobbers A, B, C.
; Evidence: probes/basic/answers/comma.out; docs/cursor-vg8020-characterization.md §5.
print_comma_zone:
                call    sink_col            ; A = the sink's column, B = its limit
                jr      nc,pcz_mod          ; a file
                cp      b
                jp      nc,print_crlf
pcz_mod:
                sub     14
                jr      nc,pcz_mod
                neg                         ; spaces to the next zone (1..14)
                ld      b,a
pcz_pad:
                ld      a,' '
                rst     $18                 ; screen, printer or file; preserves BC
                djnz    pcz_pad
                ret

; A field takes the next value. [the format][state][cursor][2 words]
pu_field:
                pop     af
                pop     af
                pop     hl
                dec     hl
                rst     $10                 ; Z: the statement ends here
                jr      z,pu_last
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
                jr      z,pu_strval             ; a string field: any width
                ld      a,b
                add     a,c
                cp      25
                jp      nc,err_illegal          ; the value is worked out by now. Evidence: probes/basic/answers/usingwide.out
                ld      a,l                     ; num_fmt's format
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
                cp      13
                call    z,cr_col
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
                call    err_ill_0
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

                ds      $8000 - $, $00


