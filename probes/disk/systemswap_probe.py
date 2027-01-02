# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""CALL SYSTEM when the disk in the drive is another one than at power-on.

CLEAN-ROOM: typed commands and the text screen only.

  python3 probes/disk/systemswap_probe.py --record          the originals -> evidence/systemswap_probe.out
  python3 probes/disk/systemswap_probe.py --check [MACHINE ...]
"""
import os
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "systemswap_probe.out")
DOS = os.path.join(REPO, "build", "zerobas-dos-720k.dsk")
REFS = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK"]
KEEP = '10 PRINT "KEEP"'
POKE = "POKE &HF346,1"      # "MSX-DOS has been started"
# what it is: the disk at power-on, the disk put in before CALL SYSTEM, whether it starts in MSX-DOS, a line before the swap, a line after it
CASES = {
    "a data disk, stays in": ("data", None, False),
    "a data disk, then an MSX-DOS disk": ("data", "dos", False),
    "a data disk with MSX-DOS's start-up code, then an MSX-DOS disk": ("coded", "dos", False),
    "no disk, then an MSX-DOS disk": (None, "dos", False),
    "MSX-DOS and BASIC, the disk stays in": ("dos", None, True),
    "MSX-DOS and BASIC, then a data disk": ("dos", "data", True),
    "a data disk, then an MSX-DOS disk and the POKE": ("data", "dos", False, "", POKE),
    "a data disk, the POKE, then an MSX-DOS disk right after FILES": ("data", "dos", False, POKE + ":FILES", ""),
    "MSX-DOS and BASIC, then another MSX-DOS disk": ("dos", "second", True, "FILES", ""),
}

# after the POKE the originals differ in whether COMMAND.COM shows its title and asks for the date: each of their answers will do
MAY_DIFFER = [c for c in CASES if "POKE" in c]


def skipped(machine, case):
    """a turbo R without a disk, or with this MSX-DOS disk, starts its Disk BASIC 2"""
    return machine.startswith(("Panasonic_FS-A1GT", "zerobas_MSXTR")) and CASES[case][0] in (None, "dos")


def content(image, name):
    """A file of a 720 KB image."""
    for at in range(7 * 512, 14 * 512, 32):
        if image[at:at + 11] == name:
            cluster, size, data = int.from_bytes(image[at + 26:at + 28], "little"), int.from_bytes(image[at + 28:at + 32], "little"), b""
            while 2 <= cluster < 0xFF0:
                data += image[(14 + 2 * (cluster - 2)) * 512:][:1024]
                pair = int.from_bytes(image[512 + cluster * 3 // 2:][:2], "little")
                cluster = pair >> 4 if cluster & 1 else pair & 0xFFF
            return data[:size]
    raise SystemExit("no %s on the MSX-DOS disk" % name)


def images(folder):
    """`second`: the same MSX-DOS behind other files, so that its directory and its FAT differ from those of `dos`"""
    data = msxrun.disk({"A.BAS": '10 PRINT "HI"\r\n'})
    with open(DOS, "rb") as f:
        dos = f.read()
    empty = os.path.join(folder, "empty.dsk")
    with open(empty, "wb") as f:
        f.write(dos[:512] + msxrun.disk({})[512:])
    second = msxrun.disk({"FILL.DAT": bytes(20000), "COMMAND.COM": content(dos, b"COMMAND COM"), "MORE.DAT": bytes(3000),
                          "MSXDOS.SYS": content(dos, b"MSXDOS  SYS")}, empty)
    got = {}
    for name, image in (("data", data), ("coded", dos[:512] + data[512:]), ("dos", dos), ("second", second)):
        got[name] = os.path.join(folder, name + ".dsk")
        with open(got[name], "wb") as f:
            f.write(image)
    return got


def one(job):
    machine, case = job
    first, then, dos, before, after_swap = (CASES[case] + ("", ""))[:5]
    with tempfile.TemporaryDirectory() as d:
        disks = images(d)
        lines = ["", "", "BASIC"] if dos else [""]
        lines += [KEEP] + [before] * bool(before)
        if then:
            new = os.path.join(d, "new.dsk")
            shutil.copyfile(disks[then], new)
            lines.append("!diska {%s}" % new)
        lines += [after_swap] * bool(after_swap) + ["CALL SYSTEM", "", "LIST"]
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
        text = ["# CALL SYSTEM with another disk in the drive than at power-on: what the screen shows after it", "# command: python3 probes/disk/systemswap_probe.py --record", "# machines: " + ", ".join(REFS)]
        bad = 0
        for c in CASES:
            answers = {got[m, c] for m in machines if (m, c) in got}
            bad += (len(answers) != 1 and c not in MAY_DIFFER) or any(a.startswith("?") for a in answers)
            text.append(f"{c}: {' | '.join(sorted(answers))}")
        print("\n".join(text))
        if bad:
            return "the originals differ or did not answer: nothing recorded"
        with open(OUT, "w") as f:
            f.write("\n".join(text) + "\n")
        return 0
    with open(OUT) as f:
        want = dict(x.rstrip("\n").split(": ", 1) for x in f if not x.startswith("#"))
    wrong = [(m, c, a) for (m, c), a in got.items() if a not in want[c].split(" | ")]
    for m, c, a in wrong:
        print(f"FAIL {m}, {c}: {a}, recorded: {want[c]}")
    print(f"systemswap: {len(got)} answers, {len(wrong)} differ")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
