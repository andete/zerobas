; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; lrsetst.asm -- the LSET/RSET record-field store as a page-0 sub-ROM tenant
; (SUBROM_IDX_LRSETST). docs/spec-basic-fldary.md §6.4.
;
; Clean-room: zerobas's own code. Nothing here is derived from a disassembly
; or byte-copy of any reference ROM. Verb semantics (LSET left-justifies and
; space-pads, RSET right-justifies, a too-long value truncates from the right)
; follow the public MSX-BASIC language reference.
; Basis: basic/PROVENANCE.md §random-access records.
;
; Called from lrset_common (basic/field.asm). Every input is a RAM cell that
; survives CALSLT (LRSET_DEST, LRSET_W, LRSET_JUST, STRPTR) and nothing is
; returned, so no register marshalling is needed. pu_deref_body lives in the
; main low region, which a page-0 CALSLT switches out, so it is inlined below.
; Cold path: once per LSET/RSET statement.
;
; Page-0 clean: RAM only. No BIOS call, no low-region call, no main page-1
; call, no data target outside this file.

; --- lrset_store_tenant ----------------------------------------------------
; in:  (LRSET_DEST)= destination address: the target variable's own body
;                    (docs/spec-basic-lrvar.md §4.1); for a FIELDed target that
;                    is its slice of the record buffer
;      (LRSET_W)   = destination width 0..255, the target's current length.
;                    Width 0 (an unset target) makes the routine a no-op rather
;                    than a write through a null body pointer (spec §4.3); the
;                    `jr z` and the `ret z` below both rely on that.
;      (LRSET_JUST)= the verb's token: bit 0 clear left-justify (LSET), set right (RSET)
;      (STRPTR)   -> the source [len][ptr] descriptor
; out: the destination is space-filled, then min(srclen,width) bytes are copied
;      into it, left- or right-aligned. No failure mode.
; Clobbers AF,BC,DE,HL (tenant convention).
lrset_store_tenant:
                ld      hl,(LRSET_DEST)     ; HL = destination start
                ; space-fill the whole destination
                push    hl
                ld      a,(LRSET_W)
                or      a
                jr      z,lrst_filled
                ld      b,a
lrst_fill:
                ld      (hl),' '
                inc     hl
                djnz    lrst_fill
lrst_filled:
                pop     hl                  ; HL = field start
                ld      de,(STRPTR)
                ld      a,(de)              ; source length
                ld      c,a                 ; C = source length
                push    hl                  ; guard field start
                ld      h,d
                ld      l,e                 ; HL = source descriptor addr
                ; --- pu_deref_body inlined: [len][ptr] -> body. A is dead here (reloaded
                ; from LRSET_W below), so no push af/pop af.
                inc     hl
                ld      a,(hl)              ; ptr-lo
                inc     hl
                ld      h,(hl)              ; ptr-hi
                ld      l,a                 ; HL = source bytes
                ex      de,hl               ; DE = source bytes
                pop     hl                  ; HL = field start (restored)
                ld      a,(LRSET_W)
                cp      c
                jr      nc,lrst_ncopy       ; width >= len -> copy len
                ld      c,a                 ; width < len -> copy width (truncate)
lrst_ncopy:
                ld      a,(LRSET_JUST)
                rra                         ; bit 0: the RSET token's
                jr      nc,lrst_copy        ; left: dest = field start
                ; right: dest = field start + (width - ncopy)
                ld      a,(LRSET_W)
                sub     c
                add     a,l
                ld      l,a
                jr      nc,lrst_copy
                inc     h
lrst_copy:
                ld      a,c
                or      a
                ret     z                   ; nothing to copy
                ld      b,c
lrst_cp:
                ld      a,(de)
                ld      (hl),a
                inc     de
                inc     hl
                djnz    lrst_cp
                ret
