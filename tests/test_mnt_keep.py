# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Host test for D-COPYSLOW step 3 S2: fat_mount's 2-second skip (mnt_keep) and the image's invalidation.

The CF-3300 (evidence/AE_m2_dirty.out@a5bdd1314, M2): a mount within 2 s of the last sector command reads nothing; one
after it reads the media sector, then the whole FAT image. zerobas: mnt_keep skips when IMG_ST bit 0 says drive
A's image is valid and DSKCHG_CNT is not 0 (dsk_aged, DSKCHG's rule; 100 until D-DSKCHGTIME, 2026-12-03), with the layout in drive
A's DPB; otherwise the full mount (sector 1, then the image's sectors). The harness runs no fdc_prep,
so DSKCHG_CNT is poked here -- the clock the skip reads. read_sector (and img_load's multi-sector read,
msxtest's _multi_read) is served from a 720 KB media-$F9 disk built in memory; every sector read is logged.
"""

import os
import subprocess
import sys
from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import Machine, carry  # noqa: E402

DISK_BASE = 0x4000
ROM = tp("zb_mntkeep_ut.rom")
SYM = tp("zb_mntkeep_ut.sym")
DPB_A = 0xF195                         # drive A's DPB, the CF-3300's place (DPBLIST's word)
FULL = [1, 1, 2, 3]                    # media sector 1, then the image: FAT sectors 1..3 (720 KB)


def build():
    src = os.path.join(ROOT, "disk", "disk.asm")
    subprocess.run(["pasmo", "-I", os.path.join(ROOT, "disk"), "--bin", src, ROM, SYM],
                   check=True, capture_output=True)


def disk(tag):
    """A 720 KB disk: FAT sector 1 starts with the media ID $F9; each FAT sector carries `tag` at +3 so
    the image shows which disk it was loaded from."""
    secs = {0: bytearray(512)}
    secs[0][0] = 0xEB
    for n in (1, 2, 3):
        s = bytearray(512)
        s[3] = tag
        secs[n] = s
    secs[1][0:3] = bytes([0xF9, 0xFF, 0xFF])
    return secs


def run():
    build()
    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    s = m.sym
    fails = 0
    reads = []
    current = {"disk": disk(0x11)}

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    def read_sector(mach):
        lsn = mach.cpu.de
        reads.append(lsn)
        mach.poke(mach.cpu.hl, bytes(current["disk"].get(lsn, bytearray(512))))
        mach.cpu.f &= ~0x01
    m.trap("read_sector", read_sector)

    m.poke_w(s["DPBLIST"], DPB_A)
    m.poke(s["DSK_CURDRV"], 0)
    m.poke(s["DK_FCB_DRV"], 0)
    m.poke(s["DRVCNT"], 2)

    def clock(stamp, now):
        m.poke(s["DSKCHG_CNT"], max(0, 60 - (now - stamp)))      # ms_timi's countdown after the last sector command

    def mount():
        reads.clear()
        cpu = m.call("fat_mount")
        return cpu

    def geo():
        return m.layout(m.mem[s["DSK_CURDRV"]])

    def img_st():
        return m.mem[s["IMG_STB" if m.mem[s["DSK_CURDRV"]] else "IMG_ST"]]

    # 1. power-on state (IMG_ST 0): the full mount -- the media sector, then the image
    m.poke(s["IMG_ST"], 0)
    clock(1000, 1000)
    cpu = mount()
    want_geo = geo()
    check(not carry(cpu) and reads == FULL and img_st() == 1
          and m.mem[s["FAT_IMG"] + 3] == 0x11,
          f"first mount: Cy={carry(cpu)} reads {reads} (want {FULL}), IMG_ST {img_st()} (want 1)")

    # 2. 59 jiffies later (D-DSKCHGTIME: the window is 60), NO read, the layout in the drive's parameter block stays
    clock(1000, 1059)
    current["disk"] = disk(0x22)       # a swap the window cannot see: the CF's rule too
    cpu = mount()
    check(not carry(cpu) and reads == [] and geo() == want_geo and m.mem[s["FAT_IMG"] + 3] == 0x11,
          f"mount 59 jiffies later: Cy={carry(cpu)} reads {reads} (want []), geometry "
          f"{geo()} (want the full mount's), the image kept")

    # 3. 60 jiffies (the CF-3300's 57 .. 64) after the last sector command: the full mount again, the new disk's image
    clock(1000, 1060)
    cpu = mount()
    check(not carry(cpu) and reads == FULL and m.mem[s["FAT_IMG"] + 3] == 0x22 and img_st() == 1,
          f"mount 60 jiffies later: reads {reads} (want {FULL}), the new disk's image")

    # 4. within the window, after each invalidation site's own clear: the full mount
    for name, how in (("img_inval", lambda: m.call("img_inval")),
                      ("WRABS (wrabs_body)", None),
                      ("a $4010 DSKIO write (dskio_ext)", None)):
        clock(2000, 2000)
        mount()                         # A's image valid (kept or reloaded: either way bit 0 is set)
        if name.startswith("WRABS"):
            m.trap("bdos_dskio", lambda mach: setattr(mach.cpu, "f", mach.cpu.f & ~0x01))
            m.poke_w(s["DOS_DTAPTR"], 0xC000)
            m.call("wrabs_body", de=20, hl=0x0100)
            m.traps.pop(s["bdos_dskio"])
        elif name.startswith("a $4010"):
            m.trap("dskio", lambda mach: setattr(mach.cpu, "f", mach.cpu.f & ~0x01))
            m.call(0x4010, a=0, b=1, c=0xF9, de=20, hl=0xC000, f=0x01)
            m.traps.pop(s["dskio"])
        else:
            how()
        st = img_st()
        clock(2000, 2010)
        cpu = mount()
        check(st == 0 and not carry(cpu) and reads == FULL,
              f"{name}: IMG_ST {st} (want 0), then a mount 10 jiffies later reads {reads} (want {FULL})")

    # 5. a $4010 DSKIO READ leaves the image valid
    clock(3000, 3000)
    mount()
    m.trap("dskio", lambda mach: setattr(mach.cpu, "f", mach.cpu.f & ~0x01))
    m.call(0x4010, a=0, b=1, c=0xF9, de=20, hl=0xC000, f=0x00)
    m.traps.pop(s["dskio"])
    clock(3000, 3010)
    cpu = mount()
    check(img_st() == 1 and reads == [], f"a $4010 DSKIO read: the next mount reads {reads} (want [])")

    # 6. the swap prompt (MSX-DOS arm: the harness's port $A8 reads $FF) invalidates before it prints
    for t in ("fmt_pr", "conout_emit_e", "key_new"):
        m.trap(t, lambda mach: None)
    seen = []
    m.trap("fmt_pr", lambda mach: seen.append(mach.mem[s["IMG_ST"]]))
    clock(4000, 4000)
    mount()
    m.poke(s["DK_FCB_DRV"], 2)          # B: -- the other drive
    clock(4000, 4010)
    cpu = mount()
    check(seen and seen[0] == 0 and reads == FULL and img_st() == 1
          and m.mem[s["DSK_CURDRV"]] == 1,
          f"swap to B: IMG_ST {seen[:1]} at the prompt (want [0]), reads {reads} (want {FULL}), "
          f"IMG_ST {img_st()} after B's mount (want 1: B's image valid -- D-DRVBIMAGE step 1, 2026-12-02)")
    clock(4000, 4020)
    cpu = mount()
    check(reads == [], f"... B again within the window: reads {reads} (want []: kept, as drive A -- D-DRVBIMAGE step 1)")
    m.poke(s["DK_FCB_DRV"], 1)          # back to A: a swap, so a full mount, then the skip
    clock(4000, 4030)
    mount()
    first = list(reads)
    clock(4000, 4040)
    mount()
    check(first == FULL and reads == [] and img_st() == 1,
          f"... back to A: reads {first} (want {FULL}), then {reads} (want [])")

    # 7. a failed transfer (bdos_dskio's error path) clears IMG_ST, the geometry left
    m.poke(s["DK_FCB_DRV"], 0)
    clock(5000, 5000)
    m.new_disk()
    mount()
    served = m.traps.pop(s["dskio_any"], None)      # the stand-in disk's: here the driver itself answers
    m.trap("dskio", lambda mach: (setattr(mach.cpu, "a", 2), setattr(mach.cpu, "f", mach.cpu.f | 0x01)))
    m.poke_w(s["DISKVE"], 0)
    m.poke(s["DISKVE"] + 1, 0)          # no handler: BASIC's route
    m.call("bdos_dskio", a=0, b=1, c=0, de=20, hl=0xC000, f=0x00)
    m.traps.pop(s["dskio"])
    check(img_st() == 0 and geo()["FATCNT"] == 2,
          f"a failed DSKIO: IMG_ST {img_st()} (want 0), FAT copies {geo()['FATCNT']} (want 2, kept)")
    # ... but not for a sector that cannot be read (code 4): the disk is the same
    m.new_disk()
    mount()
    m.traps.pop(s["dskio_any"], None)
    m.trap("dskio", lambda mach: (setattr(mach.cpu, "a", 4), setattr(mach.cpu, "f", mach.cpu.f | 0x01)))
    m.call("bdos_dskio", a=0, b=1, c=0, de=20, hl=0xC000, f=0x00)
    m.traps.pop(s["dskio"])
    check(img_st() == 1, f"an unreadable sector: IMG_ST {img_st()} (want 1, kept)")
    if served:
        m.traps[s["dskio_any"]] = served

    # 8. mnt_if: geometry there + A's image valid -> no mount, even past 2 s (the
    #    old rule); invalidated -> a mount (full); drive B -> the old rule (no mount while the geometry is there)
    clock(6000, 6000)
    mount()
    clock(6000, 9000)
    reads.clear()
    cpu = m.call("mnt_if")
    kept = list(reads)
    m.call("img_inval")
    reads.clear()
    cpu2 = m.call("mnt_if")
    check(not carry(cpu) and kept == [] and not carry(cpu2) and reads == FULL,
          f"mnt_if: valid image reads {kept} (want []), after img_inval reads {reads} (want {FULL})")
    m.call("img_inval")
    m.poke(s["DSK_CURDRV"], 1)
    reads.clear()
    cpu = m.call("mnt_if")
    check(not carry(cpu) and reads == [], f"mnt_if on drive B, the last mount good: reads {reads} (want [])")
    m.poke(s["DIR_LAST"], 0xFF)         # the last mount failed: B mounts again
    reads.clear()
    m.call("mnt_if")
    check(reads != [], f"mnt_if on drive B after a failed mount (DIR_LAST $FF): reads {reads} (want a mount)")
    m.poke(s["DSK_CURDRV"], 0)

    print()
    print("ALL PASS -- a mount within 2 s of a valid image reads nothing; anything else loads it whole"
          if not fails else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
