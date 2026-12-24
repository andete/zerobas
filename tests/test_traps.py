# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: the interrupt-trap dispatch state machine (basic/traps.asm), no
emulator paging: a flat host Z80 image of zerobas's main ROM.

These are the §9.1 host tests of docs/spec-traps-t1-stop-reslice.md: the tri-state,
auto-STOP, PENDING latch and GSP-match service-stack logic. They poke
ct_find / check_traps / trap_return_check by label and assert the RAM result.
End-to-end Ctrl-STOP -> handler -> RETURN -> resume is covered by the openMSX
stop-trap-acceptance differential (§9.2).

Oracle: the documented trap semantics (arc spec §3): only state==ON fires; firing
auto-suspends to SERVICING; OFF clears PENDING; a RETURN whose
GSP matches the service record re-enables the trap to ON.
"""

import os
from _tmp import tp
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import MAIN_BASE, Machine, assemble_main, carry  # noqa: E402

RES_ROM = tp("zb_traps_reloc.rom")
RES_SYM = tp("zb_traps_reloc.sym")

# trap state-byte encoding (basic/sysvars.inc)
ZTS_OFF, ZTS_ON, ZTS_STOP, ZTS_SERVICING = 0, 1, 2, 3
ZTS_PENDING = 0x04        # bit 2, the reference's TRPTBL event bit
ZTI_STOP = 10             # the reference's TRPTBL order: KEY 0-9, STOP 10,
ZTI_STRIG0 = 12           # SPRITE 11, STRIG n -> entry 12 + n, INTERVAL 17
ENTSZ = 3


def build():
    assemble_main(RES_ROM, RES_SYM)


def check(fails, label, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {label}: got {got}" + ("" if ok else f"  want {want}"))
    return fails + (not ok)


def stop_entry(m):
    return m.addr("ZTRAP") + ZTI_STOP * ENTSZ


def reset_traps(m):
    """Clear the whole ZTRAP window and bookkeeping, as trap_init does."""
    z = m.addr("ZTRAP")
    for a in range(z, m.addr("TRAPSVC") + 1):           # ZTRAP..TRAPSVC, as trap_init
        m.poke(a, b"\x00")
    for a in range(m.addr("FNKFLG"), m.addr("TRAPPEND") + 1):   # FNKFLG..ONGSBF (= TRAPPEND)
        m.poke(a, b"\x00")


def set_entry(m, idx, state, handler=0, pending=False):
    a = m.addr("ZTRAP") + idx * ENTSZ
    sb = state | (ZTS_PENDING if pending else 0)
    m.poke(a, bytes([sb]))
    m.poke_w(a + 1, handler)


# ---------------------------------------------------------------------------

def t_set_state(fails):
    """The statements' states in the reference's bits (evidence/AE_trapref2.out):
    OFF -> 00 (the event forgotten); ON -> 01 with the event kept; STOP adds bit 1 and
    keeps bit 0 and the event, so STOP after ON is 03."""
    m = Machine(RES_ROM, RES_SYM, rom_base=MAIN_BASE)
    e = stop_entry(m)
    cases = (
        ("OFF->ON keeps the event", ZTS_OFF | ZTS_PENDING, ZTS_ON, ZTS_ON | ZTS_PENDING),
        ("ON->STOP is 03, the event kept", ZTS_ON | ZTS_PENDING, ZTS_STOP, 3 | ZTS_PENDING),
        ("OFF->STOP is 02", ZTS_OFF, ZTS_STOP, ZTS_STOP),
        ("ON->OFF forgets the event", ZTS_ON | ZTS_PENDING, ZTS_OFF, ZTS_OFF),
        ("STOP(03)->ON drops bit 1", 3 | ZTS_PENDING, ZTS_ON, ZTS_ON | ZTS_PENDING),
        ("ON->ON", ZTS_ON, ZTS_ON, ZTS_ON),
    )
    for label, old, new, want in cases:
        reset_traps(m)
        m.poke(e, bytes([old]))
        m.call("set_state", hl=e, a=new)
        fails = check(fails, f"set_state {label}", m.peek(e)[0], want)
    # ON with an event kept wakes the dispatcher one statement on (trap_pend_late: 2)
    reset_traps(m)
    m.poke(e, bytes([3 | ZTS_PENDING]))
    m.call("set_state", hl=e, a=ZTS_ON)
    fails = check(fails, "set_state ON with an event: TRAPPEND 2", m.peek(m.addr("TRAPPEND"))[0], 2)
    reset_traps(m)
    m.poke(e, bytes([ZTS_STOP]))
    m.call("set_state", hl=e, a=ZTS_ON)
    fails = check(fails, "set_state ON with no event: TRAPPEND 0", m.peek(m.addr("TRAPPEND"))[0], 0)
    return fails


# The control frames live in one descending pool whose top the sub-ROM tenant
# derives; there is no sub ROM here, so the harness seeds it. The addresses are
# arbitrary; what matters is STREND < STKTOP with room between.
POOL_TOP, POOL_FLOOR = 0xD000, 0x9000


def seed_pool(m, top=POOL_TOP):
    """An empty pool: every pointer at the top, the collision floor well below."""
    for cell in ("STKTOP", "CSP", "GSP", "FSP", "TSP"):
        m.poke_w(m.addr(cell), top)
    m.poke_w(m.addr("STREND"), POOL_FLOOR)


def seed_record(m, idx, rec=0x7B00, prev=POOL_TOP):
    """One live service record at `rec`, with its GOSUB frame directly above it.
    The record carries no gsp: `TSP + TRAP_FRAME == GSP` is what says "this RETURN
    is the trap's". Returns the GSP value that matches it."""
    m.poke_w(m.addr("TSP"), rec)
    m.poke_w(rec, prev)                       # prevTSP, the record chain
    m.poke(rec + 2, bytes([idx]))
    gsp = rec + m.addr("TRAP_FRAME")
    m.poke_w(m.addr("GSP"), gsp)
    return gsp


def t_check_traps_fire(fails):
    m = Machine(RES_ROM, RES_SYM, rom_base=MAIN_BASE)
    reset_traps(m)
    e = stop_entry(m)
    HANDLER = 0x5AA5          # arbitrary "line link" -- check_traps only stores it
    STMT = 0x9C40            # the resume statement pointer passed in HL
    set_entry(m, ZTI_STOP, ZTS_ON, handler=HANDLER, pending=True)
    m.poke(m.addr("TRAPPEND"), b"\x01")
    m.poke(m.addr("TRAPSVC"), b"\x00")
    # The frames come out of one descending pool; the harness stands in for the
    # sub-ROM tenant that would size it (see the pool note above).
    # GSP and FSP are seeded apart on purpose: GSP is the innermost GOSUB frame,
    # FSP is the FOR run's floor, and seeding both to STKTOP would let a fix that
    # confused them pass. FSP is parked one FOR frame below the top, so the value
    # the frame records cannot come by accident from a zeroed cell.
    POOL_TOP, POOL_FLOOR = 0xD000, 0x9000
    for cell in ("STKTOP", "CSP", "GSP", "TSP"):
        m.poke_w(m.addr(cell), POOL_TOP)
    m.poke_w(m.addr("STREND"), POOL_FLOOR)
    m.poke_w(m.addr("CURLIN"), 20)                 # the current line, saved into the frame
    seeded_fsp = POOL_TOP - m.addr("FOR_FRAME")
    m.poke_w(m.addr("FSP"), seeded_fsp)

    # A trap that fires does not return: the stack starts anew under the frames, with the run
    # loop's return, found through SAVSTK, as its one word. Here that is call()'s own return.
    m.poke_w(m.addr("SAVSTK"), 0xF380 - 2)
    gone = []
    m.trap("go_line", lambda mm: gone.append((mm.cpu.hl, mm.cpu.sp)))
    m.call("check_traps", hl=STMT)
    fails = check(fails, "check_traps went to the handler's line", [g[0] for g in gone], [HANDLER])
    fails = check(fails, "the stack is the loop's return, under both frames", gone[0][1],
                  POOL_TOP - m.addr("GOSUB_FRAME") - m.addr("TRAP_FRAME") - 2)
    fails = check(fails, "SAVSTK names it", m.peek(m.addr("SAVSTK"), 2), gone[0][1].to_bytes(2, "little"))
    fails = check(fails, "STOP now SERVICING", m.peek(e)[0] & 3, ZTS_SERVICING)
    fails = check(fails, "STOP PENDING cleared", m.peek(e)[0] & ZTS_PENDING, 0)
    fails = check(fails, "TRAPSVC bumped to 1", m.peek(m.addr("TRAPSVC"))[0], 1)
    # GSP advanced by one frame; the record's gsp == that new GSP.
    # Frame widths are read from the symbols, not restated: a test that restates a
    # constant rots into agreement with whatever it was last edited to match.
    gframe = m.addr("GOSUB_FRAME")
    tframe = m.addr("TRAP_FRAME")
    new_gsp = m.peek(m.addr("GSP"), 2)
    new_gsp = new_gsp[0] | (new_gsp[1] << 8)
    # The pool descends, so a push lowers the pointer by exactly one frame.
    fails = check(fails, "GSP descended by one GOSUB_FRAME", POOL_TOP - new_gsp, gframe)
    # The service record sits immediately below its own GOSUB frame, so no gsp key
    # is stored: the pointer identity is the match. Assert that geometry.
    tsp = m.peek(m.addr("TSP"), 2)
    tsp = tsp[0] | (tsp[1] << 8)
    fails = check(fails, "service record sits under its frame", tsp + tframe, new_gsp)
    rec = m.peek(tsp, tframe)
    fails = check(fails, "service record prevTSP", rec[0] | (rec[1] << 8), POOL_TOP)
    fails = check(fails, "service record idx", rec[2], ZTI_STOP)
    # FSP moves to the record, not to the frame: the FOR run is [CSP,FSP), so
    # leaving FSP at the frame base would put the record inside the run and the
    # next NEXT would read it as a FOR frame.
    new_fsp = m.peek(m.addr("FSP"), 2)
    fails = check(fails, "FSP excludes the service record",
                  new_fsp[0] | (new_fsp[1] << 8), tsp)
    # the pushed GOSUB frame carries resume == STMT (bytes 2-3 of the frame)
    frame = m.peek(new_gsp, gframe)
    fails = check(fails, "frame line = CURLIN", frame[0] | (frame[1] << 8), 20)
    fails = check(fails, "frame resume ptr = STMT", frame[2] | (frame[3] << 8), STMT)
    # Bytes 4-5 carry the FOR run's floor at push time, so the handler's RETURN
    # discards whatever FOR frames it opened. Byte 6 is gdelta: the previous GOSUB
    # frame is prevFSP + gdelta. This test seeds GSP and FSP 25 B apart (a real run
    # never reaches that; there the gap is 0 or one 3-B trap record), which still
    # fits the byte, so the chain must come back exactly: POOL_TOP.
    fails = check(fails, "frame records prevFSP", frame[4] | (frame[5] << 8), seeded_fsp)
    fails = check(fails, "frame records gdelta", frame[6], POOL_TOP - seeded_fsp)
    fails = check(fails, "prevFSP + gdelta = prevGSP",
                  (frame[4] | (frame[5] << 8)) + frame[6], POOL_TOP)
    return fails


def t_check_traps_nofire(fails):
    m = Machine(RES_ROM, RES_SYM, rom_base=MAIN_BASE)
    HANDLER = 0x5AA5
    for label, state, handler, pending in [
        ("OFF",        ZTS_OFF,       HANDLER, True),
        ("suspended",  ZTS_STOP,      HANDLER, True),
        ("no PENDING", ZTS_ON,        HANDLER, False),
        ("no handler", ZTS_ON,        0,       True),
    ]:
        reset_traps(m)
        set_entry(m, ZTI_STOP, state, handler=handler, pending=pending)
        m.poke(m.addr("TRAPPEND"), b"\x01")
        seed_pool(m)
        e = stop_entry(m)
        before = m.peek(e)[0]
        r = m.call("check_traps", hl=0x9C40)
        fails = check(fails, f"check_traps NO fire ({label}) CF=0", carry(r), False)
        fails = check(fails, f"check_traps NO fire ({label}) entry unchanged", m.peek(e)[0], before)
        fails = check(fails, f"check_traps NO fire ({label}) TRAPPEND cleared", m.peek(m.addr("TRAPPEND"))[0], 0)
    return fails


def t_trap_return_check(fails):
    m = Machine(RES_ROM, RES_SYM, rom_base=MAIN_BASE)
    e = stop_entry(m)

    reset_traps(m)
    m.poke(e, bytes([ZTS_SERVICING]))
    m.poke(m.addr("TRAPSVC"), b"\x01")
    seed_pool(m)
    GSPV = seed_record(m, ZTI_STOP)             # this RETURN's GSP == the record
    m.call("trap_return_check")
    fails = check(fails, "return match: SERVICING->ON", m.peek(e)[0] & 3, ZTS_ON)
    fails = check(fails, "return match: TRAPSVC popped", m.peek(m.addr("TRAPSVC"))[0], 0)

    # gsp MISMATCH: a normal/nested RETURN -> nothing changes
    reset_traps(m)
    m.poke(e, bytes([ZTS_SERVICING]))
    m.poke(m.addr("TRAPSVC"), b"\x01")
    seed_record(m, ZTI_STOP)
    # A nested GOSUB inside the handler: the pool descends, so a further frame puts
    # GSP one GOSUB_FRAME below the record's own: no match, nothing moves. Any
    # non-equal value would pass, so the width is not load-bearing; the sign is
    # what makes it a nested GOSUB.
    m.poke_w(m.addr("GSP"), GSPV - m.addr("GOSUB_FRAME"))
    m.call("trap_return_check")
    fails = check(fails, "return mismatch: state untouched", m.peek(e)[0] & 3, ZTS_SERVICING)
    fails = check(fails, "return mismatch: TRAPSVC untouched", m.peek(m.addr("TRAPSVC"))[0], 1)

    # handler changed the state (SERVICING overwritten by STOP OFF/ON): leave it,
    # but still pop the record on a gsp match
    reset_traps(m)
    m.poke(e, bytes([ZTS_OFF]))               # handler did STOP OFF
    m.poke(m.addr("TRAPSVC"), b"\x01")
    seed_record(m, ZTI_STOP)
    m.call("trap_return_check")
    fails = check(fails, "return match, handler-OFF: stays OFF", m.peek(e)[0] & 3, ZTS_OFF)
    fails = check(fails, "return match, handler-OFF: record popped", m.peek(m.addr("TRAPSVC"))[0], 0)
    return fails


def main():
    build()
    fails = 0
    fails = t_set_state(fails)
    fails = t_check_traps_fire(fails)
    fails = t_check_traps_nofire(fails)
    fails = t_trap_return_check(fails)
    print()
    print("ALL PASS" if fails == 0 else f"{fails} FAILURE(S)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())

