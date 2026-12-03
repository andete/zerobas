#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 3b (2026-12-03): KILL end to end in MS-BASIC's statement-hook convention, so the disk ROM's
KILL runs under a foreign BASIC (the VG-8020) as under zerobas -- ONE convention for both, zerobas's private one
(FN_RESUME staging, chan_gate's status, main's kill_status decode, the calbak into fname_expr / pdfcb_resume)
dropped for this verb.
  entry (measured, scratchpad/AE_fbhook1.out): H.KILL with HL = the text past the KILL token, A = its first byte;
  the name: FRMEVL ($4C64) at HL, FRESTR ($67D0) -> the descriptor; the string copied to SECTOR_BUF and closed with
    a `"`, then parse_disk_fcb / build_83_name's rules (basic/pdfcb-body.inc, fcbname-body.inc), ported line for
    line: drive A: / B: (else 62), the 8.3 field with `*` and the illegal set (else 56), the typed case kept;
  errors: ERROR ($406F) through hk_err_exit -- 53 none matched, 64 open, DISKOP_ERR on a mount / I-O failure;
  exit: SP := (SAVSTK), NEWSTT ($4601) through RDPRIM with page 1 := BASIC (measured, AE_fb_gt2_newstt.out).
zerobas's ex_kill: CHRGTR, then `call H_KILL`; an unclaimed cell returns and is Illegal function call, as before.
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


# --- main: ex_kill in MS-BASIC's convention ---------------------------------------------------------------------
rep("basic/files.asm", """ex_kill:
                ld      de,H_KILL
                call    verb_run            ; A = status, HL = resume cursor,
                                            ; and FALLS THROUGH into kill_status
""", """; 🔁 D-FOREIGNBASIC step 3b (2026-12-03): KILL CALLS H.KILL THE WAY MS-BASIC DOES -- HL = the text past the
; token, A = its first byte (CHRGTR's; measured on the VG-8020, scratchpad/AE_fbhook1.out) -- and the disk ROM
; does the rest: the name (FRMEVL / FRESTR, its own parser), the errors (ERROR), the exit (NEWSTT). The same
; handler then serves a foreign BASIC. The paragraphs above (FN_RESUME, chan_gate) are KILL's history; NAME,
; FILES and COPY still cross that way. A claimed cell never returns here; an unclaimed one is a bare `ret`.
ex_kill:
                call    zb_chrgtr           ; HL -> the argument, A = its first byte
                call    H_KILL              ; claimed: the disk ROM runs KILL and leaves through NEWSTT
                jp      gb_illegal          ; no disk ROM: Illegal function call (unchanged)
""")

# --- disk: the statement exit beside the function exit -----------------------------------------------------------
rep("disk/kernel.asm", """hfx_drop:
                add     hl, sp
                ld      sp, hl
                in      a, ($A8)""", """hfx_drop:
                add     hl, sp
                ld      sp, hl
hfx_page:                                   ; (fb_stmt_end: the same page switch, NEWSTT pushed)
                in      a, ($A8)""")

# --- disk: hk_kill -----------------------------------------------------------------------------------------------
rep("disk/kernel.asm", """hk_kill:
                call    hk_fname2           ; 💰 D-DISKCARVE7: the name -> DISK_FCB_NAME; may
                                            ; RAISE (ERR 13) and NOT return -- see the ABI
""", """hk_kill:
                ; 🔁 D-FOREIGNBASIC step 3b (2026-12-03): MS-BASIC's statement hook, on ANY BASIC -- HL = the text
                ; past KILL. The name through FRMEVL / FRESTR and our own parser (fb_fname, may RAISE 13 / 56 / 62);
                ; the errors through ERROR; the exit through NEWSTT (fb_stmt_end). It was hk_fname2 (a call-back
                ; into zerobas's main) and a status in DISKOP_STATUS for main's kill_status to decode.
                call    fb_fname            ; DISK_FCB_NAME; HL = the text past the name
                push    hl                  ; (fb_stmt_end's cursor)
""")
rep("disk/kernel.asm", """                call    hkk_open_check  ; CF=1: an open file matches the pattern
                jr      c,hkn_open      ; File still open: DISKOP_ERR := 64, status 2, the""",
    """                call    hkk_open_check  ; CF=1: an open file matches the pattern
                ld      a,64            ; File still open
                jr      c,hkk_raise     ; (was hkn_open: DISKOP_ERR := 64, status 2, the""")
rep("disk/kernel.asm", """hkk_end:
                ld      a,c
hkk_done:
                ; 🔴 DISKOP_STATUS IS WRITTEN ONCE, HERE. It is a SHARED
                ; channel -- main's FAT primitives marshal their own disposition
                ; through the same cell -- and pre-setting it is what made NAME
                ; answer `Syntax error` at an empty drive (see hkn_done). The
                ; pre-set that used to stand above was harmless only because the
                ; tenant it guarded overwrote the cell itself.
                jr      hk_claim_status ; 0 none matched / 1 deleted / 2 mount
                                        ; or refused (DISKOP_ERR says which)
""", """hkk_end:
                pop     hl              ; the text past the name
                dec     c
                jp      z,fb_stmt_end   ; deleted at least one: the next statement
                ld      a,53            ; none matched: File not found
                jr      hkk_raise
hkk_done:                               ; (A = 2) the mount failed: the code it left pending
                ld      a,(DISKOP_ERR)
hkk_raise:
                jp      hk_err_exit     ; ERROR -- never returns (SP is BASIC's again)
                ; (🔁 D-FOREIGNBASIC step 3b: KILL raises its own errors now; DISKOP_STATUS and main's
                ; kill_status decode -- 0 none / 1 deleted / 2 mount or refused -- are NAME's, FILES' and COPY's.)
""")

# --- disk: fb_fname + the ported parser + fb_stmt_end, in front of the $4C29 pin (fat.asm) ------------------------
rep("disk/fat.asm", """                jp      wzg_pos
                ds      $4C29 - $, $00      ; pad to fdc_zero (net-zero)""", """                jp      wzg_pos
; --- fb_fname: a statement's FILE-NAME argument, MS-BASIC's way (D-FOREIGNBASIC step 3b, 2026-12-03) ------------
; in   HL = the text at the expression (a statement hook's entry). FRMEVL ($4C64) evaluates it, FRESTR ($67D0)
;      frees the temporary and gives its descriptor [len][addr] (MSX2 TH; served by zerobas at the same addresses,
;      measured on both hosts: scratchpad/AE_frestr_both.out); FRESTR raises 13 for a number.
; out  DISK_FCB_DRV / DISK_FCB_NAME as zerobas's parse_disk_fcb leaves them; HL = the text past the expression.
;      56 / 62 raised (fbp_bad / fbp_baddrv). The string is copied to SECTOR_BUF and closed with a `"`, so the
;      parser below is basic/pdfcb-body.inc + fcbname-body.inc's, line for line (a `"` inside it ends the name
;      there, as in zerobas's own path). SECTOR_BUF is this ROM's (its claim) on every host.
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
                ret
; fb_parse -- parse_disk_fcb: an optional "X:" (A / B, case-insensitive; else 62), then the 8.3 field.
fb_parse:
                xor     a
                ld      (DISK_FCB_DRV), a   ; 0 = no drive typed
                ld      a, (hl)
                call    hkn_up
                ld      c, a
                inc     hl
                ld      a, (hl)
                cp      ':'
                jr      nz, fbp_nodrv
                ld      a, c
                sub     'A' - 1             ; A: 1, B: 2
                jr      z, fbp_baddrv       ; ('@')
                cp      3
                jr      nc, fbp_baddrv
                ld      (DISK_FCB_DRV), a
                inc     hl
                jr      fbp_name
fbp_nodrv:
                dec     hl
fbp_name:
                call    fb_83
                ret     nc
                ld      a, 56               ; Bad file name
                jp      hk_err_exit
fbp_baddrv:
                ld      a, 62               ; Bad drive name
                jp      hk_err_exit
; fb_stmt_end -- a STATEMENT hook's exit on any BASIC: HL = the text past the statement. SP := (SAVSTK), then
; NEWSTT ($4601) with page 1 := BASIC through RDPRIM (hk_fn_exit's tail) -- the exit measured on the VG-8020 and
; zerobas (scratchpad/AE_fb_gt2_newstt.out, D-FOREIGNBASIC step 1).
fb_stmt_end:
                ld      sp, (SAVSTK)
                ld      de, $4601           ; NEWSTT
                push    de
                ei
                jp      hfx_page
                ds      $4C29 - $, $00      ; pad to fdc_zero (net-zero)""")
open_note = None

# build_83_name's port: into the $4692 hole (in front of k_46BA) and wherever it fits -- placed by the first
# build; here in front of the $504E pin (kernel.asm), whose run is 32 B, is too small, so it goes in front of $46BA.
rep("disk/fat.asm" if "ds      $46BA - $" in get("disk/fat.asm") else "disk/driver.asm" if "ds      $46BA - $" in get("disk/driver.asm") else "disk/kernel.asm",
    "                ds      $46BA - $", """; fb_83 -- build_83_name (basic/fcbname-body.inc), ported: HL = the name, `"`- or NUL-ended -> DISK_FCB_NAME,
; 11 bytes, blank-padded, the typed case kept; `*` fills its field with `?`; the illegal set (fcbname-body.inc
; bn_badchars) and a second `.` are CF; a name full at 8 goes on into the extension; an extension full at 3
; swallows the rest; an empty name is CF.
fb_83:
                ld      de, DISK_FCB_NAME
                ld      b, 11
                ld      a, ' '
f83_fill:
                ld      (de), a
                inc     de
                djnz    f83_fill
                ld      de, DISK_FCB_NAME
                ld      b, 8
f83_name:
                call    f83_end
                jr      z, f83_done
                cp      '.'
                jr      z, f83_ext
                cp      '*'
                jr      z, f83_nstar
                call    f83_chk
                ret     c
                inc     b
                dec     b
                jr      z, f83_extpos       ; the name is full: the extension, positionally
                ld      (de), a
                inc     de
                inc     hl
                dec     b
                jr      f83_name
f83_nstar:
                call    f83_star
f83_nskip:
                inc     hl
                call    f83_end
                jr      z, f83_done
                cp      '.'
                jr      nz, f83_nskip
f83_ext:
                inc     hl
f83_extpos:
                ld      de, DISK_FCB_NAME + 8
                ld      b, 3
f83_eloop:
                inc     b
                dec     b
                jr      z, f83_skip         ; full: swallow the rest
                call    f83_end
                jr      z, f83_done
                cp      '.'
                scf
                ret     z                   ; a second `.` while filling
                cp      '*'
                jr      z, f83_estar
                call    f83_chk
                ret     c
                ld      (de), a
                inc     de
                inc     hl
                dec     b
                jr      f83_eloop
f83_estar:
                call    f83_star
f83_skip:
                call    f83_end
                jr      z, f83_done
                inc     hl
                jr      f83_skip
f83_done:
                ld      a, (DISK_FCB_NAME)
                cp      ' '
                ret     nz                  ; a name: CF clear
                scf                         ; empty
                ret
; f83_end -- A = (HL); Z at the closing `"` or a NUL.
f83_end:
                ld      a, (hl)
                cp      '"'
                ret     z
                or      a
                ret
; f83_star -- DE[0..B) := '?'.
f83_star:
                inc     b
                dec     b
                ret     z
                ld      a, '?'
f83_sfill:
                ld      (de), a
                inc     de
                djnz    f83_sfill
                ret
; f83_chk -- CF = A is not allowed in a name: below $20, or one of fcbname-body.inc's bn_badchars.
f83_chk:
                cp      ' '
                ret     c
                push    bc
                push    hl
                ld      hl, f83_bad
                ld      bc, 10
                cpir
                pop     hl
                pop     bc
                scf
                ret     z
                or      a
                ret
f83_bad:
                db      '+', ',', '/', ':', ';', '=', '[', $5C, ']', $FF
                ds      $46BA - $""")

for path, s in files.items():
    open(os.path.join(REPO, path), "w").write(s)
print("edited", sorted(files))
