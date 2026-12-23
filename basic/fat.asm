; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; fat.asm -- main page 1 code: ex_for (the FOR statement), cont_record (the CONT
; resume point), ctl_put, and fatprim_op (the call into the sub-ROM's FAT-primitive
; tenant). cont_record and ctl_put are assembled here only when the fixed-address pins
; are in force (BASICINT_PINS); program.asm holds the other copies.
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
;
; The FAT12 primitive/sector layer (docs/spec-evict-diskfile-cluster.md §11) runs
; in a sub-ROM page-1 tenant (sub/fatprim.asm fatprim_tenant), reached through
; fatprim_op below with the routine picked by DISKOP_OP. No resident shims for it
; remain in this file. See basic/PROVENANCE.md §FAT12 primitive eviction.

; --- ex_for: FOR <variable>=<start> TO <limit> [STEP <step>] ---------------------
; The variable is made before the start is worked out, as LET does. Start, limit and step
; become the variable's own type here, once: a `%` loop cuts them toward zero and raises
; Overflow for what it cannot hold, any other loop keeps limit and step as doubles. So NEXT
; has nothing to convert. The frame (FOR_FRAME, basic/sysvars.inc) is built in FOR_CUR, which
; no expression writes, and copied to the control pool.
; A `(` behind the name (`FOR A(1)=`) fails the `=` test.
ex_for:
                inc     hl                  ; past the FOR token
                call    req_letter
                call    var_name_key        ; BC = the name, (VARTYPE) = its type
                ld      a,(VARTYPE)
                cp      DEFTBL_STR
                jp      z,type_mismatch_error
                ld      (FOR_CUR+FRM_KIND),a
                push    hl
                call    var_alloc_or_find   ; HL = the variable's entry
                inc     hl
                inc     hl
                inc     hl
                ld      (FOR_CUR+FRM_VALUE),hl
                pop     hl
                call    skip_eq
                jp      nz,stmt_error
                call    inc_eval
                push    hl
                ld      hl,(FOR_CUR+FRM_VALUE)
                ld      a,(FOR_CUR+FRM_KIND)
                call    var_store_val       ; the start
                pop     hl
                call    skip_spaces
                cp      TO_TOKEN
                jp      nz,stmt_error
                call    inc_eval
                push    hl
                ld      hl,FOR_CUR+FRM_LIMIT
                call    for_slot
                pop     hl
                call    set_factyp2         ; no STEP: the integer 1
                call    skip_spaces
                ld      de,1
                cp      STEP_TOKEN
                call    z,inc_eval
                push    hl
                ld      hl,FOR_CUR+FRM_STEP
                call    for_slot
                ld      (FOR_CUR+FRM_ENDS),a
                pop     hl
                push    hl
                call    skip_stmt_tail      ; the body starts behind the whole statement, so what
                ld      (FOR_CUR+FRM_BODY),hl ; does not belong there is one Syntax error
                ld      hl,(CURLINE)
                ld      (FOR_CUR+FRM_LINE),hl
                ; The FOR frames a NEXT may match are [CSP, FSP): moving CSP is the push.
                call    for_alloc
                jp      c,gosub_stk_over    ; it would reach the variables: Out of memory
                ex      de,hl
                ld      hl,FOR_CUR
                ld      bc,FOR_FRAME
                ldir
                jp      pop_exec

; --- for_slot: the value in hand in the loop's type -> the frame's field at HL. Out: A =
; the comparison of variable and limit that ends a loop with this step: 4 (>) for a positive
; one, 1 (<) for a negative one, 0 (none) for 0. Clobbers everything.
for_slot:
                push    hl
                ld      a,(FOR_CUR+FRM_KIND)
                cp      2
                jr      z,fsl_int
                call    dac_dbl
                pop     de
                ld      hl,DAC
                ld      a,(hl)              ; the lead byte: 0, or the sign in bit 7
                ld      bc,8
                ldir
                or      a
                ret     z
fsl_sign:
                rlca
                ld      a,4
                ret     nc
                ld      a,1
                ret
fsl_int:
                call    fac_to_int_strict
                pop     hl
                ld      (hl),e
                inc     hl
                ld      (hl),d
                ld      a,d
                or      e
                ret     z
                ld      a,d
                jr      fsl_sign

    IF BASICINT_PINS
; cont_record and ctl_put sit here, at the hole before the $6CF3 pin, so
; the `jr`s that span the hole keep their reach. program.asm holds the copies
; assembled when the pins are off.
; Evidence: tools/pin_plan.py.
cont_record:
                ld      a,(DIRECTF)
                or      a
                ret     nz                  ; direct mode: leave the resume point alone
                ld      (CONTPTR),hl        ; resume token pointer (0 = fresh-line entry)
                ld      hl,(CURLINE)
                ld      (CONTLINE),hl       ; line to resume in (link-field addr)
                inc     a                   ; A is still 0 -> 1
                ld      (CONTVALID),a       ; a CONT resume point is now live
                ret
ctl_put:
                ld      a,l
                ld      (de),a
                inc     de
                ld      a,h
                ld      (de),a
                inc     de
                ret
    ENDIF


; --- fatprim_op: run fatprim-tenant op A ------------------------------------
; Returns what subrom_call returns: CF=1 iff the sub-ROM is absent. Clobbers IX,
; as subrom_call does.
fatprim_op:
                ld      (DISKOP_OP),a
                call    sr_inl1
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_FATPRIM)
                ret
