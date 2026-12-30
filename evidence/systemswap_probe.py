# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""CALL SYSTEM when the disk in the drive is another one than at power-on.

CLEAN-ROOM: typed commands and the text screen only.

  python3 evidence/systemswap_probe.py --record          the originals -> evidence/systemswap_probe.out
  python3 evidence/systemswap_probe.py --check [MACHINE ...]
"""
import os
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "systemswap_probe.out")
DOS = os.path.join(REPO, "build", "zerobas-dos-720k.dsk")
REFS = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK"]
KEEP = '10 PRINT "KEEP"'
# what it is: the disk at power-on, the disk put in before CALL SYSTEM, whether it starts in MSX-DOS
CASES = {
    "a data disk, stays in": ("data", None, False),
    "a data disk, then an MSX-DOS disk": ("data", "dos", False),
    "a data disk with MSX-DOS's start-up code, then an MSX-DOS disk": ("coded", "dos", False),
    "no disk, then an MSX-DOS disk": (None, "dos", False),
    "MSX-DOS and BASIC, the disk stays in": ("dos", None, True),
    "MSX-DOS and BASIC, then a data disk": ("dos", "data", True),
}


def skipped(machine, case):
    """a turbo R without a disk, or with this MSX-DOS disk, starts its Disk BASIC 2"""
    return machine.startswith("Panasonic_FS-A1GT") and CASES[case][0] in (None, "dos")


def images(folder):
    data = msxrun.disk({"A.BAS": '10 PRINT "HI"\r\n'})
    with open(DOS, "rb") as f:
        dos = f.read()
    got = {}
    for name, content in (("data", data), ("coded", dos[:512] + data[512:]), ("dos", dos)):
        got[name] = os.path.join(folder, name + ".dsk")
        with open(got[name], "wb") as f:
            f.write(content)
    return got


def one(job):
    machine, case = job
    first, then, dos = CASES[case]
    with tempfile.TemporaryDirectory() as d:
        disks = images(d)
        lines = ["", "", "BASIC"] if dos else [""]
        lines.append(KEEP)
        if then:
            new = os.path.join(d, "new.dsk")
            shutil.copyfile(disks[then], new)
            lines.append("!diska {%s}" % new)
        lines += ["CALL SYSTEM", "", "LIST"]
        s = msxrun.session(machine, lines, disks={"a": disks[first]} if first else {}, limit=90, silent=9)
    rows = [x.strip() for x in s.screens[-1] if x.strip()] if s.screens else []
    if "CALL SYSTEM" not in rows:
        return "MSX-DOS, the screen is new" if any(x.startswith("A>") for x in rows) else "? " + " / ".join(rows)
    after = rows[rows.index("CALL SYSTEM") + 1:]
    return " / ".join(x for x in after if not x.startswith("color"))


def main(argv):
    record = argv[0] == "--record"
    machines = REFS if record else argv[1:] or OURS
    jobs = [(m, c) for c in CASES for m in machines if not skipped(m, c)]
    with ThreadPoolExecutor(6) as ex:
        got = dict(zip(jobs, ex.map(one, jobs)))
    if record:
        text = ["# CALL SYSTEM with another disk in the drive than at power-on: what the screen shows after it", "# command: python3 evidence/systemswap_probe.py --record", "# machines: " + ", ".join(REFS)]
        bad = 0
        for c in CASES:
            answers = {got[m, c] for m in machines if (m, c) in got}
            bad += len(answers) != 1 or any(a.startswith("?") for a in answers)
            text.append(f"{c}: {' | '.join(sorted(answers))}")
        print("\n".join(text))
        if bad:
            return "the originals differ or did not answer: nothing recorded"
        with open(OUT, "w") as f:
            f.write("\n".join(text) + "\n")
        return 0
    with open(OUT) as f:
        want = dict(x.rstrip("\n").split(": ", 1) for x in f if not x.startswith("#"))
    wrong = [(m, c, a) for (m, c), a in got.items() if a != want[c]]
    for m, c, a in wrong:
        print(f"FAIL {m}, {c}: {a}, recorded: {want[c]}")
    print(f"systemswap: {len(got)} answers, {len(wrong)} differ")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
