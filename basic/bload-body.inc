; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; bload-body.inc — the BLOAD verb body (dispatch + tape load).
; ===========================================================================
; Home: the overflow ROM page-1 tenant (overflow/bload.asm, OVF_IDX_BLOAD;
; docs/keywords/BLOAD.md "Where it lives"). No other ROM includes this file.
;
; A disk file's BLOAD is the disk ROM's, which takes it over at H.PARD (main's ms_bload); this body loads
; from tape only: a "CAS:" name, or any name when there is no disk ROM.
;
; Every name it calls resolves on the tenant's side:
;   bl_tape_dio — 19 for a failed tape search / read.
;   The ,R exec jump is main's (basic/bload.asm load_handoff): it CALLs into the
;     loaded program, so it must not run inside the tenant's CALSLT, which
;     would leave main page 1 switched out. The tenant returns normally.
;
; TAPIN/TAPION/TAPIOF are BIOS calls; main page 0 stays mapped while a page-1
; tenant runs, so they are reachable from both sides unchanged.
;
; CLEAN-ROOM: extracted verbatim from our own basic/bload.asm; provenance for the
; BSAVE formats is unchanged (basic/PROVENANCE.md).
; ===========================================================================


do_bload:
                ; The name is in CAS_WANT (main's file_name); the search leaves the tape at the data block.
                ; Evidence: probes/basic/basic_probe_casbin.py.
                ld      a,BINARY_ID
                ld      (CM_STATUS),a       ; the type asked for
                call    cas_open_match      ; Found:/Skip : rows, as the reference
                jp      c,bl_tape_dio       ; I/O error / Ctrl-STOP: 19

                ; --- data block: skip its tone, then read the 6-byte header --
                call    TAPION              ; sync block 2 (data)
                jp      c,bl_tape_dio       ; Ctrl-STOP / I/O -> 19, raised

                ; spec-bload-r.md §1: start(LE), end(LE), exec(LE) -- into
                ; CURPTR, ENDPTR, EXECPTR, six contiguous bytes (sysvars.inc).
                ; CF is tested on every read: a Ctrl-STOP mid-header must not
                ; load to a garbage range (VG-8020: 19 in 15).
                ld      hl,CURPTR
blh_lp:
                push    hl                  ; TAPIN trashes every register
                call    TAPIN
                pop     hl
                jp      c,bl_tape_dio       ; Ctrl-STOP / I/O -> 19, raised
                ld      (hl),a
                inc     hl
                ld      a,l
                cp      low (EXECPTR + 2)
                jr      nz,blh_lp
                call    bl_apply_ofs        ; + BLOAD's ,offset

                ; --- load loop: bytes start..end inclusive, verbatim --------
                ; spec-bload-r.md §2. State lives in RAM because TAPIN trashes
                ; all registers on every call.
load_loop:
                call    TAPIN
                jp      c,bl_tape_dio       ; Ctrl-STOP in the data -> 19
                ld      hl,(CURPTR)
                ld      (hl),a              ; store the byte
                ld      de,(ENDPTR)
                or      a
                sbc     hl,de
                add     hl,de               ; HL = CURPTR again (Z kept from sbc)
                jp      z,TAPIOF            ; cur == end -> last byte stored: motor
                                            ; off; its `ret` ends the tape load
                inc     hl
                ld      (CURPTR),hl
                jr      load_loop
                ; The end is a tail jump, not a call into bl_apply_ofs: the
                ; offset is added once, in the header read above (VG-8020 runs
                ; exec + ofs), as on the disk path.

; bl_apply_ofs -- add BL_OFS (set by main's pcr_bload) to the header's start,
; end and exec, wrapping at 16 bits, as the CF-3300 does to all three.
; Evidence: evidence/casofs_probe.py.
bl_apply_ofs:
                ld      de,(BL_OFS)
                ld      hl,(CURPTR)
                add     hl,de
                ld      (CURPTR),hl
                ld      hl,(ENDPTR)
                add     hl,de
                ld      (ENDPTR),hl
                ld      hl,(EXECPTR)
                add     hl,de
                ld      (EXECPTR),hl
                ret

; The ,R hand-off is main's (basic/bload.asm load_handoff / lh_back); RUNFLAG
; and EXECPTR reach it in RAM.

; The disk load (mount, find, header, offset, data into RAM or through WRTVRM,
; errors 53 and 61) is disk.rom's hk_dpbload (disk/kernel.asm).
