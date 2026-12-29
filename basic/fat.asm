; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; fat.asm -- main page 1 code: ex_for (the FOR statement) and cont_record (the CONT
; resume point).
;
; The FAT12 engine is no longer assembled here: its bodies are the shared files
; basic/fat-prim-body.inc, fat-delete-body.inc and fatio-body.inc, which
; disk/kernel-hooks.asm includes. The
; text below is that engine's provenance.
; ===========================================================================
; The engine drives the standard $4010 DSKIO sector interface of whatever disk ROM
; occupies the slot, and owns the FAT12 / directory logic itself.
;
; Ported from disk/disk.asm (this project's own clean-room FAT12 code, so the port
; carries its provenance forward). The one substantive change is the
; physical-sector primitive: there it tail-called the local DSKIO; the port
; CALSLTs the in-slot disk ROM's DSKIO at $4010 (slot id from the INIT scan's
; DISKSLOT capture). The primitive/sector layer now lives in
; basic/fat-prim-body.inc. Everything above the sector primitive -- BPB parse,
; cluster-chain walk, 8.3 directory search, FAT12 nibble pack/unpack,
; free-cluster allocation, multi-FAT sync, directory create/update -- is the same
; algorithm as disk.asm.
;
; CLEAN-ROOM: every constant/address/algorithm traces to an allowed source (same
; provenance as disk/disk.asm):
;   * DSKIO register convention + $4010 offset -- MSX2 Technical Handbook, disk-ROM
;     interface (§5); cross-checked by black-box openMSX observation of the real
;     National CF-3300 (docs/archive/disk/expansion-protocol.md §3). CY = direction
;     (clear = read, set = write).
;   * CALSLT ($001C) inter-slot call + slot-id byte format -- MSX2 TH / MSX Assembly
;     Page BIOS call list; CALSLT passes the caller's AF (hence the direction CY)
;     through to the target and returns the target's AF (hence the error CY), as
;     C-BIOS's clprim restores AF around `jp (ix)` (allowed C-BIOS source,
;     observed not transcribed). State is kept in RAM across the call because
;     CALSLT clobbers AF/BC/DE/HL/IX/IY.
;   * BPB / FAT / directory layout -- Microsoft FAT filesystem specification; ECMA-107
;     geometry. Assumes 512-byte sectors (validated at mount).
;   * On-disk BSAVE ($FE) / tokenised-BASIC ($FF) markers -- MSX-BASIC file formats
;     (public MSX-BASIC file-format reference), already in sysvars.inc.
; No reference BIOS / disk-ROM / MSX-BASIC / MSX-DOS disassembly was read.
; See basic/PROVENANCE.md §disk DSKIO host engine.

; --- ex_for: FOR <variable>=<start> TO <limit> [STEP <step>] ---------------------
; The variable is made before the start is worked out, as LET does. Start, limit and step become the variable's own type here,
; once: a `%` loop cuts them toward zero and raises Overflow for what it cannot hold, a single one rounds them to six digits.
; The frame has them as doubles, so NEXT has nothing to convert. It is built on the stack as the values come, as on the
; references: the text behind the statement and its line, the limit, the step, and the rest when all is well (docs/control-stack.md).
; Whatever stands behind the last value is a Syntax error when the program goes on from there. An expression keeps its end in TEMP2.
; A `(` behind the name (`FOR A(1)=`) fails the `=` test. Evidence: evidence/forbuild_probe.out.
ex_for:
                call    req_letter
                call    vnk_paren           ; BC = the name, (FACTYP) = its type; an element is a Syntax error at its `(`
                call    ptg_scalar          ; DE = the variable's value, A = its type
                cp      DEFTBL_STR
                jp      z,err_type
                call    let_val             ; the start, as LET stores it: the references go through LET's code too
                rst     $08
                db      TO_TOKEN
                push    hl
                ld      de,FOR_ROOM
                call    frame_room
                jp      c,out_of_memory     ; it would reach the variables: Out of memory
                pop     hl
                pop     de                  ; the way back: the frame stands in its place
                push    hl
                call    skip_stmt_tail
                ld      (ENDFOR),hl
                ex      (sp),hl             ; [the body]
                ld      de,(CURLIN)
                push    de                  ; [its line]
                push    de                  ; (the references keep the loop's type there: `FRE(0)` counts it)
                call    eval
                pop     af                  ; (DE has the value)
                call    for_push            ; [the limit]
                call    set_factyp2         ; no STEP: the integer 1
                ld      a,(hl)
                ld      de,1
                cp      STEP_TOKEN
                call    z,inc_eval
                call    for_push            ; [the step]
                jr      z,for_ends          ; A = 0: `STEP 0` ends never
                rlca
                ld      a,4                 ; a positive step: when the variable is greater
                jr      nc,for_ends
                ld      a,1                 ; a negative one: when it is less
for_ends:
                ld      c,a
                call    for_type
                ld      (FACTYP),a
                ld      b,a
                cp      2
                jr      nz,for_real
                ld      a,6                 ; the rest of an integer loop's 16 bytes
for_pad:
                push    hl
                dec     a
                jr      nz,for_pad
for_real:
                push    bc                  ; [what ends it, the type]
                ld      hl,(TEMP)           ; the variable's value: let_val put it there
                push    hl
                ld      a,FOR_TOKEN
                push    af
                inc     sp
                ld      (SAVSTK),sp
                ld      hl,(TEMP2)
                jp      exec_stmt

; zb_frmevl -- FRMEVL ($4C64) for code outside BASIC: HL = the text in; out: HL past the expression,
; the value in DAC typed by VALTYP ($F663 = FACTYP) in the reference's shapes. A string: DAC+2 = its
; [len][address] descriptor, VALTYP 3. An integer at DAC+2 with DAC+0..1 = 0; a float is already the whole
; DAC (FAC is DAC, BCD). Any byte that continues no expression ends it (NAME's `AS`, COPY's `TO`).
; Clobbers A, BC, DE, IX.
zb_frmevl:
                call    req_operand         ; blanks skipped; nothing there: Missing operand (`KILL` alone: 24 on the CF-3300)
                call    eval_any            ; DE / FAC / STRPTR = the value, FACTYP its type
                rst     $28
                ret     p                   ; a float is already in DAC, a string's descriptor in DAC+2
zf_int:                                     ; DAC := the integer DE; keeps A and HL
                push    hl
                ld      hl,0
                ld      (DAC),hl
                pop     hl
                ld      (DAC+2),de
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
MCL_PART        defl    40
                include "basic/mcl.asm"
MCL_PART        defl    35
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    10
                include "basic/circle.asm"
CIRCLE_PART     defl    1
                include "basic/circle.asm"
    ENDIF
; cont_record sits here, at the hole before the $6CF3 pin, so
; the `jr`s that span the hole keep their reach. program.asm holds the copies
; assembled when the pins are off.
; Evidence: tools/pin_plan.py.
cont_record:
                ld      de,(CURLIN)
                ld      a,d
                and     e
                inc     a
                ret     z                   ; a typed line: leave the resume point alone
                ld      (OLDTXT),hl
                ld      (OLDLIN),de
                ret

