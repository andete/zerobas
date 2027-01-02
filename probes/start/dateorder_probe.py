# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The date question at start-up: its text, and what each typed date gives, on machines of three date orders.

CLEAN-ROOM: typed keys, the text screen, and the date in the directory entry of a file saved afterwards.

  python3 probes/start/dateorder_probe.py --record          the originals -> evidence/dateorder_probe.out
  python3 probes/start/dateorder_probe.py --check           ours: the day first and the year first
  python3 probes/start/dateorder_probe.py --check-foreign   our disk ROM in original machines of the three orders
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "dateorder_probe.out")
REFS = {"month first": ["Philips_VG_8020+Sony_HBD-F1", "Philips_VG_8020+Philips_NMS_1200"],
        "day first": ["Sony_HB-75P+Sony_HBD-F1", "Toshiba_HX-10+Philips_NMS_1200"],
        "year first": ["Sony_HB-10+Sony_HBD-F1", "Sony_HB-10+Philips_NMS_1200", "National_CF-3300"]}
OURS = {"zerobas_MSX1_EU+zerobas-disk": "day first", "zerobas_MSX1_JP_DISK": "year first"}
FOREIGN = {"Philips_VG_8020+zerobas-disk": "month first", "Sony_HB-75P+zerobas-disk": "day first", "Sony_HB-10+zerobas-disk": "year first"}
TYPED = """
1-2-3 1-2-83 13-2-85 2-13-85 85-2-13 12-25 25-12 12-85 85-12 2085-2-3 1985-2-3 2-3-1985 2-3-2085 29-2-84 84-2-29 2-29-84 29-2-85 85-2-29 2-29-85
1/2/83 1.2.83 83/1/2 83.1.2 83/2.1 1-2/83 1/2-83 1-2.83 1.2/83 83-1/2 83/1-2 83.1/2 1-2/1985 1,2,83 1:2:83
85-2 85-2- 2-13- 1-2- 1/2/ 1-2/ 1-2. 1-2-x 1-2--83 1 1-2 1-2-79 1-2-80 79-1-2 80-1-2 99-12-31 31-12-99 12-31-99 1980-1-1 2099-12-31 1979-12-31 2100-1-1
0-1-85 85-0-1 85-1-0 0-1-1 1-2-0 1-2-00 1-2-000 0-1-2 000-1-2 01-02-85 001-2-85 1-002-85 1-02-085 1-2-0085 5-2-3 005-2-3 5-002-3 85-2-003
1-2-83x 1-2x 12-255 12-255-85 1-234 1-2-198 1-2-100 100-1-2 1-2-20855 19855-2-3 1-2:85 1x2-85 1-2-3-4 85-2-3x 85-2-333 85-2-3- X
""".split() + ["", " 1-2-83", "1-2-83 ", "1 -2-85", "1- 2-85", "85 2 3", "85-2-28 "]
SCRIPT = """set throttle off
after time 14 {
  binary scan [debug read_block VRAM [expr {[debug read memory 0xFCAF] ? 0x1800 : 0}] 80] H* dor_h
  puts $::out $dor_h; puts $::out @@
  type "%s\\r"
  after time 4 { puts $::out [get_screen]; puts $::out @@; type "SAVE\\"Q\\"\\r"; after time 8 exit }
}
"""
IMAGE = msxrun.disk({"A": "x"})


def one(job):
    machine, typed = job
    r = msxrun.start(machine, SCRIPT % typed, disks={"a": IMAGE}, timeout=60)
    codes, screen = r.out.split("@@")[:2]
    b, image = bytes.fromhex(codes.strip()), r.disks["a"]
    start = b.find(b"Enter")
    asked = "".join(chr(x) if 32 <= x < 127 else f"<{x:02X}>" for x in b[start:b.find(b":", start) + 1]) if start >= 0 else "no question"
    for e in range(7 * 512, 14 * 512, 32):
        if image[e:e + 11] == b"Q          ":
            d = int.from_bytes(image[e + 24:e + 26], "little")
            return asked, f"{1980 + (d >> 9)}-{d >> 5 & 15}-{d & 31}"
    return asked, "asks again" if "nvalid date" in screen else "?"


def ask(machines):
    jobs = [(m, t) for m in machines for t in TYPED]
    with ThreadPoolExecutor(9) as ex:
        return dict(zip(jobs, ex.map(one, jobs)))


def main(argv):
    if argv[0] == "--record":
        got = ask([m for ms in REFS.values() for m in ms])
        text = ["# The date question at start-up and what each typed date gives (the date a file saved afterwards has; 1984-1-1 is the date kept)",
                "# command: python3 probes/start/dateorder_probe.py --record", *(f"# {k}: {', '.join(ms)}" for k, ms in REFS.items())]
        for i, key in enumerate(["the question", *TYPED]):
            row = []
            for ms in REFS.values():
                answers = {got[m, TYPED[0]][0] if i == 0 else got[m, key][1] for m in ms}
                if len(answers) != 1 or "?" in answers:
                    return f"{key!r}: the originals differ or gave nothing: {answers}"
                row.append(answers.pop())
            text.append(" | ".join([key if i == 0 else f'"{key}"', *row]))
        with open(OUT, "w") as f:
            f.write("\n".join(text) + "\n")
        print(f"{len(TYPED)} dates recorded")
        return 0
    ours = FOREIGN if argv[0] == "--check-foreign" else OURS
    with open(OUT) as f:
        rows = [x.rstrip("\n").split(" | ") for x in f if x[0] != "#"]
    got, bad = ask(ours), 0
    for m, order in ours.items():
        n = 1 + list(REFS).index(order)
        for row in rows:
            want = row[n]
            have = got[m, TYPED[0]][0] if row[0] == "the question" else got[m, row[0][1:-1]][1]
            if have != want:
                bad += 1
                print(f"FAIL {m}, {row[0]}: {have}, on the originals {want}")
    print(f"dateorder: {len(ours) * len(rows)} answers, {bad} differ")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
