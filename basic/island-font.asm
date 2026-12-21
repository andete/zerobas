; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; island-font.asm -- island 1: BASIC code in C-BIOS's padding before the font (pad_font..$1BBE).
; CLEAN-ROOM: original code, placed in C-BIOS's padding (see basic/islands.asm).

; --- ems_print: PRINT's string-item tail (basic/print.asm) ----------------------
; exps_print lands here. It prints the string str_eval just read (the operand start
; is still pushed).
ems_print:
                pop     de                  ; drop the saved operand-start (balances
                                            ; exps_print's push; str_eval already clobbers DE)
                call    check_fperr_only    ; e.g. print hex$(65536.) -- the
                                            ; overflow happens inside str_eval's HEX$
                                            ; argument conversion (fac_to_int_addr)
                push    hl                  ; print_strval clobbers HL (token cursor)
                call    print_strval_rel    ; print, then pop the item's temp
                pop     hl
                jp      exp_loop
; --- str_arg_open: the prologue LEFT$ / RIGHT$ / MID$ share ---
; The `(` test, both empty-argument tests, str_arg_snap, the `,` test and the temp
; address capture. What follows differs: LEFT$/RIGHT$ evaluate a 0-based count
; (eval_byte_arg), MID$ a 1-based position (eval_pos_arg).
;   in:  HL = cursor ON the function's selector byte.
;   out: CF set: BC = the owned temp's descriptor address, STRPTR -> it, HL =
;        cursor just past the ','. CF clear: malformed call.
; A malformed call does not bail from here: str_arg_empty ends in a decline out of
; the verb, which behind a `call` would run one frame deeper and land back inside
; this helper. So this returns CF clear and each caller does its own
; `jp/jp nc,str_arg_empty` at the verb's frame depth. (A `pop af` bail would be
; unobservable: its only outcome is a deferred error, whose report resets SP.)
; Each level first asks stk_room (basic/main.asm; stk_guard's threshold,
; non-dropping): a source nest such as LEFT$(LEFT$(... (Out of memory on the VG-8020) recurses through here
; (str_arg_snap -> str_eval -> str_eval_one -> str_func_ff), 8 B per level, and the
; count argument's guarded `eval` runs only after the inner level returns. A
; refusal is the malformed-call exit: CF clear -> FPERR 4, which loses to the
; deferred 6 from stk_room (first-error-wins).
str_arg_open:
                call    stk_room            ; room for one more level?
                ret     nc                  ; no -> ERR 7 deferred, CF clear: malformed
                call    inc_skip_paren     ; past the name and any spaces before '('
                jr      nz,sao_empty
                rst     $10                 ; past '(' and any spaces (both references); A = the byte.
                                            ; Empty first arg -> deferred syntax error
                                            ; Evidence: evidence/argspace_run.out.
                cp      ')'
                ret     z                   ; Z from an equal cp => CF clear: malformed
                cp      ','
                ret     z                   ; (same: CF clear)
                call    str_arg_snap        ; STRPTR -> an OWNED temp; HL = cursor
                call    skip_comma          ; Z iff ','; skips spaces first
                jr      nz,sao_empty
                inc     hl
                ld      bc,(STRPTR)         ; BC = temp addr (ld rr,(nn) leaves flags)
                scf                         ; CF set = a well-formed call
                ret
sao_empty:
                or      a                   ; CF clear -> the caller raises, in ITS frame
                ret

; LEFT$(a$,n): the first min(n,len) bytes. Snapshot the source into an owned
; temp, then truncate in place.
str_fn_left:
                call    str_arg_open        ; BC = temp addr; HL past the ','
                jp      nc,str_arg_empty    ; malformed -> raise HERE, not one frame in
                push    bc                  ; save it across the numeric eval
                call    eval_byte_arg       ; DE = n, 0..255 (or aborts)
                pop     bc                  ; BC = temp addr
                ld      a,(hl)
                cp      ')'
                jp      nz,str_arg_empty
                inc     hl                  ; HL = cursor past ')'
                push    hl                  ; save cursor
                call    str_lr_count        ; BC = temp (kept), E = count; D = 0 still
                                            ; (eval_byte_arg's high byte) = the start
                ; The slice-into-a-temp-and-publish tail shared by LEFT$, RIGHT$
                ; and MID$. Contract: BC = the source temp, D = start, E = count,
                ; one saved cursor on the stack.
str_slice_done:
                call    str_temp_slice
                jp      sfi_done            ; pop hl (restore cursor), then str_eval_ok

; RIGHT$(a$,n): the last min(n,len) bytes. Snapshot, then slice from (len-count).
str_fn_right:
                call    str_arg_open        ; BC = temp addr; HL past the ','
                jp      nc,str_arg_empty    ; malformed -> raise HERE, not one frame in
                push    bc
                call    eval_byte_arg       ; DE = n, 0..255 (or aborts)
                pop     bc
                ld      a,(hl)
                cp      ')'
                jp      nz,str_arg_empty
                inc     hl
                push    hl
                call    str_lr_count        ; BC = temp (kept), E = count, A = templen
                sub     e                   ; A = start = templen - count
                ld      d,a                 ; D = start
                jr      str_slice_done      ; slice and publish

; str_lr_count: the clamp LEFT$ and RIGHT$ share.
;   in : BC = the temp copy [len][bytes], E = n (the requested count; D = 0,
;        eval_byte_arg's, is not read)
;   out: (STRPTR) = temp, E = min(templen, n), A = templen. BC, D, HL kept.
; Only this middle span is shared: the prefix before it is identical, but its
; `jr nc/nz,str_arg_empty` exits reach str_eval_no, a deferred error that returns
; to the evaluator, so a helper's return address (or a selector flag parked on the
; stack) would be left under it. This span starts after both sites' own `push hl`
; and has no exit, so a call is exact.
; Evidence: tools/ngram_sweep.py.
; (str_lr_count itself is in basic/str-engine.asm, in the main low region.)

; MID$(a$,p[,n]): count bytes from 1-based position p (or to end if n omitted).
; p is 1..255 (eval_pos_arg raises on 0); p>len yields "". Snapshot, then slice.
str_fn_mid:
                call    str_arg_open        ; BC = temp addr; HL past the ','
                jp      nc,str_arg_empty    ; malformed -> raise HERE, not one frame in
                push    bc                  ; [temp]
                call    eval_pos_arg        ; DE = p, 1..255 (or aborts). p is the
                                            ; family's one 1-based argument:
                                            ; MID$("abc",0) raises where 255 does not.
                push    de                  ; [temp][p]
                call    skip_comma          ; Z iff ','; skips spaces first
                ld      e,$FF               ; n omitted -> 255 >= any avail (<= 255);
                jr      nz,sfm_close        ; (ld keeps skip_comma's Z) -- only a REAL
                                            ; n goes through eval_byte_arg's check
                inc     hl
                call    eval_byte_arg       ; E = n, 0..255 (or aborts)
sfm_close:
                ld      a,(hl)
                cp      ')'
                jp      nz,sfm_reject2      ; unbalance-safe: pop [temp][p] first
                inc     hl                  ; HL = cursor past ')'
                ld      c,e                 ; C = n (or 255)
                pop     de                  ; E = p, 1..255 (eval_pos_arg)  stack: [temp]
                ex      (sp),hl             ; HL = temp addr; stack top := cursor
                ld      (STRPTR),hl         ; STRPTR = temp (eval may have moved it)
                ld      a,(hl)              ; A = templen
                dec     e                   ; E = p-1, the 0-based start
                sub     e                   ; A = avail = templen - start
                jr      nc,sfm_start        ; start <= templen
                add     a,e                 ; start past the end: A = templen,
                ld      e,a                 ; start := templen,
                xor     a                   ; avail := 0 ("")
sfm_start:
                ld      d,e                 ; D = start
                cp      c
                jr      c,sfm_count         ; avail < n -> count = avail
                ld      a,c                 ; else count = n
sfm_count:
                ld      e,a                 ; E = count
                ld      b,h
                ld      c,l                 ; BC = temp addr      stack: [cursor]
                jr      str_slice_done      ; slice and publish
    IF $ > $1AF5
                db      ISLAND1_OVERRAN_1AF5
    ENDIF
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
