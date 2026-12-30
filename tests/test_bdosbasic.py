# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Host test for D-BDOSBASIC slice 1: bdos_entry (the $F37D BDOS door in the
boot code's environment) answers $09 STROUT, $11 SFIRST and $12 SNEXT, and $1A
SETDTA also writes the work-area DTA cell $F23D.

Measured first: ROBOCOP's boot loader calls $09, $1A, $11, $0F, $27 and runs on the
CF-3300 (evidence/bootpath_robocop_bdos.out); the CF-3300's SETDTA from BASIC
leaves the DTA in $F23D (evidence/bdos_dtacell.out). The bodies are trapped
here -- the dispatch and the cell are what this slice adds; the root walk
(sfirst_body / snext_body) and the '$'-string printer were already in use.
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
ROM = tp("zb_bdosbasic_ut.rom")
SYM = tp("zb_bdosbasic_ut.sym")
RES_PRINT, DOS_DTAPTR, SRCH_FCB = 0xF1C9, 0xF23D, 0xF307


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

    for fn, target in ((0x09, RES_PRINT), (0x11, "sfirst_body"), (0x12, "snext_body")):
        m = Machine(ROM, SYM, rom_base=DISK_BASE)
        seen = []
        for name in (RES_PRINT, "sfirst_body", "snext_body"):
            m.trap(name, lambda mach, name=name: seen.append((name, mach.cpu.de)))
        m.poke(SRCH_FCB, bytes(((0x34, 0x12), (0xDA, 0xC0))[fn == 0x12]))        # the last SFIRST's FCB: SNEXT takes it, not DE
        m.call("bdos_entry", c=fn, de=0xC0DA if fn != 0x12 else 0x5678)
        check(seen == [(target, 0xC0DA)],
              f"BDOS ${fn:02X} -> {seen} (want {target} with DE = $C0DA)")

    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    m.poke(DOS_DTAPTR, b"\0\0")
    m.call("bdos_entry", c=0x1A, de=0xD100)
    cell = m.mem[DOS_DTAPTR] | m.mem[DOS_DTAPTR + 1] << 8
    check(cell == 0xD100, f"BDOS $1A DE=$D100: $F23D ${cell:04X} (want $D100)")

    # --- slice 3a: the table at bdos_more2 ----------------------------------
    for fn, target in ((0x0B, "const_body"), (0x0E, "seldsk_set"), (0x18, "login_body"),
                       (0x19, "curdrv_body"), (0x1B, "getalloc_body"), (0x2A, "gdate_body"),
                       (0x2E, "verify_body"),
                       # D-BDOSABS: a boot loader's absolute sector read / write
                       (0x2F, "rdabs_body"), (0x30, "wrabs_body")):
        m = Machine(ROM, SYM, rom_base=DISK_BASE)
        seen = []
        m.trap(target, lambda mach: seen.append((mach.cpu.e, mach.cpu.hl)))
        m.call("bdos_entry", c=fn, de=0x0005, hl=0x0800)
        check(seen == [(5, 0x0800)],
              f"BDOS ${fn:02X} -> {target} {seen} (want one call, E = 5, the caller's HL "
              "$0800 -- RDABS's sector count is H)")
    # a function with no body: A = 0, B = 0, Z (a hole in the table, and past its end)
    for fn in (0x1C, 0x25, 0x29, 0x31, 0x6F, 0xFF):
        m = Machine(ROM, SYM, rom_base=DISK_BASE)
        cpu = m.call("bdos_entry", c=fn, bc=0x9900 | fn, de=0x1234, hl=0x5678)
        check(cpu.a == 0 and cpu.b == 0 and cpu.f & 0x40 and cpu.de == 0x1234 and cpu.hl == 0x5678,
              f"BDOS ${fn:02X} (no body): A ${cpu.a:02X} B ${cpu.b:02X} F ${cpu.f:02X} DE ${cpu.de:04X} "
              f"HL ${cpu.hl:04X} (want A 0, B 0, Z, DE / HL kept)")
    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    cpu = m.call("bdos_entry", c=0x0C)
    check(cpu.a == 0x22 and cpu.hl == 0x0022 and cpu.b == 0,
          f"BDOS $0C VERSION: A ${cpu.a:02X} HL ${cpu.hl:04X} B ${cpu.b:02X} (want 22 / 0022 / 00)")
    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    cpu = m.call("bdos_entry", c=0x2C, de=0x1234, hl=0x5678, bc=0x9A2C)
    check((cpu.a, cpu.bc, cpu.de, cpu.hl) == (0, 0, 0, 0),
          f"BDOS $2C GTIME: A {cpu.a:02X} BC {cpu.bc:04X} DE {cpu.de:04X} HL {cpu.hl:04X} "
          "(want all 0: no clock)")
    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    out = []

    def conout(mach):
        out.append(mach.cpu.e)
        mach.cpu.a = mach.cpu.e
    m.trap("conout_body", conout)
    cpu = m.call("bdos_entry", c=0x02, de=0x0041)
    check(out == [0x41] and cpu.a == 0x41, f"BDOS $02 CONOUT 'A': {out}, A ${cpu.a:02X} (want "
                                            "[65], A = $41)")
    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    m.poke(0xF247, b"\x01")
    cpu = m.call("bdos_entry", c=0x0D)
    check(cpu.a == 0 and m.mem[0xF247] == 0 and m.mem[m.addr("BASENT_REQ")] != ord("S"),
          f"BDOS $0D DSKRST: A ${cpu.a:02X}, drive {m.mem[0xF247]} (want 0, A:, no DOS mark)")

    # --- slice 3b: DELETE / RENAME -- since D-BDOSFCB stage C (2026-11-10) the $F37D
    # BDOS routes them to the KERNEL's bodies (fdel_body, fren_wild: every match, as the
    # CF-3300); their own behaviour is the MSX-DOS ladder's (DOSL-D5). Here: the route --
    # each is reached with DE = the caller's FCB, and its A comes back.
    for fn, body, a_back in ((0x13, "fdel_body", 0x00), (0x13, "fdel_body", 0xFF),
                             (0x17, "fren_wild", 0x00), (0x17, "fren_wild", 0xFF)):
        m = Machine(ROM, SYM, rom_base=DISK_BASE)
        seen = []

        def reach(mach, a_back=a_back):
            seen.append(mach.cpu.de)
            mach.cpu.a = a_back
        m.trap(body, reach)
        cpu = m.call("bdos_entry", c=fn, de=0xC100)
        check(seen == [0xC100] and cpu.a == a_back,
              f"BDOS ${fn:02X} -> {body}: reached with DE {[hex(d) for d in seen]}, "
              f"A ${cpu.a:02X} (want DE $C100 once, A ${a_back:02X})")

    # ⏱ D-F37DHIGH (2026-11-26): a function with no row answers A = 0 -- the CF-3300's answer to every undefined
    # number measured through $F37D ($1C-$20, $25, $29, $31, $40, $5F, $6F, $7F, $FF; bdosf37d-acceptance). It was
    # $FF ("not answered yet"). $00 (TERMINATE) is pinned at the same 0 but is NOT the reference's behaviour: on the
    # CF-3300 it never returns (D-F37DTERM).
    for fn in (0x00, 0x31):
        m = Machine(ROM, SYM, rom_base=DISK_BASE)
        cpu = m.call("bdos_entry", c=fn, de=0xC0DA)
        check(cpu.a == 0x00, f"BDOS ${fn:02X} (no row): A = ${cpu.a:02X} (want $00, the CF-3300's answer)")

    # --- D-COPYSLOW 2.1: the $F37D door (install_f37d) -- a 5-byte CALLF at $F331, the CF-3300's ----------
    # (evidence/door_probe.py: the CF's door runs whatever page 0 holds at $0030 -- no page-0 test, so the
    # caller's CALLF does the slot work; the old 28 B stub's CALSLT / bridge rows went with it)
    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    m.poke(m.addr("HOOK_SLOT"), b"\x87")
    m.call("install_f37d")
    door = m.addr("F37D_DOOR")
    be = m.addr("bdos_entry")
    want = bytes([0xF7, 0x87, be & 0xFF, be >> 8, 0xC9])
    check(door == 0xF331 and m.peek(door, 5) == want,
          f"$F37D door at ${door:04X} = {m.peek(door, 5).hex(' ')} (want $F331 = {want.hex(' ')})")
    # ... and the page-0 table lays the RST vectors ONLY -- no $0005 entry (D-BOOTP0, 2026-11-27: the CF-3300's
    # page 0 at the boot code's entry has vectors at $000C/$0014/$001C/$0024/$0030/$0038 and zeros elsewhere,
    # evidence/AE_bootp0_page0.out; D-BOOTREGS's $0005 -> BR_BDOS, pinned here until then, came from a misread trace)
    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    tab, rows = m.addr("p0_env_tab"), []
    while True:
        cell = m.peek(tab, 2)
        cell = cell[0] | cell[1] << 8
        if cell == 0:
            break
        tgt = m.peek(tab + 2, 2)
        rows.append((cell, tgt[0] | tgt[1] << 8))
        tab += 4
    p0 = sorted(c for c, _ in rows if c < 0x4000)
    check(p0 == [0x000C, 0x0014, 0x001C, 0x0024, 0x0030, 0x0038],
          f"p0_env_tab lays the six RST vectors and no $0005: {[f'{c:04X}->{t:04X}' for c, t in rows]}")
    # the $F368 table's two MSX-DOS entries go in with them (install_dos_env's segment bodies)
    hi = {c: t for c, t in rows if c >= 0x4000}
    want = {0xF368: m.addr("WA_SEG_ROM"), 0xF36B: m.addr("WA_SEG_RAM")}
    check(hi == want, f"p0_env_tab's $F368 rows: {[f'{c:04X}->{t:04X}' for c, t in sorted(hi.items())]} "
                      f"(want F368->WA_SEG_ROM, F36B->WA_SEG_RAM)")

    print()
    print("ALL PASS — bdos_entry answers STROUT / SFIRST / SNEXT and sets $F23D"
          if not fails else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
