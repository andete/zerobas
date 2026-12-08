; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-sub — bload.asm  (the BLOAD verb tenant)
; ===========================================================================
; The BLOAD verb's device dispatch, cassette load loop and disk 8.3 name, run
; as a tenant of sub-ROM page 1 (docs/keywords/BLOAD.md "Where it lives"). The body is
; shared with the resident side through basic/bload-body.inc.
;
; The disk load loop itself is disk.rom's (hk_dpbload, disk/kernel-console.asm),
; reached through H_FOPEN, the cell the CF-3300's BLOAD enters once, like LOAD's. For a disk name this tenant builds DISK_FCB_NAME and
; answers BL_STAT = FOPEN_SEL_BLOAD; main (basic/bload.asm) crosses. Page 1
; serves the tape path (TAPIN / TAPION are BIOS, cas_open_match is sub-local);
; `build_83_name` is a sub-local page-1 body (sub/fcbname.asm).
;
; Resident in main, and why:
;   * `load_handoff`: the `,R` tail CALLs INTO THE LOADED PROGRAM. Run inside
;     this tenant's CALSLT it would leave main page 1 switched out, so the
;     tenant returns normally and the resident stub (basic/bload.asm) does the
;     handoff, after disk.rom's load as after the tape's.
;   * `load_error` / `print_string`: the reporter, with many external callers.
;   * `parse_disk_fcb`: a shared service routine, COPIED here (not moved).
;
; INTERRUPTS. The cassette path holds the CPU for the length of a tape read.
; subrom_call enters DI, so this tenant re-enables interrupts at entry and
; disables them before returning. That is safe for the same reason as in
; play_service: an IRQ vectors to $0038 in MAIN page 0, which stays mapped
; throughout a page-1 tenant, and `htimi_guard` (basic/subromcall.asm) sees that
; page 1 is not main-ROM and skips the PLAY/trap seam for that frame. Without
; that guard this would be a wild jump (docs/spec-traps-t1-htimi-page1-safety.md).
; disk.rom's hk_dpbload enables interrupts for the disk load the same way.
;
; The file also hosts a second, unrelated tenant, seqio_tenant
; (SUBROM_IDX_SEQIO): the EOF() answer for a non-disk channel, which in
; practice means the cassette (sq_deveof). It takes the channel's mode in H and
; leaves the answer in the RAM cell SEQ_EOF.
;
; MARSHALLING: BL_PTR in (the staged filename), BL_STAT out (0 = loaded, 1 =
; load_error, FOPEN_SEL_BLOAD = a disk file for main to hand disk.rom, else an
; ERR code). subrom_call clobbers every register and forces CF=0 on return, so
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
                ei                          ; the tape path needs a live ISR; htimi_guard
                                            ; makes that safe while page 1 is ours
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
; (TAPIOF, ERRMARK, then `ret`) instead of aborting, because the body reaches it
; by `jp` from several stack depths and the `ret` must return to the caller.
; The message is not printed here: the resident stub sees BL_STAT and reports
; once.
bl_load_error:
                call    TAPIOF
                ld      a,$EE
                ld      (ERRMARK),a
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
; pdf_baddrive / pdf_badname: the tenant's bindings for parse_disk_fcb's two
; rejects, a drive past B: and a malformed 8.3 name. Each files its MSX ERR code
; in BL_STAT (62 `Bad drive name`, 56 `Bad file name`, as the resident copy in
; basic/str-engine.asm raises) and `ret`s. Reached by `jp` from parse_disk_fcb's
; own level, so the `ret` lands in isd_disk (basic/bload-body.inc), which sees
; BL_STAT set and returns without a load. The codes are the ones every other
; disk verb raises: 62 measured on the CF-3300 for OPEN / KILL / SAVE / FILES /
; RUN and before $FE5D for BSAVE, 56 for KILL / LOAD / SAVE / OPEN / FILES.
; BLOAD's own face for either is unmeasured on the reference.
; No TAPIOF and no ERRMARK: no tape runs on the disk path, and `$EE` at ERRMARK
; marks the PRINTED `load error`, which these are not.
;
; BL_STAT carries an ERR code, not an index: 0 = loaded, 1 = `load error`
; printed, FOPEN_SEL_BLOAD = a disk file for main to load through disk.rom, and
; anything else is the MSX ERR code the resident stub must RAISE (`cp 1`, then
; `jp raise_error` with A already right). So BLOAD can never raise ERR 1 or
; ERR 90 ($5A) through this cell. A missing file (53) and a file with no $FE
; marker (61), measured on the CF-3300, are answered by hk_dpbload in
; DISKOP_STATUS.
; Evidence: scratchpad/drvname_run.out.
pdf_baddrive:
                ld      a,62                ; Bad drive name
                jr      bl_stat_raise
pdf_badname:
                ld      a,56                ; Bad file name
bl_stat_raise:
                ld      (BL_STAT),a
                ret

; Main parses the whole option tail (including the `,offset` expression, since
; `eval` is main page 1 and switched out here) in basic/bload.asm pcr_bload
; before calling in.

; dev_cas: the device name the body compares against.
dev_cas:
                db      "CAS:",0

; --- seqio_tenant: EOF() on a NON-DISK channel (SUBROM_IDX_SEQIO) -----------------
; Only the tape's EOF (op 6) lives here: main's eof_dev (basic/expr.asm) sends
; H = the channel's mode and no op byte. An INPUT channel on disk is disk.rom's.
;   in : H = the channel's FCH_MODES value (not a disk file)
;   out: SEQ_EOF = 1 at the end, else 0 (subrom_call returns only A, so the flag
;        rides in RAM).
; Evidence: scratchpad/ipe_probe.py.
seqio_tenant:
; --- sq_deveof: EOF() on a NON-DISK channel, H = its mode --------
; Measured on the CF-3300: a tape opened FOR INPUT answers 0 while data remains
; and -1 once the last line is read. The tape reader keeps (CAS_BUFP)+CAL_CNT
; on the NEXT byte after every serve and latches CAL_NEEDFILL = 2 when there is
; none, so the end is that latch, or a Ctrl-Z next (the soft end cas_in_getbyte
; stops INPUT# on). A peek, nothing consumed. Any other device channel keeps
; ev_f_ifc's answer: main's deferred FPERR=3 (first error wins), EOF reading 0.
; Evidence: scratchpad/eofcas_run.out.
sq_deveof:
                ld      a,h
                cp      CAS_IN_MODE
                jr      nz,sq_devifc
                ld      a,(CAL_NEEDFILL)
                cp      2
                jr      z,sq_end            ; the tape's last byte was served
                ld      hl,(CAS_BUFP)       ; the channel's own buffer
                ld      a,(CAL_CNT)
                ld      e,a
                ld      d,0
                add     hl,de
                ld      a,(hl)              ; the next byte, not consumed
                ; Look past one LF: the reference's INPUT# swallows the LF after its CR,
                ; but our line reader (read_into_strscr) ignores an LF only when it
                ; reaches it, so after the last line the LF is still next (a bare peek
                ; read 0 where the CF-3300 reads -1). The byte
                ; after it may be the next block's first (not read yet), or nothing (CAL_NEEDFILL 2).
                cp      $0A
                jr      nz,sq_dev1a
                inc     hl
                inc     e
                jr      nz,sq_devnext       ; still inside this buffer
                ; The LF is the buffer's last byte and the next block is not read yet:
                ; consume the LF and read the next block; none means the end.
                call    cal_refill          ; CAL_CNT 0 after; CF = no further block
                ld      a,2
                jr      c,sq_devlast
                xor     a
sq_devlast:
                ld      (CAL_NEEDFILL),a
                jr      c,sq_end
                ld      hl,(CAS_BUFP)       ; the new block, offset 0
sq_devnext:
                ld      a,(hl)
sq_dev1a:
                cp      $1A
                jr      z,sq_end            ; Ctrl-Z next: the soft end
                jr      sq_byte
sq_devifc:
                ld      a,(FPERR)
                or      a
                jr      nz,sq_byte          ; a fault is already pending: it wins
                ld      a,3                 ; FPERR 3 -> ERR 5, as ev_f_ifc
                ld      (FPERR),a
sq_byte:                                    ; not at the end
                ld      hl,SEQ_EOF
                ld      (hl),0
                ret
sq_end:                                     ; at the end
                ld      a,1
                ld      (SEQ_EOF),a
                ret

; The verb body itself, shared with the resident side.
                include "basic/bload-body.inc"       ; do_bload .. isd_disk (+ parse_disk_fcb)
