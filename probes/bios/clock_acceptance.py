#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: our own machines only; the reference answers are the recorded ones in evidence/ (registers, RAM, the chip).
"""clock-acceptance: the disk ROM and the MSX2 clock chip, on our machines.

  1. GDATE, GTIME, SDATE, STIME and a written file's stamp (probes/bios/spec/xclkdos.asm) on the MSX1 machine with a clock chip
     added, against the three MSX2 references' recorded answers (evidence/AE_xclkdos_msx2.out).
  2. The same calls on the MSX1 machine as it is: the date SDATE keeps, the time always 0.
  3. A start-up without a disk: $F338 ($FF: a chip) and whether the date is asked, on the MSX1 machine with and without a chip and
     on the MSX2, MSX2+ and turbo R machines (the references: evidence/AE_xclkflag_ref.out).

    python3 probes/bios/clock_acceptance.py"""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(REPO, "probes", "lib"), os.path.join(REPO, "tools"), os.path.join(REPO, "evidence")]
os.environ.setdefault("ZEROBAS_REFCACHE", "refs")          # our own machines are always run, never read from the store
os.environ["ZEROBAS_DATE_PROMPT"] = "keep"                  # the start-up part looks for the question; the probe disk skips it
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402
import openmsx_paths  # noqa: E402

RTC = ('<RTC id="Real time clock"><io base="0xB4" num="2" type="O"/><io base="0xB5" num="1" type="I"/>'
       '<sramname>t.cmos</sramname></RTC>')
MSX1 = "zerobas_MSX1_EU_DISK"
ASM = os.path.join(HERE, "spec", "xclkdos.asm")
# what a call promises; the rest of the registers is a leftover
FIELDS = {"GDATE": ("A", "F", "BC", "DE", "HL"), "GTIME": ("A", "F", "BC", "DE", "HL"), "SDATE": ("A",), "STIME": ("A",),
          "file": ("DE", "HL")}
# a date the chip should not hold keeps the last good one here (the references pass it on), and a year past the chip's two digits
OURS = {14: "A=06 F=44 BC=0000 DE=0101 HL=07D0", 15: "A=06 F=44 BC=0000 DE=0101 HL=07D0", 16: "A=00",
        17: "A=06 F=44 BC=0C22 DE=060F HL=07C1"}
NOCHIP = {0: "A=00 F=44 BC=0000 DE=0101 HL=07C0", 1: "A=00 F=44 BC=0000 DE=0000 HL=0000", 4: "A=00",
          5: "A=03 F=44 BC=0000 DE=021C HL=07D1", 6: "A=00", 7: "A=00 F=44 BC=0000 DE=0000 HL=0000", 8: "A=FF",
          9: "A=03 F=44 BC=0000 DE=021C HL=07D1", 10: "A=FF", 16: "A=00", 17: "A=05 F=44 BC=0000 DE=060F HL=0825",
          18: "DE=D2CF HL=0000"}
START = [(MSX1, "00 yes"), (MSX1 + "_RTC", "FF no"), ("zerobas_MSX2_EU_DISK", "FF no"), ("zerobas_MSX2P_JP_DISK", "FF no"),
         ("zerobas_MSXTR_JP_DISK", "FF no")]
TCL = r'''set throttle off
after time 25 {
  set s ""
  foreach b {0 0x1800} { for {set i 0} {$i < 960} {incr i} {
    set c [debug read VRAM [expr {$b + $i}]]; append s [expr {$c > 31 && $c < 127 ? [format %c $c] : " "}] } }
  set o [open {@OUT@} w]
  puts $o "[format %02X [debug read memory 0xF338]] [expr {[string match -nocase {*enter date*} $s] ? {yes} : {no}}]"; close $o; exit
}
'''
FAILS = []


def check(what, ok, detail=""):
    print(f"  {'ok  ' if ok else 'FAIL'} {what}{'' if ok else '  ' + detail}")
    if not ok:
        FAILS.append(what)


def user_data(td):
    """The user's openMSX share with one machine more: the MSX1 one with a clock chip."""
    user, ud = openmsx_paths.find_user_share(), os.path.join(td, "ud")
    os.makedirs(os.path.join(ud, "machines"))
    for n in os.listdir(user):
        if n != "machines":
            os.symlink(os.path.join(user, n), os.path.join(ud, n))
    for m in {m for m, _ in START if not m.endswith("_RTC")}:
        x = open(os.path.join(user, "machines", m + ".xml")).read()
        open(os.path.join(ud, "machines", m + ".xml"), "w").write(x)
        if m == MSX1:
            assert "<RTC" not in x
            open(os.path.join(ud, "machines", m + "_RTC.xml"), "w").write(x.replace("</devices>", RTC + "</devices>"))
    return ud


def start_up(machine, td):
    out, tcl = os.path.join(td, machine + ".start"), os.path.join(td, machine + ".start.tcl")
    open(tcl, "w").write(TCL.replace("@OUT@", out))
    env = dict(os.environ, OPENMSX_HOME=os.path.join(td, machine + ".home2"))
    subprocess.run(omsx_preflight.guarded([openmsx_paths.find_openmsx_binary(), "-machine", machine, "-command",
                                           "set renderer none", "-script", tcl]),
                   capture_output=True, timeout=300, env=env)
    return open(out).read().strip() if os.path.exists(out) else "no reading"


def rows(cap):
    """The capture as {case: {field: value}}, with the chip's own line."""
    got = {}
    for i in range(19):
        r = bytes.fromhex(cap)[64 * i:64 * i + 64].ljust(64, b"\0")
        c = r[8:21]
        got[i] = {"A": f"{r[0]:02X}", "F": f"{r[1]:02X}", "BC": f"{r[3]:02X}{r[2]:02X}", "DE": f"{r[5]:02X}{r[4]:02X}",
                  "HL": f"{r[7]:02X}{r[6]:02X}", "chip": f"{c[12]}{c[11]}-{c[10]}{c[9]}-{c[8]}{c[7]} day {c[6]} "
                  f"{c[5]}{c[4]}:{c[3]}{c[2]}:{c[1]}{c[0]} mode {r[21]:X}"}
    return got


def references():
    """[(name of the case, [{field: value} per reference])]"""
    blocks = re.split(r"^== .*\n", open(os.path.join(REPO, "evidence", "AE_xclkdos_msx2.out")).read(), flags=re.M)[1:]
    lines = [b.splitlines() for b in blocks]
    assert len(lines) == 3 and all(len(b) == 19 for b in lines)
    return [(k[0][2:22].strip(), [dict(re.findall(r"\b(A|F|BC|DE|HL)=(\w+)", ln), chip=ln.split("  chip ")[1]) for ln in k])
            for k in zip(*lines)]


def main():
    with tempfile.TemporaryDirectory(prefix="clock_") as td:
        os.environ["OPENMSX_USER_DATA"] = user_data(td)
        import biosl_run
        rom, st = biosl_run.build(ASM, td), biosl_run.settings(open(ASM).read())
        with ThreadPoolExecutor(4) as pool:
            caps = [pool.submit(biosl_run.run, m, rom, st, td, True) for m in (MSX1 + "_RTC", MSX1)]
            starts = [pool.submit(start_up, m, td) for m, _ in START]
            caps, starts = [c.result() for c in caps], [s.result() for s in starts]
    if any(not c or c.get("DONE") != "165" for c in caps):
        sys.exit("clock-acceptance: FAIL (the probe did not finish)")
    refs = references()
    print("== with a clock chip, against the MSX2 references")
    for i, (name, ref) in enumerate(refs):
        if i < 2:
            continue                        # the host's own time
        got = rows(caps[0]["CAP"])[i]
        if i in OURS:
            want = [dict(f.split("=") for f in OURS[i].split())]
        else:
            fields = FIELDS[name.split()[0]] + (("chip",) if name[:4] != "file" else ())
            # one second may pass between the clock's start and the reading
            want = [{f: r[f] for f in fields} for r in ref]
            if name[:4] == "file":          # the stamp counts in twos: it has to be the chip's own time, a second later than the references' at most
                h, m, sec = map(int, re.search(r"(\d+):(\d+):(\d+)", got["chip"]).groups())
                late = h * 3600 + m * 60 + sec - min(int(a) * 3600 + int(b) * 60 + int(c) for a, b, c in
                                                     (re.search(r"(\d+):(\d+):(\d+)", r["chip"]).groups() for r in ref))
                if late in (0, 1):
                    want.append({"DE": ref[0]["DE"], "HL": f"{h << 11 | m << 5 | sec >> 1:04X}"})
        check(name, any(all(got[f] == w[f] for f in w) for w in want), f"{got} wants {want[0]}")
    print("== without one")
    got = rows(caps[1]["CAP"])
    for i, w in NOCHIP.items():
        w = dict(f.split("=") for f in w.split())
        check(refs[i][0], all(got[i][f] == w[f] for f in w), f"{got[i]} wants {w}")
    print("== the start-up: $F338, and whether the date is asked")
    for (m, w), g in zip(START, starts):
        check(f"{m}: {w}", g == w, g)
    print(f"clock-acceptance: {'PASS' if not FAILS else 'FAIL (%d)' % len(FAILS)}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
