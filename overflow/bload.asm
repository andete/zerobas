; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-overflow — bload.asm  (the BLOAD verb tenant)
; ===========================================================================
; The BLOAD verb's device dispatch and cassette load loop, run as a tenant of overflow ROM page 1
; (docs/keywords/BLOAD.md "Where it lives"); the body is basic/bload-body.inc. A disk file's BLOAD is the
; disk ROM's, which takes it over at H.PARD (main's ms_bload), so this tenant loads from tape only (TAPIN /
; TAPION are BIOS, cas_open_match is sub-local).
;
; Resident in main, and why:
;   * `load_handoff`: the `,R` tail CALLs INTO THE LOADED PROGRAM. Run inside
;     this tenant's CALSLT it would leave main page 1 switched out, so the
;     tenant returns normally and the resident stub (basic/bload.asm) does the
;     handoff.
;
; INTERRUPTS. The cassette path holds the CPU for the length of a tape read.
; ovf_call enters DI, so this tenant re-enables interrupts at entry and
; disables them before returning. That is safe: an IRQ vectors to $0038 in MAIN
; page 0, which stays mapped throughout a page-1 tenant, and the interrupt's
; work (music, traps, keyboard) is the BIOS's own, all in page 0.
;
; The name is in CAS_WANT; BL_STAT comes back: 0 = loaded, else an ERR code. ovf_call clobbers every register.
;
; CLEAN-ROOM: original code, extracted from our own basic/bload.asm and
; basic/fat.asm. Provenance for the BSAVE tape/disk formats, the DSKIO contract
; and FAT12 is in basic/PROVENANCE.md. The dispatch/marshalling glue is
; own-design. No reference-ROM disassembly. See overflow/PROVENANCE.md.
; ===========================================================================

; --- bload_tenant: the OVF_IDX_BLOAD entry ------------------------------
bload_tenant:
                xor     a
                ld      (BL_STAT),a         ; assume success
                ei                          ; the tape path needs a live ISR
                call    do_bload
                di                          ; ovf_call's CALSLT returns under DI
                ret

; --- sub-local clones of the resident helpers the body calls ----------------
; Copies, not evictions: each also stays resident for callers outside bload.asm.

; bl_tape_dio: the tape SEARCH failed (an I/O error or Ctrl-STOP, cas_open_match's
; CF): motor off, BL_STAT = 19, and the resident stub raises it, as main's
; dpl_dio does for LOAD / CLOAD / RUN / OPEN / MERGE (the VG-8020 gives
; `19 in 20`). Reached by `jp` at do_bload's depth.
bl_tape_dio:
                call    TAPIOF
                ld      a,19                ; Device I/O error
                ld      (BL_STAT),a
                ret

; BL_STAT: 0 = loaded, else the ERR code main raises.
                include "basic/bload-body.inc"       ; do_bload .. is_disk
