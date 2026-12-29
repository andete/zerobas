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

hook_jp:        jp      (hl)
; arl_getbyte -- the next byte of the file in use, whose block it is, on
; tape or on disk (or a cartridge's), as MS-BASIC finds it. A = the byte, CF clear; CF set = the end. Keeps nothing.
arl_getbyte:
                ld      hl,(PTRFIL)
arl_file:                                   ; HL = the block
; The next byte of the file whose block is at HL: A, CF clear; at the end A = $1A, CF set. A disk's: H.INDS in
; BASIC's frame, HL = the block; BASIC's HL, DE and BC pushed, which the handler takes off when it returns past our call.
                ld      a,8
                call    blk_ext
                jp      c,ext_call
                call    din_inds
                ei                          ; a hook is a CALLF
                ret

; --- sink_col: A = the 0-based column of the sink PRINT is writing to; CF set: B = the column from which a comma starts a new line, CF clear: a file ---
; Shared by the comma zones and TAB. Clobbers A, B and F only.
; A file's column is the byte at +8 of its block. No original writes it for a disk's file or CRT:, LPT:, GRP:, so it holds what was in memory there;
; ours is 0. A cartridge's device keeps its own there.
sink_col:
                call    isflio              ; its hook first, as on the references
                ld      a,(PRTFLG)
                or      a
                ld      a,(LPTPOS)          ; already 0-based
                ld      b,238
                scf
                ret     nz
                push    hl
                ld      hl,(PTRFIL)
                ld      a,h
                or      l
                jr      z,pcz_scr
                call    blk_dev
                cp      (16 + 1) * 4 + 4
                ld      a,0
                jr      c,pcz_ret
                ld      a,8
                add     a,l
                ld      l,a
                jr      nc,pcz_nc
                inc     h
pcz_nc:
                ld      a,(hl)
pcz_ret:
                pop     hl
                or      a
                ret
pcz_scr:
                pop     hl
                ld      a,(CLMLST)
                ld      b,a
                scf
                ld      a,(TTYPOS)          ; BASIC's own column: CLS leaves it alone
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    14
                include "basic/mcl.asm"
MCL_PART        defl    53
                include "basic/mcl.asm"
MCL_PART        defl    50
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    11
                include "basic/circle.asm"
MCL_PART        defl    10
                include "basic/mcl.asm"
MCL_PART        defl    45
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
; fn_chan: A = E = the argument, a file's number; D = 0, FACTYP 2. The hook comes before the argument is looked at.
; Evidence: evidence/hooksweep.out.
fn_chan:
                add     a,a                 ; an extension finds twice the function's row, as on the references
                call    H_SAVD
                call    get_byte2
                jp      fch_check           ; 5 / 59 / 52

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

                include "basic/onerror.asm"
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
; CLOSE [[#]n [,[#]n ...]]
ex_close:
                jr      z,cls_all
cls_next:
                dec     hl
                rst     $10
                call    file_num
                push    hl
                jr      z,cls_done          ; CLOSE #0 does nothing
                call    fch_check_nz
                call    fch_do_close_ch
cls_done:
                pop     hl
                call    skip_comma
                jr      z,cls_next
                ret
cls_all:                                    ; every file closed, HL kept
                push    hl
                call    fch_close_any
                pop     hl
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
ev_f_paren:
                rst     $08
                db      '('
ev_f_inner:                                 ; behind the `(`
                call    ev_logic            ; DE = inner value (full expression)
                rst     $08                 ; the `)` must follow
                db      ')'
                ret

; lg_apply: HL = lhs, DE = rhs, BC = apply leaf -> DE = result.
; The byte loop is shared; each leaf is the 2-3 byte ALU core that actually
; distinguishes the six operators. `ld e,d` slides the rhs high byte into E so
; every leaf can name its operand as `e` in both passes.
lg_apply:
                ld      a,l
                call    lg_go
                ld      l,a
                ld      a,h
                ld      e,d
                call    lg_go
                ld      h,a
                ex      de,hl               ; DE = result
                ret

fn_len:
                call    fn_str
                ld      a,(hl)
                jp      ev_ret_e
                ds      $6B24 - $, $00
                jp      ms_close_a          ; $6B24
; blk_ext -- HL = a block: CF = 1 when ext_call has to do with its file: a cartridge's, or one on GRP:, CRT:, LPT: or CAS:. All
; registers are kept.
blk_ext:
                push    bc
                ld      b,a
                call    blk_dev
                jr      c,bex_yes
                cp      (16 + 1) * 4 + 4    ; page 1 of slot 1
                ccf
bex_yes:
                ld      a,b
                pop     bc
                ret

; ext_fn -- EOF, LOF, LOC or FPOS of file E (D = 0), C = din_len's op (4, 6, 8; 2 for FPOS). A cartridge's file: its
; answer is the function's value, and this does not return to its caller. Another one: HL = its block; AF, C, DE kept.
ext_fn:
                push    af
                ld      a,e
                call    ms_blk
                call    blk_ext
                jr      c,exf_go
                pop     af
                ret
exf_go:
                pop     af
                pop     af                  ; the caller
                ld      (DAC+2),de
                call    set_factyp2
                ld      a,18
                sub     c                   ; 14, 12, 10
                call    ext_call
                jp      usr_value           ; the value in DAC, by VALTYP

dskf_hook:
                call    H_DSKF              ; a disk ROM leaves past our `call`; unclaimed (RETs) it returns:
                jp      err_illegal          ; no disk ROM -> Illegal function call
                ; (The range rule -- 5 for a value that is not a byte, 62 for a byte that is no drive -- lives
                ; with the body, disk/kernel-rdblk.asm hk_dskf.)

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
                include "basic/screen.asm"
; --- gosub_push: a GOSUB frame, for GOSUB and for a trap -----------------------
; As on the references (docs/control-stack.md): [GOSUB token][trap entry:2][CURLIN:2][where to go on:2], 7 bytes right
; under the frame before it, on the machine stack.
;   IN:  HL = where to go on, a `:` or an end byte; CURLIN = the line; DE = the entry of the trap, 0 for GOSUB.
;   OUT: CF set = no room, nothing done. CF clear = pushed, and the stack starts anew under the frame.
;        BC kept. Clobbers A, DE, HL, IX.
gosub_push:
                push    hl
                push    de
                ld      de,GOSUB_ROOM
                call    frame_room
                pop     de
                pop     hl
                ret     c
                pop     ix                  ; the way back
                ld      sp,(SAVSTK)
                push    hl
                ld      hl,(CURLIN)
                push    hl
                push    de
                ld      a,GOSUB_TOKEN
                push    af
                inc     sp
                ld      (SAVSTK),sp         ; (CF is still clear)
                jp      (ix)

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
; Evidence: evidence/uplus_probe.py@75c35e018.
ev_f_neg:
                inc     hl
                call    ev_pw               ; DE = operand (`^` binds tighter
                                            ; than unary minus: -2^2=-4 and
                                            ; 2^-3^2=2^-(3^2) fall out)
                push    hl
                ld      bc,fn_back
                push    bc                  ; HL comes back there
                call    neg_de_hl           ; HL = 0 - operand. P/V is set only for
                                            ; the int16 operand $8000, which is its
                                            ; own negation: 0-(-32768) = +32768 is
                                            ; out of range
                push    af                  ; carry P/V across the FACTYP read --
                                            ; `cp 2` overwrites it with parity
                ex      de,hl
                rst     $28
                jp      z,err_type
                jp      p,evfn_flt
                pop     af
                ret     po                  ; int, no overflow -> DE is the answer
                jp      sng_32768           ; int $8000: the true value is +32768,
                                            ; which fits no int16: a single
                                            ; (measured: docs/fixpoint8000-msx1-sweep.md §4.6)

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
; prg_next: a comma, then as prg_num.
prg_next:
                cp      ','
                ret     nz
                rst     $10
; prg_num: A = the character at HL. A line number, or `.` for the last line listed, stored or refused: CF set, DE = it, HL and A
; behind it. Else CF clear and nothing changed.
prg_num:
                cp      '.'
                jr      nz,prn_token
                ld      de,(DOT)
                jr      prn_yes
prn_token:
                cp      LINENO_TOKEN
                jr      z,prn_num
                or      a
                ret
prn_num:
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
prn_yes:
                rst     $10
                scf
                ret

; --- err_text: HL = the text of the error in ERRFLG, which ends in a 0 ---
; H.ERRP gets E = the code and HL = the 0 in front of the list. Its handler may change both: the text printed is
; then number E, from 1, behind the 0 it leaves HL at; a text in RAM is printed as it is. The list is packed (et_put), and the text
; comes back written out in the line buffer, where the disk ROM puts its own. Clobbers A, B, DE.
err_text:
                ld      a,(ERRFLG)
                ld      e,a
                ld      hl,err_texts
                call    H_ERRP
                ld      a,e
                cp      26
                jr      c,et_go
                cp      60
                jr      nc,et_none
                cp      50
                jr      nc,et_files
et_none:
    IF DEFINED MSX2_BASIC
                ld      ix,SUB_ERRTEXT      ; the RAM disk's texts are the sub-ROM's: CF = 1, HL = a copy of one in BUF
                call    $015F               ; EXTROM; else HL and E are kept
                ret     c
    ENDIF
                ld      a,23 + 24
et_files:
                sub     24                  ; 50 follows 25
et_go:
                call    et_find
                bit     7,h
                ret     nz                  ; a handler's own text, in RAM: as it is
                ld      de,BUF+$A6
                push    de
                call    et_put              ; A = 0
                ld      (de),a
                pop     hl
                ret

; math_const: HL := the address of number A; 0..2 are the passing doubles. Clobbers DE.
math_const:
                ld      l,a
                ld      h,0
                add     hl,hl
                add     hl,hl
                add     hl,hl
                ld      de,MATH_T
                cp      M_X+1
                jr      c,mc_add
                ld      de,MATH_K - 8*(M_X+1)
mc_add:
                add     hl,de
                ret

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

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    32
                include "basic/mcl.asm"
    ENDIF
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
                or      a                   ; CF=0: never the end
                ret

; BSAVE and BLOAD. MS-BASIC has the return of their name parse at $6E95 and $6EC9: a disk ROM knows the statement by that word (H.PARD's
; stack word 3) and puts its own there. What comes back here is for the tape. Below it, where the disk ROM's `ret` goes: the rest of the line.
; Measured on MSX BASIC 1.0 and 2.x (evidence/AE_pardret_ref.out).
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

; ext_ask -- each ROM with a DEVICE word, in slot order: is the name in PROCNM yours? CF = 1: A = the block's value.
ext_ask:
                ld      hl,SLTATR
exk_lp:
                bit     6,(hl)
                jr      z,exk_next
                push    hl
                ld      a,6
                call    slt_word
                ld      a,$FF
                call    CALSLT
                ei
                pop     hl
                jr      c,exk_next
                and     3
                ld      (DEVICE),a
                ld      e,a
                ld      a,l
                sub     low SLTATR
                add     a,a
                add     a,a
                add     a,e
                scf
                ret
exk_next:
                inc     hl
                ld      a,l
                cp      low (SLTATR + 64)
                jr      nz,exk_lp
                ret                         ; CF = 0

; et_find: HL = text number A, from 1, of the list whose first 0 HL is at. Clobbers A, B.
et_find:
                ld      b,a
et_skip:
                ld      a,(hl)
                inc     hl
                or      a
                jr      nz,et_skip
                djnz    et_skip
                ret

                ds      $6E92 - $, $00
bsv_name:                                   ; (from ex_bsave, basic/filestmt.asm)
                call    file_name
                inc     d                   ; $6E95
                jp      tap_bsave

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    43
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    19
                include "basic/mcl.asm"
MCL_PART        defl    34
                include "basic/mcl.asm"
MCL_PART        defl    33
                include "basic/mcl.asm"
    ENDIF
                ds      $6EC6 - $, $00
ex_bload:
                call    file_name
                inc     d                   ; $6EC9
                jp      tap_bload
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
                ld      a,(SCRMOD)
                cp      2
                ret     nc
                jp      err_illegal            ; SCREEN 0/1 -> Illegal function call

; inp_end -- every variable has its item (basic/read.asm). DE = the last one's end: a comma, or the line's end.
inp_end:
                call    isflio              ; its hook once more, as on the references
                push    hl
                ld      a,(de)
                or      a
                ld      hl,msg_extra        ; `?Extra ignored`
                call    nz,print_string
                pop     hl
                jp      H_FINP

; ms_open0 -- MS-BASIC's $6AFA, which a disk ROM calls (CALBAS) for BLOAD, BSAVE and COPY: file 0 opened by the name in
; FILNAM. in: D = the drive, E = NULO's mode (1 reads, 2 writes); PTRFIL = the block after it. HL and DE kept.
; Evidence: evidence/xdiskentries_regs.out.
ms_open0:
                push    de
                call    file_open0
                pop     de
                ret

; usr_ret (the USR routine's return, ev_usr's continuation) sits here to fill the pad in front of the FRMQNT pin.
; ATTR$ is an extension's: HL = the text, on the word, A = the word's token. The extension drops the word under H.ATTR and returns with its
; value in DAC, the type in VALTYP and HL behind what it read. Evidence: evidence/hookadd_probe.out.
attr_hook:
                ld      a,ATTR_TOKEN
                call    H_ATTR
                jp      err_illegal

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

; mid_own: a READ string is in the DATA text, below the variables. MID$ does not write there, as on the VG-8020: a second READ
; gives the old text, and LIST shows it. So such a string gets a copy in the string space first (no room: Out of string space).
; DE = the string. Keeps HL.
mid_own:
                push    hl
                push    de
                ex      de,hl
                call    desc_in_text
                pop     de
                ld      h,d
                ld      l,e
                call    z,str_store
                pop     hl
                ret
; ===========================================================================
; String functions: HEX$/OCT$/SPACE$ (Group A, $FF-
; prefixed), STRING$ ($E3, Group B) and INSTR ($E5, Group C), per
; docs/spec-basic-string-functions.md. Group A mirrors CHR$/STR$ above; Group B/C
; are single-byte reserved-word tokens. All are reached through ev_optab.
;
; Clean-room: original code. Verb semantics (unsigned-16 HEX$/OCT$ text, STRING$
; numeric-code-vs-string-first-byte dual form, INSTR 1-based search) are from the
; public MSX-BASIC language reference, checked black-box on the Philips VG-8020.
; The STRMAX clamp / negative-length error are zerobas's own design. No
; disassembly.
; ===========================================================================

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
; ev_hook: H.EVAL, for an operand that is neither a number nor a variable: A = its first byte, HL on it. An extension that takes it drops
; the word under the hook and returns as one for H.ATTR does.
ev_hook:
                ld      bc,evh_done
                push    bc
                call    H_EVAL
                pop     bc
                ret

; --- req_operand: a value is required at the cursor -------------------------
; PLAY's strings, PRINT USING's format and values, and SCREEN's arguments ask with it.
;   in:  HL = cursor.
;   out: A = the token, HL on it, so every caller's following `cp ','` reads the
;        same byte and re-sets its own flags. Does not return when the slot is
;        empty: err_missop owns that exit (ERR 24).
; Evidence: tools/ngram_sweep.py.
req_operand:
                dec     hl
                rst     $10
                ret     nz
                jp      err_missop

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

