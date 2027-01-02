# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: the interrupt-trap dispatch state machine (basic/traps.asm), no
emulator paging: a flat host Z80 image of zerobas's main ROM.

These are the §9.1 host tests of docs/archive/spec-traps-t1-stop-reslice.md: the tri-state,
auto-STOP, PENDING latch and the GOSUB frame that names the trap's entry. They poke
ct_find / check_traps / trap_return_check by label and assert the RAM result.
End-to-end Ctrl-STOP -> handler -> RETURN -> resume is covered by the openMSX
stop-trap-acceptance differential (§9.2).

Oracle: the documented trap semantics (arc spec §3): only state==ON fires; firing
auto-suspends to SERVICING; OFF clears PENDING; the RETURN of
a frame that names the entry re-enables the trap to ON.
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
    for a in range(z, z + m.addr("ZTRAP_NENT") * ENTSZ):   # as trap_init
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
    # TRAPPEND counts the events that wait for a trap that is ON (probes/basic/answers/trap_count.out).
    for label, old, new, before, want in (
        ("ON, an event kept across STOP", 3 | ZTS_PENDING, ZTS_ON, 1, 2), ("ON, no event", ZTS_STOP, ZTS_ON, 1, 1), ("ON again", ZTS_ON | ZTS_PENDING, ZTS_ON, 1, 1),
        ("STOP, an event waits", ZTS_ON | ZTS_PENDING, ZTS_STOP, 2, 1), ("STOP again", 3 | ZTS_PENDING, ZTS_STOP, 1, 1), ("OFF, an event waits", ZTS_ON | ZTS_PENDING, ZTS_OFF, 2, 1),
        ("OFF, the count is 0", ZTS_ON | ZTS_PENDING, ZTS_OFF, 0, 0), ("OFF after STOP", 3 | ZTS_PENDING, ZTS_OFF, 1, 1),
    ):
        reset_traps(m)
        m.poke(e, bytes([old]))
        m.poke(m.addr("TRAPPEND"), bytes([before]))
        m.call("set_state", hl=e, a=new)
        fails = check(fails, f"set_state {label}: TRAPPEND", m.peek(m.addr("TRAPPEND"))[0], want)
    return fails


# The harness's stack is the control stack: SAVSTK is the newest frame, here the end of the stack. The addresses are
# arbitrary; what matters is STREND < SAVSTK with room between.
POOL_TOP, POOL_FLOOR = 0xF380, 0x9000


def seed_pool(m, top=POOL_TOP):
    """No frame, and the collision floor well below."""
    m.poke_w(m.addr("STKTOP"), top)
    m.poke_w(m.addr("SAVSTK"), top)
    m.poke_w(m.addr("STREND"), POOL_FLOOR)


def t_check_traps_fire(fails):
    m = Machine(RES_ROM, RES_SYM, rom_base=MAIN_BASE)
    reset_traps(m)
    e = stop_entry(m)
    HANDLER = 0x5AA5          # arbitrary "line link" -- check_traps only stores it
    STMT = 0x9C40            # the resume statement pointer passed in HL
    set_entry(m, ZTI_STOP, ZTS_ON, handler=HANDLER, pending=True)
    m.poke(m.addr("TRAPPEND"), b"\x01")
    seed_pool(m)
    m.poke_w(m.addr("CURLIN"), 20)                 # the current line, saved into the frame
    # A trap that fires does not return: the stack starts anew under its frame. go_first ends the call here.
    gone = []

    def at_go_first(mm):
        gone.append((mm.cpu.hl, mm.cpu.sp))
        mm.cpu.push(m.sym["repl"])

    m.trap("go_first", at_go_first)
    m.call("check_traps", hl=STMT)
    size = m.addr("GOSUB_FRAME")
    fails = check(fails, "check_traps went to the handler's line, the stack under the frame", gone, [(HANDLER, POOL_TOP - size)])
    fails = check(fails, "SAVSTK is the frame", m.peek(m.addr("SAVSTK"), 2), (POOL_TOP - size).to_bytes(2, "little"))
    fails = check(fails, "STOP now SERVICING, the event taken", m.peek(e)[0], ZTS_SERVICING)
    fails = check(fails, "one event fewer waits", m.peek(m.addr("TRAPPEND"))[0], 0)
    want = bytes([m.addr("GOSUB_TOKEN")]) + b"".join(w.to_bytes(2, "little") for w in (e, 20, STMT))
    fails = check(fails, "the frame: token, the entry, CURLIN, STMT", m.peek(POOL_TOP - size, size), want)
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
        fails = check(fails, f"check_traps NO fire ({label}) TRAPPEND stays", m.peek(m.addr("TRAPPEND"))[0], 1)
    return fails


def t_trap_return_check(fails):
    """RETURN hands it the entry the GOSUB frame names. 03 (the handler ran, or its STOP) goes back to ON; what the
    handler's own OFF or ON left stands."""
    m = Machine(RES_ROM, RES_SYM, rom_base=MAIN_BASE)
    e = stop_entry(m)
    for label, state, want, pend in (
        ("SERVICING", ZTS_SERVICING, ZTS_ON, 0),
        ("SERVICING, an event since", ZTS_SERVICING | ZTS_PENDING, ZTS_ON | ZTS_PENDING, 1),
        ("the handler's OFF", ZTS_OFF, ZTS_OFF, 0),
        ("the handler's ON", ZTS_ON, ZTS_ON, 0),
    ):
        reset_traps(m)
        m.poke(e, bytes([state]))
        m.call("trap_return_check", hl=e)
        fails = check(fails, f"return, {label}: the entry", m.peek(e)[0], want)
        fails = check(fails, f"return, {label}: TRAPPEND", int(m.peek(m.addr("TRAPPEND"))[0] != 0), pend)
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

