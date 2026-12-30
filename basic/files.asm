; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; files.asm -- the main-ROM side of the Disk BASIC file-channel verbs, plus a number of
; other main page 1 routines.
; The disk work itself is done by disk.rom; what is here is
; the head of each verb and the plumbing around it:
;   * the crossings into the disk ROM: chan_gate / chan_gate_bare (the presence gate
;     the channel verbs share), hook_call;
;   * the channel table and its helpers: fch_use, fch_check,
;     fch_do_close_ch, fch_close_all;
;   * the statement heads ex_files / ex_lfiles, ex_kill, ex_name,
;     ex_copy, ex_new / new_prog, ex_line, ex_input / input_common,
;     ex_strig_stmt;
;   * the BASIC-service entries for code outside BASIC (zb_frmevl, zb_chrgtr,
;     zb_frestr, zb_error) and basicint_6cf3, at a fixed address;
;   * variable and array access shortcuts (ev_f_keyed, var_load_fac,
;     ary_resolve_fast).
;
; FILES / LFILES -- list the root-directory file names.
;
;   FILES  ["[drive:]pattern"]   list the root directory on the SCREEN
;   LFILES ["[drive:]pattern"]   list it on the PRINTER, one entry per line
;
; Output format (black-box, real National CF-3300 Disk BASIC v1.0): each entry
; renders as the 8.3 name in a fixed 12-char field -- 8-char name (space-padded) +
; '.' + 3-char extension (space-padded). Deleted ($E5) and volume/sub-dir entries
; are skipped; the listing stops at the first free ($00) directory slot. The two
; verbs differ (docs/spec-basic-lfiles.md):
;   * FILES  packs as many fields as fit the active text width, separated by a
;     single space, wrapping on the live cursor column (CSRX) against the active
;     width (LINLEN), so it gives 2 per line at WIDTH 29 and scales to any width;
;   * LFILES prints one entry per line, each field followed by a trailing space
;     and CR/LF, with no wrap arithmetic: the wrap reads the SCREEN cursor and
;     width, and a printer moves neither.
;
; Evidence: docs/lptverb-msx1-characterization.md §4, §4.2 (empty volume
; `File not found`, both references).
; A filespec argument filters with 8.3 '*'/'?' wildcards; no match prints nothing
; and raises ERR 53 `File not found`, for FILES as well. An empty, mounted, writable
; volume takes the same arm.
;
; The walk, the names on the screen and the errors are the disk ROM's (hk_files): here is only the call of its hook.
;
; Without a disk ROM FILES is Illegal function call.
;
; Clean-room: original code. FILES/LFILES *semantics* + the 8.3 field layout and
; the one-entry-per-line printer form from the MSX-BASIC language reference and
; black-box CF-3300 observation; the FAT12 directory walk reuses the engine's
; primitives (read_sector, in basic/fat-prim-body.inc,
; + the on-disk directory-entry layout, Microsoft FAT
; spec). No disassembly. See file-channel-protocol.md and basic/PROVENANCE.md
; §FILES.

tap_wordout:                                ; the two bytes of HL
                ld      a,l
                call    tap_out
                ld      a,h
                jp      tap_out

; --- num_base: the digits behind `&H`, `&O` or `&B`, HL on the `&`. out: as val_read, always an integer.
num_base:
                inc     hl
                call    nr_char             ; blanks may stand before the letter
                inc     hl
                ld      bc,$0410            ; B = the bits of a digit, C = the base
                cp      'H'
                jr      z,nb_go
                ld      bc,$0308
                cp      'O'
                jr      z,nb_go
                ld      bc,$0102
                cp      'B'
                jr      z,nb_go
                ld      a,2
                scf
                ret
nb_go:
                ld      de,0
nb_digit:
                ld      a,(hl)
                call    upcase
                sub     '0'
                jr      c,nb_end
                cp      10
                jr      c,nb_value
                sub     'A'-'0'-10
                cp      10
                jr      c,nb_end
nb_value:
                cp      c
                jr      nc,nb_end
                push    bc
                ex      de,hl
nb_shift:
                add     hl,hl
                jr      c,nb_over
                djnz    nb_shift
                or      l
                ld      l,a
                ex      de,hl
                pop     bc
                inc     hl
                jr      nb_digit
nb_over:
                pop     bc
                ld      a,6
                ret                         ; CF set
nb_end:
                ld      a,2
                ld      (FACTYP),a
                or      a
                ret

; --- num_read: a number without a sign at HL. out: as val_read. Blanks between its characters are passed over, those
; behind it are not. DE = where the point stands: the value is 0.<digits> times 10^DE; B = how many digits, from the
; first that is not 0; C = what was seen:
NRF_POINT       equ     0                   ; a `.`
NRF_INTEGER     equ     1                   ; `%`: bits 1 to 3 are the type's own number, 2, 4 or 8
NRF_SINGLE      equ     2                   ; `!`
NRF_DOUBLE      equ     3                   ; `#` or a D exponent
NRF_EXP         equ     4                   ; an exponent
NRF_MINUS       equ     7                   ; the exponent's sign

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
CIRCLE_PART     defl    8
                include "basic/circle.asm"
    ELSE
MCL_PART        defl    24
                include "basic/mcl.asm"
    ENDIF
; --- hstke / hrunc: call H.STKE ($FEDA) / H.RUNC ($FECB), every register kept ---
; Software hands BASIC work through these hooks (MemMan's installer points H.STKE at
; its own code and restarts BASIC; a stock disk ROM patches H.RUNC in its INIT and
; rebuilds BASIC's memory layout from there). H.STKE is called on CLEAR, NEW, LOAD,
; RUN, a typed program line and an error, and once at the start of BASIC after the
; banner; never on a direct statement, GOTO, STOP, CONT or END. H.RUNC is called on
; NEW, a typed program line and RUN, and once in the cold start after the cartridge
; scan; not on CLEAR, MAXFILES, a direct statement or a direct error.
; Every register is kept: a hook may clobber anything, and the call sites sit
; mid-routine with live registers.
hrunc:
                push    hl
                ld      hl,H_RUNC
                jr      hook_call
; err_clean -- an error: the pool of temporary strings is empty, for the message or the handler, as on the references; then fn_none.
err_clean:
                ld      hl,TEMPPOOL
                ld      (TEMPPT),hl
                jp      fn_none
hstke:
                push    hl
                ld      hl,H_STKE
hook_call:
                push    af
                push    bc
                push    de
                call    hook_jp
                pop     de
                pop     bc
                pop     af
                pop     hl
                ret
; --- str_release_top: release a consumed temporary ---------------------------
; If STRPTR is the newest temp-stack entry, pop it, as the reference frees a
; temporary its consumer has used up. The descriptor's bytes are untouched (its GC-
; root status ends, and a body at the heap's edge moves FRETOP past it, but no byte
; is written), so a caller that reads STRPTR right after (LEN's length, ASC's first
; byte) still reads the right value as long as nothing allocates in between.
; Preserves HL, DE, BC, IX. Clobbers A, F.
; Evidence: evidence/tempst_probe.py.
str_release_top:
                push    hl
                push    de
                ld      hl,(STRPTR)
                call    str_drop
                jr      nz,srt_keep         ; not the newest: it stays
                ; A body at the heap's edge is given back at once, as the reference's FRETOP does. A temporary's body is its own.
                ; Evidence: evidence/strtemp_probe.py.
                ld      a,(hl)              ; A = len
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                dec     de                  ; DE = the byte below the body
                ld      hl,(FRETOP)
                sbc     hl,de               ; CF is clear: RST $20 found them equal
                jr      nz,srt_keep         ; not the edge: waits for a collection
                add     a,e
                ld      l,a
                adc     a,d
                sub     l
                ld      h,a                 ; HL = the body's last byte
                ld      (FRETOP),hl
srt_keep:
                pop     de
                pop     hl
                ret

; --- pnum_fit: wrap a number item that does not fit the screen line ------------
; A PRINT number item that does not fit the rest of the screen line goes to the
; next one whole (measured on the VG-8020 and CF-3300). Only the space behind it may
; wrap alone. The test: the text past
; LINLEN from BASIC's column (TTYPOS, which CLS leaves alone) -> CR LF first, at column 1 too, for a number wider than
; the line. The screen only (no printer, no file). Evidence: probes/basic/answers/wide_numbers.out.
; in: HL = the number's text, 0 at its end. Kept.
pnum_fit:
                call    isflio
                ret     nz                  ; a file: not here
                ld      a,(PRTFLG)
                or      a
                ret     nz                  ; the printer: nor there
                call    text_len
                ld      b,a
                ld      a,(TTYPOS)          ; columns already used
                add     a,b
                ld      c,a
                ld      a,(LINLEN)
                cp      c
                ret     nc                  ; it fits
                jp      print_crlf

; MS-BASIC's file-name parse ($6A0E), which a disk ROM's FILES calls (CALBAS): the name is a string
; expression at HL; out as ms_fname (FILNAM, HL past the expression, A = D = the drive).
; Measured: evidence/AE_nmscalbas_ref.out.
                include "basic/strjoin.asm"
exc_write:                                  ; exc_hook's byte: E = the device
                ld      a,c
                dec     e
                jp      m,pch_grp           ; the graphics screen, the byte in C
                jp      z,CHPUT
                jp      bios_outdlp         ; the printer: a TAB as spaces, LPTPOS counted, a failure raised
                ds      $6A0E - $, $00
ms_namfil:                                  ; $6A0E
                jp      file_name
; --- zb_frestr: FRESTR ($67D0), for code outside BASIC: VALTYP must be 3, or Type mismatch; DAC+2 = a string's descriptor,
; which goes if it is the newest temporary. Out: HL = the descriptor. Clobbers A, DE.
zb_frestr:
                rst     $28
                jp      nz,err_type
                ld      hl,(DAC+2)
; --- str_drop: HL = a string: if it is the newest temporary, it goes (Z). Keeps HL; clobbers A, DE.
; H.FRET finds the string in DE, as on the references (evidence/hooksweep.py).
str_drop:
                ex      de,hl
                call    H_FRET
                ld      hl,(TEMPPT)
                dec     hl
                dec     hl
                dec     hl
                rst     $20
                ex      de,hl
                ret     nz
                ld      (TEMPPT),hl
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
MCL_PART        defl    22
                include "basic/mcl.asm"
MCL_PART        defl    35
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    5
                include "basic/circle.asm"
    ENDIF
vlf_found_int:
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ret
; --- var_load_fac: BC = the name, FACTYP = the type -> DE = an integer or FAC = a float,
; as ev_f_float leaves a literal. An unset variable reads back as 0 (MSX auto-init).
; Clobbers A, B, C, D, E, H, L.
var_load_fac:
                call    var_find_typed
                ld      a,(FACTYP)
                jr      c,vlf_value
                xor     a                   ; never set: 0 in every type. A real's zero is its lead byte
                ld      (FAC),a             ; (docs/spec-basic-faczero.md §5)
                ld      de,0
                ret
; Evidence: tools/dupspan_indep.py.
; MS-BASIC's "the block of file A" location ($6A6D): in A = the file number; out HL = its block, A = the
; mode byte at it, flags `and a`'s (Z: not open), BC kept. A disk ROM's LOF / LOC (the NMS 1200's) calls it
; (CALBAS). Measured on the reference: evidence/AE_nmscalbas_ref.out. H.GETP is called.
; Body: ms_get (basic/nisrc.inc). The blocks around it are ordered to put a boundary here.
                ds      $6A6D - $, $00
ms_filidx:                                  ; $6A6D
                jp      ms_get
; vlf_value: A = type (2/4/8), HL = a value field -> FACTYP = A, DE = the int16
; (type 2) or FAC = the float. ev_f_arr (arrays.asm) joins
; here with an array element's address.
vlf_value:
                ld      (FACTYP),a
                cp      2
                jr      z,vlf_found_int
                ld      c,a                 ; C = byte count (4 single / 8 double)
                ld      b,0
                ld      de,FAC
                ldir                        ; HL = value field (source), DE = FAC
                ret

; --- the arrays (docs/concepts/variables.md) ---------------------------------
; An array between ARYTAB and STREND is
;   type, name (2), length of the rest (2), number of dimensions, one size (2) per dimension, elements
; A size is the highest subscript + 1, the LAST dimension's first; the first subscript varies fastest.

; ary_apply: ary_parse_call's second half, reached by a jump once the closing parenthesis is read.
; B = the number of subscripts, DE = the text cursor, the last subscript on top of the stack, under them the name and the type:op word,
; then the return address. Finds the array; DIM makes it (Redimensioned array if it exists) and any other use
; makes one of 11 elements a dimension; then the subscripts give the element.
; out: HL = the text cursor, DE = the element's address, (FACTYP) = its type. Clobbers AF', BC, IX.
; Meanwhile A' = the number of subscripts, and the cursor waits in the name's place.
ary_apply:
                ld      l,b
                ld      h,0
                ld      a,l
                ex      af,af'
                add     hl,hl
                add     hl,sp
                ld      c,(hl)
                ld      (hl),e
                inc     hl
                ld      b,(hl)              ; BC = the name
                ld      (hl),d              ; [the cursor]
                inc     hl
                ld      a,(hl)
                ld      (DIMFLG),a
                inc     hl
                ld      a,(hl)
                ld      (FACTYP),a
                call    ary_find
                jp      nc,ary_new          ; (basic/input.asm)
                ld      a,(DIMFLG)
                or      a
                jr      z,ary_elem
                ld      a,10                ; Redimensioned array
                jr      ary_raise
ary_oor:
                ld      a,9                 ; Subscript out of range
ary_raise:
                jp      raise_now

; HL = the array. Every subscript must be under its size: place = place * size + subscript.
ary_elem:
                ld      de,5
                add     hl,de
                ex      af,af'
                cp      (hl)
                jr      nz,ary_oor
                inc     hl                  ; HL = the last dimension's size
                ld      de,0                ; DE = the place so far
arye_lp:
                ex      af,af'
                pop     bc                  ; the subscript
                push    de
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      a,c
                sub     e
                ld      a,b
                sbc     a,d
                jr      nc,ary_oor
                ex      (sp),hl             ; [the next size]
                ld      a,h
                or      l
                jr      z,arye_add
                push    bc
                call    mul16x16_32
                pop     bc
arye_add:
                add     hl,bc
                pop     de
                ex      de,hl
                ex      af,af'
                dec     a
                jr      z,arye_size
                jr      arye_lp
; --- gfx_mode_gate: a drawing statement needs SCREEN 2 or 3 -----------------
; (docs/spec-basic-lineerr.md.) The ordering rule:
;
;   a graphics statement moves the work area to the point its mandatory
;   arguments resolve to, and refuses a wrong SCREEN mode immediately after
;   that -- after every fault the mandatory arguments can raise, and before the
;   first optional argument is looked at.
;
; Measured on the VG-8020 and the CF-3300 at all five verbs that have a precheck:
; in SCREEN 0 `PSET((Q$<5),21)` is ERR 13 and `PSET(20,21),0*(1/0)` is ERR 5, so
; the gate lies strictly between the coordinate and the colour; the second also
; leaves GRPACX/GRPACY and GXPOS/GYPOS on (20,21), so the work-area write lies
; before the gate. The same holds for LINE, for CIRCLE across its two mandatory
; arguments (a bad radius is ERR 13, a bad colour ERR 5) and for PAINT.
;
; parse_coord and coord_first (basic/pubent-coord.inc) move the work area; the gate is called behind them, and for
; CIRCLE behind the radius. That site gates on every int request, not just the first: gating twice is the same as
; gating once (the second test can only pass).
;
; BC, DE and HL are all preserved --
; every caller still holds the cursor in HL, and PSET's caller still needs the
; point in BC/DE for its own range test. Clobbers A only.
gfx_mode_gate:
                call    text_mode               ; carry: SCREEN 0/1
                ret     nc
                jp      err_illegal            ; SCREEN 0/1 -> Illegal function call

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

dr_line:                                    ; DRAW's
                call    H_DOGR
                jp      gr_c_line
                ds      $6AFA - $, $00
                jp      ms_open0            ; $6AFA: file 0 opened for a disk ROM (basic/program.asm)
arye_size:
                ld      a,(FACTYP)         ; the element's size
                ld      b,a                 ; HL is behind the last bound: element 0
arye_mul:
                add     hl,de
                djnz    arye_mul
                ex      de,hl               ; DE = the element
ary_done:
                pop     hl                  ; the cursor
                pop     bc                  ; the type and the op
                ret

; MS-BASIC's "close file A" location: a disk ROM's BINS calls it (CALBAS) once the program is written, the
; NMS 1200's among them. Body: ms_close_a (basic/pubent-getbyt.inc).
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

; ev_hook: H.EVAL, for an operand that is neither a number nor a variable: A = its first byte, HL on it. An extension that takes it drops
; the word under the hook and returns as one for H.ATTR does.
ev_hook:
                ld      bc,evh_done
                push    bc
                call    H_EVAL
                pop     bc
                ret

fn_len:
                call    fn_str
                ld      a,(hl)
                jp      ev_ret_e
                ds      $6B24 - $, $00
                jp      ms_close_a          ; $6B24
; inp_inlin / inp_qinlin -- LINE INPUT's and INPUT's typed line (basic/input.asm). Ctrl-C or Ctrl-STOP breaks and does not come back.
; With a program from a cartridge (BASROM), or a STOP trap, it counts as an empty line.
inp_inlin:
                call    INLIN
                jr      inp_brk
inp_qinlin:
                call    QINLIN
inp_brk:
                ret     nc
                ld      a,(BASROM)
                or      a
                ret     nz
                push    hl
                call    stop_trap           ; basic/program.asm
                pop     hl
                jp      nz,iscntc           ; the trap hears of CTRL-STOP now, not of CTRL-C
                ld      hl,(SAVTXT)         ; CONT asks again
                jp      rp_break

; dl_crunch -- the line in LINEBUF becomes the direct one, crunched in TOKBUF.
dl_crunch:
                call    curlin_direct
                ld      hl,LINEBUF
                ld      de,0                ; H.CRUN's line number
                jp      tokenise

; --- new_prog: clear the stored program (NEW) --------------------------------
; Empty program = a $0000 link word at the text base. Clobbers A, HL.
; (new_prog's body is in basic/files.asm.) NEW is the only thing that clears TRON;
; the tail `jp vars_reset` rebases both the scalar region (ARYTAB = VARTAB) and the
; array area's "no arrays" sentinel (docs/concepts/variables.md;
; docs/spec-basic-arrays-slice4b-scalar-reloc.md §3b).

; --- REM, ' and DATA: on to the line's end byte, or to DATA's `:` outside quotes. Run or skipped (tok_skip), it is the same text.
; The bytes decide, as on the VG-8020: a 0 inside a REM ends the line there. BC and DE kept.
ex_rem:
                push    bc
                xor     a
                ld      b,a
                ld      c,a
                cpir
                dec     hl
                pop     bc
                ret

; Fixed address $6CF3: games drop BLOAD,R's return address and `jp $6CF3`, the reference's continuation,
; which then runs the rest of the statement as a `ret` would. Ours is load_handoff's tail (lh_back).
; --- ev_f_nonlet_far: a factor that is no letter, no literal token ---------------
; `&` goes to evnl_fin, the operand tokens to their arms, and anything else to evnl_digits, for a digit or a
; missing operand.
; Evidence: evidence/basicint_probe.out.
ev_f_nonlet_far:
                cp      '&'                 ; `&B101` stays text in the line
                jp      z,evnl_fin
; The operand tokens that are not in ev_optab: HL on the token.
                cp      TIME_TOKEN          ; $CB -> TIME (JIFFY as an UNSIGNED word)
                jp      z,ev_f_time
                cp      INPUT_TOKEN         ; INPUT$: a `$` follows the token
                jp      z,str_eval_maybe_inputd
                cp      VDP_TOKEN           ; $C8 -> VDP(n) (graphics G8, graphics.asm)
                jp      z,ev_f_vdp
                cp      BASE_TOKEN          ; $C9 -> BASE(n) function
                jp      z,ev_f_base
                cp      PLAY_TOKEN          ; $C1 -> PLAY(n) background-queue status
                jp      z,ev_f_play
                cp      SPRITE_TOKEN        ; SPRITE$: a `$` follows the token
                jp      z,ev_f_sprite
                jp      evnl_digits
; mem_boot: the start-up's layout under HIMEM, 200 bytes of string space. As the VG-8020 has it at HIMEM $F380 and $DF95
; alike: MEMSIZ = HIMEM - $218, STKTOP = MEMSIZ - 200, SAVSTK = STKTOP - 2, FILTAB = MEMSIZ + 2. A disk ROM reads these at
; H.RUNC to lay out the memory under the HIMEM it lowers. Out: HL = STKTOP. It writes no zero word there (ctl_reset): a disk
; ROM asks for the version line with its stack at STKTOP.
; Evidence: evidence/AE_hrunc_when.out, evidence/AE_nmshost_sysdata.out, evidence/stke_memman.out.
mem_boot:
                ld      a,(MAXF)
                ld      bc,200
                ld      de,(HIMEM)
                call    mem_layout
                call    mem_set
                push    hl
                dec     hl
                dec     hl
                ld      (SAVSTK),hl
                call    heap_reset          ; the string space
                call    file_tab
                pop     hl
                ret
; $6B9C: an extension's loader comes here when it has put a program in tokens in memory: file 0 is in use again, and the prompt
; reads the rest of it, usually nothing.
                ds      $6B9C - $, $00
                xor     a
                call    ms_blk
                ld      (PTRFIL),hl
                jp      repl_quiet
; --- auto_num: the number of the next line, for AUTO --------------------------
; docs/spec-basic-editverb.md §3.3. AUTFLG becomes the character behind the number: a space, or `*` when
; the line exists. The line is read from column 1 on, so the number is part of it; dispatch_line drops the
; `*`. Clobbers all.
auto_num:
                ld      de,(AUTLIN)
                push    de
                call    list_num
                pop     bc
                call    find_line_bc        ; CF set = that line exists
                ld      a,' '
                jr      nc,an_mark
                ld      a,'*'
an_mark:
                ld      (AUTFLG),a
                rst     $18
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    41
                include "basic/mcl.asm"
MCL_PART        defl    18
                include "basic/mcl.asm"
MCL_PART        defl    52
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    2
                include "basic/mcl.asm"
MCL_PART        defl    31
                include "basic/mcl.asm"
    ENDIF
; fn_dskf -- DSKF(d)'s evaluator side. in: DE = the drive. out: DE = the free clusters, FACTYP 2.
fn_dskf:
                call    get_byte_arg
                ; The body is in disk.rom as `hk_dskf`; this is the argument hand-off and the call.
                ; H.DSKF is called as MS-BASIC calls it, so one disk ROM serves both BASICs: the drive
                ; EVALUATED in DAC+2 with VALTYP 2, the answer back in DAC, from a routine whose `call`
                ; word the handler drops (dskf_hook). An argument error is raised before this point.
                call    zf_int
                call    set_factyp2         ; VALTYP 2
                call    dskf_hook           ; the handler returns past it, the count in DAC
                ld      de,(FAC+2)          ; DE = free cluster count
                ret
; MS-BASIC's close-all location; the body is ms_clsall (basic/pubent-ptrget.inc, where there is room).
; --- usr_setslot: USRTAB[A] = DE -------------------------------------------
; Clobbers A, HL. (Caller guards the token cursor.)
;
; The index add is 8-bit: the index is 0..9 (usr_index clamps it to the
; digit tokens), so the offset is 0..18, and USRTAB's low byte $9A + 18 = $AC stays
; inside the page. H is left as USRTAB's own (ev_usr has the same sequence). The
; assert below fails the build if USRTAB moves to a low byte above $ED.
    IF (low USRTAB) + 18 > 255
                db      USRTAB_TOO_CLOSE_TO_A_PAGE_END__8BIT_SLOT_INDEX_WOULD_CARRY
    ENDIF
usr_setslot:
                add     a,a                 ; index * 2 (0..18)
                ld      hl,USRTAB
                add     a,l                 ; low byte only -- cannot carry (assert)
                ld      l,a                 ; HL = slot address
                ld      (hl),e
                inc     hl
                ld      (hl),d
                ret
                ds      $6C1C - $, $00
ms_ptrfil0:                                 ; $6C1C
                jp      ms_clsall

; fch_mode_class -- file E, for EOF, LOF and LOC: HL = its block, A = its mode. Not open: ERR 59, trappable. Keeps DE and IX. The
; caller has refused file 0 (fch_check).
; Evidence: docs/spec-basic-chan-notopen-err59.md; measured on the CF-3300
; (a never-opened channel raises 59 and traps).
fch_mode_class:
                ld      a,e
                push    de
                call    ms_get              ; HL = the block
                pop     de
                jp      z,err_notopen_raise ; ERR 59, trappable
                ret
                include "basic/nisrc.inc"
                include "basic/strstore.asm"
lg_imp:         cpl
                or      e                   ; IMP = (NOT a) OR b
                ret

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

ext_write:                                  ; exc_tape's byte
                ld      a,c
                jp      cas_wbyte
                ds      $6CF3 - $, $00
basicint_6cf3:
                jp      lh_back

                include "basic/fileopen.inc"

; --- LINE: disambiguate LINE INPUT (file/console) from graphics LINE ------
; Evidence: docs/spec-basic-graphics-g3.md §7, measured §11.1.
; After the LINE token, an INPUT token ($85) means LINE INPUT; anything else (the graphics
; forms all begin with '(' ($28), '-' ($F2) or STEP ($DC)) is a graphics LINE.
; --- INPUT #n, A$  (file form only) ----------------------------------------
                ; eval_byte_arg raises a fault in the channel-number expression here, before
                ; the field is read, as the reference does: a string, an out-of-range value, a
                ; Division by zero.
ex_line:
                cp      INPUT_TOKEN         ; LINE must be followed by INPUT ...
                jp      nz,ex_line_gfx      ; else it's a graphics LINE (graphics.asm)
                rst     $10
                cp      '#'
                jp      nz,lin_console      ; from the keyboard (basic/input.asm)
                call    inp_chan
                call    str_target_parse
                push    hl
                push    de                  ; [the cursor][the target]
                ld      c,0
                call    file_item
                pop     de
                call    buf_string
                pop     hl
                jr      inp_done
ex_input:
                cp      '#'
                jp      nz,inp_console
                call    inp_chan
inf_lp:                                     ; `INPUT #n` takes a list of variables
                call    ptr_named
                push    hl
                push    de                  ; [the cursor][the target]
                ld      c,','
                cp      DEFTBL_STR
                jr      z,inf_go
                ld      c,' '
inf_go:
                push    af
                call    isflio              ; its hook for each, and once more behind the last, as on the references
                call    file_item
                pop     af
                jr      z,inf_str
                push    af                  ; [the target's type]
                ld      hl,BUF
                call    val_read            ; `12X` in a file is 12, `1E99` Overflow
                jp      c,raise_error
                pop     af
                pop     hl
                call    var_store_val
                jr      inf_got
inf_str:
                pop     de
                call    buf_string
inf_got:
                pop     hl
                call    skip_comma
                jr      z,inf_lp
                call    isflio
inp_done:
                jp      exp_done            ; no file in use any more; the next statement

; inp_chan -- `#n,`: the file to read from, in PTRFIL. 61 on a RANDOM file, 52 on one open FOR OUTPUT or APPEND.
; Evidence: evidence/chdir_run.out.
inp_chan:
                call    chan_use
                dec     a                   ; it must be open for INPUT (1)
                ret     z
                jp      inp_notin
; --- ev_f_arr: array-element rvalue  A(i[,j...])  --------------------------
; BC=key, (FACTYP)=type, HL=cursor at '(' on entry (reached from ev_f_name,
; expr.asm, right after var_name_key; ev_f reaches that only for a plain
; letter, never a function token, so a '(' after a plain name is a subscript).
; Resolves via ary_op0_vt (op=RESOLVE, auto-dim on read), then loads
; FACTYP and FAC or DE like var_load_fac's value-field read.
; An error in a subscript or in the resolve raises and does not return here.
ev_f_arr:
                call    ary_op0_vt     ; HL=cursor, DE=elem_addr
                push    hl
                ex      de,hl               ; HL = elem addr = the value field (DE dead)
                ld      a,(FACTYP)
                call    vlf_value           ; var_load_fac's value-field read:
                pop     hl                  ; FACTYP, then DE = int16 or FAC
                ret

; =============================================================================
; String arrays (docs/spec-basic-arrays-slice3-strings.md).
; A string element is a 3-byte descriptor, stored like a string variable's. What is
; here is the glue at the two dispatch sites, reached from page-1 call sites through a
; `$`-name-followed-by-`(` peek (interp.asm's ex_let_str, basic/strvar.asm's
; ev_f_svar), both built on ary_op0_vt.
; =============================================================================

; --- ex_cont: CONT statement -- resume a STOPped / broken program ------------
; If a CONT resume point is live (recorded by cont_record at the last run stop,
; and not invalidated by RUN / NEW / CLEAR / a program edit), restore CURLIN and
; go on at OLDTXT. Otherwise report "Can't CONTINUE".
; Reached as a direct-mode statement from the REPL.
; CONT does not consume the resume point (docs/spec-basic-cont-record.md §2.1): a second bare CONT
; re-resumes the
; same point, and after a run that has finished that point is the $0000 end
; marker, so it resumes past the end, runs nothing and returns silently to Ok.
ex_cont:
                ld      hl,(OLDTXT)
                ld      a,h
                or      l
                jr      z,ex_cont_no        ; nothing to continue
                ; The control stack is as the run left it. go_stmt drops what is after CONT on the typed
                ; line, as the VG-8020 does.
                ld      de,(OLDLIN)
                ld      (CURLIN),de
                jp      go_stmt
ex_cont_no:
                ld      a,17                ; Can't CONTINUE, an ordinary error, typed or not
                jp      raise_error         ; (as the VG-8020). Evidence: evidence/contusr_run.out.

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

    IF DEFINED TURBOR_BASIC
                slot0_page1_code            ; C-BIOS's, which has to be in page 1
    ENDIF
; exc_open -- OPEN on GRP:, CRT:, LPT: or CAS:, the end of exc_hook (basic/main.asm); here for room
exc_open:
                ld      a,d
                inc     a
    IF DEFINED TURBOR_BASIC
                jp      z,pdf_badname       ; no cassette
    ELSE
                jp      z,fop_cas
    ENDIF
                ld      a,e
                and     2+4                 ; the screens and the printer: out, or no mode at all
                jp      z,pdf_badname
                ld      (hl),e
                ret
                ds      $6E41 - $, $00
ms_bakuback:                                ; $6E41: past MS-BASIC's H.BAKU call (basic/fileitem.asm)
                jp      din_bk

; --- sid_byte: INPUT$'s next byte: a file's, or without a file the next key ---------
; Source: CHGET $009F, the BIOS "wait for a character" entry (MSX2 Technical Handbook BIOS list); page 0,
; mapped throughout. The keyboard has no end (CF clear), and CHGET does not echo, as on both references.
sid_byte:
                ld      hl,(PTRFIL)
                ld      a,h
                or      l
                jp      nz,arl_file
                call    CHGET
                push    af
                call    ckcntc              ; CTRL-STOP: the break; CTRL-C is a key
                pop     af
                or      a                   ; CF=0: never the end
                ret

; BSAVE and BLOAD. MS-BASIC has the return of their name parse at $6E95 and $6EC9: a disk ROM knows the statement by that word (H.PARD's
; stack word 3) and puts its own there. What comes back here is for the tape. Below it, where the disk ROM's `ret` goes: the rest of the line.
; Measured on MSX BASIC 1.0 and 2.x (evidence/AE_pardret_ref.out).
; NLONLY is a published cell: bit 7 leaves all files open (LOAD and RUN with ,R), bit 0 file 0 (a load is going on).
; Evidence: evidence/nlonly_probe.out.
; fch_close_all -- close every open channel (flushing OUTPUT ones), unless NLONLY says not to; bare CLOSE enters at fch_close_any. Used by bare
; CLOSE and by MAXFILES (which reinitialises the channel table). Guard HL caller-
; side (CALSLT). Clobbers everything.
fch_close_all:
                ld      a,(NLONLY)
                rla
                ret     c
fch_close_any:
                ld      a,(MAXF)            ; from the last down to 1, as on the references: that is the order in which their last sectors
fcla_lp:                                    ; get a place on the disk. Evidence: evidence/closeorder_probe.out.
                or      a
                jr      nz,fcla_one
                ld      a,(NLONLY)
                rra
                ret     c                   ; file 0 is being loaded, and PTRFIL stays: a LOAD in ASCII stores a line and reads on
                xor     a
                jp      fch_do_close_ch
fcla_one:
                push    af
                call    fch_do_close_ch
                pop     af
                dec     a
                jp      p,fcla_lp
                ret

; --- KILL "name" -- delete a file -------------------------------------------
; The body is `hk_kill` in disk.rom, reached through H_KILL. The hook is called the
; way MS-BASIC does: HL = the text past the token, A = its first byte (CHRGTR's).
; The disk ROM does the rest: the names (FRMEVL / FRESTR), the errors (ERROR), the
; exit (NEWSTT). A claimed cell never returns here; an unclaimed one is a bare `ret`,
; so with no disk ROM the verb answers ERR 5 before any filename is evaluated.
; See basic/PROVENANCE.md §KILL.
; --- NAME "old" AS "new" -- rename a file -----------------------------------
; The body is `hk_name` in disk/kernel.asm, reached through H_NAME, with the same
; hook protocol as KILL. The disk ROM looks the OLD file up first, then evaluates
; the NEW name (`NAME"X.DAT"AS 5` is ERR 53 with the old file absent, ERR 13 with it
; present; docs/spec-basic-dkname.md). See basic/PROVENANCE.md §NAME.
; Evidence: evidence/nameexist_probe.py@75c35e018, evidence/sweep_tranche65.py@75c35e018.

; file_close0 -- the prompt closes file 0 when it is still open, as the references do after the error's text. A file that was
; being written is closed as a random one (mode 4): what is in its record goes to the disk, no Ctrl-Z behind it. When that is an
; error too (a full disk), the second time only marks it closed.
; Evidence: evidence/saveerr_probe.out.
file_close0:
                xor     a
                call    ms_blk
                ret     z
                sub     4
                jr      z,fc0_mark
                cp      $FE                 ; 2, less the 4
                jr      nz,fc0_close        ; one that is read
                ld      (hl),4
fc0_close:
                xor     a
                jp      fch_do_close_ch
fc0_mark:
                ld      (hl),a
                ret

fpw_half:                                   ; y := y / 2, CF = its lowest bit
                ld      hl,MATH_N+1
                srl     (hl)
                dec     hl
                rr      (hl)
                ret

                ds      $6E92 - $, $00
bsv_name:                                   ; (from ex_bsave, basic/filestmt.asm)
                call    file_name
                inc     d                   ; $6E95
                jp      tap_bsave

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

                ds      $6EC6 - $, $00
ex_bload:
                call    file_name
                inc     d                   ; $6EC9
                jp      tap_bload
; inp_question -- `? ` and the typed line. Out: HL = the comma in front of it, Z: nothing but blanks. Does not come back
; from Ctrl-C and Ctrl-STOP.
inp_question:
                call    inp_qinlin          ; basic/basicrom.asm
                push    hl
                rst     $10
                or      a
                pop     hl
                ret

; --- ex_wait: WAIT port,mask[,xor] -------------------------------------------
; Spin until `(INP(port) XOR xor) AND mask` is non-zero.
; `mask = 0` never terminates, on the reference too: that is the documented
; behaviour (WAIT blocks on a hardware line), not a bug to guard.
; Registers in the loop: D = mask, E = xor, C = port.
;   in:  HL -> the WAIT token (the stmt_table contract, as for ex_out)
ex_wait:
                call    eval_addr           ; DE = port (checked, as OUT's is)
                call    vdp_comma_byte      ; BC = the port, DE = the mask
                push    bc
                push    de                  ; the mask is not optional; both bytes 0..255: `WAIT 1,256` is
                                            ; error 5, `WAIT 256*256,1` error 6
                                            ; Evidence: evidence/t6enum_b9.out.
                ld      e,d                 ; E = the xor: 0 when it is left out
                dec     hl
                rst     $10
                jr      z,wt_go             ; two-argument form
                rst     $08                 ; else a comma, checked before the wait
                db      ','
                call    eval_byte_arg       ; DE = xor, 0..255 (`WAIT 1,1,256` is 5)
wt_go:
                pop     bc
                ld      d,c                 ; D = the mask
                pop     bc                  ; C = the port number
wt_lp:
                in      a,(c)
                xor     e
                and     d
                ret     nz                  ; HL = the text behind, untouched since
                call    ckcntc              ; CTRL+STOP ends a wait that never comes true
                jr      wt_lp

                ds      $6EF4 - $, $00
                jp      ms_bload_end        ; $6EF4: a disk ROM goes on here after a BLOAD (basic/program.asm)

; OPEN, CLOSE, MAXFILES, SAVE, LOAD and MERGE are in basic/filestmt.asm.

; ===========================================================================
; Channel manager (MAXFILES)
;
; A file is its block (FILTAB, ms_blk): +0 the mode, 0 closed, 1 INPUT, 2 OUTPUT or APPEND, 4 random; +4 the
; device, the drive or $FC GRP:, $FD CRT:, $FE LPT:, $FF CAS:, or a cartridge's. PTRFIL names the block of the file a
; statement works with, 0 = none, as in MS-BASIC. A disk's file has an MSX-DOS FCB in the disk ROM besides.
; ===========================================================================

for_type:                                   ; A = the loop variable's type, from its entry
                ld      hl,(TEMP)
                dec     hl
                dec     hl
                dec     hl
                ld      a,(hl)
                ret

; the climber's entry at the relational level (expr.asm's ev_logic / ev_e shape: the
; caller's return address, THEN the sentinel, then the loop, which returns at it)
evnf_rel:
                ld      b,CL_REL-1          ; a relational and tighter join
                push    bc                  ; [sentinel]
                jp      cl_opnd

; tk_end -- the end of tokenise (basic/tokenise.asm): three zeros at DE, which stays on the last. A = 0.
tk_end:
                ld      (de),a
                inc     de
                ld      (de),a
                inc     de
                ld      (de),a
                ret
                ds      $6F0B - $, $00
                jp      zb_frmqnt           ; $6F0B: an address of BLOAD or BSAVE, for a disk ROM: HL the text, DE = it
; fch_check -- E = a channel number, a byte: the whole rule, for the verbs with no
; exception for channel 0.
fch_check:
                ld      a,e
                or      a
                jp      z,err_notopen_raise ; channel 0 -> ERR 59: a legal number that is
                                            ; merely not open
; fch_check_nz -- entered directly by CLOSE and OPEN, which have already disposed
; of channel 0 themselves. Falls in from fch_check above.
fch_check_nz:
                ld      b,a
                ld      a,(MAXF)
                cp      b                   ; CF set iff ch > MAXF
                jp      c,oo_fail_bfn       ; -> ERR 52
                ld      a,b
                ret

                ds      $6F1D - $, $00
basicint_6f1d:
                jp      fdv_name            ; $6F1D: where MS-BASIC's name parse goes on after H.POSD (the

; --- fch_check -- a rejected channel number, dispositioned as the reference does ---
; (docs/spec-basic-badfnum-channel-class.md §2a.)
; DE = channel. Returns A = E (1..MAXF) or does not return at all. Clobbers A, B.
; DE and HL are untouched (three callers read E afterwards).
;
;   D != 0 (> 255 or negative)  ERR 5   illegal function call  -- all 12 verbs
;   channel 0                   ERR 59  file not open          -- except CLOSE (no-op)
;                                                               and OPEN (52)
;   1 .. MAXF                   proceed to the mode checks
;   channel > MAXF              ERR 52  bad file number        -- all 12 verbs
;
; The `> MAXF` boundary is MAXFILES, not the constant 2: `MAXFILES=2 : PRINT
; #2,"X"` answers 59, not 52.
;
; Raising from here is safe at every site: raise_error resets SP from SAVSTK on
; both the trap and the abort arm, so a caller's pushed cursor needs no pop.

; fch_do_close_ch -- close file A, if it is open: a tape's or a disk's output is written out. PTRFIL is the block meanwhile
; and what it was after that: LOAD and MERGE close the others while they read file 0. A hook or a
; tape call clobbers everything incl. IX / IY -- the caller must guard its HL cursor.
fch_do_close_ch:
                ld      hl,(PTRFIL)
                push    hl
                call    ms_blkptr           ; PTRFIL = HL = the block, A = the mode
                jr      z,fdcc_done         ; it is not open
                ; Every disk file is closed through H.NTFL, INPUT too, as MS-BASIC does:
                ; HL = PTRFIL = the block. The handler (an output file's Ctrl-Z, last
                ; record and directory entry; a random file's entry) drops its return
                ; word and the two words pushed before it, so it comes back at
                ; fdcc_clear; a failure raises with the file still open.
                push    hl
                ld      bc,fdcc_clear
                push    bc
                call    blk_ext
                ld      a,2
                jp      c,ext_call          ; a cartridge or BASIC itself closes it
                push    hl
                push    hl
                call    H_NTFL
fdcc_clear:
                ei                          ; a CALLF returns DI
                ; CLOSE leaves the FIELD definitions alone, as the reference does: the
                ; variable's descriptor is the channel block's own bytes, so after
                ; CLOSE `LEN(A$)` still reads the record, but a later OPEN + FIELD on
                ; a channel that reuses the block silently rebinds it.
                ; Evidence: evidence/flddesc_run.out.
                pop     hl                  ; the block
                ld      (hl),0              ; closed
fdcc_done:
                pop     hl
                ld      (PTRFIL),hl
                ret
; ex_new. The copy in basic/program.asm is the ELSE arm.
ex_new:
                ; NEW takes no argument: `20 NEW 1` is `Syntax error in 20` and the
                ; program survives. The check comes FIRST, before anything is cleared.
                ; Evidence: evidence/newarg_before.out.
                jp      nz,err_syntax
                call    new_prog
                ld      hl,(TXTTAB)         ; the run goes on at the end of the empty program, as on the references: CONT answers Ok;
                jp      go_line             ; with the stack anew, as the frames are gone: exec_stmt sets SAVSTK by SP

