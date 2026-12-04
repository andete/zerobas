#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 1b, the program area (2026-12-04): on the National CF-2000 (16 KB, TXTTAB = $C001) the hand-over's
RUN gave "Syntax error" before the first Ok. Both disk ROMs read the boot sector to $C000 (cell writes, scratchpad/
AE_1b_cf2000_c000w_*.out: ours at 5.09 s, the NMS 1200's at 6.75 s) -- on a 16 KB machine that is BASIC's program
area. The NMS 1200 writes 0, 0, 0 back to $C000..$C002 (TXTTAB-1 and the end link) at 12.084 s, in its hand-over;
ours left EB FE 90 there (AE_1b_cf2000_txt_*.out: the program area at the first H.CRUN). 9 B; the room: the two
inline ZB_HOST compares in this run (hk_format_gate, hrunc_tail) share one helper, 1 B net. Anchored; refuses on a
missing or non-unique anchor."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = {}


def rep(p, old, new):
    if p not in files:
        files[p] = open(os.path.join(REPO, p)).read()
    s = files[p]
    if s.count(old) != 1:
        sys.exit(f"REFUSED {p}: anchor x{s.count(old)}: {old[:80]!r}")
    files[p] = s.replace(old, new)


K = "disk/kernel.asm"
rep(K, """hk_format_gate:                             ; H_FORM's row (hook_tab), in front of hk_format
""", """; zb_host_cmp -- Z = zerobas BASIC hosts the disk ROM (ZB_HOST = ZB_HOST_SIG), Cy = 0; HL / DE changed, A kept.
; (D-FOREIGNBASIC step 1b, 2026-12-04: hk_format_gate's and hrunc_tail's compare, shared -- 1 B net.)
zb_host_cmp:
                ld      hl,(ZB_HOST)
                ld      de,ZB_HOST_SIG
                or      a
                sbc     hl,de
                ret
hk_format_gate:                             ; H_FORM's row (hook_tab), in front of hk_format
""")
rep(K, """                ; CLEAN-ROOM: our own marker cell (MSX2 TH ch.5 sec.7 SLTWRK) and C-BIOS's published source.
                ld      hl,(ZB_HOST)
                ld      de,ZB_HOST_SIG
                or      a
                sbc     hl,de
                scf
                ret     nz
                jp      hk_format
""", """                ; CLEAN-ROOM: our own marker cell (MSX2 TH ch.5 sec.7 SLTWRK) and C-BIOS's published source.
                call    zb_host_cmp
                scf
                ret     nz
                jp      hk_format
""")
rep(K, """                ld      hl, (ZB_HOST)
                ld      de, ZB_HOST_SIG
                sbc     hl, de              ; (Cy = 0: the xor)
                ret     z                   ; zerobas's main: back, as before
                dec     a                   ; A = $FF (the xor's 0)
""", """                call    zb_host_cmp         ; (A kept: 0)
                ret     z                   ; zerobas's main: back, as before
                ld      hl, (TXTTAB)        ; the program area: both disk ROMs read the boot sector to $C000 -- on a
                dec     hl                  ; 16 KB machine (the CF-2000) TXTTAB-1 and the end link; the NMS 1200
                ld      (hl), a             ; writes 0, 0, 0 back here (AE_1b_cf2000_c000w_*.out), else RUN reads
                inc     hl                  ; the boot sector as a program: "Syntax error"
                ld      (hl), a
                inc     hl
                ld      (hl), a
                dec     a                   ; A = $FF (the xor's 0)
""")
for p, s in files.items():
    open(os.path.join(REPO, p), "w").write(s)
print("edited", sorted(files))
