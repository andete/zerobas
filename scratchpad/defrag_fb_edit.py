#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 3b's room (2026-12-03): DEFRAGMENT the disk ROM's free bytes into the run in front of the $4C29
pin (disk/fat.asm), where KILL's name parser (fb_83, ~150 B -- bigger than any run) goes. Whole routines, each
entered only by call / jp (grep: no `jr` reaches them) and each ending in ret / jp (no fall-through), move out of
that region into the small runs: dout_row_b + a0_ix -> in front of $46BA (40 B), dwr_secidx -> in front of $504E
(32 B), dout_slot0 -> in front of $4392 (20 B), fw_refuse -> in front of $75A5 (13 B). Their comments move with them.
Anchored on text; every anchor checked before anything is written."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = {}


def get(path):
    if path not in files:
        files[path] = open(os.path.join(REPO, path)).read()
    return files[path]


def take(path, start, end_incl):
    s = get(path)
    if s.count(start) != 1 or s.count(end_incl) != 1:
        sys.exit(f"REFUSED {path}: take anchors x{s.count(start)} / x{s.count(end_incl)}: {start[:50]!r}")
    a, b = s.index(start), s.index(end_incl) + len(end_incl)
    if not a < b:
        sys.exit("REFUSED: order")
    files[path] = s[:a] + s[b:]
    return s[a:b]


def put_before(path, anchor, text):
    s = get(path)
    if s.count(anchor) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(anchor)}: {anchor[:60]!r}")
    files[path] = s.replace(anchor, text + anchor)


NOTE = "; 📍 D-FOREIGNBASIC step 3b (2026-12-03): moved here from the $4C29 hole (disk/fat.asm), which KILL's parser needs.\n"
fw = take("disk/fat.asm", "; fw_refuse -- fren_wild's refusal", """                jp      fren_refuse         ; the name exists: A $FF, carry CLEAR (D-BDOSCARRY)
""")
dsx = take("disk/fat.asm", "; dwr_secidx -- A = the sector, within the cluster", """                djnz    dsx_lp              ; HL -= index x secPerClus
                ld      a, l
                ret
""")
ds0 = take("disk/fat.asm", "; (sited in the $4C29 fill for room) dout_slot0", """dso_add:
                add     hl, de
                ret
""")
drb = take("disk/fat.asm", "; dout_row_b -- dout_row's body", """a0_ix:
                call    dout_slot0
                push    hl
                pop     ix
                ret
""")
put_before("disk/fat.asm", "                ds      $46BA - $, $00      ; pure $00 pad (M26", NOTE + drb)
put_before("disk/kernel.asm", "                ds      $504E - $, $00  ; pad up to the pinned $504E LOGIN entry (M22a)", NOTE + dsx)
put_before("disk/driver.asm", "                ds      $4392 - $, $00      ; pad remainder up to the next canonical entry", NOTE + ds0)
put_before("disk/kernel.asm", "p1n_end:\n                ds      $75A5 - $, $00\n", NOTE + fw.replace(
    "(Here, in the $4C29 hole, for\n; the room in front of $75A5: D-FRENWILD.)", "(It sat in the $4C29 hole, for\n; the room in front of $75A5: D-FRENWILD.)"))
# put_before inserted BEFORE p1n_end -- keep p1n_end right after the template's last byte: insert after it instead
s = files["disk/kernel.asm"]
blk = NOTE + fw.replace("(Here, in the $4C29 hole, for\n; the room in front of $75A5: D-FRENWILD.)",
                        "(It sat in the $4C29 hole, for\n; the room in front of $75A5: D-FRENWILD.)")
s = s.replace(blk + "p1n_end:\n", "p1n_end:\n" + blk)
files["disk/kernel.asm"] = s
for path, s in files.items():
    open(os.path.join(REPO, path), "w").write(s)
print("edited", sorted(files))
