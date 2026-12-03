#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 3b (2026-12-03): KILL, NAME and COPY in MS-BASIC's statement-hook convention on BOTH BASICs,
so the disk ROM runs them under a foreign BASIC (the VG-8020) as under zerobas. Supersedes scratchpad/fbkill_edit.py
(KILL alone, which did not fit); the room: scratchpad/defrag_fb_edit.py + scratchpad/carve62.patch.
  entry (measured, scratchpad/AE_fbhook1.out): HL = the text past the token, A = its first byte; NAME's AS is two
    letters, COPY's TO the token $D9, as zerobas tokenises them;
  a name: fb_fname -- FRMEVL ($4C64), FRESTR ($67D0), the string copied to SECTOR_BUF closed by a `"`, then
    parse_disk_fcb + build_83_name (basic/pdfcb-body.inc, fcbname-body.inc) ported line for line (fb_parse falls
    into fb_83): drive A: / B: (else 62), the 8.3 field (else 56);
  the end: hkn_done -- the three verbs' 0 / 1 / 2 / 3 / 4 dispositions, which main's kill_status / ex_name /
    ex_copy decoded, now decoded here: 1 -> fb_stmt_end (SAVSTK, NEWSTT through hk_fn_exit's RDPRIM tail),
    0 -> 53, 2 -> DISKOP_ERR, 3 -> 5, 4 -> 2, raised through ERROR ($406F, hk_err_exit). The text cursor rides
    the stack (one slot, pushed after the first name; NAME / COPY swap the second name's start into it).
  gone: hk_fname2 / fname_fcb (their only users), NAME's call-back for its second name, the FN_RESUME staging.
zerobas's ex_kill / ex_name / ex_copy: CHRGTR, `call H_xxx`, and an unclaimed cell is Illegal function call.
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


MAIN_NOTE = """; 🔁 D-FOREIGNBASIC step 3b (2026-12-03): this verb CALLS ITS HOOK THE WAY MS-BASIC DOES -- HL = the text past
; the token, A = its first byte (CHRGTR's; measured on the VG-8020, scratchpad/AE_fbhook1.out) -- and the disk ROM
; does the rest: the names (FRMEVL / FRESTR, its own parser), the errors (ERROR), the exit (NEWSTT). The same
; handler then serves a foreign BASIC. A claimed cell never returns here; an unclaimed one is a bare `ret`.
"""
# --- main ----------------------------------------------------------------------------------------------------------
rep("basic/files.asm", """ex_kill:
                ld      de,H_KILL
                call    verb_run            ; A = status, HL = resume cursor,
                                            ; and FALLS THROUGH into kill_status
""", MAIN_NOTE + """; (The paragraphs above -- FN_RESUME, chan_gate -- are KILL's history; FILES still crosses that way.)
ex_kill:
                call    zb_chrgtr           ; HL -> the argument, A = its first byte
                call    H_KILL              ; claimed: the disk ROM runs KILL and leaves through NEWSTT
                jp      gb_illegal          ; no disk ROM: Illegal function call (unchanged)
""")
rep("basic/files.asm", """ex_name:
                ld      de,H_NAME
                call    verb_run            ; A = status, HL = resume cursor
                cp      4
                jp      z,stmt_error        ; 4 = no `AS` -> Syntax error
                jr      kill_status         ; 0 not found / 1 renamed / 2 I-O
""", MAIN_NOTE + """ex_name:
                call    zb_chrgtr
                call    H_NAME
                jp      gb_illegal
""")
rep("basic/files.asm", """ex_copy:
                ld      de,H_COPY
                call    verb_run            ; A = status, HL = resume cursor
                cp      3
                jp      z,gb_illegal        ; 3: refused, or no `TO` -> ERR 5
                jp      kill_status         ; 0 / 1 / 2 exactly as KILL decodes them
""", MAIN_NOTE + """ex_copy:
                call    zb_chrgtr
                call    H_COPY
                jp      gb_illegal
""")

# --- disk: the statement exit's page switch, shared with the function exit --------------------------------------
rep("disk/kernel.asm", """hfx_drop:
                add     hl, sp
                ld      sp, hl
                in      a, ($A8)""", """hfx_drop:
                add     hl, sp
                ld      sp, hl
hfx_page:                                   ; (fb_stmt_end: the same page switch, NEWSTT pushed)
                in      a, ($A8)""")

# --- disk: KILL ----------------------------------------------------------------------------------------------------
rep("disk/kernel.asm", """hk_kill:
                call    hk_fname2           ; 💰 D-DISKCARVE7: the name -> DISK_FCB_NAME; may
                                            ; RAISE (ERR 13) and NOT return -- see the ABI
""", """hk_kill:
                ; 🔁 D-FOREIGNBASIC step 3b (2026-12-03): MS-BASIC's statement hook on ANY BASIC -- HL = the text past
                ; KILL; the name through fb_fname (may RAISE 13 / 56 / 62), the end through hkn_done.
                call    fb_fname            ; DISK_FCB_NAME; HL = the text past the name
                push    hl                  ; hkn_done's slot: the cursor
""")
rep("disk/kernel.asm", """                jr      hk_claim_status ; 0 none matched / 1 deleted / 2 mount
                                        ; or refused (DISKOP_ERR says which)
""", """                jr      hkn_done        ; 0 none matched / 1 deleted / 2 mount
                                        ; or refused (DISKOP_ERR says which)
""")

# --- disk: NAME ----------------------------------------------------------------------------------------------------
rep("disk/kernel.asm", """hk_name:
                call    hk_fname2           ; 💰 D-DISKCARVE7: the name -> DISK_FCB_NAME; may
""", """hk_name:
                call    fb_fname            ; D-FOREIGNBASIC step 3b: the OLD name; HL past it
                push    hl                  ; hkn_done's slot (the new name's start goes in at AS)
""")
s = get("disk/kernel.asm")
i = s.index("                call    fb_fname            ; D-FOREIGNBASIC step 3b: the OLD name; HL past it\n")
j = s.index("                call    skip_sp             ; skip blanks before `AS` (carve 34)", i)
between = s[i:j]
# drop the old continuation comment line(s) and the FN_RESUME reload that followed hk_fname2
lines = between.split("\n")
keep = [l for l in lines if "ld      hl,(FN_RESUME)" not in l and not l.strip().startswith("; RAISE")
        and not (l.strip().startswith(";") and "ABI" in l)]
new_between = "\n".join(keep)
if new_between.count("ld      hl,(FN_RESUME)"):
    sys.exit("REFUSED: NAME's FN_RESUME reload survived")
files["disk/kernel.asm"] = s[:i] + new_between + s[j:]
rep("disk/kernel.asm", """                ld      (FN_RESUME),hl      ; the NEW name's text starts here
""", """                ex      (sp),hl             ; the NEW name's text starts here: into the slot
""")
rep("disk/kernel.asm", """                ld      hl,(FN_RESUME)
                call    fname_ev            ; NEW name -> STRSCR, FN_RESUME moved
                ld      hl,STRSCR + 1
                ld      ix,parse_disk_fcb
                call    calbak              ; new -> DISK_FCB_NAME
""", """                pop     hl                  ; the NEW name's text
                call    fb_fname            ; -> DISK_FCB_NAME (may RAISE); HL past it
                push    hl                  ; the slot: the cursor
""")
rep("disk/kernel.asm", """hkn_syn:
                ld      a,4                 ; no `AS` -> Syntax error
hkn_done:
""", """hkn_syn:
                ld      a,4                 ; no `AS` -> Syntax error
hkn_done:
                ; 🔁 D-FOREIGNBASIC step 3b (2026-12-03): KILL's, NAME's and COPY's end, decoded HERE -- main's
                ; kill_status / ex_name / ex_copy did it from DISKOP_STATUS (the history below). A = 1 done: the next
                ; statement (fb_stmt_end); 0 -> 53 File not found; 2 -> the code pending in DISKOP_ERR; 3 -> 5 Illegal
                ; function call; 4 -> 2 Syntax error -- raised through ERROR. The text cursor is the slot on the stack.
                pop     hl
                dec     a
                jp      z, fb_stmt_end      ; 1
                ld      b, a                ; 0 / 2 / 3 / 4 -> -1 / 1 / 2 / 3
                ld      a, 53
                inc     b
                jr      z, hnd_raise        ; 0: File not found
                ld      a, (DISKOP_ERR)
                dec     b
                dec     b
                jr      z, hnd_raise        ; 2: the pending disk code
                ld      a, 5
                dec     b
                jr      z, hnd_raise        ; 3: Illegal function call
                ld      a, 2                ; 4: Syntax error
hnd_raise:
                jp      hk_err_exit
                ; (It FELL THROUGH into hk_claim_status, the DISKOP_STATUS tail FILES and the others still use.)
""")

# --- disk: COPY ----------------------------------------------------------------------------------------------------
rep("disk/kernel.asm", """hk_copy:
                call    hk_fname2           ; 💰 D-DISKCARVE7: the name -> DISK_FCB_NAME; may
                                            ; RAISE (ERR 13) and NOT return -- see the ABI
                ld      hl,DISK_FCB_NAME    ; stash the SOURCE, LOCAL now
                ld      de,COPY_SRC         ; a main sysvar owned by COPY alone,
                call    ldir_11
                ld      hl,(FN_RESUME)      ; the ldir clobbered HL
""", """hk_copy:
                call    fb_fname            ; D-FOREIGNBASIC step 3b: the SOURCE; HL past it
                push    hl                  ; hkn_done's slot (the cursor after the destination goes in)
                ld      hl,DISK_FCB_NAME    ; stash the SOURCE, LOCAL now
                ld      de,COPY_SRC         ; a disk-claim cell owned by COPY alone,
                call    ldir_11
                ex      (sp),hl             ; HL = the text past the source (the slot: stale until TO)
""")
rep("disk/kernel.asm", """                inc     hl
                call    fname_fcb           ; DESTINATION name -> DISK_FCB_NAME
""", """                inc     hl
                call    fb_fname            ; DESTINATION name -> DISK_FCB_NAME (may RAISE); HL past it
                ex      (sp),hl             ; the slot := the cursor
""")
rep("disk/kernel.asm", """                jr      hk_claim_status     ; D-ERRKEEP: stores it, CF = 1
""", """                jr      hkn_done            ; D-FOREIGNBASIC step 3b: 0 / 1 / 2 / 3 decoded there
""")

# --- disk: hk_fname2 / fname_fcb go ----------------------------------------------------------------------------
rep("disk/kernel.asm", """hk_fname2:
                ld      hl,(FN_RESUME)      ; the cursor main staged for us
; fname_fcb -- a string EXPRESSION at HL -> STRSCR (may RAISE), then -> DISK_FCB_NAME
; (8.3, wildcards); fname_ev -- the expression only. 💰 D-DSKFMT carve 29 (2026-11-10):
; `ld ix,fname_expr / call calbak` stood at four sites, the pair with pdfcb_resume at two.
fname_fcb:
                call    fname_ev
                ld      ix,pdfcb_resume
                jp      calbak
""", """; 🗑️ hk_fname2 / fname_fcb ARE GONE (D-FOREIGNBASIC step 3b, 2026-12-03): KILL, NAME and COPY take their names
; through fb_fname (disk/fat.asm) -- FRMEVL / FRESTR and this ROM's own parser, on any BASIC. fname_ev (FILES) stays.
""")

# --- disk: fb_fname + fb_parse + fb_83 in front of $4C29, fb_stmt_end in front of $5C11 ------------------------
_K = open(os.path.join(REPO, "scratchpad", "fbkill_edit.py")).read()   # fb_83's text: the KILL-only script's port
F83 = _K[_K.index("; fb_83 -- build_83_name"):_K.index("                ds      $46BA - $\"\"\")")]
rep("disk/fat.asm", """                ds      $4C29 - $, $00      ; pad to fdc_zero (net-zero)""", """; --- fb_fname: a statement's FILE-NAME argument, MS-BASIC's way (D-FOREIGNBASIC step 3b, 2026-12-03) ------------
; in   HL = the text at the expression (a statement hook's entry). FRMEVL ($4C64) evaluates it, FRESTR ($67D0)
;      frees the temporary and gives its descriptor [len][addr] (MSX2 TH; served by zerobas at the same addresses,
;      measured on both hosts: scratchpad/AE_frestr_both.out); FRESTR raises 13 for a number.
; out  DISK_FCB_DRV / DISK_FCB_NAME as zerobas's parse_disk_fcb leaves them; HL = the text past the expression.
;      56 / 62 raised. The string is copied to SECTOR_BUF and closed with a `"`, so the parser below is
;      basic/pdfcb-body.inc + fcbname-body.inc's, line for line (a `"` inside the string ends the name there, as in
;      zerobas's own path). SECTOR_BUF and DISK_FCB are in this ROM's claim on every host.
fb_fname:
                ld      ix, $4C64           ; FRMEVL
                call    $0159               ; CALBAS
                push    hl
                ld      ix, $67D0           ; FRESTR
                call    $0159               ; HL = the descriptor
                ld      c, (hl)
                ld      b, 0
                inc     hl
                ld      a, (hl)
                inc     hl
                ld      h, (hl)
                ld      l, a                ; HL = the bytes, BC = the length
                ld      de, SECTOR_BUF
                push    de
                ld      a, c
                or      a
                jr      z, fbf_empty        ; (ldir with BC = 0 would copy 64 KB)
                ldir
fbf_empty:
                ld      a, '"'
                ld      (de), a
                pop     hl                  ; HL = the name, `"`-closed
                call    fb_parse
                pop     hl
                ret     nc
                ld      a, 56               ; Bad file name
                jp      hk_err_exit
fbp_baddrv:
                ld      a, 62               ; Bad drive name
                jp      hk_err_exit
; fb_parse -- parse_disk_fcb: an optional "X:" (A / B, case-insensitive; else 62), then fb_83 (falls into it).
; out CF = a malformed name (fb_fname raises 56).
fb_parse:
                xor     a
                ld      (DISK_FCB_NAME - 1), a   ; 0 = no drive typed
                inc     hl
                ld      a, (hl)
                dec     hl
                cp      ':'
                jr      nz, fb_83           ; not "X:": a bare name
                ld      a, (hl)
                call    hkn_up
                sub     'A'
                cp      2
                jr      nc, fbp_baddrv      ; not A / B (a '@' wraps to $FF)
                inc     a                   ; A: 1, B: 2
                ld      (DISK_FCB_NAME - 1), a
                inc     hl
                inc     hl                  ; past "X:" -- into fb_83
""" + F83 + """                ds      $4C29 - $, $00      ; pad to fdc_zero (net-zero)""")
rep("disk/kernel.asm", """                ds      $5C11 - $, $00""", """; fb_stmt_end -- a STATEMENT hook's exit on any BASIC (D-FOREIGNBASIC step 3b): HL = the text past the statement.
; SP := (SAVSTK), then NEWSTT ($4601) with page 1 := BASIC through RDPRIM (hk_fn_exit's tail, hfx_page) -- the exit
; measured on the VG-8020 and zerobas (scratchpad/AE_fb_gt2_newstt.out, D-FOREIGNBASIC step 1).
fb_stmt_end:
                ld      sp, (SAVSTK)
                ld      de, $4601           ; NEWSTT
                push    de
                ei
                jp      hfx_page
                ds      $5C11 - $, $00""")

for path, s in files.items():
    open(os.path.join(REPO, path), "w").write(s)
print("edited", sorted(files))
