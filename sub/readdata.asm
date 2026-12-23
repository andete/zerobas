; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; readdata.asm -- the READ/DATA value engine as a page-0 sub-ROM tenant
; (SUBROM_IDX_READVAL). docs/spec-eviction-g7-space.md.
;
; A page-0 tenant may call page-1 residents but not the BIOS or the page-0 low
; region (the float pack), judged transitively (G6 spec §8; evidence/g6_carve_scout.py).
; This engine qualifies: it walks tokenised program RAM (DATAPTR/DATALINE/
; RESTORE_LINE/DATASTATE, all page-3 RAM) and parses ASCII digits, with no eval,
; no float work and no BIOS. One CALSLT per READ item.
;
; The body is basic/readdata-body.inc. Registers cannot ride back through
; subrom_call, so the tenant lands (A, DE) in RDV_ST/RDV_VAL and the resident stub
; rebuilds them. This entry serves a string target, which takes the item by reference; a number goes through
; sub/strheap.asm sh_read_num, which calls read_one_value itself (docs/spec-basic-readvar.md).
;
; skip_spaces, upcase and tok_skip are duplicated sub-locally below (the page-0
; tokeniser's own `upcase` is reused instead; the resident tok_skip and
; sub/lineedit.asm's are page 1).
;
; Clean-room: this is our own code, relocated. No disassembly.

readdata_tenant:
                ei                          ; a DATA scan under DI measured ~90 ms (the
                                            ; program ladder's L2_adven line 40), losing
                                            ; frames and keys. An IRQ takes the $0038
                                            ; trampoline, and nothing the ISR runs
                                            ; touches program text or RDV_*
                call    read_one_value      ; A = status, DE = the item
                ld      (RDV_VAL),de
                ld      (RDV_ST),a
                di                          ; the trampoline contract: DI before ret
                ret

                include "basic/readdata-body.inc"

; --- sub-local skip_spaces (the resident's is page 1) ----------------------
skip_spaces:
                ld      a,(hl)
                cp      ' '
                ret     nz
                inc     hl
                jr      skip_spaces

; --- sub-local tok_skip (page 0's copy of the shared body) -----------------
                include "basic/tokskip-body.inc"
