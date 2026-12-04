#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 1b (2026-12-04, Joost: "let's implement the handover, one step at a time"): on a FOREIGN BASIC,
hrunc_h's tail does the references' hand-over instead of returning -- measured on the VG-8020 + NMS 1200, the CF-2000 +
NMS 1200 and the NMS 8250's own disk ROM (scratchpad/AE_banner_stk*_*.out, AE_banner_target*_*.out,
AE_banner_handback_*.out; the two host-BASIC entries recorded under Joost's rulings of 2026-12-03):
  SP := STKTOP; OUTDO CHR$(12); CALBAS $7D31 (BASIC's version line, returns); our line; BUF+9 := 0,"RUN",0 (step 2:
  RUN"AUTOEXEC.BAS when the file is there); then from RAM (BUF, behind the 0): ENASLT the main ROM into page 1,
  HL = BUF+9, DE = $000C, BC = $00F3, A = 0 (Z, NC), JP $4173.
On zerobas's own main ROM (ZB_HOST = "ZB") the tail returns as before: main prints our line ($7F7C) and runs
AUTOEXEC.BAS itself. The tail sits in step 1a's run in front of $75A5. Anchored; every anchor checked first."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = {}


def get(p):
    if p not in files:
        files[p] = open(os.path.join(REPO, p)).read()
    return files[p]


def rep(p, old, new):
    s = get(p)
    if s.count(old) != 1:
        sys.exit(f"REFUSED {p}: anchor x{s.count(old)}: {old[:80]!r}")
    files[p] = s.replace(old, new)


K = "disk/kernel.asm"
rep(K, """                pop     hl
                call    layout_rebuild      ; the last claim
                xor     a
                ld      (de), a             ; FCB #1's mode := 0 (closed). D-FOREIGNBASIC (2026-12-03): it held the
                ret                         ; RAM's $FF fill, and when H.RUNC returned MS-BASIC's start-up "closed"
                                            ; #1 and #0 as cassette files -- 5 s each, interrupts off, the motor on
                                            ; (scratchpad/AE_bootgap_vg.out); the NMS 1200 leaves both 0 at each
                                            ; claim (AE_bootgap_ref.out). Not in layout_rebuild: at INIT's claim
                                            ; FCB #1 lies on the boot-scan stack (writing it hung the boot).
""", """                pop     hl
                jp      hrunc_tail          ; the last claim, FCB #1's mode, then back -- or, on a foreign BASIC,
                                            ; the hand-over (D-FOREIGNBASIC step 1b: in front of $75A5)
""")
rep(K, """                db      "Rename across disk", 0 ; 71 (the NMS 1200's text)
                ds      $75A5 - $, $00
""", """                db      "Rename across disk", 0 ; 71 (the NMS 1200's text)
; hrunc_tail -- hrunc_h's end (D-FOREIGNBASIC step 1b, 2026-12-04). The last claim, then FCB #1's mode := 0 (closed:
; it held the RAM's $FF fill, and when H.RUNC returned MS-BASIC's start-up "closed" #1 and #0 as cassette files --
; 5 s each, interrupts off, the motor on, scratchpad/AE_bootgap_vg.out; the NMS 1200 leaves both 0 at each claim,
; AE_bootgap_ref.out. Not in layout_rebuild: at INIT's claim FCB #1 lies on the boot-scan stack.)
; Then on zerobas's main ROM (ZB_HOST = "ZB") back to H.RUNC's caller: main prints our line ($7F7C) and runs
; AUTOEXEC.BAS. On a FOREIGN BASIC there is no later moment to show it (no hook between BASIC's banner and READY,
; and an H.STKE line is wiped by its INITXT -- todo/open/D-FOREIGNBASIC.md), so it does what both reference disk ROMs
; do, measured on the VG-8020 + NMS 1200, the CF-2000 + NMS 1200 and the NMS 8250's own (AE_banner_stk*_*.out,
; AE_banner_target*_*.out, AE_banner_handback_*.out): never returns; BASIC's stack from its top, the screen cleared,
; BASIC's version line through CALBAS, ours under it, then BASIC runs BUF+10 (`RUN`; step 2: RUN"AUTOEXEC.BAS).
hrunc_tail:
                call    layout_rebuild      ; the last claim; DE = FCB #1
                xor     a
                ld      (de), a             ; FCB #1's mode := 0 (closed)
                ld      hl, (ZB_HOST)
                ld      de, ZB_HOST_SIG
                sbc     hl, de              ; (Cy = 0: the xor)
                ret     z                   ; zerobas's main: back, as before
                ld      sp, (STKTOP)        ; the H.RUNC frames abandoned, as the references do
                ld      a, 12
                rst     $18                 ; OUTDO (published): the screen cleared
                ld      ix, HO_VERLINE
                call    CALBAS              ; BASIC's version line (+ "Bytes free" on MSX1), and back
                call    disk_show_banner    ; ours, under it
                ld      hl, ho_tpl
                ld      de, LINEBUF + 9
                ld      bc, ho_tpl_end - ho_tpl
                ldir                        ; BUF+9: 0,"RUN",0, the trampoline behind it (BASIC reads to the 0)
                jp      LINEBUF + 9 + (ho_tramp - ho_tpl)
ho_tpl:         db      0, "RUN", 0
ho_tramp:                                   ; runs in BUF (page 3; position-free): ENASLT takes page 1 from us
                ld      a, (EXPTBL)         ; the main ROM's slot
                ld      h, $40
                call    ENASLT
                ld      hl, LINEBUF + 9     ; the jump state both references leave (AE_banner_handback_*.out):
                ld      de, $000C           ; HL = BUF+9, DE = $000C, BC = $00F3, A = 0, Z, NC
                ld      bc, $00F3
                xor     a
                jp      HO_RUNBUF
ho_tpl_end:
                ds      $75A5 - $, $00
""")
E = "disk/equates.inc"
rep(E, """STKTOP          equ     $F674   ; PUBLISHED: top of BASIC's stack
""", """STKTOP          equ     $F674   ; PUBLISHED: top of BASIC's stack
CALBAS          equ     $0159   ; PUBLISHED BIOS (MSX2 TH): inter-slot call into the BASIC ROM, IX = the address
ENASLT          equ     $0024   ; PUBLISHED BIOS (MSX2 TH): A = the slot, H = an address in the page; all registers changed
HO_VERLINE      equ     $7D31   ; MEASURED, NOT PUBLISHED (D-FOREIGNBASIC; Joost's ruling 2026-12-03, one host-BASIC
                                ; target): the host BASIC's version line (+ "Bytes free" on MSX1), returns -- the
                                ; same on the VG-8020, the CF-2000 and the NMS 8250 (scratchpad/AE_banner_target*_*.out)
HO_RUNBUF       equ     $4173   ; MEASURED, NOT PUBLISHED (the same ruling): the host BASIC runs the line after HL
                                ; (= BUF+9), reached by a JP with the stack empty (scratchpad/AE_banner_handback_*.out)
""")
for p, s in files.items():
    open(os.path.join(REPO, p), "w").write(s)
print("edited", sorted(files))
