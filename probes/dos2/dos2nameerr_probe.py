#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which error Disk BASIC 2 gives for a wrong file name, and what it has done by then.

    python3 probes/dos2/dos2nameerr_probe.py --record MACHINE...    write dos2nameerr_probe.out
    python3 probes/dos2/dos2nameerr_probe.py --check MACHINE...     compare: a turbo R with the turbo R's part, any other with kernel 2.20's

The first part: a name, and the error's number in each of the statements in STATEMENTS, 0 for none. The disk has the files T.TXT and A and the
directory SUB; there is no NOD and no drive H: or Z:.
The second part: statements in ORDER, each with the error's number and what it prints behind it: LOC and LOF of number 1 after a GET or PUT that is
followed by something wrong, the names that are left, or the bytes that were read.

CLEAN-ROOM: our own BASIC programs in, the printer's output out. No ROM byte is read.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dos2names_probe import session  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "dos2nameerr_probe.out")
NAMES = [
    '.DAT', '.', '..', '.*', '..\\A', '.\\A', '.\\.DAT', '.A B', 'A:.DAT', 'A:.', 'A:..\\A', 'H:A', 'H:', 'H:.DAT', 'H:ABC.DAT.', 'H:A*B',
    'H:A.DATX', 'H:A\\B', 'H:A?', 'Z:A', 'NOD\\A', 'NOD\\A.DAT.', 'NOD\\A..B', 'NOD\\*', 'NOD\\.DAT', 'SUB\\', 'SUB\\.DAT', 'ABC.DATX', 'ABC.DAT*',
    'ABC.DATX*', 'ABC.DAT?', 'ABC.DATXYZ?', 'ABCDEFGHIJ*', 'ABCDEFGH*', 'ABCDEFGH*.DAT', 'AB CD*', 'AB .DAT*', 'AB.D *', 'AB.DAT *', 'A.B.C',
    'A.DAT.', 'A..B', '', 'A\\', 'T.TXT\\X', 'A+B', 'A=B', 'A;B', 'A,B', 'A/B', 'A:B:C', '1:A', 'AB:C', '*', '*.*', '*A.B', 'A*B.C?D', '?', 'T?TXT',
    'H:A..B', 'H:.*', 'H:..', 'H:.', 'Z:.DAT', 'Z:A..B', 'H:NOD\\A..B', 'H:NOD\\.DAT', 'H:A B.C', 'H:AB.C D', 'H:A+B', 'A:.*', '.DATX', '.D ',
    '.D E', '. ', '.. ', '.\\', '..\\', '\\.DAT', '\\T.TXT', '\\', 'A:\\.X', 'A:', 'A.', 'A .', 'AB.C.*', 'SUB\\A..B', 'SUB\\.*', 'SUB',
    'SUB\\..\\T.TXT', 'SUB\\..', 'NOD\\A B', 'NOD\\A.B C', 'N..D\\A', 'N.O.D\\A', 'NO D\\A', 'NOD\\ABC.DATX', 'NOD\\ABC.DAT*', 'NOD\\A+B', '.SUB\\A',
    'T.TXT ', 'T .TXT', 'T.TXTX', 'T.TXT*',
]
STATEMENTS = [
    'KILL N$', 'OPEN N$ FOR INPUT AS#1', 'OPEN N$ FOR OUTPUT AS#1', 'OPEN N$ FOR APPEND AS#1', 'OPEN N$ AS#1', 'NAME N$ AS "NEW.X"',
    'NAME "T.TXT" AS N$', 'COPY N$ TO "NEW.X"', 'COPY "T.TXT" TO N$', 'FILES N$', 'BLOAD N$', 'BSAVE N$,&HC000,&HC001', 'CALL MKDIR(N$)',
    'CALL CHDIR(N$)', 'CALL RMDIR(N$)',
]
# (what comes first, the statement, what is printed after it)
R = 'OPEN"R"AS#1 LEN=8:FIELD#1,8 AS F$:GET#1,1'
D = 'CALL MKDIR("D1"):CALL MKDIR("D2")'
HEX = 'FOR Q=1 TO LEN(A$):LPRINT HEX$(ASC(MID$(A$,Q,1)));".";:NEXT'
ORDER = [(R, x, "LPRINT LOC(1);LOF(1);F$;") for x in ("GET#1,2", "GET#1,2)", "GET#1)", "PUT#1,3", "PUT#1,3)", "PUT#1)", "PUT#1,", "GET#1,0)")]
ORDER += [("", x, "") for x in ('LFILES"K"', 'LFILES"K")', 'LFILES"K",', 'LFILES"K",L', 'LFILES"K",L)', 'LFILES"Q")')]
ORDER += [("", x, 'FILES"L"') for x in ('KILL"K")', 'NAME"K"AS"L")', 'NAME"K"A S"L"', 'NAME"K" A  S "L"')] + [(R, "FIELD#1,3 A S X$", "LPRINT X$;")]
ORDER += [(f'OPEN"{f}.DAT"AS#1', x, "") for f in "ABC" for x in (
    'OPEN"*.DAT"AS#2', 'OPEN"*.DAT"FOR INPUT AS#2', 'OPEN"*.DAT"FOR OUTPUT AS#2', 'OPEN"?.DAT"FOR APPEND AS#2', 'OPEN"B*.DAT"AS#2', 'OPEN"*.X"AS#2',
    'BSAVE"*.DAT",&HC000,&HC001', 'BLOAD"*.DAT"', 'SAVE"*.DAT"', 'SAVE"Q?.X"', 'MERGE"*.DAT"')]
ORDER += [(D, f'CALL RMDIR("{x}")', 'FILES"D1":FILES"D2"') for x in ("*", "D*", "K*", "K", "D?", "Q*")] + [("", 'CALL RMDIR("*")', "")]
ORDER += [(f'Z$={z}:OPEN"Z"FOR OUTPUT AS#1:PRINT#1,Z$;:CLOSE:OPEN"Z"FOR INPUT AS#1', x, HEX) for z in ('CHR$(0)+"AB"', 'CHR$(0)+CHR$(0)+"C"', '"A"+CHR$(0)+"C"')
          for x in ("A$=INPUT$(1,#1)", "INPUT#1,A$", "LINE INPUT#1,A$", "A$=STR$(EOF(1))+INPUT$(1,#1)", "INPUT#1,A:A$=INPUT$(1,#1)")]


def names(machine, statement):
    p = ['10 MAXFILES=1:ON ERROR GOTO 90:CALL MKDIR("SUB"):GOSUB 70:OPEN"A"FOR OUTPUT AS#1:PRINT#1,"A":CLOSE',
         '20 READ N$:IF N$="END" THEN LPRINT"END":END', '25 E=0:PRINT".";', "30 IF DSKF(0)<0 THEN 20", f"40 {statement}",
         '50 CLOSE:F=E:LPRINT F;:IF F=0 THEN CALL CHDIR("\\"):KILL"T.TXT":GOSUB 70', "60 GOTO 20", '70 OPEN"T.TXT"FOR OUTPUT AS#1:PRINT#1,"T":CLOSE:RETURN',
         "90 E=ERR:RESUME NEXT"]
    out, _ = session(machine, p + [f'{100 + i} DATA "{n}"' for i, n in enumerate(NAMES)] + ["900 DATA END"])
    return out.split("END")[0].split()


def order(machine, part):
    p = ["10 CLEAR 600:MAXFILES=2:ON ERROR GOTO 90:GOTO 100", "90 E=ERR:RESUME NEXT",
         '50 CLOSE:X$="":A$="":KILL"L"', '51 KILL"Q*.X"', '52 CALL RMDIR("D1")', '53 CALL RMDIR("D2")',
         '54 OPEN"K"FOR OUTPUT AS#1:PRINT#1,"k":CLOSE:OPEN"R"AS#1 LEN=8:FIELD#1,8 AS F$:LSET F$="r1":PUT#1,1:LSET F$="r2":PUT#1,2:CLOSE',
         '55 FOR I=1 TO 3:OPEN CHR$(64+I)+".DAT"FOR OUTPUT AS#1:CLOSE:NEXT:RETURN']
    for i, (first, statement, then) in enumerate(part):
        n = 100 + 10 * i
        p += [f"{n} GOSUB 50", f"{n + 1} {first or 'REM'}", f'{n + 2} E=0:PRINT".";:LPRINT"@";', f"{n + 3} {statement}", f'{n + 4} LPRINT"=>";E;:E=0',
              f"{n + 5} {then.replace('FILES', 'LFILES') or 'REM'}", f"{n + 6} IF E THEN LPRINT E;"]
    out, _ = session(machine, p + ['9000 LPRINT"END":END'])
    return [" ".join(x.split()) for x in out.split("END")[0].split("@")[1:]]


def measure(machines):
    with ThreadPoolExecutor(8) as ex:
        jobs = [([ex.submit(names, m, s) for s in STATEMENTS], [ex.submit(order, m, ORDER[k:k + 25]) for k in range(0, len(ORDER), 25)]) for m in machines]
        done = []
        for a, b in jobs:
            table = [j.result() for j in a]
            for s, t in zip(STATEMENTS, table):
                if len(t) != len(NAMES):
                    sys.exit(f"{s}: {len(t)} answers for {len(NAMES)} names")
            done.append([f"{n!r:18}" + "".join(f"{x:>4}" for x in row) for n, row in zip(NAMES, zip(*table))]
                        + [f"{f + ' : ' if f else ''}{s} {x}" for (f, s, _), x in zip(ORDER, [x for j in b for x in j.result()])])
    return done


def main(argv):
    machines = [a for a in argv if not a.startswith("--")]
    got = measure(machines)
    if "--record" in argv:
        with open(OUT, "w", encoding="ascii") as f:
            f.write("# command: python3 probes/dos2/dos2nameerr_probe.py --record " + " ".join(machines) + "\n# the columns: " + " | ".join(STATEMENTS) + "\n")
            for m, g in zip(machines, got):
                f.write(f"== {m}\n" + "\n".join(g) + "\n")
        return 0
    with open(OUT, encoding="ascii") as f:
        kinds = {p.split("\n")[0]: p.rstrip("\n").split("\n")[1:] for p in f.read().split("== ")[1:]}
    bad = 0
    for m, g in zip(machines, got):
        want = next(v for k, v in kinds.items() if ("FS-A1" in k) == ("MSXTR" in m))
        diff = [(a, b) for a, b in zip(want, g) if a != b]
        for a, b in diff:
            print(f"  {m}: {b}\n      the original: {a}")
        print(f"{m}: {len(g) - len(diff)} of {len(want)} rows as on the original")
        bad += len(diff) + (len(g) != len(want))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
