# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Host test for set_ramad (disk/init.asm): the disk ROM's INIT fills RAMAD0-3 ($F341-$F344) with the RAM slot of each page and sets
HOKVLD ($FB20) bit 0 on every host, as both references hold them from the Disk BASIC prompt on (evidence/memman_cells*.out,
evidence/memman_hokvld*.out: the CF-3300 83 83 83 83 and 1, the VG-8020 + NMS 1200 03 03 03 03 and 1).

Pages 2 and 3 are the slots the machine has them in; pages 0 and 1 the lowest slot, then subslot, with RAM there, $40 when there is
none. Which slots have RAM is a table here (RAM_TST trapped); on machines: probes/disk/sharedslot_probe.py. $F368 is a RET on every
host until MSX-DOS starts, and the first ROM to set HOKVLD's bit lays EXTBIO, DISINT and ENAINT ($FFCA-$FFD8) as RETs.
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
ROM = tp("zb_ramad_ut.rom")
SYM = tp("zb_ramad_ut.sym")
RAMAD0, HOKVLD, EXPTBL, WA_JMPTAB = 0xF341, 0xFB20, 0xFCC1, 0xF368
MASTERS = 0xF348      # DRVTBL+0: the master disk ROM's slot (D-MASTERS)


def build():
    src = os.path.join(ROOT, "disk", "disk.asm")
    subprocess.run(["pasmo", "-I", os.path.join(ROOT, "disk"), "--bin", src, ROM, SYM],
                   check=True, capture_output=True)


def run():
    build()
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    # (label, RAMAD0 before, HOKVLD before, page-3 primary, expanded?, page-3 subslot,
    #  other slots with RAM in page 0 / page 1, want RAMAD, want HOKVLD)
    rows = [
        ("C-BIOS host (RAMAD0 $C9), RAM in 3-0", 0xC9, 0x00, 3, True, 0, (), "83 83 83 83", 0x01),
        ("uninitialised host ($FF), RAM in 3-0", 0xFF, 0x00, 3, True, 0, (), "83 83 83 83", 0x01),
        ("RAM in 3-2, expanded", 0xC9, 0x00, 3, True, 2, (), "8b 8b 8b 8b", 0x01),
        ("RAM in slot 3, not expanded (the VG-8020's 03)", 0xC9, 0x00, 3, False, 0, (), "03 03 03 03", 0x01),
        ("HOKVLD's other bits kept", 0xC9, 0x80, 3, True, 0, (), "83 83 83 83", 0x81),
        ("RAM in slots 1 and 3", 0xC9, 0x00, 3, False, 0, (0x01,), "01 01 03 03", 0x01),
        ("RAM in 3-1 and 3-2", 0xC9, 0x00, 3, True, 2, (0x87,), "87 87 8b 8b", 0x01),
        ("RAM in pages 2 and 3 alone", 0xC9, 0x00, 3, False, 0, None, "40 40 03 03", 0x01),
    ]
    for label, ramad0, hok, prim, exp, sub, more, want, want_hok in rows:
        m = Machine(ROM, SYM, rom_base=DISK_BASE)
        # SNSMAT (D-BOOTKEYS' CTRL test): row 6 reads $FF, no key held. 🔴 Unstubbed, $0141
        # was a NOP sled into the ROM at $4000, so the run's outcome hung on the disk ROM's
        # LAYOUT -- D-DISKVE's byte moves turned the $FF row RED without touching set_ramad.
        m.trap(0x0141, lambda mach: setattr(mach.cpu, "a", 0xFF))
        m.poke(RAMAD0, bytes([ramad0, 0xC9, 0xC9, 0xC9]))
        m.poke(HOKVLD, bytes([hok]))
        m.poke(EXPTBL, bytes([0x80 if (i == prim and exp) else 0 for i in range(4)]))
        m.poke(0xFFFF, bytes([(~(sub << 6)) & 0xFF]))      # $FFFF reads inverted
        m.poke(WA_JMPTAB, bytes([0x5A]))                   # sentinel
        # C-BIOS's fill comes at power-on, BEFORE INIT; INIT's first store then puts our slot in HOOK_SLOT,
        # which IS $F348 since D-CLAIM473 (2026-11-27) -- so the order matters: fill first, then the slot.
        # What this test holds now: set_ramad leaves the slot byte alone on every host.
        m.poke(MASTERS, bytes([0xC9]))                     # C-BIOS's fill
        # this ROM in 3-1, or in slot 1 when slot 3 is not expanded, as INIT set it; page 1 shows it
        own, page1 = (0x87, 3) if exp else (0x01, 1)
        m.poke(m.addr("HOOK_SLOT"), bytes([own]))
        m.poke(EXPTBL + 4, bytes([(sub * 0x50 | 0x04) if (i == 3 and exp) else 0 for i in range(4)]))    # SLTTBL
        m.cpu.io_in = lambda port, v=prim * 0x50 | page1 << 2: v if port & 0xFF == 0xA8 else 0xFF
        ram = set() if more is None else {*more, (0x80 | sub << 2 if exp else 0) | prim}

        def ram_tst(mach, ram=ram):                        # Z: slot C has RAM at HL
            mach.cpu.f = mach.cpu.f & ~0x40 | (0x40 if mach.cpu.c in ram else 0)
        block = m.addr("INT_H_HIRAM") - m.addr("int_h_hiram_tmpl")     # the block's copy in high RAM is what runs
        m.trap(block + m.addr("ram_tst_tmpl"), ram_tst)
        m.trap(block + m.addr("br_enaslt_tmpl"), lambda mach: None)             # this ROM back into page 1
        # 🔴 The harness's default SP ($F380) puts the stack ON the $F368 table under test:
        # D-DISKVE's bdos_dskio (8 B more stack on build_resident's failing mount read)
        # pushed over the freshly built table. Run on a stack below the work area.
        m.cpu.sp = 0xE000
        m.call("set_ramad", keep_sp=True)
        got = bytes(m.mem[RAMAD0:RAMAD0 + 4])
        ret = m.mem[WA_JMPTAB] == 0xC9
        ext = bytes(m.mem[0xFFCA:0xFFD9]) == b"\xC9" * 15
        check(got.hex(' ') == want and m.mem[HOKVLD] == want_hok and ret and ext,
              f"{label}: RAMAD {got.hex(' ')} (want {want}), HOKVLD "
              f"{m.mem[HOKVLD]:02X} (want {want_hok:02X}), $F368 "
              f"{m.mem[WA_JMPTAB]:02X} (want C9), EXTBIO to ENAINT all RETs: {ext}")
        # $F348 holds the disk ROM's slot on EVERY host (the CF-3300's 87)
        check(m.mem[MASTERS] == own,
              f"{label}: $F348 MASTERS {m.mem[MASTERS]:02X} (want {own:02X}, this ROM's slot)")

    print()
    print("ALL PASS — RAMAD0-3 and HOKVLD as both references hold them"
          if not fails else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
