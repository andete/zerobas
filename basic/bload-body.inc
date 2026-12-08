; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; bload-body.inc — the BLOAD verb body (dispatch + tape load + the disk name).
; ===========================================================================
; Home: the sub-ROM page-1 tenant (sub/bload.asm, SUBROM_IDX_BLOAD), evicted
; there in the repack build to free main page-1 space (docs/spec-traps-t3-key.md
; §7.6). No other ROM includes this file.
;
; The disk load is disk.rom's (hk_dpbload, disk/kernel.asm), reached through
; H_FOPEN with FOPEN_SEL_BLOAD, the cell the CF-3300's BLOAD enters. For a disk
; name this body builds DISK_FCB_NAME and answers BL_STAT = FOPEN_SEL_BLOAD;
; main (basic/bload.asm) makes the crossing.
;
; Every name it calls resolves on the tenant's side:
;   parse_disk_fcb / bl_upcase — sub-local copies in sub/bload.asm. The tenant
;     binds parse_disk_fcb's two rejects, pdf_baddrive and pdf_badname, to
;     62 / 56 in BL_STAT, which main raises.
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
; Disk path: build the 8.3 name, then hand the load to main, which crosses to
; disk.rom.
;
; On entry to is_disk: the top of the stack holds the filename start (the
; char after the opening quote), and HL points partway through the prefix
; comparison (it must not be trusted -- restore from the stack). DE is
; don't-care.
;
; FCB convention (CP/M / MSX-DOS, MSX2 TH): drive code 0=default, 1=A, 2=B.
; The 11-byte 8.3 name field is space-padded ($20), upper-cased. See
; basic/sysvars.inc DISK_FCB and PROVENANCE.md §disk-BLOAD scratch FCB.
is_disk:
                pop     hl                  ; HL = filename start (staged copy)
                ; With no disk the cassette is the default device (VG-8020), and
                ; a drive name is 56. Main's nodisk_dev cannot be called from
                ; here (main page 1 is switched out), so the rule is restated:
                ; the tape path never reads the name (TAPION takes the next file).
                ld      a,(DISKSLOT_OK)
                or      a
                jr      nz,isd_disk
                inc     hl
                ld      a,(hl)
                cp      ':'
                jr      nz,isd_tape
                ld      a,56                ; Bad file name -- main raises it
                ld      (BL_STAT),a
                ret
isd_tape:
                dec     hl                  ; back to the name's FIRST char --
                                            ; is_tape reads the name (the `cp ':'`
                                            ; above stepped one past it)
                jr      is_tape_named       ; (past is_tape's drop of a pushed start)
isd_disk:
                ; The load itself is disk.rom's: the CF-3300's BLOAD enters $FE5D
                ; once, as LOAD does (disk/docs/disk-code-home.md §3;
                ; disk/docs/expansion-protocol.md §8.2). The tenant builds the name and answers BL_STAT =
                ; FOPEN_SEL_BLOAD; main crosses H_FOPEN with it (basic/bload.asm)
                ; and disk.rom's hk_dpbload runs the load over its own FAT. The
                ; tail was parsed by main's pcr_bload.
                call    parse_disk_fcb      ; DISK_FCB_DRV + DISK_FCB_NAME; a bad drive
                                            ; or name files 62 / 56 and returns HERE
                ld      hl,BL_STAT
                ld      a,(hl)
                or      a
                ret     nz                  ; 62 / 56: main raises it; nothing is read
                push    hl                  ; a wildcard name is 56 too, as for LOAD
                ; Evidence: scratchpad/wildload_snap_cf.out.
                ld      hl,DISK_FCB_NAME    ; (`BLOAD "GB.*"` with GB.BIN: CF-3300, measured)
                ld      bc,11
                ld      a,'?'
                cpir
                pop     hl
                ld      a,56
                jr      z,bl_wild
                ld      a,FOPEN_SEL_BLOAD   ; a disk file, its name built: main loads
bl_wild:                                    ;  it through disk.rom
                ld      (hl),a
                ret

                include "basic/pdfcb-body.inc"

; The disk load (mount, find, header, offset, data into RAM or through WRTVRM,
; errors 53 and 61) is disk.rom's hk_dpbload (disk/kernel.asm).
