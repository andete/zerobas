#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which characters a BDOS call refuses in an FCB's name.

    python3 evidence/fcbchars_probe.py MACHINE ...

evidence/fcbchars.asm makes a file for every code at one place of the name (0 and 1: the first and second letter, 7: the last, 8: the first of the
extension) and prints the codes that FMAKE refuses.
CLEAN-ROOM: own program, published BDOS calls, the text screen. No ROM byte is read.
"""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import msxrun  # noqa: E402

DOS = os.path.join(HERE, "..", "build", "zerobas-dos-720k.dsk")


def ask(job):
    machine, place, com = job
    s = msxrun.session(machine, ["", "MODE 37", f"CC {place}"], limit=6000, silent=1500, disks={"a": msxrun.disk({"CC.COM": com}, base=DOS)})
    text = s.screens[-1] if isinstance(s.screens[-1], str) else "\n".join(s.screens[-1])
    text = re.sub(r"\s", "", text[text.rfind(f"CC {place}") + 4:])
    if "z" not in text:
        return "no answer"
    codes = [int(x, 16) for x in re.findall("[0-9A-F]{2}", text[:text.index("z")])]
    low = "00-1F " if set(range(32)) <= set(codes) else ""
    return low + " ".join(f"{c:02X}" for c in codes if c > 31 or not low)


if __name__ == "__main__":
    out = os.path.join(tempfile.mkdtemp(), "cc.com")
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", os.path.join(HERE, "fcbchars.asm"), out], check=True)
    com = open(out, "rb").read()
    jobs = [(m, p, com) for m in sys.argv[1:] for p in (0, 1, 7, 8)]
    with ProcessPoolExecutor(7) as pool:
        for (m, p, _), answer in zip(jobs, pool.map(ask, jobs)):
            print(f"{m:28} place {p}: {answer}")
