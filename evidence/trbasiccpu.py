#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""trbasiccpu.py -- on which processor does a turbo R run BASIC?

    python3 evidence/trbasiccpu.py [MACHINE...]          the FS-A1GT and the FS-A1ST, or the machines named
    python3 evidence/trbasiccpu.py --check MACHINE...    ours against the recorded answers

Started with nothing, with a disk without MSX-DOS 2 and with a disk that is not formatted; each without a cartridge and with one of our own that
holds a BASIC program. The S1990's register 6 tells the processor: $60 the Z80, $40 the R800, $00 the R800 in DRAM mode. It is read at the
prompt or when the cartridge's program does an OUT. Also: whether it changed before H.READ, which BASIC calls ahead of its first prompt.
A machine without DISK in its name has no drive, and only the starts without a disk are for it.
CLEAN-ROOM: breakpoints on RAM hooks and one register of the hardware; no ROM byte is read and no PC recorded.
"""
import concurrent.futures, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), HERE]
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402,F401
import bootorder_probe  # noqa: E402
OUT = os.path.join(HERE, "trbasiccpu.out")
REFS = ["Panasonic_FS-A1GT", "Panasonic_FS-A1ST"]
CASES = [(d, c) for c in ("", "cartridge") for d in ("no disk", "a boot disk", "an unformatted disk")]
CPU = {"60": "Z80", "40": "R800 ROM", "00": "R800 DRAM"}
TCL = r"""
set throttle off
set ::o [open {%s} w]; set ::at {never}
proc r6 {} {format %%02X [debug read {S1990 regs} 6]}
proc done {what} { puts $::o "$what [r6] $::at"; close $::o; exit }
debug set_bp 0xFF07 {[machine_info time] > 3} { if {$::at eq "never"} { set ::at [r6] } }
debug set_watchpoint write_io 0x2E {} { done program }
after time 20 { done prompt }
"""


def run(job):
    machine, (disk, cart) = job
    td = tempfile.mkdtemp(prefix="trcpu_")
    out, script = os.path.join(td, "o"), os.path.join(td, "s.tcl")
    open(script, "w").write(TCL % out)
    cmd = [omsx_preflight.find_omsx(), "-machine", machine]
    if disk != "no disk":
        dsk = os.path.join(td, "d.dsk")
        if disk == "a boot disk": shutil.copy(os.path.join(ROOT, "disk", "test720.dsk"), dsk)
        else: open(dsk, "wb").write(bytes(737280))
        cmd += ["-diska", dsk]
    if cart: cmd += ["-cart", CART]
    subprocess.run(omsx_preflight.guarded(cmd + ["-command", "set renderer none; set sound_driver null", "-script", script]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=55)
    what, r6, at = open(out).read().split()
    return f"{what} on the {CPU.get(r6, r6)}" + ("" if what == "program" else f", H.READ on the {CPU.get(at, at)}")


def main():
    global CART
    args = sys.argv[1:]
    check = args[:1] == ["--check"]
    machines = args[1:] if check else args or REFS
    CART = bootorder_probe.cartridge()
    jobs = [(m, c) for m in machines for c in CASES if not check or "DISK" in m or c[0] == "no disk"]
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        res = dict(zip(jobs, ex.map(run, jobs)))
    want = {}
    if check:
        for ln in open(OUT):
            if ln.count(" | ") == 2: n, _, r = ln.rstrip("\n").split(" | "); want.setdefault(n.strip(), set()).add(r)
    bad = 0
    for (m, (d, c)), r in res.items():
        name = d + (", " + c if c else "")
        wrong = check and r not in want[name]
        bad += wrong
        print(f"{name:32s} | {m:22s} | {r}" + (f"   DIFFERS: {' or '.join(want[name])}" if wrong else ""))
    if check: print(f"{'FAIL' if bad else 'PASS'}: {len(jobs)} starts, {bad} on another processor than the references")
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
