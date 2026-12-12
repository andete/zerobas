#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNCHAN move 1 step 2 (2026-12-03): tests/test_seqin.py's numeric-item rows drove hk_chin op 4 (din_num),
which is gone -- the item is main's ni_numitem now. The rows keep their bytes and expectations; they now run the
REAL ni_numitem in a main-ROM Machine whose din_call is trapped into this disk rig's ops 1 (raw take) / 2 (peek), so
both sides are the real Z80 code across the record boundary. Anchored on text; refuses on a missing anchor."""
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(REPO, "tests/test_seqin.py")
s = open(P).read()


def rep(old, new, count=1):
    global s
    if s.count(old) != count:
        sys.exit(f"REFUSED: anchor x{s.count(old)} (want {count}): {old[:70]!r}")
    s = s.replace(old, new)


rep("""  numeric INPUT # item: leading blanks / CR / LF skipped, the item ends at a
      blank, comma or CR, then blanks are eaten and ONE comma, or ONE CR with
      its LF -- any other byte is the NEXT item's and stays.
""", """  numeric INPUT # item: leading blanks / CR / LF skipped, the item ends at a
      blank, comma or CR, then blanks are eaten and ONE comma, or ONE CR with
      its LF -- any other byte is the NEXT item's and stays.
      🔁 D-FOREIGNCHAN move 1 (2026-12-03): the item is MAIN's (basic/vars.asm
      ni_numitem, one parser for every device, as MS-BASIC); disk.rom answers it
      with op 1 (the next byte RAW) and op 2 (the peek). Its rows below run the
      real ni_numitem in a main-ROM Machine (MainParser) whose din_call is trapped
      into this rig's ops -- both sides real Z80 code across the refill.
""")
rep("""def build():
    subprocess.run(["pasmo", "-I", "disk", "--bin", "disk/disk.asm", DISK_ROM, DISK_SYM],
                   check=True, capture_output=True, cwd=ROOT)
""", """MAIN_ROM, MAIN_SYM = tp("seqin_main.rom"), tp("seqin_main.sym")
MAIN_BASE = 0x2781              # tests/test_input.py's RELOC_BASE


def build():
    subprocess.run(["pasmo", "-I", "disk", "--bin", "disk/disk.asm", DISK_ROM, DISK_SYM],
                   check=True, capture_output=True, cwd=ROOT)
    subprocess.run(["pasmo", "--bin", "basic/main.asm", MAIN_ROM, MAIN_SYM],
                   check=True, capture_output=True, cwd=ROOT)


class MainParser:
    \"\"\"Main's ni_numitem over a disk Rig: ARL_GETBYTE := fat_io_seqbyte (ni_isdisk's test), din_call trapped into
    the rig's hk_chin (op 1 take / op 2 peek). item() -> (CF, STRSCR's bytes).\"\"\"
    def __init__(self, rig):
        self.rig = rig
        m = self.m = Machine(MAIN_ROM, MAIN_SYM, rom_base=MAIN_BASE)
        q = self.q = m.sym
        m.poke(q["ARL_GETBYTE"], q["fat_io_seqbyte"] & 0xFF)
        m.poke(q["ARL_GETBYTE"] + 1, q["fat_io_seqbyte"] >> 8)
        self.ops = []

        def din_call(mm):
            op = mm.cpu.a
            if op not in (1, 2):
                raise RuntimeError(f"ni_numitem sent H_CHIN op {op}")
            self.ops.append(op)
            b, end = rig.op(op)
            mm.cpu.a = b
            mm.cpu.f = (mm.cpu.f & ~0x01) | (0x01 if end else 0)
        m.trap("din_call", din_call)

    def item(self):
        cpu = self.m.call("ni_numitem")
        n = self.m.mem[self.q["STRSCR"]]
        return carry(cpu), bytes(self.m.peek(self.q["STRSCR"] + 1, n))
""")

# the numeric rows: r.op(4) -> the parser
block_a = s.index("    # --- the numeric item, across a refill")
block_b = s.index("    # --- D-LINEJECT: a failed read is pending")
blk = s[block_a:block_b]
blk, _n = re.subn(r"(    r = Rig\([^\n]*\)\n)", r"\1    p = MainParser(r)\n", blk)
if _n != 6:
    sys.exit(f"REFUSED: {_n} Rig rows, want 6")
blk = blk.replace("b, end = r.op(4)\n", "end, item = p.item()\n").replace("r.op(4)\n", "p.item()\n")
blk = blk.replace("r.strscr()", "item")
blk = blk.replace('r.m.mem[r.s["STRSCR"]] == 0', 'item == b""')
if "op(4)" in blk:
    sys.exit("REFUSED: an op 4 left")
# rows whose `item` is read after a later p.item() / r.op: re-bind
blk = blk.replace("""    p.item()
    rest = r.read_all()""", """    end, item = p.item()
    rest = r.read_all()""")
blk = blk.replace("""    p.item()
    end, item = p.item()
    report("`1   ,2\"""", """    p.item()
    end, item = p.item()
    report("`1   ,2\"""")
blk += """    # op 1 itself: the next byte RAW -- a CR's LF is NOT swallowed (op 0's R2 would undo the LF lead-in rule)
    r = Rig(b"A\\r\\nB")
    got = [r.op(1)[0] for _ in range(4)]
    report("op 1: the bytes raw, CR and LF both returned", got == [0x41, 0x0D, 0x0A, 0x42], repr(got))
    b, end = r.op(1)
    report("... and CF at the end", end, f"end={end}")

"""
s = s[:block_a] + blk + s[block_b:]
open(P, "w").write(s)
print("edited")
