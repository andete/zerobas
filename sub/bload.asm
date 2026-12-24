; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-sub — bload.asm  (the BLOAD verb tenant)
; ===========================================================================
; The BLOAD verb's device dispatch and cassette load loop, run as a tenant of sub-ROM page 1
; (docs/keywords/BLOAD.md "Where it lives"); the body is basic/bload-body.inc. A disk file's BLOAD is the
; disk ROM's, which takes it over at H.PARD (main's ms_bload), so this tenant loads from tape only (TAPIN /
; TAPION are BIOS, cas_open_match is sub-local).
;
; Resident in main, and why:
;   * `load_handoff`: the `,R` tail CALLs INTO THE LOADED PROGRAM. Run inside
;     this tenant's CALSLT it would leave main page 1 switched out, so the
;     tenant returns normally and the resident stub (basic/bload.asm) does the
;     handoff.
;   * `load_error` / `print_string`: the reporter, with many external callers.
;
; INTERRUPTS. The cassette path holds the CPU for the length of a tape read.
; subrom_call enters DI, so this tenant re-enables interrupts at entry and
; disables them before returning. That is safe: an IRQ vectors to $0038 in MAIN
; page 0, which stays mapped throughout a page-1 tenant, and the interrupt's
; work (music, traps, keyboard) is the BIOS's own, all in page 0.
;
; MARSHALLING: BL_PTR in (the staged filename), BL_STAT out (0 = loaded, 1 =
; load_error, else an ERR code). subrom_call clobbers every register and forces CF=0 on return, so
; neither the cursor nor a carry can ride in registers. The cells are BL_PTR /
; BL_STAT rather than aliases of DISKOP_HL / DISKOP_STATUS because the status is
; held across the whole load.
;
; CLEAN-ROOM: original code, extracted from our own basic/bload.asm and
; basic/fat.asm. Provenance for the BSAVE tape/disk formats, the DSKIO contract
; and FAT12 is in basic/PROVENANCE.md. The dispatch/marshalling glue is
; own-design. No reference-ROM disassembly. See sub/PROVENANCE.md.
; ===========================================================================

; --- bload_tenant: the SUBROM_IDX_BLOAD entry ------------------------------
bload_tenant:
                xor     a
                ld      (BL_STAT),a         ; assume success; load_error flips it
                ld      (DISKOP_ERR),a      ; no DSKIO failure pending yet
                ld      hl,(BL_PTR)         ; token cursor (from the resident stub)
                ei                          ; the tape path needs a live ISR
                call    do_bload
                di                          ; subrom_call's CALSLT returns under DI
                ret

; --- sub-local clones of the resident helpers the body calls ----------------
; Copies, not evictions: each also stays resident for callers outside bload.asm.

; bl_upcase: upcase A. A clone of basic/interp.asm's `upcase`, kept here
; because check_tenant_closure.py --page1 tells a sub-local routine from a
; switched-out main one by name (a defined label vs an imported equ), so an
; `equ` alias would read as a main-page-1 escape.
bl_upcase:
                cp      'a'
                ret     c
                cp      'z'+1
                ret     nc
                sub     $20
                ret

; bl_load_error: sub-local reporter. Mirrors the resident routine's shape
; (TAPIOF, then `ret`) instead of aborting, because the body reaches it
; by `jp` from several stack depths and the `ret` must return to the caller.
; The message is not printed here: the resident stub sees BL_STAT and reports
; once.
bl_load_error:
                call    TAPIOF
                ld      a,1
                ld      (BL_STAT),a
                ret

; bl_tape_dio: the tape SEARCH failed (an I/O error or Ctrl-STOP, cas_open_match's
; CF): motor off, BL_STAT = 19, and the resident stub raises it, as main's
; dpl_dio does for LOAD / CLOAD / RUN / OPEN / MERGE (the VG-8020 gives
; `19 in 20`). Reached by `jp` at do_bload's depth.
bl_tape_dio:
                call    TAPIOF
                ld      a,19                ; Device I/O error
                ld      (BL_STAT),a
                ret

                include "basic/cascap-body.inc"     ; cas_capture_name
                include "basic/cascut-body.inc"     ; cas_capture_cut: a '.' ends the name
; BL_STAT carries an ERR code, not an index: 0 = loaded, 1 = `load error` printed, anything else the MSX ERR
; code the resident stub raises (`cp 1`, then `jp raise_error` with A already right), so BLOAD can never raise
; ERR 1 through this cell.

; Main parses the whole option tail (including the `,offset` expression, since
; `eval` is main page 1 and switched out here) in basic/bload.asm pcr_bload
; before calling in.

; dev_cas: the device name the body compares against.
dev_cas:
                db      "CAS:",0

; The verb body itself, shared with the resident side.
                include "basic/bload-body.inc"       ; do_bload .. is_disk
