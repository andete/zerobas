#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 3b, FILES / LFILES (2026-12-03): H.FILE in MS-BASIC's statement-hook convention on both BASICs.
Measured on the VG-8020 (scratchpad/AE_fbfiles_entry.out): FILES and LFILES both call H.FILE with HL = the text past
the token; FILES with A = the next byte (CHRGTR's, $00 at the end), LFILES with A = 1 and CHRGTR's flags.
  disk: hk_files picks LFILES by A = 1 (it read the verb's token back at FN_RESUME - 1); the pattern through fb_fstr
    (fb_fname's FRMEVL / FRESTR / copy, split out: HL = the name, DE = the text past it) and hkf_pat on SECTOR_BUF,
    whose name arm is fb_parse (it called back into zerobas's pdfcb_resume); the end through hkn_done (0 none -> 53,
    1 -> the next statement, 2 -> the pending disk code) -- what main's kill_status decoded. fname_ev goes (its last
    user). Room: fb_fname's split costs 6 B in the $4C29 run, which f83_end (7 B, reached by call) leaves for the
    hole in front of $607B.
  main: ex_files `call zb_chrgtr / call H_FILE / jp gb_illegal`, ex_lfiles the same with A := 1 after CHRGTR;
    verb_run, kill_status and ks_nz_diskerr lose their last callers and go.
Anchored on text; every anchor checked before anything is written."""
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


def cut(path, start, end_incl):
    s = get(path)
    if s.count(start) != 1 or s.count(end_incl) != 1:
        sys.exit(f"REFUSED {path}: cut x{s.count(start)} / x{s.count(end_incl)}: {start[:50]!r}")
    a, b = s.index(start), s.index(end_incl) + len(end_incl)
    if not a < b:
        sys.exit("REFUSED: cut order")
    files[path] = s[:a] + s[b:]
    return s[a:b]


# --- disk: fb_fname split into fb_fstr + the parse --------------------------------------------------------------
rep("disk/fat.asm", """fb_fname:
                ld      ix, $4C64           ; FRMEVL
                call    $0159               ; CALBAS
""", """fb_fname:
                call    fb_fstr             ; HL = the name, DE = the text past the expression
                push    de
                call    fb_parse
                pop     hl
                ret     nc
fbf_bad:
                ld      a, 56               ; Bad file name
                jp      hk_err_exit
; fb_fstr -- fb_fname's first half (FILES: hkf_pat parses the name its own way): FRMEVL / FRESTR at HL, the string
; copied to SECTOR_BUF and closed with a `"`. out HL = SECTOR_BUF, DE = the text past the expression.
fb_fstr:
                ld      ix, $4C64           ; FRMEVL
                call    $0159               ; CALBAS
""")
rep("disk/fat.asm", """                pop     hl                  ; HL = the name, `"`-closed
                call    fb_parse
                pop     hl
                ret     nc
                ld      a, 56               ; Bad file name
                jp      hk_err_exit
""", """                pop     hl                  ; HL = the name, `"`-closed
                pop     de                  ; DE = the text past the expression
                ret
""")
f83e = cut("disk/fat.asm", "; f83_end -- A = (HL); Z at the closing `\"` or a NUL.\n", """f83_end:
                ld      a, (hl)
                cp      '"'
                ret     z
                or      a
                ret
""")
rep("disk/kernel.asm", """                ld      b, 0
                ret
                ds      $607B - $, $00
""", """                ld      b, 0
                ret
; 📍 (D-FOREIGNBASIC step 3b, FILES: moved here from the $4C29 run -- fb_fname's split needed its bytes.)
""" + f83e + """                ds      $607B - $, $00
""")

# --- disk: hk_files ------------------------------------------------------------------------------------------------
rep("disk/kernel.asm", """hk_files:
                ei                          ; D-HOOKDI: the hook arrives DI (CALSLT)
                ld      hl,(FN_RESUME)
                dec     hl
                ld      a,(hl)              ; the verb's own token
                inc     hl
                cp      LFILES_TOKEN
                ld      a,DISKOP_SEL_FILES
""", """hk_files:
                ; 🔁 D-FOREIGNBASIC step 3b (2026-12-03): MS-BASIC's statement hook on ANY BASIC -- HL = the text past
                ; the token; A = 1 for LFILES, else CHRGTR's byte (scratchpad/AE_fbfiles_entry.out). It read the verb's
                ; token back at FN_RESUME - 1.
                ei                          ; D-HOOKDI: the hook arrives DI (CALSLT)
                dec     a                   ; Z: LFILES
                ld      a,DISKOP_SEL_FILES
""")
rep("disk/kernel.asm", """                call    fname_ev            ; an EXPRESSION; may RAISE (ERR 13)
                call    hkf_pat             ; D-FILESBARE: the name, or none (the fill)
hkf_run:
                pop     af                  ; the selector, asserted only now
                ld      (DISKOP_OP),a       ; op AND sink AND layout, all three
                call    hkf_body            ; LOCAL: writes DISKOP_STATUS itself
                scf                         ; CF=1: the hook is claimed
                ret
""", """                call    fb_fstr             ; an EXPRESSION (may RAISE 13 / 24): HL = the name, DE = past it
                push    de
                call    hkf_pat             ; D-FILESBARE: the name, or none (the fill)
                pop     hl                  ; the text past the pattern
hkf_run:
                pop     af                  ; the selector, asserted only now
                push    hl                  ; hkn_done's slot: the cursor
                ld      (DISKOP_OP),a       ; op AND sink AND layout, all three
                call    hkf_body            ; LOCAL: writes DISKOP_STATUS itself
                ld      a,(DISKOP_STATUS)
                jp      hkn_done            ; 0 none -> 53 / 1 -> the next statement / 2 -> the pending code
""")
rep("disk/kernel.asm", """hkf_pat:
                ld      hl,STRSCR+1
                ld      a,(hl)
""", """hkf_pat:
                ld      a,(hl)              ; HL = the name in SECTOR_BUF, `"`-closed (fb_fstr)
""")
rep("disk/kernel.asm", """hkp_name:
                ld      ix,pdfcb_resume
                call    calbak              ; -> DISK_FCB_NAME (8.3 wildcard)
""", """hkp_name:
                ld      hl,SECTOR_BUF       ; the whole name again (the drive too)
                call    fb_parse            ; -> DISK_FCB_NAME (8.3 wildcard); CF = malformed
                jp      c,fbf_bad           ; 56
""")
rep("disk/driver.asm", """; fname_ev -- the file-name expression through calbak (MOVED here by D-DISKCARVE6 step 2).
fname_ev:
                ld      ix,fname_expr
                jr      calbak              ; D-DISKROOM: jp -> jr
""", """; (fname_ev -- the file-name expression through calbak into zerobas's fname_expr -- is gone: KILL, NAME, COPY and
; FILES take their names through fb_fname / fb_fstr, MS-BASIC's FRMEVL / FRESTR, D-FOREIGNBASIC step 3b.)
""")

# --- main: ex_files / ex_lfiles; verb_run, kill_status, ks_nz_diskerr go -----------------------------------------
rep("basic/files.asm", """ex_files:
ex_lfiles:
                ld      de,H_FILE
                call    verb_run            ; A = status, HL = resume cursor
                jp      kill_status         ; 0 none matched / 1 listed / 2 I-O
""", """; 🔁 D-FOREIGNBASIC step 3b (2026-12-03): FILES and LFILES call H.FILE the way MS-BASIC does -- HL = the text past
; the token; FILES with A = CHRGTR's byte, LFILES with A = 1 and CHRGTR's flags (measured on the VG-8020,
; scratchpad/AE_fbfiles_entry.out). The disk ROM decodes and raises its own errors and leaves through NEWSTT.
ex_lfiles:
                call    zb_chrgtr
                ld      a,1                 ; LFILES (`ld` keeps CHRGTR's flags)
                jr      ef_call
ex_files:
                call    zb_chrgtr
ef_call:
                call    H_FILE              ; claimed: never back
                jp      gb_illegal          ; no disk ROM: Illegal function call (unchanged)
""")
for path in ("basic/files.asm",):
    s = get(path)
    a = s.index("verb_run:\n")
    seg = s[a:a + 400]
    want = """verb_run:
                inc     hl                  ; HL -> bytes after the verb token
                ld      (FN_RESUME),hl      ; stage the cursor for the handler
                ex      de,hl               ; HL = the hook cell
                call    chan_gate           ; unclaimed -> ERR 5 (trappable);
                                            ; claimed -> disk.rom ran the whole verb
                ld      hl,(FN_RESUME)      ; the cursor the handler resumed at
                ret
"""
    if s.count(want) != 1:
        sys.exit("REFUSED: verb_run body")
    files[path] = s.replace(want, """; (verb_run -- stage FN_RESUME, cross through chan_gate, reload the cursor -- is gone: its four verbs call their
; hooks MS-BASIC's way since D-FOREIGNBASIC step 3b, 2026-12-03.)
""")
rep("basic/files.asm", """kill_status:                            ; D-COPY shares this decode (0/1/2)
                                        ; in: A = DISKOP_STATUS, from verb_run
                or      a
                jp      z,df_notfound       ; 0 = nothing matched -> ERR 53
                dec     a
ks_nz_diskerr:                              ; B4: save.asm's disk SAVE exit shares this tail
                jp      nz,disk_error       ; 2 = mount / DSKIO error -> the mapped code (D-DISKERR)
                jp      exec_stmt
""", """; (kill_status -- the 0 / 1 / 2 decode KILL, NAME, COPY and FILES shared -- is gone: the disk ROM decodes it now,
; hkn_done in disk/kernel.asm, D-FOREIGNBASIC step 3b, 2026-12-03.)
""")
for path, s in files.items():
    open(os.path.join(REPO, path), "w").write(s)
print("edited", sorted(files))
