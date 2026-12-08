; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; fat.asm -- main page 1 code: ex_for (the FOR statement), cont_record (the CONT
; resume point), ctl_put, and fatprim_op (the call into the sub-ROM's FAT-primitive
; tenant). The first three are assembled only when the fixed-address pins are in
; force (BASICINT_PINS); program.asm holds the other copies.
;
; The FAT12 engine is no longer assembled here: its bodies are the shared files
; basic/fat-prim-body.inc, fat-delete-body.inc, fatio-body.inc,
; fatiocreate-body.inc and fatiow-body.inc, which disk/kernel-hooks.asm includes. The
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
;     National CF-3300 (disk/docs/expansion-protocol.md §3). CY = direction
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

    IF BASICINT_PINS
; ex_for, cont_record and ctl_put sit here, at the hole before the $6CF3 pin, so
; the `jr`s that span the hole keep their reach. program.asm holds the copies
; assembled when the pins are off.
; Evidence: tools/pin_plan.py.
ex_for:
                inc     hl                  ; past the FOR token
                call    req_letter          ; FOR needs a loop variable
                call    for_name            ; FOR_CUR[0..2] = the key; A = the type
                cp      DEFTBL_STR          ; `FOR A$=`, `DEFSTR A` / `FOR AB=`: ERR 13, not ERR 2, as both references
                jp      z,type_mismatch_error ; (tested on the resolved type, not the `$` char)
                push    hl                  ; [cursor]
                call    vaof_oom            ; A = the type, BC = the key (for_name's out) -> HL = the
                                            ; variable's entry, created zero-valued if new, before the
                                            ; start expression; Out of memory is raised inside (vaof_oom)
                ex      (sp),hl             ; HL = cursor, [entry] across '=' + eval
                call    skip_eq             ; '=' -> $EF
                jp      nz,stmt_error
                call    inc_eval            ; DE = initial value, HL advanced
                ex      (sp),hl             ; HL = entry, [cursor]
                push    hl                  ; [cursor][entry]
                call    for_set_at          ; var := initial value, through the entry
                pop     de                  ; DE = the entry
                pop     hl                  ; HL = the cursor
                push    de                  ; [entry] kept for the frame
                call    skip_spaces
                cp      TO_TOKEN           ; TO -> $D9
                jp      nz,stmt_error
                call    inc_eval            ; the limit, as a factor leaves it
                push    hl
                ld      hl,FOR_LIM
                call    slot_store          ; typed, not an int16 tail
                pop     hl
                call    set_factyp2         ; the default STEP below is an int16 1
                call    skip_spaces
                ; The default is loaded first and eval overwrites it, so the
                ; The default step is loaded first and eval overwrites it, so the two arms need
                ; no join. `ld de,nn` touches no flag, so the CP below still reads
                ; skip_spaces' char.
                ld      de,1                ; default step = +1
                cp      STEP_TOKEN         ; STEP -> $DC (optional)
                jr      nz,ef_havestep
                call    inc_eval            ; DE = step
ef_havestep:
                push    hl
                ld      hl,FOR_STEP
                call    slot_store          ; the step, typed
                pop     hl
                ; The loop variable's entry is cached in the int16 limit's spare slot bytes
                ; (FOR_LIM+3..+4) for nx_fast; see program.asm's copy of this routine for why
                ; the address stays valid for the frame's life.
                pop     de                  ; DE = the entry
                ld      a,(FOR_LIM)
                cp      2
                jr      nz,ef_nocache       ; a float limit uses those bytes
                ld      (FOR_LIM+3),de
ef_nocache:
                ld      (FOR_BODY),hl       ; the resume ptr (loop body)
                push    hl                  ; the body ptr rides the stack to the tail below;
                                            ; ldir does not touch the stack
                ld      hl,(CURLINE)        ; HL is free: it is reloaded with FOR_FRAME below
                ld      (FOR_LINE),hl       ; HL is reloaded with FOR_FRAME just below
                ; FSP is not touched here, and the NEXT walk rests on that: the FOR run is
                ; [CSP, FSP), so lowering the frontier is the push and the run stays
                ; contiguous -- nothing but a FOR frame is pushed without also moving FSP.
                ; A fault the limit or STEP expression deferred (a string: Type mismatch; STEP
                ; with nothing: Missing operand) is raised here, before the frame is pushed, so
                ; RESUME NEXT never finds a frame with a 0 step. The _popbc entry discards the
                ; body pointer pushed above along with its own return. The call replaces `ld
                ; hl,FOR_FRAME / call ctl_alloc` at the same 6 B: a longer sequence shifts the
                ; code below the $6CF3 pin and breaks machine-code programs that call into it.
                ; for_alloc lives in front of the $72D4 pin (basic/field.asm).
                ; Evidence: probes/basic/spec/kfor.py.
                call    check_expr_errors_popbc
                call    for_alloc           ; HL := FOR_FRAME, ctl_alloc (its carry out)
                jp      c,ef_over           ; collided with the variable area
                ex      de,hl               ; DE = the frame base (ldir destination)
                ld      hl,FOR_CUR          ; push the FOR_FRAME-byte frame
                ld      bc,FOR_FRAME
                ldir
                jp      pop_exec            ; HL = loop body -> run it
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


                include "basic/fatiocreate-body.inc"   ; fat_io_create: assembled only under SUB_BUILD/DISK_BUILD (disk.rom); nothing here

                include "basic/fatiow-body.inc"        ; fat_io_putbyte/fwr_bytes_inc/fat_io_close: SUB_BUILD/DISK_BUILD only (disk.rom); nothing here

; --- fatprim_op: run fatprim-tenant op A ------------------------------------
; Returns what subrom_call returns: CF=1 iff the sub-ROM is absent. Clobbers IX,
; as subrom_call does.
fatprim_op:
                ld      (DISKOP_OP),a
                call    sr_inl1
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_FATPRIM)
                ret
