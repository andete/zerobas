#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""An own program in the place of MSXDOS.SYS that calls before it has laid out page 0: is it started once, and does it go on?

probes/disk/dosstandin.asm goes over the data of MSXDOS.SYS on a copy of the MSX-DOS disk. After 45 seconds its two marks are read.

    python3 probes/disk/dosstandin_probe.py MACHINE ...            print the marks of each machine
    python3 probes/disk/dosstandin_probe.py --check MACHINE ...    against evidence/dosstandin_probe.out (five originals agree in it)

CLEAN-ROOM: an own program; the only bytes read are the two it writes.
"""
import os
import pathlib
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "probes/lib")]
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402, F401

CASES = {"no call": 0, "$F37D": 1, "RDSLT": 2, "$F37D and $0005": 5}
DOS = ROOT / "build/zerobas-dos-720k.dsk"
SCRIPT = """after time 14 { type_via_keybuf "\\r" }
after time 45 { puts $::out "started [peek 0xC000] done [peek 0xC001]"; exit }
"""


def image(calls):
    """The MSX-DOS disk with the program in MSXDOS.SYS's place."""
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "p.asm").write_text(f"CALLS equ {calls}\n" + (ROOT / "probes/disk/dosstandin.asm").read_text())
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", str(d / "p.asm"), str(d / "p.bin")], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    prog, img = (d / "p.bin").read_bytes(), bytearray(DOS.read_bytes())
    entry = next(i for i in range(7 * 512, 14 * 512, 32) if img[i:i + 11] == b"MSXDOS  SYS")
    at = (10 + 2 * int.from_bytes(img[entry + 26:entry + 28], "little")) * 512
    img[at:at + len(prog)] = prog
    img[entry + 28:entry + 32] = len(prog).to_bytes(4, "little")
    return bytes(img)


def main():
    check = "--check" in sys.argv
    machines = [a for a in sys.argv[1:] if a != "--check"]
    disks = {c: image(n) for c, n in CASES.items()}
    jobs = [(m, c) for c in CASES for m in machines]
    with ThreadPoolExecutor(4) as pool:
        got = dict(zip(jobs, pool.map(lambda j: msxrun.start(j[0], SCRIPT, disks={"a": disks[j[1]]}, timeout=60).out.strip() or "no answer", jobs)))
    want = {}
    if check:
        want = dict(ln.split(": ", 1) for ln in (ROOT / "evidence/dosstandin_probe.out").read_text().splitlines() if ln and ln[0] != "#")
    bad = 0
    for c in CASES:
        for m in machines:
            wrong = check and got[m, c] != want[c]
            bad += wrong
            print(f"{c}, {m}: {got[m, c]}" + (f"   WRONG, the originals: {want[c]}" if wrong else "") if check else f"{c}: {got[m, c]}   {m}")
    if check:
        print("ALL PASS" if not bad else f"FAIL: {bad}")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
