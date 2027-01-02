"""The order in which several open files are closed, on the originals and on ours.

CLEAN-ROOM: our own program opens three files and writes one line to each; a file gets its first cluster when it is closed, so the clusters
in the disk's directory afterwards show the order. The turbo R writes the last file's entry later: cluster 0 there, so it counts as the last.
Only that directory, on our own blank disk, is read.

  python3 probes/cartridge/closeorder_probe.py --record     the originals -> evidence/closeorder_probe.out
  python3 probes/cartridge/closeorder_probe.py --check [OURS ...]
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "closeorder_probe.out")
REFS = ["Philips_VG_8020+Sony_HBD-F1", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_JP_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSXTR_JP_DISK"]
WAYS = ["CLOSE", "CLEAR", "RUN 60", "NEW", "END", "MAXFILES=1", "CLOSE#3,#1,#2"]


def clusters(image):
    """The files of a disk image by first cluster: their numbers."""
    def word(at):
        return image[at] | image[at + 1] << 8
    root = (word(14) + image[16] * word(22)) * 512
    entries = [image[root + 32 * k:root + 32 * k + 32] for k in range(word(17))]
    return " ".join(e[:8].decode("latin-1").strip() for e in sorted((e for e in entries if e[0] not in (0, 0xE5)), key=lambda e: e[26] | e[27] << 8 or 65536))


def one(machine):
    groups = [["", "10 MAXFILES=3"] + [f'{10 + 10 * n} OPEN"F{n}"FOROUTPUTAS#{n}' for n in (1, 2, 3)] +
              ["50 PRINT#2,2:PRINT#3,3:PRINT#1,1:" + how, "60 END", "RUN"] for how in WAYS]
    return [f"{how}: " + clusters(msxrun.session(machine, g, disks={"a": msxrun.disk({})}, limit=60).disks["a"]) for how, g in zip(WAYS, groups)]


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    with ThreadPoolExecutor(5) as ex:
        got = dict(zip(machines, ex.map(one, machines)))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/cartridge/closeorder_probe.py --record\n")
            for m in machines:
                f.write(f"== {m}\n" + "\n".join(got[m]) + "\n")
        print(open(OUT).read())
        return 0
    want = {tuple(x.rstrip("\n").split("\n")[1:]) for x in open(OUT).read().split("== ")[1:]}
    bad = [m for m in machines if tuple(got[m]) not in want]
    for m in bad:
        print("BAD", m, *got[m], sep="\n  ")
    print(f"closeorder: {len(machines) - len(bad)} of {len(machines)} as the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
