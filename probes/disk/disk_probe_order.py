# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What a disk statement has done when it stops with an error (gate: diskorder-acceptance): `KILL "N"X` deletes nothing,
`COPY "N" TO "M"X` copies nothing, `PUT #1X` writes nothing, a bad line in a loaded file is reported without a line number.
The whole comparison is evidence/before_error_disk.rows@a5bdd1314; these are the rows that once differed.

Each row: SETUP, the statement, what to print afterwards. Prints `ROW <name> CF=[...] ZB=[...] <verdict>`.
Exit 0 all agree; 1 a divergence; 2 the CF-3300 gave no reading.
Clean-room: typed BASIC in, the text screen out. CF-3300 vs zerobas DISK, each on a private copy of disk/empty720.dsk.
"""
import os, shutil, sys
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl                                    # noqa: E402
import probe_tmp                                    # noqa: E402

F = 'OPEN"N"FOROUTPUTAS#1:PRINT#1,"HI":CLOSE'
R = 'OPEN"N"AS#1:FIELD#1,5ASA$'
SPECS = {
    "kill": (F, 'KILL"N"X', "FILES"), "killmiss": (F, 'KILL"Z"X', "FILES"), "killok": (F + ':COPY"N"TO"M"', 'KILL"N" :A=1', "?A:FILES"),
    "copy": (F, 'COPY"N"TO"M"X', "FILES"), "copyopen": (F + ':OPEN"N"FORINPUTAS#1', 'COPY"N"TO"M"X', "FILES"),
    "copyend": (F, 'COPY"N" :A=1', "?A:FILES"), "put": (R, "PUT#1X", "?LOC(1);LOF(1)"),
    "get": (R, "GET#1X", "?LOC(1);LOF(1)"), "putnum": (R, "PUT#1,3X", "?LOC(1);LOF(1)"),
    "fieldend": (R, "FIELD#1:A=1", "?A;LEN(A$)"), "fieldjunk": ('OPEN"N"FOROUTPUTAS#1', "FIELD#1X", "?LOC(1)"),
    "merge": (F, 'MERGE"N"X', "FILES"), "mergemiss": (F, 'MERGE"Z"X', "FILES"),
    "mergebad": ('OPEN"N"FOROUTPUTAS#1:PRINT#1,"HI:PRINT8":CLOSE', 'MERGE"N":PRINT7', "FILES"),
    "loadbad": (F, 'LOAD"N"', "FILES"), "runbad": (F, 'RUN"N"', "FILES"),
    "lineinput": (F + ':OPEN"N"FORINPUTAS#1', "LINEINPUT#1,A$,B$", "?A$"),
}


def lines(spec):
    return [f"10 {spec[0]}", "15 REM" if spec[1] in ('LOAD"N"', 'RUN"N"') else "15 ON ERROR GOTO 90",
            f"20 {spec[1]}", f"30 {spec[2]}:END", "90 PRINT ERR;ERL:" + ("RESUME NEXT" if spec[1].startswith('MERGE"N":') else "RESUME 30"), "RUN"]


def rows(scr):
    if scr is None:
        return None
    r = [scr[i:i + 40].rstrip() for i in range(0, len(scr), 40)][:-1]
    if "RUN" in r:
        r = r[r.index("RUN") + 1:]
    return " | ".join(x for x in r if x and x.strip() not in ("Ok", "ZB"))


def main():
    only = sys.argv[1:] or list(SPECS)
    bad, blind = [], []
    for name in only:
        got = {}
        for side, m in (("CF", "National_CF-3300"), ("ZB", "zerobas_MSX1_EU_DISK")):
            dsk = probe_tmp.tmp(f"diskorder_{name}_{m}.dsk")
            shutil.copyfile(os.path.join(REPO, "disk", "empty720.dsk"), dsk)
            got[side] = rows(omsx_repl.run_cases(m, [("direct", lines(SPECS[name]))], batch=False,
                                                 diska=dsk, boot=14.0,
                                                 reset=("", "SCREEN 0:WIDTH 40"), step=4.5,
                                                 run_gap=20.0)[0])
        if got["CF"] is None:
            blind.append(name)
            verdict = "NO-REFERENCE"
        elif got["CF"] == got["ZB"]:
            verdict = "SAME"
        else:
            verdict = "DIVERGES"
            bad.append(name)
        print(f"ROW {name} CF=[{got['CF']}] ZB=[{got['ZB']}] {verdict}", flush=True)
    if blind:
        print(f"\nINSTRUMENT FAULT: the CF-3300 gave no reading on {', '.join(blind)}")
        return 2
    print(f"\n{'PASS' if not bad else 'FAIL'}: what a disk statement does before its error "
          f"({len(only) - len(bad)}/{len(only)})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
