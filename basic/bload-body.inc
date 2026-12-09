; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; bload-body.inc — the BLOAD verb body (dispatch + tape load).
; ===========================================================================
; Home: the sub-ROM page-1 tenant (sub/bload.asm, SUBROM_IDX_BLOAD;
; docs/keywords/BLOAD.md "Where it lives"). No other ROM includes this file.
;
; A disk file's BLOAD is the disk ROM's, which takes it over at H.PARD (main's ms_bload); this body loads
; from tape only: a "CAS:" name, or any name when there is no disk ROM.
;
; Every name it calls resolves on the tenant's side:
;   bl_upcase — a sub-local copy in sub/bload.asm.
;   bl_load_error — sub-local in the tenant: TAPIOF + ERRMARK, sets BL_STAT and
;     rets; the resident stub does the reporting once on the way out.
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
                ; --- parse: <name expression> [ ,R ] -----------------------
                ; HL arrives (via BL_PTR) pointing at a staged, '"'-terminated
                ; copy of the evaluated filename: str_eval lives in main page 1
                ; and cannot be called from a page-1 tenant, so the resident stub
                ; in basic/bload.asm does it.
                ; --- device dispatch: "CAS:" -> tape, else -> disk ----------
                ; Match the literal "CAS:" prefix without side effects and take
                ; the tape path only when all of it matched, so a name like
                ; "CASE.BIN" falls through to the disk path.
                push    hl                  ; remember filename start
                ld      de,dev_cas          ; compare device name to "CAS:"
parse_dev:
                ld      a,(de)
                or      a
                jr      z,is_tape           ; matched all of "CAS:" -> tape
                ld      c,a                 ; expected (uppercase) char
                ld      a,(hl)              ; typed char
                call    bl_upcase              ; case-insensitive (typed may be lower)
                cp      c
                jr      nz,is_disk          ; prefix mismatch -> disk path (out of jr range)
                inc     hl
                inc     de
                jr      parse_dev
is_tape:
                pop     af                  ; discard saved filename start
is_tape_named:                              ; (isd_tape: nothing pushed)
                ; The `,R` / `,S` / `,offset` tail is already parsed by main's
                ; pcr_bload (basic/bload.asm), which needs `eval` for the offset.
                ; RUNFLAG / VRAM_FLAG / BL_OFS are set.
                ld      a,(VRAM_FLAG)
                or      a
                jp      nz,bl_load_error       ; ,S VRAM-from-tape not supported here
                ; The tape is searched by name and type, as every other tape verb
                ; does (VG-8020: BLOAD"CAS:X" skips a binary Y and loads X). The
                ; name goes into CAS_WANT (cascap-body.inc, shared with main), bit
                ; 6 = binary, and the sub-local matcher leaves the tape at the
                ; DATA block.
                ; Evidence: probes/basic/basic_probe_casbin.py.
                call    cas_capture_cut     ; a . ends the name; HL past "CAS:" (or the bare diskless name)
                ld      hl,CAS_WANT_ON
                set     6,(hl)              ; BLOAD wants $D0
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
; Evidence: scratchpad/casofs_probe.py.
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

; ===========================================================================
; is_disk -- a name without "CAS:". The tenant only sees one with no disk ROM: with one, sub/loadsave.asm
; ls_bload hands it to the disk ROM's BLOAD (main's ms_bload), and main's nodisk_dev has already raised 56
; for a drive name. With no disk the cassette is the default device (VG-8020), and the tape path never reads
; the name (TAPION takes the next file). On entry the top of the stack holds the name's start.
is_disk:
                pop     hl                  ; HL = filename start (staged copy)
                jr      is_tape_named       ; (past is_tape's drop of a pushed start)

; The disk load (mount, find, header, offset, data into RAM or through WRTVRM,
; errors 53 and 61) is disk.rom's hk_dpbload (disk/kernel.asm).
