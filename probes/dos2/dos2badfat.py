#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2badfat.py -- Disk BASIC 2 on a disk whose FAT cannot be read in one place: kernel 2.20 (recorded) and ours.

    python3 probes/dos2/dos2badfat.py --record      kernel 2.20, to evidence/dos2k_badfat_220.out
    python3 probes/dos2/dos2badfat.py --check       our kernel (the extension zerobas-dos2, build/dos2.rom) against it

The first sector of the first FAT cannot be read, that of both FATs, or the second sector of both. With a volume id the second FAT
keeps what a deleted file had, so that after a KILL it is no copy of the first. The programs count the free
clusters, read, load, write, delete and copy. Both kernels run on the same machine, a Philips NMS 8250. CLEAN-ROOM: our own
programs and disk; what comes back is the printer's output.
"""
import concurrent.futures
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.join(ROOT, "probes", "disk")]
ARGS, sys.argv = sys.argv[1:], sys.argv[:1]
import dskierr_probe  # noqa: E402
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402

OUT = os.path.join(ROOT, "evidence", "dos2k_badfat_220.out")
LINE = "THE QUICK BROWN FOX 0123456789 ABCDEFGHI\n"
IMAGE = msxrun.disk({"T.TXT": LINE * 100, "B.BIN": b"\xfe\x00\xa0\xff\xa7\x00\xa0" + bytes(2048), "K.TXT": "K\n", "S.TXT": "SMALL,1\n"})
BAD = {"first": {1}, "both": {1, 4}, "both, second sector": {2, 5}, "first, volume id": {1}, "first, second sector, volume id": {2}}
COUNT = ["A=DSKF(0)", 'LPRINT S;"D";A']
PROGRAMS = {
    "DSKF": COUNT,
    "INPUT$": ['OPEN"T.TXT"FOR INPUT AS#1', "A$=INPUT$(200,#1)", "LPRINT S;LOF(1);LEFT$(A$,5)", "CLOSE"],
    "BLOAD": ['BLOAD"B.BIN"'],
    "PRINT#": ['OPEN"N.TXT"FOR OUTPUT AS#1', 'PRINT#1,"HELLO"', "CLOSE", 'OPEN"N.TXT"FOR INPUT AS#1', "INPUT#1,A$", "LPRINT S;A$", "CLOSE"] + COUNT,
    "KILL": ['KILL"K.TXT"'] + COUNT,
    "KILL, SAVE": ['KILL"K.TXT"', 'SAVE"N.BAS"'] + COUNT,
    "COPY": ['COPY"S.TXT"TO"V.TXT"', 'OPEN"V.TXT"FOR INPUT AS#1', "LINE INPUT#1,A$", "LPRINT S;A$", "CLOSE"],
}


def one(job):
    machine, bad, name = job
    lines = ["10 CLEAR 1500,&H9FFF:SCREEN 0:WIDTH 37:ON ERROR GOTO 900"]
    lines += [f"{100 + 10 * i} S={i}:{s}" for i, s in enumerate(PROGRAMS[name], 1)]
    lines += ['800 LPRINT"done":PRINT"x":END', '900 PRINT S:LPRINT S;"E";ERR:RESUME NEXT']
    path = probe_tmp.tmp("".join(c for c in machine + bad + name if c.isalnum())) + ".dmk"
    with open(path, "wb") as f:
        f.write(dskierr_probe.dmk(IMAGE[:0x20] + b"VOL_ID\0\x12\x34\x56\x78" + IMAGE[0x2B:] if "volume" in bad else IMAGE, BAD[bad]))
    s = msxrun.session(machine, ['LOAD"P.BAS"', "!diska {%s}" % path, "RUN"], disks={"a": msxrun.disk({"P.BAS": "\n".join(lines) + "\n"})},
                       silent=22, limit=300, timeout=120)
    rows = [" ".join(x.split()) for x in s.printer.decode("latin-1").replace("\r", "").split("\n")]
    return f"{bad}: {name}: " + "; ".join(x for x in rows if x)


def main():
    if ARGS not in (["--record"], ["--check"]):
        raise SystemExit(__doc__)
    machine = "Philips_NMS_8250+" + ("msxdos2" if ARGS == ["--record"] else "zerobas-dos2")
    with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("DOS2_JOBS", 3)) + 2) as ex:
        got = list(ex.map(one, [(machine, b, p) for b in BAD for p in PROGRAMS]))
    short = [x for x in got if not x.endswith("done")]
    if ARGS == ["--record"]:
        if short:
            raise SystemExit("cut short, nothing recorded: " + str(short))
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/dos2/dos2badfat.py --record; kernel 2.20, Philips_NMS_8250 with msxdos2\n" + "\n".join(got) + "\n")
        print("\n".join(got))
        return 0
    want = [x for x in open(OUT).read().split("\n") if x and x[0] != "#"]
    wrong = [(a, b) for a, b in zip(want, got) if a != b]
    for a, b in wrong:
        print(f"2.20: {a}\nnow:  {b}")
    print(f"a FAT that cannot be read: {len(want)} programs, {len(wrong)} not as 2.20")
    return 1 if wrong or len(want) != len(got) else 0


if __name__ == "__main__":
    sys.exit(main())
