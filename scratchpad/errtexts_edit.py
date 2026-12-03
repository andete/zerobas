#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC (2026-12-03): the disk error texts 60..71 are the DISK ROM's -- measured: a VG-8020 with no disk ROM
prints its own texts for 50..59 and "Unprintable error" for all of 60..71; with the reference NMS 1200 all twelve print
(scratchpad/AE_errtexts_vg.out). Ours hosted 66 / 68..70; zerobas's sub ROM held 60..65 (so a foreign BASIC lacked
them) and nobody 67 / 71 (zerobas printed "Unprintable error" for them too).
  disk: hk_errp hosts all twelve -- a prefix by RANGE ("Bad " 60..63, "File " 64..65, "Disk " 66 / 68..70; 67 and 71
    whole) and the code's suffix, the (code - 60)-th 0-terminated string -- in the run in front of $75A5 (96035b35);
    the old hk_errp (66 / 68..70) goes from its site, which is in the same region.
  sub: em_table's 60..65 rows, their texts and the diskless gate go; a 60..71 code misses the table and em_offer hands
    it to H.ERRP -- the disk ROM prints it, a diskless machine's bare `ret` leaves "Unprintable error".
  test: tests/test_msgsub.py's EXPECT loses 60..65.
Texts: the CF-3300's for 60..66 / 68..70 (the old rows); 67 "Too many files" and 71 "Rename across disk" as the NMS
1200 printed them (scratchpad/AE_errtexts_vg.out). Anchored; every anchor checked before anything is written."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = {}


def get(path):
    if path not in files:
        files[path] = open(os.path.join(REPO, path)).read()
    return files[path]


def rep(path, old, new):
    s = get(path)
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    files[path] = s.replace(old, new)


def cut(path, start, end_incl, note=""):
    s = get(path)
    if s.count(start) != 1 or s.count(end_incl) != 1:
        sys.exit(f"REFUSED {path}: cut x{s.count(start)} / x{s.count(end_incl)}: {start[:50]!r}")
    a, b = s.index(start), s.index(end_incl) + len(end_incl)
    if not a < b:
        sys.exit("REFUSED: cut order")
    files[path] = s[:a] + note + s[b:]


# --- disk: the old hk_errp goes -----------------------------------------------------------------------------------
cut("disk/kernel.asm", "hk_errp:\n                ld      a, e\n                sub     66\n",
    """                db      "offline", 0        ; 70
""", """; (🔁 2026-12-03: hk_errp -- these notes' code -- moved to the run in front of $75A5 and hosts 60..71 now.)
""")
# --- disk: the new hk_errp in front of $75A5 ----------------------------------------------------------------------
rep("disk/kernel.asm", "                ds      $75A5 - $, $00\n", """; --- hk_errp: the disk error texts 60..71, on any BASIC (D-FOREIGNBASIC, scratchpad/AE_errtexts_vg.out) ----------------
; MS-BASIC's own table ends at 59; a disk ROM prints 60..71 through H.ERRP (MSX2 TH's hook; the oracle: AE_errtexts_vg.out --
; a diskless VG-8020 answers "Unprintable error" for all twelve, the NMS 1200 prints them). in E = the code (MS-BASIC's
; convention, step 3a). A code printed here returns E := 0 and HL := $FB23 (a 0 byte: an empty string for BASIC to
; print after it); any other returns E / HL as they came. The prefix is chosen by range, the suffix is the
; (code - 60)-th 0-terminated string of dke_txt. CHPUT keeps every register (the BIOS's contract).
hk_errp:
                ld      a, e
                sub     60
                cp      12
                ret     nc                  ; not 60..71: BASIC prints its own
                inc     a
                ld      b, a                ; 1..12
                ld      hl, dke_bad
                cp      5
                jr      c, hke_pre          ; 60..63 "Bad "
                ld      hl, dke_file
                cp      7
                jr      c, hke_pre          ; 64..65 "File "
                ld      hl, dke_disk
                and     3
                jr      z, hke_txt          ; 67 / 71 (8 / 12: the two past 65 with both low bits clear): whole
hke_pre:
                call    hke_pr              ; the prefix (66 / 68..70: "Disk ")
hke_txt:
                ld      hl, dke_txt
                jr      hke_skip
hke_skp1:
                ld      a, (hl)
                inc     hl
                or      a
                jr      nz, hke_skp1
hke_skip:
                djnz    hke_skp1            ; past B - 1 strings: HL = the code's suffix
hke_last:
                call    hke_pr              ; the suffix; A = 0
                ld      hl, DISK_FCB_NAME - 1   ; DISK_FCB_DRV, this ROM's claim: a 0 there (the default drive; every
                ld      (hl), a             ; file statement sets it again) -- BASIC prints nothing more. NOT $FB23:
                ld      e, a                ; with HL = $FB23 MS-BASIC hangs after a DIRECT-mode error even with a 0
                ret                         ; there (scratchpad/AE_errphl.out); E := 0: printed
hke_pr:
                ld      a, (hl)
                inc     hl
                or      a
                ret     z
                call    CHPUT
                jr      hke_pr
dke_bad:        db      "Bad ", 0
dke_file:       db      "File ", 0
dke_disk:       db      "Disk ", 0
dke_txt:        db      "FAT", 0            ; 60 (the CF-3300's texts, 60..66 / 68..70)
                db      "file mode", 0      ; 61
                db      "drive name", 0     ; 62
                db      "sector number", 0  ; 63
                db      "still open", 0     ; 64
                db      "already exists", 0 ; 65
                db      "full", 0           ; 66
                db      "Too many files", 0 ; 67 (the NMS 1200's text)
                db      "write protected", 0    ; 68
                db      "I/O error", 0      ; 69
                db      "offline", 0        ; 70
                db      "Rename across disk", 0 ; 71 (the NMS 1200's text)
                ds      $75A5 - $, $00
""")

# --- sub: the diskless gate, the 60..65 rows and their texts go ------------------------------------------------
rep("sub/errmsg.asm", """                ld      a,(ERRFLG)
                ; D-NODISKERRTXT (2026-11-04): 60.. are the DISK ROM's codes. Their
                ; texts are in em_table below (the CF-3300's), but a machine with no
                ; disk ROM must answer `Unprintable error` for them, as the VG-8020
                ; does -- the diskless build printed `Bad FAT` .. `File already
                ; exists`. No disk ROM leaves H_ERRP a bare `ret` ($C9; RAM, read
                ; only), so a code >= 60 then skips the table for the offer below.
                ; (Moving the six texts into the disk ROM was measured first and does
                ; not fit: its largest hole is 82 B, the texts 90 B.)
                cp      60
                jr      c,em_scan0
                ld      c,a
                ld      a,(H_ERRP)
                cp      $C9
                ld      a,c
                jr      z,em_offer          ; no disk ROM: not ours to print
em_scan0:
""", """                ld      a,(ERRFLG)
                ; 🔁 D-FOREIGNBASIC (2026-12-03): 60..71 are the DISK ROM's (measured: scratchpad/AE_errtexts_vg.out)
                ; and its hk_errp prints all twelve now; they left this table, and with them D-NODISKERRTXT's diskless
                ; gate -- a 60..71 code misses the table, and em_offer's H_ERRP is a bare `ret` without a disk ROM:
                ; `Unprintable error`, as the diskless VG-8020.
em_scan0:
""")
rep("sub/errmsg.asm", """                db      60
                dw      em_bad_fat
                db      61
                dw      em_bad_filemode
                db      62
                dw      em_bad_drive
                db      63
                dw      em_bad_sector
                db      64
                dw      em_file_still_open
                db      65                  ; D-NAMEEXIST (2026-09-28): the first code
                dw      em_file_exists      ; ever raised past 64 -- NAME onto an
                                            ; existing file. Without this row it
                                            ; printed `Unprintable error in 40`
                                            ; where the CF-3300 prints the text below
EM_ROWS         equ     35
""", """                ; (60..65 -- Bad FAT .. File already exists -- are the disk ROM's hk_errp's since 2026-12-03.)
EM_ROWS         equ     29
""")
rep("sub/errmsg.asm", """em_bad_fat:         db  "Bad FAT",0                     ; ERR 60
em_bad_drive:       db  "Bad drive name",0              ; ERR 62
em_bad_sector:      db  "Bad sector number",0           ; ERR 63
em_file_still_open: db  "File still open",0             ; ERR 64
em_file_exists:     db  "File already exists",0         ; ERR 65 (CF-3300, t8namerename65)
""", "")
rep("sub/errmsg.asm", """em_bad_filemode:    db  "Bad file mode",0               ; ERR 61
""", "")

# --- test: EXPECT loses 60..65 -----------------------------------------------------------------------------------
rep("tests/test_msgsub.py", """    60: "Bad FAT",             # CF-3300 only, from here down
    62: "Bad drive name",
    63: "Bad sector number",
    64: "File still open",
    65: "File already exists",     # D-NAMEEXIST, 2026-09-28 (doc §2, CF-3300)
""", """    # (60..65 left this table 2026-12-03: the disk ROM's hk_errp prints 60..71 -- D-FOREIGNBASIC.)
""")
rep("tests/test_msgsub.py", """    61: "Bad file mode",
""", "")

for path, s in files.items():
    open(os.path.join(REPO, path), "w").write(s)
print("edited", sorted(files))
