#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2drv -- when does the kernel ask the disk driver whether the disk was changed?

    python3 probes/dos2/dos2drv.py [--record | --rom build/dos2.rom]       with --rom: does our kernel follow 2.20's rule?

A write to a file and its ensuring, a pause made by printing that many carriage returns, then a search for a file. Per pause: did the search call the driver's DSKCHG entry ($4013)? On
the NMS 8250 the driver answers "not changed", on the HB-F700P "I do not know". The second part counts the driver calls in one set of dos2calls.
CLEAN-ROOM: registers and time at two published entries of the disk ROM and at their return; nothing of a ROM is read.
"""
import concurrent.futures
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dos2calls as d  # noqa: E402
import probe_tmp  # noqa: E402,F401

OUT = os.path.join(d.ROOT, "evidence", "dos2k_drv_220.out")
MACHINES = {"nms8250": ("Philips_NMS_8250", 3, 3), "hbf700p": ("Sony_HB-F700P", 3, 0)}
PAUSES = list(range(0, 480, 16)) + list(range(480, 1440, 40))      # characters; ours prints twice as fast as 2.20
TCL = r"""
set ::l [open {%(log)s} w]
%(hz)s
proc lg {n} { puts $::l [format "%%.4f %%d %%s %%02X" [machine_info time] $::n $n [reg B]]; flush $::l }
proc ent {n} { lg $n; set r [expr {[debug read memory [reg SP]] + 256*[debug read memory [expr {([reg SP]+1)&65535}]]}]
  set ::sp [expr {[reg SP]+2}]; debug set_bp -once $r {[reg SP]==$::sp} "lg {$n-end}" }
debug set_bp 0x4010 {[pc_in_slot %(ps)d %(ss)d]} {ent DSKIO}
debug set_bp 0x4013 {[pc_in_slot %(ps)d %(ss)d]} {ent DSKCHG}
"""


def pause_rows():
    r, S = [("CREATE ONE", 0x44, {"DE": ("str", b"ONE\0"), "save": 1})], lambda s: ("str", s.encode() + b"\0")
    line = ("str", b"\r" * PAUSES[-1])
    for n in PAUSES:
        r += [("WRITE", 0x49, {"b": 1, "DE": 0xC000, "HL": 1}), ("ENSURE", 0x46, {"b": 1})]
        r.append(("pause", 0x49, {"B": 1, "DE": line, "HL": n}))
        r.append((f"FFIRST {n}", 0x40, {"DE": S("ONE"), "IX": d.F1}))
    return r


def case(job):
    m, hz, which, rom = job
    name, ps, ss = MACHINES[m]
    log = os.path.join(tempfile.mkdtemp(prefix="dos2drv_"), "log")
    extra = TCL % dict(log=log, ps=ps, ss=ss, hz="after time 20 {debug write {VDP regs} 9 %d}" % (0 if hz == 60 else 2))
    args = ["-machine", name] + (["-cart", rom, "-romtype", "MSXDOS2"] if rom else ["-ext", "msxdos2"])
    rows = pause_rows() if which == "pause" else d.sets()[which]
    lines, times = d.run(args, rom=True, table=rows, extra=extra.replace("%", "%%"))
    if any(x.startswith("NOT FINISHED") for x in lines):
        return [f"{m} {hz} Hz {which}: {lines[-1]}"]
    ev = [(float(a), int(b), c, e) for a, b, c, e in (x.split() for x in open(log))]
    if which != "pause":
        n = {k: sum(x[2] == k for x in ev) for k in ("DSKCHG", "DSKIO")}
        return [f"{m} {hz} Hz, set {which}: DSKCHG {n['DSKCHG']} times, DSKIO {n['DSKIO']}, {times[-1] - times[0]:.1f} s"]
    out = [f"{m} {hz} Hz"]
    for i, (label, _, _) in enumerate(rows):
        if label.startswith("FFIRST"):
            start = times[i - 1]            # the row before it has ended
            ios = [t for t, _, k, _ in ev if k == "DSKIO-end" and t < start]
            asked = [e for t, r, k, e in ev if r == i and k == "DSKCHG-end"]
            out.append(f"  {(start - ios[-1]) * 1000:4.0f} ms after the last transfer = {(start - ios[-1]) * hz:4.1f} interrupts: " + (f"asked, answer B={asked[0]}" if asked else "not asked"))
    return out


def main():
    rom = sys.argv[sys.argv.index("--rom") + 1] if "--rom" in sys.argv else None
    jobs = [(m, hz, "pause", rom) for m in MACHINES for hz in (50, 60)] + [(m, 50, "names", rom) for m in MACHINES]
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        got = [y for x in ex.map(case, jobs) for y in x]
    if "--record" in sys.argv and not rom:
        open(OUT, "w").write("# command: python3 probes/dos2/dos2drv.py --record; kernel 2.20\n" + "\n".join(got) + "\n")
    print("\n".join(got))
    if rom:                     # the limits agree when ours neither asks within 0.3 s nor fails to ask after 0.5 s
        bad = [x for x in got if " ms " in x and (int(x.split()[0]) < 300) != ("not asked" in x) and not 300 <= int(x.split()[0]) <= 500]
        long = sum(" ms " in x and int(x.split()[0]) > 500 for x in got)
        print(f"{len(bad)} differ from 2.20's rule; {long} pauses were longer than 0.5 s")
        return 1 if bad or not long or any("NOT FINISHED" in x for x in got) else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
