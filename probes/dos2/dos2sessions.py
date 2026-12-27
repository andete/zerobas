#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2sessions.py -- MSX-DOS 2 itself on our kernel: zerobas-dos's typed sessions, compared with what it recorded on kernel 2.20.

    DOS2DISK=... python3 probes/dos2/dos2sessions.py [show|verify] [--rom build/dos2.rom] [--machine NAME] NAME ...

NAME is a session of zerobas-dos (probes/dos/runs/d2_NAME.txt), `all`, or `ready`: those that need nothing our
kernel does not have yet. $ZEROBAS_DOS is its folder, else the one beside this repository. The screens, what goes
through CHPUT, and the disk afterwards must be equal. By default the two system files are zerobas-dos's own, from its build/; --original takes
the originals of $DOS2SYS ($DOS2DISK) instead. $DOS2DISK is a system disk of one's own: a copy of it, emptied, is the disk. Nothing is written
in that repository.
"""
import argparse
import glob
import os
import re
import shutil
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
KANJI = ("kmodeon",)            # CALL KANJI: 2.20's cartridge has a driver, ours has not (on our machines it is a ROM of its own)


def ready(dos):
    for path in sorted(glob.glob(os.path.join(dos, "probes", "dos", "runs", "d2_*.txt"))):
        name, text = os.path.basename(path)[3:-4], open(path).read()
        on = re.search(r"^M:(.*)", text, re.M)
        if os.path.exists(os.path.join(dos, "tests", "recorded2", f"d2_{name}.json")) and "show only" not in text and (not on or "C20" in on[1]):
            if name not in KANJI:
                yield name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("show", "verify", "record"))
    ap.add_argument("names", nargs="+")
    ap.add_argument("--rom", default=os.path.join(ROOT, "build", "dos2.rom"))
    ap.add_argument("--machine", default="Philips_NMS_8250")
    ap.add_argument("--ext", metavar="NAME", help="one more cartridge, as ram1mb: the kernel then moves to its memory mapper")
    ap.add_argument("--original", action="store_true")
    ap.add_argument("--kernel220", action="store_true", help="on kernel 2.20 with the original files: what the answer should be")
    ap.add_argument("--jobs", type=int, default=int(os.environ.get("DOS2_JOBS", 3)))
    ap.add_argument("--keep", metavar="DIR", help="copy each session's log, with the time of every character, to this folder")
    ap.add_argument("--errors", metavar="FILE", help="note the registers at every entry of the routine whose address MSXDOS2.SYS has put in $F300")
    a = ap.parse_args()
    dos = os.environ.get("ZEROBAS_DOS") or os.path.expanduser("~/projects/zerobas-dos")
    if not (os.path.isdir(dos) and os.path.exists(os.environ.get("DOS2DISK", ""))):
        print("skipped: the sessions need zerobas-dos beside this repository, and $DOS2DISK, a system disk of one's own")
        return 0
    if a.names == ["ready"]:
        a.names = list(ready(dos))
    if not (a.original or a.kernel220):
        os.environ["DOS2SUBJECT"] = os.path.join(dos, "build")
    sys.path[:0] = [os.path.join(dos, "probes", "dos"), os.path.join(dos, "probes", "lib")]
    os.chdir(os.path.join(dos, "probes", "dos"))
    import dos2_lib
    import session2_probe
    args = ["-machine", a.machine, "-cart", os.path.abspath(a.rom), "-romtype", "MSXDOS2", *(["-ext", a.ext] if a.ext else [])]
    if not a.kernel220:
        dos2_lib.KERNELS["C20"] = (args, 8)
    elif a.ext:
        dos2_lib.KERNELS["C20"] = ([*dos2_lib.KERNELS["C20"][0], "-ext", a.ext], *dos2_lib.KERNELS["C20"][1:])
    if all(os.path.exists(os.path.join(HERE, "runs", f"d2_{n}.txt")) for n in a.names):     # our own sessions
        session2_probe.RUNS = os.path.join(HERE, "runs")
        session2_probe.ANSWERS = os.path.join(ROOT, "evidence", "dos2k_sessions")
    session2_probe.WORKERS = a.jobs
    exact = session2_probe.difference

    def difference(want, got):                  # another kernel's files get another time by some seconds, that is no difference
        if any("FIXDISK" in s["step"] and "/S" in s["step"] for s in want["steps"]) and want.get("blankfacts") and got.get("blankfacts"):
            # that writes the kernel's own boot program: the fields before it are compared, not the program. dos2fmt.py has more on it
            got = dict(got, blankfacts=dict(got["blankfacts"], boot=want["blankfacts"]["boot"]))
        for part in ("disk", "diskb", "blank"):
            w, g = want.get(part), got.get(part)
            if isinstance(w, dict) and isinstance(g, dict) and "entries" in w and "entries" in g:
                old = {e["path"]: e for e in w["entries"]}
                got = dict(got, **{part: dict(g, entries=[dict(e, time=old[e["path"]]["time"]) if e["path"] in old and e["date"] == old[e["path"]]["date"]
                                                          and abs(old[e["path"]]["time"] - e["time"]) <= 64 else e for e in g["entries"]])})
        return exact(want, got)
    near = session2_probe.near

    def near_time(want, got):                   # the same in a listing, and in what TIME says: a minute earlier or later
        clock = r"\b(\d+):(\d\d)(:\d\d)?(?=[ap]\b)"
        times = [[int(h) % 12 * 60 + int(m) + int(s[1:] or 0) / 60 for h, m, s in re.findall(clock, x)] for x in (want, got)]
        if len(times[0]) == len(times[1]) and all(abs(x - y) <= 1 for x, y in zip(*times)):
            here = iter(m[0] for m in re.finditer(clock, want))
            got = re.sub(clock, lambda m: next(here), got)
        return near(want, got)
    if not a.kernel220:
        session2_probe.difference = difference
        session2_probe.near = near_time
    if a.errors:
        plain = dos2_lib.boot

        def noted(args, dsk, script, *more):
            open(script, "a").write("""
debug set_watchpoint write_mem 0xF301 {} { after time 1 { set ::ke [expr {[debug read memory 0xF300] + 256 * [debug read memory 0xF301]}]
 if {$::ke > 0xC000 && ![info exists ::kb]} { set ::kb [debug set_bp $::ke {} { set f [open {%s} a]
  puts $f [format "A=%%02X A'=%%02X B=%%02X C=%%02X DE=%%04X" [reg a] [expr {[reg af2] >> 8}] [reg b] [reg c] [reg de]]; close $f }] } } }
""" % a.errors)
            return plain(args, dsk, script, *more)
        dos2_lib.boot = noted
    if a.keep:
        boot = dos2_lib.boot

        def kept(args, dsk, script, *more):
            said = boot(args, dsk, script, *more)
            shutil.copy(script[:-3] + "txt", a.keep)
            return said
        dos2_lib.boot = kept
    sys.argv[1:] = [a.mode, "--on", "C20", *a.names]
    return session2_probe.main()


if __name__ == "__main__":
    a = sys.argv        # paths given on the command line are the caller's, not this script's
    if "--rom" in a:
        a[a.index("--rom") + 1] = os.path.abspath(a[a.index("--rom") + 1])
    for k in ("--keep", "--errors"):
        if k in a:
            a[a.index(k) + 1] = os.path.abspath(a[a.index(k) + 1])
    sys.exit(main())
