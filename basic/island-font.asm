; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; island-font.asm -- island 1: BASIC code in C-BIOS's padding before the font (pad_font..$1BBE).
; CLEAN-ROOM: original code, placed in C-BIOS's padding (cbios/src/main_msx1_eu_basic.asm places it).

; --- ems_print: PRINT's string-item tail (basic/print.asm) ----------------------
; exps_print lands here. It prints the string str_eval just read (the operand start
; is still pushed).
ems_print:
                pop     de                  ; drop the saved operand-start (balances
                                            ; exps_print's push; str_eval already clobbers DE)
                push    hl                  ; print_strval clobbers HL (token cursor)
                call    print_strval_rel    ; print, then pop the item's temp
                pop     hl
                jp      exp_loop
; --- str_arg_open: the prologue LEFT$ / RIGHT$ / MID$ share ---
; The `(` test, both empty-argument tests, the source string, held while the numbers are
; evaluated (str_arg_hold), and the `,`.
;   in:  HL = cursor ON the function's selector byte.
;   out: CF set: BC = the word that keeps the source, HL = cursor just past the ','.
;        CF clear: malformed call; the caller goes to str_arg_empty (Syntax error).
; Each level first asks stk_room (basic/main.asm): a source nest such as LEFT$(LEFT$(...
; recurses through here. No room raises Out of memory, as on the VG-8020.
str_arg_open:
                call    stk_room            ; room for one more level, or Out of memory
                ret     nc                  ; (stk_room returns only with CF set)
                call    inc_skip_paren     ; past the name and any spaces before '('
                jr      nz,sao_empty
                rst     $10                 ; past '(' and any spaces (both references); A = the byte.
                                            ; An empty first argument is a Syntax error.
                                            ; Evidence: evidence/argspace_run.out.
                cp      ')'
                ret     z                   ; Z from an equal cp => CF clear: malformed
                cp      ','
                ret     z                   ; (same: CF clear)
                call    str_arg_hold        ; BC = the word that keeps the source
                call    skip_comma          ; Z iff ','; skips spaces first
                jr      nz,sao_empty
                inc     hl
                scf                         ; CF set = a well-formed call
                ret
sao_empty:
                or      a                   ; CF clear -> the caller raises
                ret

; LEFT$(a$,n): the first min(n,len) bytes.
str_fn_left:
                call    str_lr_open         ; HL = the source's descriptor, E = the count;
                                            ; D = 0, the start         stack: [cursor]
                ; The last step LEFT$, RIGHT$ and MID$ share: HL = the source's descriptor,
                ; D = the start, E = the count, [cursor] on the stack.
str_cut:
                ld      a,5                 ; op 5 (CUT)
                jp      shx_op_tail

; RIGHT$(a$,n): the last min(n,len) bytes.
str_fn_right:
                call    str_lr_open         ; (as above); A = the length
                sub     e
                ld      d,a                 ; D = the start = the length - the count
                jr      str_cut

; str_lr_open: "(a$,n)" for LEFT$ and RIGHT$, HL on the selector byte -> HL = a$'s
; descriptor, A = its length, D = 0, E = min(n, the length), and the cursor past the `)`
; pushed under the return address.
str_lr_open:
                call    str_arg_open        ; BC = the source's word; HL past the ','
                jp      nc,str_arg_empty
                push    bc                  ; [ret][word]
                call    eval_byte_arg       ; DE = n, 0..255, or raises
                ld      a,(hl)
                cp      ')'
                jp      nz,str_arg_empty
                inc     hl                  ; HL = the cursor past the ')'
                pop     bc                  ; [ret]
                ex      (sp),hl             ; [cursor]
                push    hl                  ; [cursor][ret]
                ld      h,b
                ld      l,c
                call    str_resolve
                ld      a,(hl)
                cp      e
                ret     nc                  ; n <= the length
                ld      e,a
                ret

; MID$(a$,p[,n]): n bytes from the 1-based position p, or all the rest without n.
; p is 1..255 (eval_pos_arg raises on 0); a p past the end gives "".
str_fn_mid:
                call    str_arg_open        ; BC = the source's word; HL past the ','
                jp      nc,str_arg_empty
                push    bc                  ; [word]
                call    eval_pos_arg        ; DE = p, 1..255, or raises. p is the family's
                                            ; one 1-based argument: MID$("abc",0) raises
                                            ; where 255 does not.
                push    de                  ; [word][p]
                call    skip_comma          ; Z iff ','; skips spaces first
                ld      e,$FF               ; no n: 255, never less than what is left
                jr      nz,sfm_close        ; (`ld` keeps the flags)
                inc     hl
                call    eval_byte_arg       ; E = n, 0..255, or raises
sfm_close:
                ld      a,(hl)
                cp      ')'
                jp      nz,str_arg_empty
                inc     hl                  ; HL = the cursor past the ')'
                ld      c,e                 ; C = n (or 255)
                pop     de                  ; E = p                    [word]
                ex      (sp),hl             ; HL = the word            [cursor]
                call    str_resolve         ; HL = the source's descriptor
                ld      a,(hl)              ; A = its length
                dec     e                   ; E = p-1, the 0-based start
                sub     e                   ; A = what is left from there
                jr      nc,sfm_start
                add     a,e                 ; past the end: the start is the length,
                ld      e,a
                xor     a                   ; and nothing is left
sfm_start:
                ld      d,e                 ; D = the start
                cp      c
                jr      c,sfm_count         ; less than n is left: all of it
                ld      a,c
sfm_count:
                ld      e,a                 ; E = the count
                jr      str_cut
                ds      $1AF5 - $           ; try_init_slot and the tenants start at $1AF5

; try_init_slot -- boot-time: does the slot in A carry an "AB" ROM, and if so
; CALSLT its INIT. In page 0 because the CALSLT into the cartridge's page-1 INIT
; runs from page 0, which the page-1 switch never touches.
try_init_slot:
                call    try_text_slot       ; a page-2 TEXT cartridge? (keeps A)
                ld      (SCAN_SLOT),a
                ld      hl,$4000
                call    rdslt_scan
                cp      'A'
                ret     nz
                ld      hl,$4001
                call    rdslt_scan
                cp      'B'
                ret     nz
                ld      hl,$4002
                call    rdslt_scan
                ld      (SCAN_INIT),a       ; INIT entry, low byte
                ld      hl,$4003
                call    rdslt_scan
                ld      (SCAN_INIT+1),a     ; INIT entry, high byte
                ld      hl,(SCAN_INIT)
                ld      a,h
                or      l
                ret     z                   ; INIT vector $0000 -> nothing to call
; inter-slot call to the extension ROM's INIT (it installs its hooks / SYSTEM
; vector and returns).
                ld      a,(SCAN_SLOT)
                ld      c,a                 ; the slot in C too, as the BIOSes' scans: a disk ROM reads it there
                ld      (SCAN_IY+1),a       ; CALSLT reads the slot from IYh
                ld      iy,(SCAN_IY)
                ld      ix,(SCAN_INIT)
; DRVTBL's first entry ($FB21 drive count, $FB22 interface slot) is the disk
; ROM's to write, so nothing is recorded here: a diskless machine with a
; cartridge must report 0 / 0, as the VG-8020 does.
; Evidence: probes/bios/spec/xdrvtbl.asm.
                jp      CALSLT


; init_ext_roms -- the boot-time extension-ROM scan: every primary/secondary
; slot after ours, CALSLT each "AB" ROM's INIT via try_init_slot above. Runs
; once, with interrupts off, at power-on.
init_ext_roms:
                xor     a
                ld      (DISKSLOT_OK),a     ; no disk-ROM slot recorded yet
                ; (SUBSLOT_OK is not cleared here: the cold start clears it and the
                ; caller records the sub-ROM just before this scan.)
                di                          ; slot switching must be uninterrupted
                in      a,(PSLTREG)         ; primary slot select register
                rrca
                rrca
                and     $03                 ; A = our page-1 primary slot
                inc     a                   ; begin one past ourselves (scan order)
                ld      (SCAN_PRIM),a
ier_ploop:
                ld      a,(SCAN_PRIM)
                cp      4
                jr      nc,ier_done         ; primaries (mine+1)..3 all scanned
                ; expanded primary?  EXPTBL[prim] bit 7
                ld      hl,EXPTBL
                ld      e,a
                ld      d,0
                add     hl,de
                bit     7,(hl)
                jr      z,ier_single
                ; expanded: scan secondaries 0..3
                ld      b,0                 ; B = secondary slot
ier_sloop:
                ld      a,(SCAN_PRIM)
                ld      c,a                 ; C = primary
                ld      a,b
                add     a,a
                add     a,a                 ; secondary << 2  (into bits 3-2)
                or      c                   ; | primary
                or      $80                 ; expanded-slot flag
                push    bc                  ; try_init_slot / CALSLT clobber BC
                call    try_init_slot
                call    try_sub_slot        ; also record a CD sub-ROM here (3-2)
                pop     bc
                inc     b
                ld      a,b
                cp      4
                jr      c,ier_sloop
                jr      ier_pnext
ier_single:
                ld      a,(SCAN_PRIM)       ; slot id = primary (no expanded flag)
                call    try_init_slot
ier_pnext:
                ld      hl,SCAN_PRIM
                inc     (hl)                ; next primary slot
                jr      ier_ploop
ier_done:
                call    trap_init           ; zero the ZTRAP table: boot RAM garbage must not look like an armed trap
                ei
                ret


; rdslt_scan: A = RDSLT(slot=(SCAN_SLOT), addr=HL). RDSLT preserves HL, so the
; caller sets HL; the slot id is reloaded from RAM each call (RDSLT clobbers it).
rdslt_scan:
                ld      a,(SCAN_SLOT)
                jp      RDSLT               ; tail call: RDSLT's RET returns to caller

; --- pure-data blocks in the font island ---------------
; Read only by absolute `ld` sites. `rn_in` is an equ alias of in_msg in
; basic/program.asm (sub/pgmedit.asm imports it as p0_rn_in).
tkf_ref32767:
                db      3,2,7,6,7           ; signed 16-bit ceiling
tkf_ref65535:
                db      6,5,5,3,5           ; unsigned 16-bit ceiling
tkf_ref32768:
                db      3,2,7,6,8           ; negative magnitude ceiling (-32768)
in_msg:         db      " in ",0
brk_msg:        db      "Break",0

    IF $ > $1BBF
                db      ISLAND_BEFORE_FONT_OVERRAN_1BBF__IT_WOULD_OVERWRITE_THE_FONT
    ENDIF
