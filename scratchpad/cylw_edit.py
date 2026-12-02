#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DSKIOCYLW (2026-12-03): a DSKIO WRITE past the last cylinder answers A = 8 (record not found) as the CF-3300; only a
READ there answers 2 at once (D-DSKIOCYL). dskio_head's track >= 80 short-cut moves to the read path; a write goes on to
the FDC, whose seek past the drive's tracks finds no record. Anchored; a real build, the pads printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

D = "disk/driver.asm"


def edit(path, old, new):
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


before = carve_apply.pads() if carve_apply.build() else {}
edit(D, """                call    dskio_head      ; count 0: leaves DSKIO; else C/D/E = CHS, HL = dest
                ; page-1 bounce""", """                call    dskio_head      ; count 0: leaves DSKIO; else C/D/E = CHS, HL = dest
                ld      a, d            ; D-DSKIOCYL (2026-11-26): a READ on a track past the drive's 80 answers
                cp      80              ; 2 (NOT READY) at once, as the CF-3300 -- sectors 1440 / 1500 / 2000 of
                jr      nc, dr_far      ; a 720 KB disk; $FFFF wraps in range on both (8-bit q). D-DSKIOCYLW
                                        ; (2026-12-03): a WRITE there goes on to the FDC -- 8, as the CF-3300's
                ; page-1 bounce""")
edit(D, """                call    lsec_chs        ; C = sector, D = track, E = side (D-SIDES)
                ld      a, d            ; D-DSKIOCYL (2026-11-26): a track past the drive's 80 answers
                cp      80              ; 2 (NOT READY) at once, as the CF-3300 -- sectors 1440 / 1500 /
                jr      nc, dh_far      ; 2000 of a 720 KB disk; $FFFF wraps in range on both (8-bit q)
                ld      hl, (FDC_DEST)
                ret
dh_far:
                ld      a, 2            ; NOT READY, Cy: out through dskio_err like a failed transfer
                scf
dh_none:""", """                call    lsec_chs        ; C = sector, D = track, E = side (D-SIDES)
                ld      hl, (FDC_DEST)  ; (the track >= 80 test is the read path's: D-DSKIOCYLW)
                ret
dr_far:
                ld      a, 2            ; NOT READY, Cy: out through dskio_err like a failed transfer
                scf
                jr      dskio_err
dh_none:""")
# room (1 B short in the $436C region): the page-1 bounce's tail IS dskio_rd's -- `jr` into it, 3 B
src = open(os.path.join(carve_apply.REPO, D)).read()
i = src.index("                call    fdc_io_done")
j = src.index("                jr      dskio_next", i)
seg = src[i:j + len("                jr      dskio_next\n")]
if seg.count("call    dskio_bump") != 1:
    sys.exit("REFUSED: the bounce tail is not the expected one")
new_seg = seg.replace(seg[seg.index("                call    dskio_bump"):], "                jr      dr_bump         ; dskio_rd's tail (D-DSKIOCYLW's room, 2026-12-03: 3 B)\n")
src = src[:i] + new_seg + src[j + len("                jr      dskio_next\n"):]
open(os.path.join(carve_apply.REPO, D), "w").write(src)
edit(D, """dskio_rd:
                call    fdc_read_phys
                jr      c, dskio_err
                call    dskio_bump""", """dskio_rd:
                call    fdc_read_phys
                jr      c, dskio_err
dr_bump:
                call    dskio_bump""")
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): (before.get(k), p.get(k)) for k in p if before.get(k) != p.get(k)})
