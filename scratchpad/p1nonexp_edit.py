#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-P1NONEXP (2026-12-03): P1_BLIT for a disk ROM whose PRIMARY slot is not page 3's (a non-expanded cartridge slot).
install_p1blit (in place, +4 B) asks p1_sel (in front of $7F7C, 18 B) for the body; p1n_tmpl (the primary-slot
body, 23 B) goes in front of $75A5. Room: scratchpad/carve_p1ne.py. Anchored; a real build, the pads printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402


def edit(path, old, new):
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


def before_pin(pin, block):
    src = [p for p in carve_apply.SRCS if f"ds      ${pin} - $" in open(os.path.join(carve_apply.REPO, p)).read()]
    if len(src) != 1:
        sys.exit(f"REFUSED: pin ${pin} in {src}")
    s = open(os.path.join(carve_apply.REPO, src[0])).read()
    lines = [ln for ln in s.split("\n") if f"ds      ${pin} - $" in ln]
    if len(lines) != 1:
        sys.exit(f"REFUSED: pin ${pin} x{len(lines)}")
    edit(src[0], lines[0] + "\n", block + lines[0] + "\n")


before = carve_apply.pads()
edit("disk/driver.asm", """; install_p1blit -- D-P1RDBLK (2026-10-22): put P1_BLIT in page-3 RAM on EVERY host.
; It was installed only by install_resident, inside the $FF-gated block, so on the
; C-BIOS target any DSKIO into page 1 called whatever RAM held at P1_BLIT.
install_p1blit:
                ld      hl, p1_blit_tmpl
                ld      de, P1_BLIT
                ld      bc, p1_blit_end - p1_blit_tmpl
                ldir
                jp      p1_patch            ; the flip's operand (D-DISKMSX2HOST)
""", """; install_p1blit -- D-P1RDBLK (2026-10-22): put P1_BLIT in page-3 RAM on EVERY host.
; It was installed only by install_resident, inside the $FF-gated block, so on the
; C-BIOS target any DSKIO into page 1 called whatever RAM held at P1_BLIT.
; 🔴 D-P1NONEXP (2026-12-03): AND THE BODY FOR THE SLOT -- p1_sel. One test picks the body and the patch: LDIR
; keeps Z. (27 B copied either way: p1n_tmpl's 23 and 4 that nothing runs.)
install_p1blit:
                call    p1_sel              ; HL = the body; Z: p1_blit_tmpl, else p1n_tmpl and A = its operand
                ld      de, P1_BLIT
                ld      bc, p1_blit_end - p1_blit_tmpl
                ldir
                jp      z, p1_patch         ; the expander's operand (D-DISKMSX2HOST)
                ld      (P1_BLIT + (p1n_flip - p1n_tmpl) + 1), a
                ret
""")
before_pin("7F7C", """; p1_sel -- D-P1NONEXP (2026-12-03): install_p1blit's choice of P1_BLIT body. p1_blit_tmpl maps page 1 to RAM
; through the expander at $FFFF, which is page 3's: right only when this ROM's primary slot IS the RAM's (3-1 /
; 3-0). As a cartridge in a non-expanded slot (openMSX's extension: slot 1, DRVTBL 02 01) page 1 stayed this ROM,
; the LDIR wrote into it, and a 32 KB COPY got its 16 KB in page 1 wrong (scratchpad/AE_p1ne_ext.out). At install
; page 1 is this ROM and page 3 the RAM, so port $A8 says which: the same primary -> the expander body; another ->
; p1n_tmpl, which switches page 1's PRIMARY slot to page 3's (the RAM's subslot there left as the host has it:
; under MSX-DOS the TPA's). CLEAN-ROOM: port $A8 is the i8255 PPI primary-slot register (MSX2 TH ch.2); own code.
;   out: Z, HL = p1_blit_tmpl -- or NZ, HL = p1n_tmpl, A = page 1's primary bits XOR page 3's   clobbers B
p1_sel:
                in      a, ($A8)
                ld      b, a
                rrca
                rrca
                rrca
                rrca
                xor     b
                and     $0C                 ; page 3's primary XOR page 1's, in page 1's bits
                ld      hl, p1_blit_tmpl
                ret     z                   ; the same primary: the expander body
                ld      hl, p1n_tmpl
                ret
""")
before_pin("75A5", """; p1n_tmpl -- D-P1NONEXP (2026-12-03): P1_BLIT's body for a primary slot of its own (p1_sel): page 1's primary
; := the RAM's for the copy. The IFF handling is p1_blit_tmpl's (D-TPAPTAIL (b), D-IFFREAD2): `in a,(n)` leaves
; the flags, so the pushed F is still the IFF read's.   in / out: as p1_blit_tmpl
p1n_tmpl:
                ld      a, i
                jp      pe, P1_BLIT + (p1n_iff - p1n_tmpl)
                ld      a, i
p1n_iff:        di
                in      a, ($A8)
                push    af
p1n_flip:       xor     0                   ; page 1's primary bits: ours -> the RAM's (install_p1blit)
                out     ($A8), a
                ldir
                pop     af
                out     ($A8), a
                ret     po
                ei
                ret
p1n_end:
""")
edit("disk/disk.asm", "    IF P1_BLIT + (p1_blit_end - p1_blit_tmpl) > FLD_END",
     "    IF p1n_end - p1n_tmpl > p1_blit_end - p1_blit_tmpl     ; D-P1NONEXP: install_p1blit copies p1_blit's length\n"
     "                db      DISK_P1N_TMPL_LONGER_THAN_P1_BLIT\n"
     "    ENDIF\n"
     "    IF P1_BLIT + (p1_blit_end - p1_blit_tmpl) > FLD_END")
ok = carve_apply.build()
after = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED")
for k in sorted(set(before) | set(after)):
    if before.get(k) != after.get(k):
        print(hex(k), before.get(k), "->", after.get(k))
