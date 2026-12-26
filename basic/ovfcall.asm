; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; ovfcall.asm -- the calls into the overflow ROM, in the page-0 low region (included
; by basic/main.asm). docs/spec-basic-overflow-rom.md §3c/§3g.
;
; Contents: ovf_call, the dispatcher into an overflow ROM tenant.
; The boot-time test that the overflow ROM is there is try_ovf_slot, basic/ovfboot.asm.
;
; Why page 0: these bodies must stay below $4000. They are reached from contexts where
; main page 1 is switched out (an overflow ROM page-1 tenant) or from the interrupt. Callers
; elsewhere reach them with normal slot-0 mapping, so a page-1 to page-0 call is fine.
; ovf_call issuing a page-0 CALSLT from page-0 code is also fine: CALSLT restores
; page 0 to slot 0 before returning.
;
; Sources: the MSX2 Technical Handbook, for CALSLT. The RDSLTs read only our overflow ROM bytes; no C-BIOS code is
; read or relocated (firewall §3g).
;
; Clean-room: nothing here is derived from a disassembly or byte-copy of any
; reference BIOS/BASIC ROM. The CALSLT contract is a public MSX2 Technical Handbook
; ABI, and the dispatch glue is own-design. See basic/PROVENANCE.md.

; try_ovf_slot lives in main page 1 (basic/ovfboot.asm); it is boot-time-only, so
; neither a page-1 tenant nor the $0038 ISR can reach it. What is here is what must
; stay below $4000: the runtime dispatcher, the ISR guard, and the trampoline body.

; ovf_call: call an overflow ROM tenant. IX = its entry address (OVF_ENTRY_BASE_P0 or _P1 + 3*index);
; arguments and results are in registers CALSLT passes on (HL, DE, BC in; HL, DE, A out) or in RAM.
; The overflow ROM is part of BASIC: OVF_SLOT is the slot it is built for, and the start-up has seen it
; there. A page-0 tenant runs without the BIOS and its $0038 in page 0, so the whole call is under DI
; (§3b/§3d). CALSLT clobbers every register, so the caller guards what is live.
;   out: A = the tenant's, Z iff it is 0, CF = 0.
; Evidence: evidence/blocker_watch.out.
; the overflow ROM call wrapper: analysed inside each caller, the tenant (IX) is a constant at the CALSLT
; z80flow: inline
ovf_call:
                ld      iy,OVF_SLOT * 256   ; IYh = the slot (CALSLT ABI)
                di
                call    CALSLT
                ei
                or      a
                ret
