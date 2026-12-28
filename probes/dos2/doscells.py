#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""doscells.py -- what an MSX-DOS 1 disk ROM keeps in the data cells of its fixed area ($F195-$F37F), by value.

    python3 probes/dos2/doscells.py [--all] MACHINE[,ARG...] ...      several machines run at the same time (three at most)
    python3 probes/dos2/doscells.py --writes MACHINE[,ARG...] ...     only WHICH addresses of $F1C9-$F37F each call writes

Our own program is started from our own disk (dos2entries.py's) and makes disk calls with numbers that are easy to recognise: file size, clusters,
sectors, transfer address, record size. After each call, and at each DSKIO ($4010) inside it, the data cells are read. Printed: the cells that
changed, as words where a word holds one of those numbers.
Then the driver: which addresses above $E000 a DSKIO of ours writes (no values), and whether $F1C0 decides what DSKCHG ($4013) answers.
--writes notes, from our program's call to its return, only which addresses are written: no order, no count, no value, no register, no program counter.
CLEAN-ROOM: only data cells are read. Left out: $F1C9-$F236, $F24E-$F2B7, $F327-$F335 and $F368-$F37F, which hold code, and $F30F-$F312.
"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dos2entries as e  # noqa: E402
import probe_tmp  # noqa: E402,F401

SPANS = ((0xF195, 0xF1C8), (0xF237, 0xF24D), (0xF2B8, 0xF30E), (0xF313, 0xF326), (0xF336, 0xF348))
CELLS = [a for lo, hi in SPANS for a in range(lo, hi + 1)]
FCB, FCB2, DTA, DTB, CODE = 0x8150, 0x81A0, 0x9876, 0xA9BC, 0x1000
SIZE = 0x1A2B5
WAIT = bytes.fromhex("FB7610FDC9")          # EI, HALT, DJNZ, RET: B interrupts
STEPS = []


def call(name, fn, de=0, hl=0, a=0, bc=None, cy=0):
    STEPS.append((name, fn, de, hl, a, bc, cy, b""))


def put(b, to):
    STEPS.append(("", None, to, 0, 0, 0, 0, b))


call("set DTA 9876", 0x1A, DTA)
put(e.fcb("DATA    TXT"), FCB)
call("open DATA.TXT", 0x0F, FCB)
call("read sequentially, record 0", 0x14, FCB)
call("read sequentially, record 1", 0x14, FCB)
put(b"\x55\x01\0\0", FCB + 33)
call("read randomly, record 0155", 0x21, FCB)
put(b"\x37\0", FCB + 14)
put(b"\x93\0\0\0", FCB + 33)
call("set DTA A9BC", 0x1A, DTB)
call("read a block, 0021 of 0037 from 0093", 0x27, FCB, 0x21)
call("close", 0x10, FCB)
put(e.fcb("NEW     TXT"), FCB)
call("make NEW.TXT", 0x16, FCB)
call("write sequentially, record 0", 0x15, FCB)
put(b"\x4D\0", FCB + 14)
put(b"\x29\0\0\0", FCB + 33)
call("write a block, 0025 of 004D from 0029", 0x26, FCB, 0x25)
call("close", 0x10, FCB)
put(e.fcb("F1??????TXT"), FCB2)
call("search first F1??????.TXT", 0x11, FCB2)
call("search next", 0x12, FCB2)
put(b"\1", 0xF30B)
call("search next, $F30B = 1 by us", 0x12, FCB2)
put(b"\1", 0xF2B8)
call("search next, $F2B8 = 1 by us", 0x12, FCB2)
call("allocation", 0x1B, 0)
call("verify, E = 5A", 0x2E, 0x5A)
call("write sector 0555 with verify", 0x30, 0x555, 0x0100)
call("verify off", 0x2E, 0)
call("read sectors 0321, 2 of them", 0x2F, 0x321, 0x0200)
call("reset the disks", 0x0D)
put(WAIT, CODE)
for wait in (30, 80):
    for poke in (None, 0 if wait == 30 else 20):
        call("DSKIO: read 3 sectors from 0321 to 8800", 0x4010, 0x321, 0x8800, 0, 0x3F9)
        call(f"wait {wait}", CODE, bc=wait << 8)
        if poke is not None:
            put(bytes([poke]), 0xF1C0)
        call(f"DSKCHG {wait} interrupts later" + ("" if poke is None else f", $F1C0 = {poke} by us"), 0x4013, 0, "DPB", 0, 0x00F9)

TCL = r"""
set save_settings_on_exit false; set throttle off
set ::o [open {%(out)s} w]; set ::in 0; set ::w [dict create]
proc rd16 {a} { expr {[debug read memory $a] + 256 * [debug read memory [expr {$a + 1}]]} }
proc nr {} { expr {([rd16 0x%(step)s] - 0x%(table)s) / 14} }
proc mem {} { set s ""; foreach {a n} {%(spans)s} { binary scan [debug read_block memory $a $n] H* h; append s $h }; return $s }
proc regs {} { set s ""; foreach r {AF BC DE HL} { append s [format "%%s=%%04X " $r [reg $r]] }; return $s }
proc in0 {} { expr {[string index [get_selected_slot 0] 0] ne "0" && [rd16 0x100] == 0x0031 && [debug read memory 0x102] == 0xBF} }
debug set_bp 0x%(where)s {[in0]} { puts $::o "B [nr] [mem]"; if {[rd16 [rd16 0x%(step)s]] == 0x4010} { set ::in 1; set ::w [dict create] } }
debug set_bp 0x4010 {[in0]} { puts $::o "D [nr] [mem] [regs]" }
debug set_watchpoint write_mem {0xE000 0xFFFE} {$::in} { dict set ::w $::wp_last_address 1 }
debug set_bp 0x%(got)s {[in0]} { if {$::in} { set ::in 0; puts $::o "W [nr] [lsort -integer [dict keys $::w]]" }; puts $::o "A [nr] [mem] [regs]" }
proc bye {} { puts $::o "END"; close $::o; exit }
debug set_bp 0x%(done)s {[in0]} { bye }
after time 60 bye
"""

# The numbers read here are our own program's: the step it is at. Everything else is a write's address.
TCL_WRITES = r"""
set save_settings_on_exit false; set throttle off
set ::o [open {%(out)s} w]; set ::in 0; set ::w [dict create]
proc rd16 {a} { expr {[debug read memory $a] + 256 * [debug read memory [expr {$a + 1}]]} }
proc nr {} { expr {([rd16 0x%(step)s] - 0x%(table)s) / 14} }
proc in0 {} { expr {[string index [get_selected_slot 0] 0] ne "0" && [rd16 0x100] == 0x0031 && [debug read memory 0x102] == 0xBF} }
debug set_bp 0x%(where)s {[in0]} { set ::in 1; set ::w [dict create] }
debug set_watchpoint write_mem {0xF1C9 0xF37F} {$::in} { dict set ::w $::wp_last_address 1 }
debug set_bp 0x%(got)s {[in0]} { set ::in 0; puts $::o "V [nr] [lsort -integer [dict keys $::w]]" }
proc bye {} { puts $::o "END"; close $::o; exit }
debug set_bp 0x%(done)s {[in0]} { bye }
after time 60 bye
"""


def run(args, tcl=TCL):
    dpb = 0xF195 if "CF-3300" in args[1] or "zerobas" in args[1] else 0xF196
    with tempfile.TemporaryDirectory(prefix="doscells_") as td:
        p = lambda n: os.path.join(td, n)  # noqa: E731
        subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", os.path.join(HERE, "dos2entries.asm"), p("bin"), p("sym")], check=True, stderr=subprocess.DEVNULL)
        sym = {x.split()[0]: x.split()[2].rstrip("H") for x in open(p("sym"))}
        w = lambda *v: b"".join((x & 0xFFFF).to_bytes(2, "little") for x in v)  # noqa: E731
        table, data = bytearray(), bytearray()
        for name, fn, de, hl, a, bc, cy, b in STEPS:
            if fn is None:
                table += w(0, 0, len(b), de, 0x1800 + len(data), 0, 0)
                data += b
            else:
                table += w(fn if fn > 255 else 0xF37D, a << 8 | cy, 0x5A00 + fn if bc is None else bc, de, dpb if hl == "DPB" else hl, 0x1111, 0x2222)
        table += w(1, 0, 0, 0, 0, 0, 0)
        assert len(table) < 0x0E00
        img = e.disk((open(p("bin"), "rb").read() + table).ljust(0x1700, b"\0") + data)
        for i in range(20):
            e.d.fat12_add(img, f"F{i}", "TXT", bytes([i]) * 1500)
        e.d.fat12_add(img, "DATA", "TXT", bytes(i // 128 & 255 for i in range(SIZE)))
        open(p("d.dsk"), "wb").write(img)
        open(p("t.tcl"), "w").write(tcl % dict(sym, out=p("o"), spans=" ".join(f"{lo} {hi - lo + 1}" for lo, hi in SPANS)))
        r = subprocess.run(e.d.omsx_preflight.guarded([e.d.omsx_preflight.find_omsx(), *args, "-diska", p("d.dsk"), "-command", "set renderer none; set sound_driver null",
                                                     "-script", p("t.tcl")]), capture_output=True, timeout=110)
        return open(p("o")).read().splitlines() if os.path.exists(p("o")) else [r.stderr.decode()]


def spans(a):
    out = []
    for x in sorted(a):
        if out and out[-1][1] == x - 1:
            out[-1][1] = x
        else:
            out.append([x, x])
    return " ".join(f"{lo:04X}" + (f"-{hi:04X}" if hi > lo else "") for lo, hi in out)


def report(args, every):
    got, old, out = run(args), None, [f"== {' '.join(args)}"]
    if got[-1:] != ["END"]:
        out.append(f"NO COMPLETE RUN: {got[-1:]}")
    first = True
    for x in got:
        k, _, rest = x.partition(" ")
        if k not in "ABDW" or not rest:
            continue
        n, _, rest = rest.partition(" ")
        name = STEPS[int(n)][0]
        if k == "W":
            out.append(f"   {name}: writes to " + spans(map(int, rest.split())))
            continue
        hexs, _, regs = rest.partition(" ")
        m = dict(zip(CELLS, bytes.fromhex(hexs)))
        if first:
            out.append("   at the start: " + " / ".join(f"{lo:04X}: " + " ".join(f"{m[a]:02X}" for a in range(lo, hi + 1)) for lo, hi in SPANS))
            first = False
        if k == "B":
            old = m
            continue
        if k == "D" and not every:
            continue
        ch = [f"{a:04X}={m[a]:02X}" for a in CELLS if old and m[a] != old[a]]
        out.append(f"   {'  DSKIO in it' if k == 'D' else name}: {regs}| {' '.join(ch) or 'nothing changed'}")
        old = m
    return out


def writes(args):
    got, out = run(args, TCL_WRITES), [f"== {' '.join(args)}"]
    if got[-1:] != ["END"]:
        out.append(f"NO COMPLETE RUN: {got[-1:]}")
    for x in got:
        k, _, rest = x.partition(" ")
        if k == "V":
            n, *v = map(int, rest.split())
            if STEPS[n][1] < 256:
                out.append(f"   {STEPS[n][0]}: {spans(v) or 'none'}")
    return out


def main():
    a = [x for x in sys.argv[1:] if x not in ("--all", "--writes")]
    if "--writes" in sys.argv:
        with concurrent.futures.ThreadPoolExecutor(3) as ex:
            for r in ex.map(lambda m: writes(["-machine", *m.split(",")]), a):
                print("\n".join(r))
        return 0
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        for r in ex.map(lambda m: report(["-machine", *m.split(",")], "--all" in sys.argv), a):
            print("\n".join(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
