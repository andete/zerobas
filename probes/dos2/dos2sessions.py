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

MISSING = r"RAMDISK|ASSIGN|FORMAT|FIXDISK|BUFFERS|:BASIC|autoexec"      # what our kernel has not got yet: a session that uses it is not `ready`


def ready(dos):
    for path in sorted(glob.glob(os.path.join(dos, "probes", "dos", "runs", "d2_*.txt"))):
        name, text = os.path.basename(path)[3:-4], open(path).read()
        on = re.search(r"^M:(.*)", text, re.M)
        if os.path.exists(os.path.join(dos, "tests", "recorded2", f"d2_{name}.json")) and "show only" not in text and (not on or "C20" in on[1]) and not re.search(MISSING, text, re.I):
            yield name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("show", "verify", "record"))
    ap.add_argument("names", nargs="+")
    ap.add_argument("--rom", default=os.path.join(ROOT, "build", "dos2.rom"))
    ap.add_argument("--machine", default="Philips_NMS_8250")
    ap.add_argument("--original", action="store_true")
    ap.add_argument("--kernel220", action="store_true", help="on kernel 2.20 with the original files: what the answer should be")
    ap.add_argument("--jobs", type=int, default=int(os.environ.get("DOS2_JOBS", 3)))
    ap.add_argument("--keep", metavar="DIR", help="copy each session's log, with the time of every character, to this folder")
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
    args = ["-machine", a.machine, "-cart", os.path.abspath(a.rom), "-romtype", "MSXDOS2"]
    if not a.kernel220:
        dos2_lib.KERNELS["C20"] = (args, 8)
    if all(os.path.exists(os.path.join(HERE, "runs", f"d2_{n}.txt")) for n in a.names):     # our own sessions
        session2_probe.RUNS = os.path.join(HERE, "runs")
        session2_probe.ANSWERS = os.path.join(ROOT, "evidence", "dos2k_sessions")
    session2_probe.WORKERS = a.jobs
    exact = session2_probe.difference

    def difference(want, got):                  # a kernel that is quicker than 2.20 stamps its files earlier, that is no difference
        for part in ("disk", "diskb", "blank"):
            w, g = want.get(part), got.get(part)
            if isinstance(w, dict) and isinstance(g, dict) and "entries" in w and "entries" in g:
                old = {e["path"]: e for e in w["entries"]}
                got = dict(got, **{part: dict(g, entries=[dict(e, time=old[e["path"]]["time"]) if e["path"] in old and e["date"] == old[e["path"]]["date"]
                                                          and 0 < old[e["path"]]["time"] - e["time"] <= 64 else e for e in g["entries"]])})
        return exact(want, got)
    if not a.kernel220:
        session2_probe.difference = difference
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
    if "--keep" in a:
        a[a.index("--keep") + 1] = os.path.abspath(a[a.index("--keep") + 1])
    sys.exit(main())
