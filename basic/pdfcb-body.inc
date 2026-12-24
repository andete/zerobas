; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; pdfcb-body.inc — parse_disk_fcb, the disk drive-letter + 8.3-name parser.
; ===========================================================================
; Clean-room: zerobas's own code, split verbatim out of basic/bload.asm's parse
; layer so the resident and tenant copies cannot drift. The 8.3 name rules are
; the public FAT12 ones; nothing here is derived from a disassembly or byte-copy
; of any reference ROM. Basis: basic/PROVENANCE.md.
; ===========================================================================
; Split out of bload-body.inc because it has NINE external callers (do_files,
; do_kill, do_name, do_open, do_run, ex_merge, bsv_is_disk, sav_is_disk,
; dl_is_disk) and so must stay RESIDENT in zerobas's build even though the
; BLOAD verb around it moves to a sub-ROM tenant (docs/archive/spec-traps-t3-key.md §7.6).
; Included once, from basic/bload.asm: the resident copy those callers use. pdf_baddrive / pdf_badname
; raise 62 / 56.
; ===========================================================================

; parse_disk_fcb — parse a disk filename into the scratch FCB at DISK_FCB.
; The drive-letter + 8.3-name logic in one place.
;   in:  HL -> first char of the quoted name (the byte after the opening '"'),
;             possibly an "A:"/"B:" drive prefix.
;   out: DISK_FCB_DRV = drive code (1=A, 2=B; default A when no prefix);
;        DISK_FCB_NAME = the 11-byte space-padded upper-case 8.3 field;
;        HL -> the closing '"' (so parse_close_run resumes there).
; A drive past B: goes to pdf_baddrive (ERR 62) and a structurally malformed 8.3
; name to pdf_badname (ERR 56): RAISED resident; in the BLOAD tenant filed in
; BL_STAT, returning to the caller (see above). Clobbers A, B, C, DE, HL.
parse_disk_fcb:
                call    ext_name            ; CF: a cartridge's device (basic/extdev.asm)
                call    nc,pdf_drive
pdf_name:
                call    build_83_name       ; HL advanced to the closing quote
                ret     nc
                ld      a,(DISK_FCB_DRV)
                cp      EXT_DRV
                ret     nc                  ; a device needs no file name
                ; A malformed name is `Bad file name` (ERR 56), raised, not
                ; load_error's print-and-return: a return from here would land in
                ; the caller, which would go on with a half-built pattern.
                ; Measured uniform across KILL/LOAD/SAVE/OPEN/FILES on the
                ; reference, so one site serves all eleven callers. The drive-letter
                ; reject above raises 62 through pdf_baddrive, as the reference
                ; (evidence/drvname_run.out).
                ; `pdf_badname` binds per build: the resident copy raises ERR 56;
                ; the tenant copy (reached only by do_bload in sub/bload.asm) files
                ; 56 in BL_STAT and returns, and main raises it. BLOAD's own
                ; answer on the reference is unmeasured.
                jp      pdf_badname
; pdf_drive -- the drive of the name at HL. out: A = DISK_FCB_DRV = 0 when none is typed (the default drive, the
; FCB's own code for it), 1 = A:, 2 = B:, Z = none typed; HL = the name behind it.
; Another character before the `:` is Bad drive name.
pdf_drive:
                inc     hl
                ld      a,(hl)
                dec     hl
                cp      ':'
                ld      a,0
                jr      nz,pdf_set
                ld      a,(hl)
                and     $DF                 ; upper case
                sub     'A'
                cp      2
                jp      nc,pdf_baddrive
                inc     a
                inc     hl
                inc     hl
pdf_set:
                ld      (DISK_FCB_DRV),a
                or      a
                ret
