; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-sub — casmatch.asm  (cassette name-match/skip tenant)
; ===========================================================================
; Page-1 sub-ROM tenants for the cassette reader: cas_open_match and
; cas_skip_data (tape name matching and skipping, with the tok_payload helper)
; behind casmatch_tenant, and the ASCII byte source behind casget_tenant. The
; bodies are in basic/casmatch-body.inc, basic/tokpay-body.inc and
; basic/cal-refill-body.inc, included at the end of this file; basic/cload.asm
; keeps only small stubs that call in through subrom_call.
;
; cas_open_match takes no register inputs; its only caller-visible output is CF
; (matched vs not-found/tape-error) plus the RAM cell CAS_HDRID, set on a match.
; subrom_call always clears CF on return (CALSLT's own `or a`,
; basic/subromcall.asm), so casmatch_tenant converts CF to a status byte
; (CM_STATUS, aliased onto the shared DISKOP_STATUS cell: one subrom_call reaches
; exactly one tenant, so the value namespaces never collide) that the resident
; stub (basic/cload.asm `cas_open_match`) converts back to CF.
;
; cal_refill lives here only; its callers are all in this file: cas_skip_data's
; csd_ascii arm, cal_serve and cas_ascii_setup. It touches only TAPION/TAPIN
; (page-0 BIOS) and CAS_BUFP/CAL_CNT (RAM).
;
; CLEAN-ROOM: original code, extracted verbatim from our own basic/cload.asm
; (see that file's header for the cassette file-format provenance: MSX2
; Technical Handbook cassette file format, an allowed source). The dispatch/
; marshalling glue is own-design. No reference-ROM disassembly. See
; sub/PROVENANCE.md.
; ===========================================================================

; --- casmatch_tenant: the SUBROM_IDX_CASMATCH entry ------------------------
casmatch_tenant:
                call    cas_open_match
                jr      c,cmt_fail
                xor     a
                jr      cmt_store
cmt_fail:
                ld      a,1
cmt_store:
                ld      (CM_STATUS),a
                ret


; --- casget_tenant: the SUBROM_IDX_CASGET entry -----------------------------
; The cassette ASCII byte source. In: L = the op.
;   L = 0  serve the next byte          -> A = the byte (the resident stub
;          (cal_getbyte, basic/cload.asm) answered the latched EOF already)
;   L = 1  prime data blocks 1 and 2    -> A = 0 ok, $FF block 1 unreadable
; CF cannot cross a CALSLT, so op 1's is folded into A with `sbc a,a`.
; The tape-timing requirements in basic/cload.asm's header hold: the refill runs
; back-to-back with the byte that drains a buffer, and its state stays in RAM
; (CAL_*), never on the stack across TAPIN.
casget_tenant:
                ld      a,l
                or      a
                jr      z,cal_serve
                call    cas_ascii_setup
                sbc     a,a                 ; CF -> $FF, clear -> 0
                ret

; --- cal_serve: cal_getbyte's body, verbatim from basic/cload.asm -----------
cal_serve:
                ; One buffer, the channel's own (CAS_BUFP), as on the VG-8020
                ; (scratchpad/casbuf_probe.out). The motor stops after every block, so
                ; the tape waits while a block's lines are crunched and the buffer is
                ; refilled when it drains (scratchpad/casmotor_probe.out: the reference
                ; does exactly that, motor off between blocks).
                ld      hl,(CAS_BUFP)
                ld      a,(CAL_CNT)
                ld      e,a
                ld      d,0
                add     hl,de               ; HL = buffer + CAL_CNT
                ld      a,(hl)              ; A = the byte to return
                ld      b,a                 ; hold it across the bump (and any refill)
                ld      a,e
                inc     a                   ; advance position; 255 -> 0 wraps (8-bit)
                ld      (CAL_CNT),a
                jr      nz,cal_srv_ret      ; still within the buffer -> done
                ; This byte drained the buffer: refill it with the next block now
                ; (the byte must survive TAPIN, which clobbers every register).
                ld      a,b
                ld      (CAL_SAVE),a
                call    cal_refill          ; CF = no further block
                ld      a,0                 ; NOT `xor a`: cal_refill's CF is the
                jr      nc,cal_gb_flag      ;  test here
                ld      a,2                 ; none: a TERMINAL eof for the next call
cal_gb_flag:
                ld      (CAL_NEEDFILL),a
                ld      a,(CAL_SAVE)
                ld      b,a                 ; restore the byte to return
cal_srv_ret:
                ld      a,b
                or      a                   ; CF clear = byte valid
                ret

; --- cas_ascii_setup, verbatim from basic/cload.asm ---------------------------
cas_ascii_setup:
                ; Prime data block 1 into the channel's buffer (CAS_BUFP, set by the
                ; resident caller): one block, the reference's way.
                call    cal_refill          ; data block 1 leader + slurp 256 bytes
                ret     c                   ; block 1 unreadable -> CF
                xor     a                   ; CF clear: block 1 primed OK
                ld      (CAL_NEEDFILL),a    ; more blocks may follow (learned on drain)
                ret                         ; (CAL_CNT: cal_refill's success exit
                                            ; leaves it 0 -- serve from position 0)

                include "basic/casmatch-body.inc"    ; cas_open_match..cas_skip_data
                include "basic/tokpay-body.inc"      ; tok_payload
                include "basic/cal-refill-body.inc"  ; cal_refill
