# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Host test for D-DOSDRVBX (2026-12-02): under MSX-DOS every BDOS FCB function the disk ROM serves takes the
drive from its FCB (DK_FCB_DRV := FCB+0, bit 7 kept for attr_hl; dsel_bdos selects it AND $7F) before it can mount.

Measured (evidence/drvb_probe.py@3934b4f4d): at A> `DIR B:MSX*.*` enters SFIRST ($4FB8) with DE = the DOS kernel's FCB
copy whose drive byte is $82 ($80 + the named drive; $80 the default, $81 A:); DK_FCB_DRV -- mnt_keep's input to
dsel_bdos, the swap prompt -- stayed 0, so drive A was listed with no prompt (the CF-3300 prompts for B:).

Entered through each PINNED entry address (the veneer included), with RAM in page 0 (the harness's port $A8
reads $FF: MSX-DOS) and the FCB at $DA40:
  * the bodies that mount (SFIRST, FOPEN, FMAKE, FDEL, FREN, FSIZE): dsel_bdos -- trapped, the run abandoned
    there -- is reached with A = 2 for $82, 0 for $80, 1 for $81;
  * the others (FCLOSE, RDSEQ, WRSEQ, RDRND, WRRND, RDBLK, WRBLK, WRZER): the same, through fcb_drv -> dsel_keep
    (D-DOSDRVBX2 (3), 2026-12-02: they used only to set DK_FCB_DRV);
  * SNEXT selects ITS FCB's drive -- the search FCB the DOS kernel kept from SFIRST (D-DOSDRVBX2 (1), 2026-12-02:
    after SFIRST B: and FOPEN A: the CF-3300 asks for B again at SNEXT, evidence/AE_xd_snext_scr.out), not the
    drive the last call left in DK_FCB_DRV;
  * with the BIOS in page 0 (BASIC's open files, a $F37D call) the same: a file open on A: stays on A: after a use of
    B:, as on both references (evidence/phydrv.out open_a_files_b).
"""

import os
import subprocess
import sys
from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import Machine  # noqa: E402

DISK_BASE = 0x4000
ROM = tp("zb_dosdrvbx_ut.rom")
SYM = tp("zb_dosdrvbx_ut.sym")
FCB = 0xDA40                           # the DOS kernel's FCB copy (DE at every measured FCB entry)

MOUNTING = (("SFIRST", 0x4FB8), ("FOPEN", 0x4462), ("FMAKE", 0x461D), ("FDEL", 0x436C),
            ("FREN", 0x4392), ("FSIZE", 0x501E))
NOT_MOUNTING = (("FCLOSE", 0x456F), ("RDSEQ", 0x4775), ("WRSEQ", 0x477D), ("RDRND", 0x4788),
                ("WRRND", 0x4793), ("RDBLK", 0x47B2), ("WRBLK", 0x47BE), ("WRZER", 0x47D1))


def build():
    src = os.path.join(ROOT, "disk", "disk.asm")
    subprocess.run(["pasmo", "-I", os.path.join(ROOT, "disk"), "--bin", src, ROM, SYM],
                   check=True, capture_output=True)


def run():
    build()
    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    s = m.sym
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    def fcb(drive_byte):
        m.poke(FCB, bytes([drive_byte]) + b"MSX     SYS" + bytes(5) + b"NEW     SYS" + bytes(9))  # (FREN's new name at +17)

    def dos(on):
        m.cpu.io_in = (lambda port: 0xFF) if on else (lambda port: 0xF0 if port & 0xFF == 0xA8 else 0xFF)

    seen = []

    def at_select(mach):
        seen.append(mach.cpu.a & 0x7F)      # the drive dsel_bdos selects: its first act drops bit 7
        mach.abort_call()
    m.trap("dsel_bdos", at_select)

    def select(entry, drive_byte, preset=0):
        seen.clear()
        fcb(drive_byte)
        m.poke(s["DK_FCB_DRV"], preset)
        m.call(entry, de=FCB, hl=1, ix=0xF195)
        return seen[0] if seen else None

    # 1. the bodies that mount: the select routine sees the FCB's drive
    dos(True)
    for name, entry in MOUNTING:
        got = [select(entry, b) for b in (0x82, 0x80, 0x81)]
        check(got == [2, 0, 1], f"MSX-DOS {name} (${entry:04X}): dsel_bdos A for FCB $82/$80/$81 = {got} "
                                f"(want [2, 0, 1])")

    # 2. SNEXT selects its own (search) FCB's drive, not the one the last FCB call left: D-DOSDRVBX2 (1) (2026-12-02)
    got = [select(0x5006, b, preset=1) for b in (0x82, 0x80, 0x81)]
    check(got == [2, 0, 1], f"MSX-DOS SNEXT ($5006), DK_FCB_DRV 1 (an A: call last), FCB $82/$80/$81: dsel_bdos A = "
                            f"{got} (want [2, 0, 1], the search FCB's)")

    # 3. the bodies that do not always mount SELECT the FCB's drive too, at their head (fcb_drv -> dsel_keep ->
    #    dsel_bdos): D-DOSDRVBX2 (3) (2026-12-02) -- the CF-3300 asks for drive A at an RDSEQ after a search on B:
    #    (evidence/AE_xd_rdseq_scr.out@a5bdd1314); before, they only set DK_FCB_DRV and a non-mounting call read on.
    for name, entry in NOT_MOUNTING:
        got = [select(entry, b) for b in (0x82, 0x80, 0x81)]
        check(got == [2, 0, 1], f"MSX-DOS {name} (${entry:04X}): dsel_bdos A for FCB $82/$80/$81 = {got} "
                                f"(want [2, 0, 1]), and DK_FCB_DRV {m.mem[s['DK_FCB_DRV']]} (want $81)")
    m.traps.pop(s["dsel_bdos"])

    # 4. fcb_ix: IX = DE too
    fcb(0x81)
    cpu = m.call("fcb_ix", de=FCB, ix=0)
    check(cpu.ix == FCB and m.mem[s["DK_FCB_DRV"]] == 0x81,
          f"fcb_ix: IX ${cpu.ix:04X} (want ${FCB:04X}), DK_FCB_DRV {m.mem[s['DK_FCB_DRV']]} (want $81, bit 7 kept)")

    # 5. BASIC (the BIOS in page 0): the FCB's drive too, whatever drive BASIC's parser named last
    m.trap("dsel_bdos", at_select)
    dos(False)
    got = select(0x4FB8, 0x82, preset=1)
    check(got is not None and got & 0x7F == 2, f"BASIC SFIRST, FCB $82, DK_FCB_DRV 1 (BASIC's): dsel_bdos A = {got} (want 2, bit 7 aside)")
    cpu = m.call("fcb_ix", de=FCB, ix=0)
    check(cpu.ix == FCB and m.mem[s["DK_FCB_DRV"]] & 0x7F == 2,
          f"BASIC fcb_ix: IX ${cpu.ix:04X}, DK_FCB_DRV {m.mem[s['DK_FCB_DRV']]} (want the FCB's 2, bit 7 aside)")
    dos(True)

    print()
    print("ALL PASS -- every FCB function selects the FCB's own drive"
          if not fails else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
