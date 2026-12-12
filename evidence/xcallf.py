#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-CBIOSCALLF (2026-12-03): the stack frame CALSLT and CALLF leave under the called routine, and SLTTBL during the
call -- black box, our own code only. A cartridge of ours copies a test routine into page-3 RAM ($D000) at INIT; BASIC
runs it (`DEFUSR=&HD000:A=USR(0)`). It finds page 2's RAM slot at run time (port $A8, EXPTBL, SLTTBL), puts a 20-byte
target of ours at $BF00 in that RAM, records SP and SLTTBL, and calls the target by CALSLT ($001C) and by an inline
RST 30h (CALLF); the target records ITS SP, SLTTBL[primary] and the live secondary register (read inverted). Frame =
SP before minus the target's SP (the CALSLT row includes our own `call`'s word). No ROM byte, no stack word is read.
  python3 -u scratchpad/xcallf.py [--machine National_CF-3300]
CLEAN-ROOM: CALSLT / CALLF, EXPTBL ($FCC1), SLTTBL ($FCC5), port $A8 and the secondary register are the MSX2 TH's
published interface."""
import argparse
import os
import subprocess
import tempfile

ap = argparse.ArgumentParser()
ap.add_argument("--machine", default="National_CF-3300")
ap.add_argument("--cart", action="store_true", help="the target is OUR cartridge (slot 1, not expanded) at $7000, not page-2 RAM")
ap.add_argument("--at", type=float, default=14.0, help="when the USR line is typed (the CF-3300 boots slower)")
a = ap.parse_args()
OUT = 0xC000   # [SLOT] then 2 records of 8: [SPb lo hi][SPt lo hi][SLTb][SLTt][SSLt][-]; pointer at $C020, SP temp $C022

test = ["test:",
        "  in a, ($A8)", "  rrca", "  rrca", "  rrca", "  rrca", "  and 3", "  ld c, a        ; C = page 2's primary",
        "  ld hl, $FCC1", "  add a, l", "  ld l, a", "  ld a, (hl)", "  and $80", "  or c", "  ld b, a",
        "  bit 7, a", "  jr z, notexp",
        "  ld hl, $FCC5", "  ld a, c", "  add a, l", "  ld l, a", "  ld a, (hl)", "  rrca", "  rrca", "  and $0C",
        "  or b", "  ld b, a",
        "notexp:"] + (["  ld a, ($C030)", "  ld b, a"] if a.cart else []) + [
        "  ld a, b", f"  ld ({OUT}), a", "  ld (slotb + $D000 - test), a",
        # the target into $BF00 (page 2 RAM, ours)
        ] + ([] if a.cart else ["  ld hl, tgt", "  ld de, $BF00", "  ld bc, tgt_end - tgt", "  ldir"]) + [
        # 1: CALSLT
        f"  ld hl, {OUT + 1}", "  ld ($C020), hl", "  call sltb", f"  ld ({OUT + 5}), a", f"  ld ({OUT + 1}), sp",
        f"  ld a, ({OUT})", "  ld d, a", "  ld e, 0", "  push de", "  pop iy", "  ld ix, TGT", "  call $001C",
        # 2: CALLF
        f"  ld hl, {OUT + 9}", "  ld ($C020), hl", "  call sltb", f"  ld ({OUT + 13}), a", f"  ld ({OUT + 9}), sp",
        "  rst $30", "slotb:", "  db 0", "  dw TGT",
        "  ret",
        "sltb:", f"  ld a, ({OUT})", "  and 3", "  ld hl, $FCC5", "  add a, l", "  ld l, a", "  ld a, (hl)", "  ret",
        "tgt:", "  ld hl, ($C020)", "  inc hl", "  inc hl", "  ld ($C022), sp", "  ld de, ($C022)", "  ld (hl), e",
        "  inc hl", "  ld (hl), d", "  inc hl", "  inc hl", "  push hl", f"  ld a, ({OUT})", "  and 3",
        "  ld hl, $FCC5", "  add a, l", "  ld l, a", "  ld a, (hl)", "  pop hl", "  ld (hl), a", "  inc hl",
        "  ld a, ($FFFF)", "  cpl", "  ld (hl), a", "  ret", "tgt_end:", "test_end:"]
asm = ["  org $4000", '  db "AB"', "  dw init", "  ds 12, 0",
       "init:", "  ld hl, test", "  ld de, $D000", "  ld bc, test_end - test", "  ldir", "  ret"] + test + \
      ["  ds $8000 - $, $FF"]
# the test runs at $D000, not where it was assembled: assemble it a second time at $D000 for the copy
asm2 = ["  org $4000", '  db "AB"', "  dw init", "  ds 12, 0",
        "init:", "  ld hl, tcopy", "  ld de, $D000", "  ld bc, tcopy_end - tcopy", "  ldir",
        "  in a, ($A8)", "  rrca", "  rrca", "  and 3", "  ld ($C030), a", "  ret",
        "tcopy:", "  incbin \"t.bin\"", "tcopy_end:", "  ds $7000 - $, $FF"] + \
       test[test.index("tgt:"):test.index("tgt_end:")] + ["  ds $8000 - $, $FF"]
tmp = tempfile.mkdtemp(prefix="xcallf_")
open(os.path.join(tmp, "t.asm"), "w").write(f"TGT equ ${0x7000 if a.cart else 0xBF00:04X}\n  org $D000\n" + "\n".join(test).replace(
    "(slotb + $D000 - test)", "(slotb)") + "\n")
r = subprocess.run(["pasmo", "t.asm", "t.bin"], cwd=tmp, capture_output=True, text=True)
if r.returncode:
    raise SystemExit("pasmo t: " + r.stderr + r.stdout)
open(os.path.join(tmp, "c.asm"), "w").write("\n".join(asm2) + "\n")
r = subprocess.run(["pasmo", "c.asm", "c.rom"], cwd=tmp, capture_output=True, text=True)
if r.returncode:
    raise SystemExit("pasmo c: " + r.stderr + r.stdout)
out = os.path.join(tmp, "o.bin")
open(os.path.join(tmp, "s.tcl"), "w").write(f"""set renderer none
set sound_driver null
set throttle off
after time {a.at - 5} {{ type "\\r" }}
after time {a.at} {{ type "DEFUSR=&HD000:A=USR(0)\\r" }}
after time {a.at + 4} {{ set f [open "{out}" w]; fconfigure $f -translation binary; puts -nonewline $f [debug read_block memory {OUT} 17]; close $f; set g [open "{out}.scr" w]; puts $g [get_screen]; close $g; exit }}
after time {a.at + 8} {{ exit }}
""")
cmd = ["/opt/homebrew/bin/openmsx", "-machine", a.machine, "-cart", os.path.join(tmp, "c.rom"),
       "-script", os.path.join(tmp, "s.tcl")]
print(" ".join(cmd))
subprocess.run(cmd, capture_output=True, text=True, timeout=120)
d = open(out, "rb").read()
if os.path.exists(out + ".scr"):
    print("SCREEN:", " / ".join(x.strip() for x in open(out + ".scr", errors="replace").read().splitlines() if x.strip()))
w = lambda o: d[o] | d[o + 1] << 8  # noqa: E731
print(f"page 2 RAM slot {d[0]:02X}")
for k, name in ((1, "CALSLT (incl. our call's word)"), (9, "CALLF (RST 30h inline)")):
    spb, spt = w(k), w(k + 2)
    print(f"{name:32s} SP before {spb:04X} target {spt:04X} frame {spb - spt} B | SLTTBL[p] before {d[k + 4]:02X} "
          f"in target {d[k + 5]:02X} | live secondary in target {d[k + 6]:02X}")
