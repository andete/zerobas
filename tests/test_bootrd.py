# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: the DOS-boot bridge's sector-0 read (boot_rd) and the step-7 handoff (dos_handoff_keep), no emulator.

boot_rd reads drive A's logical sector 0 into $C000 through DSKIO and classifies its first byte: $EB or $E9 is a
boot sector (Z, NC), anything else is not (NZ, NC), a failed read is CF. What was kept of the disk used before (its FAT, a
directory sector, a data sector) no longer counts afterwards, as the disk may be another one. DSKIO is trapped: the trap
checks the request (read, drive A, one sector, sector 0, to $C000) and serves a sector, or fails.

dos_handoff_keep enters the boot sector's $C01E with CY set, DE = $F368 and HL = $F323 (the CF-3300's entry
registers), the MSX-DOS defaults in place ($F23B = 0, $F237 = 0; $F30D is VERIFY's) and BASENT_REQ
marked DOS_TRY. $C01E is trapped and records what it saw, then returns as a data disk's `RET NC`/`RET` stub does;
$F338 and $F30D must be as they were afterwards, and boot_back clears BASENT_REQ. The stack at both entries is checked too.

The whole boot (A> on screen) is the dossession suite's (probes/disk/disk_probe_dossession.py); this is the fast
layer under it.
"""

import os
import subprocess
import sys

from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import Machine, carry, zero  # noqa: E402

DISK_BASE = 0x4000
ROM = tp("zerobas_bootrd_ut.rom")
SYM = tp("zerobas_bootrd_ut.sym")
BOOT_LOAD, BOOT_ENTRY = 0xC000, 0xC01E


def build():
    subprocess.run(["pasmo", "-I", os.path.join(ROOT, "disk"), "--bin", os.path.join(ROOT, "disk", "disk.asm"),
                    ROM, SYM], check=True, capture_output=True)


def boot_rd(sector, fail=False):
    """Run boot_rd with DSKIO serving `sector` (or failing); (cpu, the request DSKIO saw, memory at $C000)."""
    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    seen = {}

    def dskio(mm):
        c = mm.cpu
        seen.update(a=c.a, b=c.b, de=c.de, hl=c.hl, cy=c.f & 1)
        if fail:
            c.a, c.f = 2, c.f | 1                       # "not ready", CF
            return
        mm.poke(c.hl, bytes(sector))
        c.f &= ~1

    m.trap("dskio", dskio)
    m.poke(m.addr("FAT_IMG"), 0xF9)                     # A:'s FAT kept and valid, a directory and a data sector held
    for cell, value in (("IMG_ST", 1), ("DIR_TAG", 7), ("DBUF_TAG", 9)):
        m.poke(m.addr(cell), value)
    m.poke(m.addr("DBUF_TAG") + 1, 0)
    cpu = m.call("boot_rd", bc=0x5555, de=0x5555, hl=0x5555, a=0x55)
    seen["kept"] = (m.mem[m.addr("IMG_ST")] & 1, m.mem[m.addr("DIR_TAG")] != 0xFF, not m.mem[m.addr("DBUF_TAG") + 1] & 0x80)
    return cpu, seen, bytes(m.mem[BOOT_LOAD:BOOT_LOAD + 512])


def run():
    build()
    fails = 0

    def check(ok, what):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {what}")

    want_req = dict(a=0, b=1, de=0, hl=BOOT_LOAD, cy=0)
    for first, is_boot in ((0xEB, True), (0xE9, True), (0x00, False), (0xF9, False), (0xC9, False)):
        sec = bytes([first]) + bytes(range(1, 256)) + bytes(256)
        cpu, seen, mem = boot_rd(sec)
        kept = seen.pop("kept")
        check(not any(kept), f"boot_rd ${first:02X}: the last disk's FAT, directory and data are forgotten ({kept})")
        check(seen == want_req, f"boot_rd ${first:02X}: DSKIO asked for read, drive A, 1 sector, sector 0, to $C000 "
                                f"({seen})")
        check(mem == sec, f"boot_rd ${first:02X}: the sector is at $C000")
        if is_boot:
            check(zero(cpu) and not carry(cpu),
                  f"boot_rd ${first:02X}: a boot sector -> Z, NC (F=${cpu.f:02X})")
        else:
            check(not zero(cpu) and not carry(cpu),
                  f"boot_rd ${first:02X}: not a boot sector -> NZ, NC (F=${cpu.f:02X})")
    cpu, seen, _ = boot_rd(b"", fail=True)
    check(carry(cpu), f"boot_rd: a failed read -> CF (F=${cpu.f:02X})")

    # the handoff, on a host whose cells hold values of its own
    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    host = {0xF338: 0xFF, 0xF23B: 0xFF, 0xF30D: 0x02}
    for a, v in host.items():
        m.poke(a, v)
    m.poke(0xF237, 0x11)
    breq = m.addr("BASENT_REQ")
    m.poke_w(breq, 0x1234)
    saw = {}

    def entry(mm):
        c = mm.cpu
        saw.update(cy=c.f & 1, de=c.de, hl=c.hl, f338=mm.mem[0xF338], f23b=mm.mem[0xF23B], f237=mm.mem[0xF237],
                   f30d=mm.mem[0xF30D], breq=mm.mem[breq] | mm.mem[breq + 1] << 8)

    m.trap(BOOT_ENTRY, entry)
    m.call("dos_handoff_keep")
    check(bool(saw), "dos_handoff_keep calls the boot sector's $C01E")
    check(saw.get("cy") == 1, f"$C01E is entered with CY set (step 7: load the system) ({saw.get('cy')})")
    check(saw.get("de") == 0xF368 and saw.get("hl") == 0xF323,
          f"$C01E is entered with DE = $F368, HL = $F323 (DE=${saw.get('de', 0):04X} HL=${saw.get('hl', 0):04X})")
    check((saw.get("f338"), saw.get("f23b"), saw.get("f237"), saw.get("f30d")) == (0xFF, 0, 0, 2),
          f"$C01E sees the clock flag $F338 as INIT left it and the MSX-DOS defaults $F23B 0, $F237 0, and VERIFY $F30D alone ({saw})")
    check(saw.get("breq") == m.addr("DOS_TRY"), f"$C01E sees BASENT_REQ = DOS_TRY (${saw.get('breq', 0):04X})")
    kept = {a: m.mem[a] for a in (0xF338, 0xF30D)}
    check(kept == {0xF338: 0xFF, 0xF30D: 0x02}, f"a returning boot sector leaves $F338 and VERIFY's $F30D as they were ({kept})")
    m.call("boot_back")
    got = m.mem[breq] | m.mem[breq + 1] << 8
    check(got == 0, f"... and boot_back clears BASENT_REQ (${got:04X})")

    # the stack a boot sector is entered on: the references' $C1FC at step 5, $C1FE at step 7, the caller's again afterwards
    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    sps = []
    m.trap(BOOT_ENTRY, lambda mm: sps.append((mm.cpu.f & 1, mm.cpu.a, mm.cpu.sp)))
    for name in (0x0056, "boot_back"):              # FILVRM: the screen cleared
        m.trap(name, lambda mm: None)
    m.trap("dos_go", lambda mm: sps.append(("dos_go", mm.cpu.sp)))
    m.trap("bd_step7", lambda mm: None)
    m.call("boot_sig_ok")
    check(sps == [(0, 0, 0xC1FC), ("dos_go", 0xC1FE)], f"step 5 enters with A = 0, Cy = 0, SP = $C1FC; step 7's stack is $C1FE ({sps})")

    print()
    print("ALL PASS -- boot_rd reads sector 0 to $C000 and classifies it; the handoff enters $C01E as the CF-3300 "
          "does, on the references' stack" if not fails else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
