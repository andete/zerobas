#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: own BASIC programs on machines emulated in openMSX; only the error numbers and LOF they print are read, and which sectors of an own disk arrived.
"""Where a write error comes out when the last sector of a file on B: still waits in memory and the next statement uses A:.

    python3 probes/disk/heldsector_probe.py --record                the originals with two drives to evidence/heldsector_probe.out
    python3 probes/disk/heldsector_probe.py --check [MACHINE...]    ours against them

Two disks in B:. `protected`: write-protected, an old file goes on. `sector`: a new file, and the header of its first sector is damaged, so that this one cannot be written.
A row: the error of PRINT #1, of the statement, of CLOSE #1 with LOF(1), of CLOSE, then the statement."""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(R, d) for d in ("probes/lib", "tools")]
import dskierr_probe  # noqa: E402
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402

OUT = os.path.join(R, "evidence/heldsector_probe.out")
REFS = ("Philips_NMS_8255", "National_FS-5500F2")
OURS = ("zerobas_MSX2_EU+zerobas-disk-2drives", "zerobas_MSX2_EU_DISK")
FILES = {"ONE.TXT": "ONE\r\n\x1a", "SMALL.TXT": "SMALL\r\n\x1a", "MID.TXT": "MIDDLE\r\n" * 150 + "\x1a", "D.BIN": bytes([0xFE, 0, 0xC0, 15, 0xC0, 0, 0xC0]) + bytes(16)}
STATEMENTS = (
    "REM", 'SAVE "A:S1.BAS"', 'BSAVE "A:S2.BIN",&HC100,&HC110', 'OPEN "A:S3" FOR OUTPUT AS #2',
    'OPEN "A:S4" FOR OUTPUT AS #2:FOR I=1 TO 9:PRINT#2,STRING$(200,65):NEXT', 'OPEN "A:MID.TXT" FOR INPUT AS #2:A$=INPUT$(200,#2)',
    'FILES "A:"', 'KILL "A:SMALL.TXT"', 'KILL "A:NONE"', 'COPY "A:ONE.TXT" TO "A:S5"', 'BLOAD "A:D.BIN"', "X=DSKF(1)", "X=DSKF(2)", 'FILES "B:"',
    'OPEN "B:MID.TXT" FOR INPUT AS #2:A$=INPUT$(200,#2)', 'NAME "A:ONE.TXT" AS "A:ZZ"', 'OPEN "A:MID.TXT" AS #2 LEN=8:FIELD #2,8 AS A$:GET #2,3',
    'SAVE "A:S6",A:OPEN "A:S6" AS #2:LPRINT LOF(2);', 'BSAVE "A:S7",&HC100,&HC110:OPEN "A:S7" AS #2:LPRINT LOF(2);',
)


def damaged(image):
    """The image as DMK, with a wrong checksum in the header of the first free cluster's first sector."""
    def entry(c):
        return (image[512 + c * 3 // 2] | image[513 + c * 3 // 2] << 8) >> 4 * (c & 1) & 0xFFF
    n = 10 + 2 * next(c for c in range(2, 700) if entry(c) == 0)
    disk = bytearray(dskierr_probe.dmk(image, set()))
    track = 16 + n // 9 * (dskierr_probe.TRACK + 128)
    mark = int.from_bytes(disk[track + 2 * (n % 9):track + 2 * (n % 9) + 2], "little") & 0x3FFF
    disk[track + mark + 5] ^= 0xFF
    return bytes(disk)


def run(job):
    machine, kind, i = job
    program = "\r\n".join((
        "1 CLEAR 1500,&HBFFF:MAXFILES=2:ON ERROR GOTO 900", '10 OPEN "B:' + ('NEW.TXT" FOR OUTPUT' if kind == "sector" else 'ONE.TXT" FOR APPEND') + ' AS #1:PRINT#1,STRING$(200,65);STRING$(200,66);STRING$(200,67)',
        "15 LPRINT E;:E=0", "20 " + STATEMENTS[i], "30 LPRINT E;:E=0", "40 CLOSE #1", "50 LPRINT E;LOF(1);:E=0", "60 CLOSE", '70 LPRINT E;"END":END', "900 E=ERR:RESUME NEXT")) + "\r\n\x1a"
    b = probe_tmp.tmp(f"held_{machine.replace('+', '_')}_{kind}{i}") + (".dmk" if kind == "sector" else ".dsk")
    image = msxrun.disk(FILES)
    with open(b, "wb") as f:
        f.write(damaged(image) if kind == "sector" else image)
    if kind == "protected":
        os.chmod(b, 0o444)
    s = msxrun.session(machine, ["SCREEN 0:WIDTH 40:KEY OFF", 'LOAD "PROG.BAS"', "!diskb {%s}" % b, "RUN"], disks={"a": msxrun.disk({**FILES, "PROG.BAS": program})}, limit=260, silent=40)
    got = " ".join(bytes(s.printer).decode("latin1").split())
    if not got.endswith("END"):
        return f"APPARATUS FAILURE: no END in {got[-60:]!r}"
    return got[:-3].strip()


def rows(machines):
    jobs = [(m, kind, i) for kind in ("protected", "sector") for i in range(len(STATEMENTS)) for m in machines]
    with ThreadPoolExecutor(7) as pool:
        got = dict(zip(jobs, pool.map(run, jobs)))
    return {m: [f"{kind:9}  {got[m, kind, i]:30} {STATEMENTS[i]}" for kind in ("protected", "sector") for i in range(len(STATEMENTS))] for m in machines}


def main():
    if sys.argv[1:2] == ["--record"]:
        got = rows(REFS)
        if any("APPARATUS" in x for v in got.values() for x in v) or got[REFS[0]] != got[REFS[1]]:
            for a, b in zip(*got.values()):
                if a != b or "APPARATUS" in a:
                    print(f"{a}\n{b}\n")
            sys.exit("not recorded: the originals differ, or a run did not come to its end")
        with open(OUT, "w") as f:
            f.write(f"# command: python3 probes/disk/heldsector_probe.py --record\n# {' and '.join(REFS)}, the same on both\n" + "\n".join(got[REFS[0]]) + "\n")
        return 0
    with open(OUT) as f:
        want = [x.rstrip("\n") for x in f if x[0] != "#"]
    bad = 0
    for m, got in rows(sys.argv[2:] or OURS).items():
        wrong = [(w, g) for w, g in zip(want, got, strict=True) if w != g]
        for w, g in wrong:
            print(f"WRONG {m}\n  original {w}\n  ours     {g}")
        print(f"heldsector {m}: {len(want) - len(wrong)} of {len(want)} as the originals")
        bad += len(wrong)
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
