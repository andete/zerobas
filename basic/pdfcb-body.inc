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
; dl_is_disk) and so must stay RESIDENT in the repack build even though the
; BLOAD verb around it moves to a sub-ROM tenant (docs/spec-traps-t3-key.md §7.6).
; Included from THREE places, byte-identically:
;   * bload-body.inc, at its original position;
;   * basic/bload.asm's repack branch -- the resident copy those nine keep calling;
;   * transitively into sub/bload.asm (via bload-body.inc) -- the tenant's copy.
; The resident and tenant copies differ in what `build_83_name` binds to -- the
; marshalling shim resident, the real sub-local body in the tenant -- and in
; pdf_baddrive / pdf_badname: resident they RAISE 62 / 56; in the tenant they file
; 62 / 56 in BL_STAT and return to isd_disk, which then loads nothing (2026-10-19,
; with the disk load's move to disk.rom; they were bl_load_error until then).
; ===========================================================================

; parse_disk_fcb — parse a disk filename into the scratch FCB at DISK_FCB.
; Shared by BOTH do_bload's disk path (is_disk) and do_load's disk path so the
; drive-letter + 8.3-name logic lives in one place.
;   in:  HL -> first char of the quoted name (the byte after the opening '"'),
;             possibly an "A:"/"B:" drive prefix.
;   out: DISK_FCB_DRV = drive code (1=A, 2=B; default A when no prefix);
;        DISK_FCB_NAME = the 11-byte space-padded upper-case 8.3 field;
;        HL -> the closing '"' (so parse_close_run resumes there).
; A drive past B: goes to pdf_baddrive (ERR 62) and a structurally malformed 8.3
; name to pdf_badname (ERR 56): RAISED resident; in the BLOAD tenant filed in
; BL_STAT, returning to the caller (see above). Clobbers A, B, C, DE, HL.
parse_disk_fcb:
                ; --- detect an optional drive letter "X:" -------------------
                ; "A:" / "B:" (case-insensitive). Default drive = A when absent.
                ; Look at name[0] and name[1]: a letter followed by ':' is a
                ; drive spec; anything else is a bare filename on drive A.
                xor     a                   ; D-FCBHDR: 0 = no drive typed (the default
                ld      (DISK_FCB_DRV),a    ; drive) -- what the reference's FCB header
                                            ; +4 reads; it was 1. Nothing else reads it:
                                            ; the engines are single-drive.
                ld      a,(hl)
                call    bl_upcase
                ld      c,a                 ; C = candidate drive letter (upper)
                inc     hl
                ld      a,(hl)              ; second char
                cp      ':'
                jr      nz,no_drive         ; not "X:" -> bare name, drive A
                ; second char is ':' -> first char must be A or B
                ld      a,c
                cp      'A'
                jr      z,drive_a
                cp      'B'
                jr      z,drive_b
                jp      pdf_baddrive           ; "X:" with X not A/B -> ERR 62 (D-DRVNAME;
                                               ; binds per build, like pdf_badname)
drive_a:
                ld      a,1
                jr      set_drive
drive_b:
                ld      a,2
set_drive:
                ld      (DISK_FCB_DRV),a
                inc     hl                  ; HL -> char after the ':'
                jr      build_name
no_drive:
                dec     hl                  ; undo the second-char peek; HL = name[0]
build_name:
                ; HL -> first char of the bare filename (after any "X:").
                ; --- convert to the 11-byte 8.3 field at DISK_FCB_NAME ------
                call    build_83_name       ; HL advanced to the closing quote
                ret     nc
                ; 🔴 D-FSPEC: A MALFORMED NAME IS `Bad file name` (ERR 56),
                ; RAISED. It was `jp bl_load_error`, and load_error PRINTS AND
                ; RETURNS -- from inside here, so the `ret` landed in the CALLER
                ; and do_files walked the directory anyway with a half-built
                ; pattern, printing TWO messages (load_error returns; it does not abort).
                ; Measured uniform across KILL/LOAD/SAVE/OPEN/FILES on the
                ; reference, which is why one site serves all eleven callers.
                ; ✅ The DRIVE-LETTER reject above is measured now (D-DRVNAME,
                ; scratchpad/drvname_run.out) and raises 62 through pdf_baddrive.
                ; ⚠️ `pdf_badname` BINDS PER BUILD: the RESIDENT copy raises
                ; ERR 56, the TENANT copy (reached only by do_bload inside
                ; sub/bload.asm) files 56 in BL_STAT and returns, and main raises
                ; it (2026-10-19; it kept bl_load_error's file-and-return before,
                ; which fell on into the disk load -- sub/bload.asm's note).
                ; BLOAD's own answer on the reference is still unmeasured.
                jp      pdf_badname
