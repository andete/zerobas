; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-overflow — casmatch.asm  (cassette name-match/skip tenant)
; ===========================================================================
; Page-1 overflow ROM tenants for the cassette reader: cas_open_match and
; cas_skip_data (tape name matching and skipping, with the tok_payload helper)
; behind casmatch_tenant. The bodies are in basic/casmatch-body.inc, basic/tokpay-body.inc and
; basic/cal-refill-body.inc, included at the end of this file; basic/cload.asm
; keeps only a small stub that calls in through ovf_call.
;
; cas_open_match takes no register inputs; its only caller-visible output is CF
; (matched vs not-found/tape-error) plus the RAM cell CAS_HDRID, set on a match.
; ovf_call always clears CF on return (CALSLT's own `or a`,
; basic/ovfcall.asm), so casmatch_tenant converts CF to a status byte
; (CM_STATUS, aliased onto the shared DISKOP_STATUS cell: one ovf_call reaches
; exactly one tenant, so the value namespaces never collide) that the resident
; stub (basic/cload.asm `cas_open_match`) converts back to CF.
;
; cal_refill is here for cas_skip_data's csd_ascii arm; main has its own copy.
;
; CLEAN-ROOM: original code, extracted verbatim from our own basic/cload.asm
; (see that file's header for the cassette file-format provenance: MSX2
; Technical Handbook cassette file format, an allowed source). The dispatch/
; marshalling glue is own-design. No reference-ROM disassembly. See
; overflow/PROVENANCE.md.
; ===========================================================================

; --- casmatch_tenant: the OVF_IDX_CASMATCH entry ------------------------
casmatch_tenant:                            ; C = the type asked for
                ld      a,c
                ld      (CM_STATUS),a
                call    cas_open_match
                jr      c,cmt_fail
                xor     a
                jr      cmt_store
cmt_fail:
                ld      a,1
cmt_store:
                ld      (CM_STATUS),a
                ret

                include "basic/casmatch-body.inc"    ; cas_open_match..cas_skip_data
                include "basic/tokpay-body.inc"      ; tok_payload
                include "basic/cal-refill-body.inc"  ; cal_refill
