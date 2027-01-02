#!/usr/bin/env python3
# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: BASIC lines of our own go in, error numbers and file lengths come out (probes/lib/msxrun.py); nothing of a ROM is read.
"""What the next statements answer after SAVE, BSAVE or KILL failed on a sector that can be neither read nor written.

    python3 probes/disk/savefail_probe.py --record            four originals, into evidence/savefail_probe.out
    python3 probes/disk/savefail_probe.py --record2           MSX-DOS 2 (kernel 2.20), into evidence/savefail_dos2.out
    python3 probes/disk/savefail_probe.py --check MACHINE...  these machines against the originals' answer; one with dos2 in its name against kernel 2.20's

Each row is a program of some statements; after each one its error number is printed. File 0 is free again after a SAVE or BSAVE that failed, the
file keeps what was written, and KILL or NAME of a missing file gives error 53, not the error of the statement before."""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "lib"), os.path.join(HERE, "..", "programs"), HERE]
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402
import random_baddisk  # noqa: E402

# REFS2 without the NMS 8250: its disk ROM says "not ready" for a sector that it cannot find, and with that BASIC's error is 70 in place of 69
OUT = os.path.join(HERE, "..", "..", "evidence", "savefail_probe.out")
OUT2, REFS2 = os.path.join(HERE, "..", "..", "evidence", "savefail_dos2.out"), ["Sony_HB-F700P+msxdos2", "Panasonic_FS-A1WSX+ram512k+msxdos2"]
REFS = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Sony_HB-F700P"]
FILES = {"ONE.TXT": "one\r\n", "D.BIN": b"\xFE\x00\xC0\xFF\xC1\x00\xC0" + b"\x55" * 512, "MID.TXT": "0123456789ABCDE\r\n" * 70}
OLD, NEW, FAT = 16, 22, 4       # the bad sector: D.BIN's first, the first free one, the first of the FAT's second copy
ROWS = [(OLD, x.split("|")) for x in (
    'BSAVE"D.BIN",&HC000,&HC8FF|SAVE"S.BAS"|OPEN"D.BIN"AS#1|LPRINT LOF(1);|CLOSE',
    'BSAVE"D.BIN",&HC000,&HC8FF|BSAVE"E.BIN",&HC000,&HC8FF|BLOAD"E.BIN"',
    'BSAVE"D.BIN",&HC000,&HC8FF|CLOSE|SAVE"S.BAS"',
    'BSAVE"D.BIN",&HC000,&HC8FF|OPEN"E.TXT"FOR OUTPUT AS#1|PRINT#1,"A"|CLOSE|NAME"D.BIN"AS"F.BIN"|KILL"F.BIN"',
    'BSAVE"D.BIN",&HC000,&HC07F|SAVE"S.BAS"|CLOSE')]
ROWS += [(NEW, x.split("|")) for x in (
    'SAVE"S.BAS"|SAVE"T.BAS"|OPEN"S.BAS"AS#1|CLOSE',
    'SAVE"S.ASC",A|SAVE"T.BAS"|OPEN"S.ASC"AS#1|CLOSE',
    'SAVE"S.ASC",A|SAVE"S.ASC",A|CLOSE|CLOSE',
    'BSAVE"N.BIN",&HC000,&HC8FF|SAVE"T.BAS"|OPEN"N.BIN"AS#1|LPRINT LOF(1);|CLOSE')]
ROWS += [(FAT, x.split("|")) for x in (
    'KILL"ONE.TXT"|KILL"ONE.TXT"|FILES"ONE.TXT"|NAME"ONE.TXT"AS"X.TXT"',
    'KILL"ONE.TXT"|NAME"NO.TXT"AS"X.TXT"|KILL"NO.TXT"',
    'KILL"ONE.TXT"|COPY"NO.TXT"TO"Y.TXT"|NAME"MID.TXT"AS"D.BIN"',
    'KILL"ONE.TXT"|OPEN"NO.TXT"FOR INPUT AS#1|LOAD"NO.BAS"|BLOAD"NO.BIN"')]


# a disk with one or two free clusters, and a sector of its last cluster: the first error is a full disk, or the closing one is the sector's
ROWS += [((free, bad), [x, 'OPEN"' + x.split('"')[1] + '"AS#1', "LPRINT LOF(1);", "CLOSE", "LPRINT DSKF(0);"]) for free, bad in ((1, 1438), (1, 1439), (2, 1437), (2, 1439)) for x in (
    'SAVE"S.ASC",A', 'SAVE"S.BAS"', 'BSAVE"S.BIN",&HC000,&HCBFF', 'BSAVE"S.BIN",&HC000,&HC07F')]
# from VRAM: the piece that fails leaves nothing of itself, only the 1Ah that closes the file. A piece is as large
# as the free memory, which is not the same everywhere, so of a file with a piece in it only that is asked
ROWS += [((free, 1439 if free < 9 else 1440), [f'BSAVE"S.BIN",0,{n},S', 'OPEN"S.BIN"AS#1', "LPRINT LOF(1)>9;" if free > 9 else "LPRINT LOF(1);", "CLOSE", "LPRINT DSKF(0);"]) for free, n in (
    (1, 2047), (2, 2999), (2, 2040), (5, 9000), (15, 16000), (16, 16376))]

# kept with MSX-DOS 2: what stays behind of a file whose first sector cannot be written. Our entry gives the old length up, where 2.20's has the
# length that was to come; and the file of 8 bytes has its cluster, where 2.20's entry has one that is free
KEPT2 = {(16, 0): "69 0 0 7 0 0 END", ((1, 1438), 2): "69 0 8 0 0 0 0 END"}


def kept(machine, i):
    """our answer to row i that is another than the original's on purpose"""
    bads = [x for x, _ in ROWS]
    return KEPT2.get((bads[i], i - bads.index(bads[i]))) if "dos2" in machine else None


def run(job):
    machine, i = job
    bad, statements = ROWS[i]
    files, padding = dict(FILES), []
    if isinstance(bad, tuple):
        free, bad = bad
        files["FILL"] = b"F" * 1024 * (713 - free - sum(max(1, (len(x) + 1023) // 1024) for x in files.values()))
        padding = [f"{1000 + k} REM {'x' * 50}" for k in range(50)]
    image = msxrun.disk(files)
    path = probe_tmp.tmp(f"savefail{i}{machine.replace('+', '-')}") + ".dmk"
    with open(path, "wb") as f:
        f.write(random_baddisk.unwritable(image, min(bad, 1439)) if bad < 1440 else random_baddisk.unwritable(image, 30))      # 30: a sector of FILL
    program = ["10 CLEAR 900,&HBFFF:MAXFILES=2:ON ERROR GOTO 90"]
    for k, x in enumerate(statements):
        program += [f"{20 + 2 * k} {x}", f"{21 + 2 * k} LPRINT E;:E=0"]
    program += ['80 LPRINT "END":END', "90 E=ERR:RESUME NEXT"] + padding + ["RUN"]
    date = [""] if "3300" in machine or "8020" in machine or "MSX1" in machine else []
    s = msxrun.session(machine, date + ["SCREEN 0:WIDTH 40:KEY OFF", "!diska {%s}" % path] + program, disks={"a": image}, silent=90, limit=600)
    return " ".join(bytes(s.printer).decode("latin1").split())


def answers(machines):
    jobs = [(m, i) for m in machines for i in range(len(ROWS))]
    with ThreadPoolExecutor(8) as ex:
        return dict(zip(jobs, ex.map(run, jobs)))


def record(command, refs, out, names):
    got = answers(refs)
    with open(out, "w") as f:
        f.write(f"# command: python3 probes/disk/savefail_probe.py {command}\n# the bad sector (and how many clusters are free), the statements, and the error after each of them, then END\n")
        for i, n in enumerate(names):
            each = sorted({got[m, i] for m in refs})
            if len(each) != 1 and refs == REFS or not all(each):
                print("the originals differ:", n, {m: got[m, i] for m in refs})
                return 1
            f.write(f"{n} = {' or '.join(each)}\n")       # with 2.20 a second SAVE "S.ASC",A works, which ends a program: no END
    return 0


def main(argv):
    names = [f"{b if isinstance(b, int) else '%d free, %d' % b:2} {'|'.join(s)}" for b, s in ROWS]
    if argv == ["--record"]:
        return record(argv[0], REFS, OUT, names)
    if argv == ["--record2"]:
        return record(argv[0], REFS2, OUT2, names)
    if argv[:1] != ["--check"] or not argv[1:]:
        print(__doc__)
        return 2
    got, bad = answers(argv[1:]), 0
    for m in argv[1:]:
        want = [x.rsplit(" = ", 1) for x in open(OUT2 if "dos2" in m else OUT).read().splitlines() if x[:1] != "#"]
        if [n for n, _ in want] != names:
            print("the recorded rows are not these: record again")
            return 1
        wrong = [(n, a, got[m, i]) for i, (n, a) in enumerate(want) if got[m, i] not in a.split(" or ") + [kept(m, i)]]
        for n, a, b in wrong:
            print(f"{m}: {n}\n    original {a}\n    ours     {b}")
        bad += len(wrong)
        print(f"savefail: {m}: {len(want) - len(wrong)} of {len(want)} as the originals")
    return bad != 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
