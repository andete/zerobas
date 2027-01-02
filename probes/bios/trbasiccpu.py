#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""trbasiccpu.py -- on which processor does a turbo R run BASIC?

    python3 probes/bios/trbasiccpu.py [MACHINE...]          the FS-A1GT and the FS-A1ST, or the machines named
    python3 probes/bios/trbasiccpu.py --check MACHINE...    ours against the recorded answers
    python3 probes/bios/trbasiccpu.py --drivers MACHINE...  our own machines only: is every call of the floppy driver on the Z80?
    python3 probes/bios/trbasiccpu.py --second MACHINE...   the same: DOS 1 mode with more disk ROMs, before the kernel and behind it

Started with nothing, with a disk without MSX-DOS 2 and with a disk that is not formatted; each without a cartridge and with one of our own that
holds a BASIC program. The S1990's register 6 tells the processor: $60 the Z80, $40 the R800, $00 the R800 in DRAM mode. It is read at the
prompt or when the cartridge's program does an OUT. Also: whether it changed before H.READ, which BASIC calls ahead of its first prompt.
A machine without DISK in its name has no drive, and only the starts without a disk are for it.
CLEAN-ROOM: breakpoints on RAM hooks and one register of the hardware; no ROM byte is read and no PC recorded.
"""
import concurrent.futures, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), HERE]
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402,F401
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("start",)]
import bootorder_probe  # noqa: E402
import omsx_repl  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "probes", "dos2"))
from dos2calls import fat12_add  # noqa: E402
OUT = os.path.join(HERE, "..", "..", "evidence", "trbasiccpu.out")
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
    subprocess.run(omsx_preflight.guarded(cmd + ["-command", "set renderer none", "-script", script]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=55)
    what, r6, at = open(out).read().split()
    return f"{what} on the {CPU.get(r6, r6)}" + ("" if what == "program" else f", H.READ on the {CPU.get(at, at)}")


DRIVERS = r"""
proc cpu {name} { incr ::n($name,[r6]) }
after time 12 {
    set s [debug read memory 0xFB22]; set p [expr {$s & 3}]; set q [expr {($s >> 2) & 3}]
    foreach {a name} {0x4010 DSKIO 0x4013 DSKCHG 0x4016 GETDPB} { debug set_bp $a "\[pc_in_slot $p $q\]" "cpu $name" }
}
"""


def drivers(machine):
    """The processors at the driver's entries under Disk BASIC 2, with a program that calls PHYDIO."""
    td = tempfile.mkdtemp(prefix="trdrv_")
    out, script, dsk = (os.path.join(td, x) for x in ("o", "s.tcl", "d.dsk"))
    img = bytearray(open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read())
    img[0] = 0                                                              # not a boot disk: DOS 2
    open(dsk, "wb").write(img)
    # PHYDIO reads sector 0 to $D000: LD HL,$D000 / LD DE,0 / LD BC,$01F9 / XOR A / CALL $0144 / RET
    code = [0x21, 0, 0xD0, 0x11, 0, 0, 0x01, 0xF9, 0x01, 0xAF, 0xCD, 0x44, 0x01, 0xC9]
    lines = ["FILES", '10 A=1', 'SAVE"T.BAS"', "FILES", "PRINT DSKF(0)", "NEW"]
    lines += ["POKE&H%X,%d:POKE&H%X,%d" % (0xC000 + i, code[i], 0xC001 + i, code[i + 1]) for i in range(0, len(code), 2)]
    lines += ["DEFUSR=&HC000:A=USR(0)", "PRINT DSKF(0)"]
    t = TCL.split("debug set_bp 0xFF07")[0] % out + DRIVERS + omsx_repl.key_proc()
    for i, ln in enumerate(lines): t += '\nafter time %d { __key "%s\\r" }' % (14 + 3 * i, ln.replace('"', '\\"'))
    p = 14 + 3 * (len(lines) - 2)
    t += '\nafter time %d { foreach k [lsort [array names ::n]] { puts $::o "$k $::n($k)" }; close $::o; exit }' % (p + 8)
    open(script, "w").write(t)
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-diska", dsk, "-command",
                   "set renderer none", "-script", script]), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=100)
    got = {}
    for ln in open(out):
        k, _, v = ln.strip().partition(" ")
        if "," in k: got[tuple(k.split(","))] = int(v)
    seen = {k[0] for k in got}
    wrong = {k: v for k, v in got.items() if k[1] != "60"}
    print(f"{machine}: " + ", ".join(f"{n} {v}x on the {CPU.get(c, c)}" for (n, c), v in sorted(got.items())))
    return bool(wrong) or not {"DSKIO", "DSKCHG"} <= seen


def second(machine):
    """A disk for DOS 1 and more disk ROMs of ours: all drives must be there, under Disk BASIC 1."""
    bad = False
    for what, exts, names in (("a disk ROM before the kernel", ["zerobas-disk"], "BA"),
                              ("a kernel and a disk ROM before both", ["zerobas-dos2", "zerobas-disk"], "BA")):
        td = tempfile.mkdtemp(prefix="trsec_")
        out, script = os.path.join(td, "o"), os.path.join(td, "s.tcl")
        t = TCL.split("debug set_bp 0xFF07")[0] % out + omsx_repl.key_proc()
        for i, d in enumerate("ab"):
            img = bytearray(open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read())
            fat12_add(img, "ONDISK" + d.upper(), "TXT", b"x")
            open(os.path.join(td, d), "wb").write(img)
            t += "\nafter time 0.2 { disk%s {%s} }" % (d, os.path.join(td, d))
        for i, ln in enumerate(['FILES"A:"', 'FILES"C:"']): t += '\nafter time %d { __key "%s\\r" }' % (40 + 4 * i, ln.replace('"', '\\"'))
        t += "\nafter time 48 { puts $::o [get_screen]; close $::o; exit }"
        open(script, "w").write(t)
        cmd = [omsx_preflight.find_omsx(), "-machine", machine] + [x for e in exts for x in ("-ext", e)]
        subprocess.run(omsx_preflight.guarded(cmd + ["-command", "set renderer none", "-script", script]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=100)
        scr = open(out).read()
        at = [scr.find(w) for w in ("Disk BASIC version 1.0", "ONDISK" + names[0], "ONDISK" + names[1])]
        ok = -1 not in at and at == sorted(at)
        print(f"{machine}, {what}: " + ("Disk BASIC 1.0 with all drives" if ok else "WRONG\n" + scr))
        bad |= not ok
    return bad


def main():
    if sys.argv[1:2] == ["--second"]: sys.exit(any([second(m) for m in sys.argv[2:]]))
    if sys.argv[1:2] == ["--drivers"]: sys.exit(any([drivers(m) for m in sys.argv[2:]]))
    global CART
    args = sys.argv[1:]
    check = args[:1] == ["--check"]
    machines = args[1:] if check else args or REFS
    CART = bootorder_probe.cartridge()
    jobs = [(m, c) for m in machines for c in CASES if not check or "DISK" in m or c == ("no disk", "")]     # a cartridge without a drive: stkeboot_probe.py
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
