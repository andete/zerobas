#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How Disk BASIC reads a file name when the MSX-DOS 2 kernel runs: blanks, points, long names, directories, in every statement.

    python3 probes/dos2/dos2names_probe.py MACHINE...             measure
    python3 probes/dos2/dos2names_probe.py --check MACHINE...     compare with dos2names_probe.out, or dos2names_220.out when it is no turbo R

A row of the first part: the name, then the file that OPEN ... FOR OUTPUT made with it, or the error's number. The second part is one program on one
disk: each statement, then what it printed and the error's number, 0 for none.
The name is read as 8 and 3 places. Blanks behind a short name end it, as a point does. Behind a full extension the kernels differ: on a turbo R a
blank ends it all, whatever follows, and a letter is an error; kernel 2.20 cuts letters off, and a blank is the error.
A Japanese machine reads a kanji as one character of two bytes. In the last place its first byte is left out, and the second one counts by itself.
A turbo R started with a disk of 720 KB in the drive takes its MSX-DOS 1 mode, so the disk goes in after the start.

CLEAN-ROOM: our own BASIC program in, the printer's output and the disk's image out. No ROM byte is read.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402

NAMES = [
    [
        'Q1.BAS FOO', 'Q2 .BAS', 'Q3 FOO', 'Q4 ', 'Q5  ', 'Q6  .BAS', 'Q7. BAS', 'Q8. ', 'Q9.B AS', 'QA.BA S', 'QB.BAS  FOO', 'QC.BAS A.B.C',
        'QD.BAS ,X', 'QE.BAS,X', 'QF,X', 'QG .B', 'QH . B', 'QI.BAS A B', 'QJ.B  X', 'QK.B FOO', 'QL.BA FOO', 'QM.BASI FOO', 'QN5678901',
        'QO5678901.BAS', 'QP567890 .BAS', 'QQ56789 FOO', 'QR\\X', 'QS.BAS\\X', 'QT.BAS X\\Y', 'QU.BAS ?', 'QV.BAS *', 'QW.BAS A:B', 'QX:B', 'QY.',
        'QZ..B', 'Q1.B.C', 'Q1X .BAS FOO', 'Q2X FOO.BAS', 'Q3X. FOO', 'Q4X.BAS\x01X', 'Q5X.BAS \x01', 'Q6X.BAS "X', 'Q7X.BAS A/B',
        'Q8X.BAS 1234567890123456789', '\\Q9X', '\\Q1Y.BAS FOO', 'A:Q2Y.BAS FOO', 'A:Q3Y FOO', 'Q4Y5678 FOO', 'Q5Y56789 FOO', 'Q6Y5678 .BAS',
        'Q7Y.BAS +', 'Q8Y.BAS .', 'Q9Y .', 'Q1Z .BAS.C', 'Q2Z.BAS (', 'Q3Z(.BAS', 'Q4Z.BAS \\X', 'Q5Z.\\X',
    ], [
        'Q1.BASIC', 'Q2.BASI', 'Q3.B ', 'Q4.BA ', '\\Q5 ', '\\Q6 FOO', 'Q7345678901', 'Q8345678901X', 'Q9345678 ', 'QA345678.BAS FOO',
        'QB345678.BASI', 'A: ', 'A:', ' ', '.', '..', 'QC  FOO BAR', 'QD FO X', 'QE FOO X', 'QF F', 'QG FO.X', 'QH345678FOO X', 'QI345678.B',
        'QJ345678  X', 'QK  .', 'QL. .B', 'QM .BA X', 'QN .BAS  ', 'QO\x00', 'QP.BAS \x00X', 'QR\x00.BAS', 'D\\QS FOO', 'QT .', 'QU ..B', 'QV FOO.',
        'QW.BAS. X', 'QX.BAS X:Y', 'A:QY FOO X', 'QZ345678 FOO.BAS', '.Q1', '..Q2', 'QA+B FOO', 'A:.', 'QB.', 'QC .  ', 'QD FOOX', 'QE.FOOX Y',
        '\\ QG', 'QH/X FOO', 'QI*.X', 'QJ?', 'QK FO*', 'QQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQ',
        'QL.BAS XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX',
        'QM.BAS                                                                      ',
    ], [
        'D\\Q1', 'D\\Q2 ', 'D\\Q3 FOO', 'D\\Q4.BAS FOO', 'D\\Q5.BASIC', 'D\\Q6 .BAS', 'D\\Q7345678X', 'D\\Q8 X\\Y', 'X\\Q9 FOO', 'X\\QA',
        'QB.BAS \\X', 'QC \\X', 'QD.\\X', 'QE.B\\X', 'QF.BASX\\X', 'QG345678X\\X', 'D \\QH', 'DIRECTOR.EXT\\QI', 'DIRECTOR.EXT\\QJ FOO',
        'DIRECTOR.EXT \\QK', 'A:D\\QL', 'A:D\\QM FOO', 'A:\\QN', 'A:\\QO ', 'QP(.BAS',
        'QQ.BAS XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX', 'QR.BAS XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX',
        'QS.BAS XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX',
        'QT.BAS                                                                      ',
        'QU345678                                                                      ',
        'QV                                                                      X', 'QW.BAS X\\Y\\Z', 'QX.BAS ..\\QX', '..\\QY', '.\\QZ',
        'D\\..\\R1', 'D\\.\\R2', 'D\\', 'R3/A', 'R4;A', 'R5.BAS/A', 'A:R6345678X', 'A:R7345678 X', 'R8.BAS:X', 'R9.B:X', 'D\\SA:X', 'D\\SB.BAS X:Y',
        'AB:SC', 'A:SD.BAS X:Y',
    ], [   # kanji: \x95\\ is one, \x88\x9f too; \x82 is a first half
        '\x95\\.TXT', '\x95\\', '\x95\\A.B', 'B\x95\\.B', '\x95\\\x95\\\x95\\\x95\\.C', '\x95\\\x95\\\x95\\\x95\\', 'CCCCCC\x95\\.C', 'DDDDDD\x95\\',
        'EEEEEEE\x95\\.C', 'FFFFFFF\x95\\', '\x95\\ G', 'GGGGGG\x95\\H', 'H.\x95\\', 'I.\x95\\A', 'J.A\x95\\', 'K.AB\x95\\', 'L.ABC\x95\\', 'D\\\x95\\',
        'D\\\x95\\.B', 'D\\MMMMMMM\x95\\', 'D\\\x95\\N.B', '\\\x95\\O', 'A:\x95\\P', 'A:QQQQQQ\x95\\.Q', '\x95\\\x95\\\x95\\RRR', 'SSSSSSS\x88\x9f.B',
        'TTTTTTT\x88\x9f', 'UUUUUU\x88\x9fUUU',
    ], [
        'VVVVVVV\x82.B', 'WWWWWWW\x82', 'XXXXXXX\x82\\B', 'YYYYYYY\x82 B', 'ZZZZZZZ\x82.', 'BB\x82.B', 'CC\x82', 'DD\x82\\B', 'EE.B\x82', 'FF.BB\x82', 'GG.BB\x82 ',
        'A:HHHHHHH\x82.B', 'D\\IIIIIII\x82.B', 'JJJJJJJ\x82.BBB', 'KKKKKKK\x82..B', 'LLLLLLL\x82  .B', 'MMMMMMM\x82\x82.B', 'NNNNNNN\xe5.B', 'OOOOOOO\xe0.B', 'PPPPPPP\x9f.B',
        'QQQQQQQ\xa0.B', 'RRRRRRR\xfc.B', 'SSSSSSS\xfd.B', 'T.BB\x82\\A', 'U\x82 .B', 'V\x82*.B', 'W\x82?',
    ]]
STATEMENTS = [
    'FILES "HELLO.BAS FOO"', 'FILES "HELLO.BAS"', 'FILES "A:"', 'FILES "D\\"', 'FILES "D"', 'FILES "D FOO"', 'FILES "D\\ "', 'FILES ".."',
    'FILES "."', 'FILES "*.*"', 'FILES "*.BAS FOO"', 'FILES "* BAS"', 'FILES "H*"', 'FILES "????????.???"', 'FILES "*.BASIC"', 'FILES ""',
    'FILES " "', 'FILES "A: "', 'FILES "A:HELLO BAS"', 'OPEN "Q1" FOR OUTPUT AS #1:PRINT #1,1:CLOSE', 'NAME "Q1" AS "Q2 TXT"',
    'NAME "Q2.TXT FOO" AS "Q3.TXT BAR"', 'NAME "Q3.TXT" AS "Q4.TEXT"', 'NAME "Q3 TXT" AS "Q5 .T"', 'COPY "HELLO.BAS FOO" TO "Q6.BAS BAR"',
    'COPY "HELLO.BAS" TO "D\\Q7 FOO"', 'COPY "HELLO.BAS" TO "D"', 'COPY "HELLO.BAS" TO "D\\"', 'COPY "H* BAS" TO "Q8 .BAS"', 'KILL "Q6 BAS"',
    'KILL "Q8.BAS FOO"', 'KILL "Q5.T FOO"', 'KILL "Q*.T X"', 'CALL MKDIR("E FOO")', 'CALL MKDIR("F.DIR BAR")', 'CALL MKDIR("G.DIRX")',
    'CALL MKDIR(" G")', 'CALL MKDIR("D\\H ")', 'CALL CHDIR("E.FOO BAR")', 'CALL CHDIR("..")', 'CALL CHDIR("F DIR")', 'CALL CHDIR("\\")',
    'CALL CHDIR("E ")', 'CALL CHDIR("D ")', 'CALL CHDIR(".. ")', 'CALL CHDIR("\\")', 'CALL RMDIR("E FOO")', 'CALL RMDIR("F.DIR X")',
    'CALL RMDIR("D\\ ")', 'BSAVE "Q9.BIN X",&HC000,&HC001', 'BLOAD "Q9 BIN"', 'SAVE "QA.B X"', 'SAVE "QA.B   X"', 'SAVE "QB.   X"',
    'SAVE "QC        FOO"', 'SAVE "QD              FOO"', 'SAVE "QE345678    X"', 'SAVE "QF B   X"', 'LOAD "A B:C"', 'SAVE "CAS :X"', 'SAVE "A B:C"',
    'SAVE "GRP :"', 'SAVE "QG.BAS CAS:"', 'SAVE "A:QH.BAS B:X"', 'SAVE "Q"', 'SAVE "A:Q"', 'SAVE "A:QI345678 "', 'SAVE "A:QJ345678.B"', 'FILES',
    'KILL " "', 'KILL "\\HELLO.BAS X"',
    'OPEN " GRP:" FOR OUTPUT AS #1:CLOSE', 'OPEN "GRP: X" FOR OUTPUT AS #1:CLOSE', 'OPEN "A GRP:" FOR OUTPUT AS #1:CLOSE', 'SAVE " A:R"',
    # a name that begins with 229, the byte of a deleted entry: the entry has 5 in its place
    'A$=CHR$(229)+"AB.X":OPEN A$ FOR OUTPUT AS #1:PRINT #1,1:CLOSE', 'FILES A$', 'OPEN A$ FOR INPUT AS #1:CLOSE', 'NAME A$ AS CHR$(229)+"BC.X"',
    'FILES "?BC.X"', 'COPY CHR$(229)+"BC.X" TO CHR$(229)', 'KILL CHR$(229)+"BC.X"', 'CALL MKDIR(CHR$(229)+"D")', 'CALL CHDIR(CHR$(229)+"D")', 'FILES',
    'CALL CHDIR("..")', 'CALL RMDIR(CHR$(229)+"D")', 'FILES', 'KILL CHR$(229)', 'FILES CHR$(229)',
]


def session(machine, program):
    s = msxrun.session(machine, ["!diska $::dir/a.dsk", 'RUN"T.BAS'], disks={"a": msxrun.disk({"T.BAS": "\n".join(program)})}, limit=900, silent=60,
                       before="diska eject\n")
    out = s.printer.decode("latin-1").replace("\r", "")
    if "END" not in out:
        sys.exit(f"{machine}: the program did not end: {out[-200:]!r}")
    return out, s.disks["a"]


def names(machine, part):
    p = ["10 ON ERROR GOTO 90", '15 CALL MKDIR("D"):CALL MKDIR("DIRECTOR.EXT")',
         f'20 FOR I=1 TO {len(part)}:N$="":READ L:FOR J=1 TO L:READ C:N$=N$+CHR$(C):NEXT:X=0:OPEN N$ FOR OUTPUT AS#1:IF X=0 THEN PRINT#1,"#";I',
         '30 CLOSE:PRINT I;:LPRINT I;X;";":NEXT:LPRINT"END":END', "90 X=ERR:RESUME NEXT"]
    n = 100
    for name in part:
        b = name.encode("latin-1")
        for d in [bytes([len(b)])] + [b[k:k + 45] for k in range(0, len(b), 45)]:
            p.append(f"{n} DATA " + ",".join(map(str, d)))
            n += 1
    out, d = session(machine, p)
    err = {int(a): int(b) for a, b in (x.split() for x in out.split("END")[0].replace("\n", "").split(";") if x.strip())}
    made, todo = {}, [("", d[7 * 512:14 * 512])]
    for where, entries in todo:
        for e in range(0, len(entries), 32):
            z = entries[e:e + 32]
            if z[0] in (0, 0xE5) or z[0] == 0x2E:
                continue
            at = (10 + 2 * (z[26] | z[27] << 8)) * 512
            name = z[:8].decode("latin-1").rstrip() + "." + z[8:11].decode("latin-1").rstrip()
            if z[11] & 16:
                todo.append((where + name + "\\", d[at:at + 1024]))
            elif d[at:at + 1] == b"#":
                made[int(d[at + 1:at + 8].split()[0])] = (where + name).encode("ascii", "backslashreplace").decode()
    return [f"{ascii(n)[:40]:42}{err[i] or made.get(i, '-')}" for i, n in enumerate(part, 1)]


def statements(machine, _):
    p = ["1 ON ERROR GOTO 9000", '2 CALL MKDIR("D"):OPEN "HELLO.BAS" FOR OUTPUT AS #1:PRINT #1,"X":CLOSE']
    for i, t in enumerate(STATEMENTS):
        p += [f'{10 + 10 * i} E=0:LPRINT"@":' + ("L" if t.startswith("FILES") else "") + t, f"{15 + 10 * i} LPRINT E:PRINT E;"]
    out, _ = session(machine, p + ['8000 LPRINT"END":END', "9000 E=ERR:RESUME NEXT"])
    return [t + " => " + " | ".join(y.strip().encode("ascii", "backslashreplace").decode() for y in b.split("\n") if y.strip()) for t, b in zip(STATEMENTS, out.split("END")[0].split("@")[1:])]


def main(argv):
    machines = [a for a in argv if not a.startswith("--")]
    with ThreadPoolExecutor(8) as ex:
        jobs = [[ex.submit(names, m, part) for part in NAMES] + [ex.submit(statements, m, None)] for m in machines]
        got = [[row for j in js for row in j.result()] for js in jobs]
    if "--check" not in argv:
        for i, row in enumerate(got[0]):
            v = [g[i] for g in got]
            print(row if len(set(v)) == 1 else "\n".join(f"{x}   <- {m}" for m, x in zip(machines, v)))
        return 0
    bad = 0
    for m, g in zip(machines, got):
        with open(os.path.join(HERE, "..", "..", "evidence", "dos2names_probe.out" if "MSXTR" in m or "FS-A1" in m else "dos2names_220.out"), encoding="ascii") as f:
            want = [x for x in f.read().split("\n") if x and x[0] != "#"]
        diff = [(a, b) for a, b in zip(want, g) if a != b]
        for a, b in diff:
            print(f"  {m}: {b}\n      the originals: {a}")
        print(f"{m}: {len(g) - len(diff)} of {len(want)} names and statements as on the originals")
        bad += len(diff) + (len(g) != len(want))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
