#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: BASIC lines and a boot sector of our own; the text screen and published work-area cells after the start. No ROM or DOS file is read.
"""The screen MSX-DOS 2 starts in.

    python3 probes/dos2/dos2screen_probe.py --record                three originals, to evidence/dos2k_screen.out
    python3 probes/dos2/dos2screen_probe.py --check [MACHINE...]    ours against them

stored: BASIC stores a screen in the clock chip (SET SCREEN); the power goes off and on with an MSX-DOS 2 disk in the drive. boot: our boot sector prints HI, some after
changing the screen. system: CALL SYSTEM from a screen of BASIC's. The answer: SCRMOD, LINLEN, FORCLR, BAKCLR, BDRCLR, CNSDFG and the first three rows at A>.
The system files are zerobas-dos's (as random_msxdos2.py)."""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(R, d) for d in ("probes/programs", "probes/lib", "tools")]
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402
import random_msxdos2  # noqa: E402

REFS = ["Philips_NMS_8250+msxdos2", "Panasonic_FS-A1WSX+ram512k+msxdos2", "Panasonic_FS-A1GT"]
OURS = {"Philips_NMS_8250+zerobas-dos2": 0, "zerobas_MSX2_EU+zerobas-dos2+zerobas-disk": 0, "zerobas_MSX2P_JP_DISK+zerobas-dos2": 1, "zerobas_MSXTR_JP_DISK": 2}
OUT = os.path.join(R, "evidence", "dos2k_screen.out")
CELLS = "!mr_note [format {{scr%d w%d colours %d,%d,%d keys %d}} {}]".format(" ".join(f"[peek 0x{a:X}]" for a in (0xFCAF, 0xF3B0, 0xF3E9, 0xF3EA, 0xF3EB, 0xF3DE)))
ROWS = [("stored", "nothing", ""), ("stored", "80 columns", "SCREEN 0:WIDTH 80:COLOR 1,7,5:SET SCREEN"), ("stored", "30 columns", "SCREEN 0:WIDTH 30:KEY OFF:SET SCREEN"),
        ("stored", "SCREEN 1", "SCREEN 1:WIDTH 20:COLOR 15,1,1:SET SCREEN"),
        ("boot", "HI", ""), ("boot", "60 columns", "ld a,60\n ld (0F3AEh),a\n call 6Ch"), ("boot", "SCREEN 1", "ld a,20\n ld (0F3AFh),a\n call 6Fh"),
        ("system", "80 columns", "SCREEN 0:WIDTH 80:COLOR 1,7,5"), ("system", "SCREEN 1", "SCREEN 1:WIDTH 20")]


def bootcode(code, tag):
    src = probe_tmp.tmp(f"dos2screen-{tag}")
    with open(src, "w") as f:
        f.write(f" org 0C030h\n ret c\n {code}\n ld a,'H'\n call 0A2h\n ld a,'I'\n call 0A2h\n or a\n ret\n")
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", src, src + ".bin"], check=True)
    return open(src + ".bin", "rb").read()


def run(job):
    machine, (kind, _, what) = job
    disk = bytearray(random_msxdos2.disk())
    disk[0x20:0x2B] = b"VOL_ID\0\x12\x34\x56\x78"          # a turbo R starts MSX-DOS 2 only with this
    before = ""
    if kind == "boot":
        code = bootcode(what, "".join(c for c in f"{machine}{ROWS.index(job[1])}" if c.isalnum()))
        disk[0:3], disk[0x1E:0x20], disk[0x30:0x30 + len(code)] = b"\xEB\xFE\x90", b"\x18\x10", code      # C01Eh: over VOL_ID to C030h
        lines = [CELLS]
    elif kind == "stored":
        before = "diska eject\n"
        lines = ([what] if what else []) + ["!diska $::dir/a.dsk; set power off; set power on", CELLS]
    else:
        lines = ["BASIC", what, "CALL SYSTEM", CELLS]
    s = msxrun.session(machine, lines, disks={"a": bytes(disk)}, before=before, limit=90, silent=9)
    top = [x.strip() for x in s.screens[-1] if x.strip()][:3] if s.screens else []
    if kind == "system":
        top = [x for x in top if x.startswith("A>")][:1]
    return " ".join(s.notes.split()) + " | " + " | ".join(top)


def main(argv):
    record = argv[:1] == ["--record"]
    names = REFS if record else argv[1:] or list(OURS)
    jobs = [(m, r) for m in names for r in ROWS]
    with ThreadPoolExecutor(7) as pool:
        got = [f"{m}: {r[0]}, {r[1]}: {a}" for (m, r), a in zip(jobs, pool.map(run, jobs))]
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/dos2/dos2screen_probe.py --record\n" + "\n".join(got) + "\n")
    want = open(OUT).read().split("\n")
    bad = 0
    for line, (m, r) in zip(got, jobs):
        ref = line if record else REFS[OURS[m]] + line[len(m):]
        right = ref in want and ("A>" in line or "MSX-DOS" in line)
        bad += not right
        if record or not right:
            print(line if right else f"WRONG {line}\n      {next((w for w in want if w.startswith(ref[:len(ref) - len(line.split(': ', 2)[2])])), '')}")
    print(f"dos2screen: {len(got)} starts, {bad} wrong")
    return bad > 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
