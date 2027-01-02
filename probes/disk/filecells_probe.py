#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which published cells hold the state of the open files: the channel in use (PTRFIL), its mode and device (the file block), and
where PRINT goes (PRTFLG).

CLEAN-ROOM: black box. BASIC lines are typed; read are published RAM cells and the text on the screen. A cell is read while a
channel is in use by an expression inside the statement, or by a USR routine of our own that copies it. No ROM byte is read.

usage: filecells_probe.py [MACHINE ...] [=GROUP ...]
       filecells_probe.py --check [MACHINE]     (filecells-acceptance: ours against the references' answers in EXPECT)
"""
import os
import sys

sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("basic",)]
import runcells_probe as R
Q = "PEEK(&HF864)+256*PEEK(&HF865)"          # PTRFIL
W = "1 DEF FNW(A)=PEEK(A)+256*PEEK(A+1):DEF FNB(N)=FNW(FNW(&HF860)+2*N)"
D = "FOR I=0 TO 8:PRINT PEEK(FNB(N)+I);:NEXT:PRINT"
T = ["NEW", W, "2 ON ERROR GOTO 90", "90 P=FNW(&HF864):CLOSE:PRINT ERR;ERL;P-FNB(1);PEEK(&HF416):END"]
N = ["NEW", W.replace("1 DEF", "1 MAXFILES=2:DEF"), "2 ON ERROR GOTO 90", "90 PRINT ERR;ERL;FNW(&HF864);PEEK(&HF416):CLOSE:END",
     '10 OPEN"T"FOR OUTPUT AS#1:PRINT#1,"ABCDEFGH":PRINT#1,"Z":CLOSE']
R.CELLS = {"PTRFIL": 0xF864, "PRTFLG": 0xF416}
R.PRE = "catch {diska ramdsk}; set printerlogfilename /dev/null; plug printerport logger"
R.GROUPS = {
    # files 1 and 2: "T" holds ABCDEFGH and Z. X says where a byte went: the length of file 1, or the screen.
    "a read inside PRINT#": N + ['20 OPEN"T"FOR INPUT AS#2:OPEN"U"FOR OUTPUT AS#1', '30 PRINT#1,INPUT$(1,#2);"XX";:PRINT LOC(1);LOF(1);"a"', '40 PRINT#1,EOF(2);LOF(2);LOC(2);"XX";:PRINT LOC(1);LOF(1);"b"',
                              "50 PRINT#1,FNW(&HF864)-FNB(1);INPUT$(1,#2);FNW(&HF864)-FNB(1);LOF(2);FNW(&HF864)-FNB(1);", "60 CLOSE", '70 OPEN"U"FOR INPUT AS#1:LINE INPUT#1,A$:PRINT A$:END', "RUN"],
    "a read inside PRINT": N + ['20 OPEN"T"FOR INPUT AS#1', "30 PRINT INPUT$(1,#1);FNW(&HF864);PEEK(&HF416)", "40 PRINT EOF(1);FNW(&HF864);LOF(1);FNW(&HF864);LOC(1);FNW(&HF864)", "50 LPRINT INPUT$(1,#1);PEEK(&HF416);FNW(&HF864)",
                              "60 PRINT INPUT$(1,#1):END", "RUN"],
    "a read inside INPUT#": N + ['20 OPEN"V"FOR OUTPUT AS#1:PRINT#1,"hello":PRINT#1,"x":CLOSE', '25 OPEN"T"FOR INPUT AS#2:OPEN"V"FOR INPUT AS#1', "30 DIM B$(300):INPUT#1,B$(LOF(2)):PRINT B$(13);B$(14);B$(15);LOC(1);LOC(2)", "40 INPUT#2,B$(EOF(1)+2):PRINT B$(2);B$(1)",
                               "50 END", "RUN"],
    "the header": N + ['20 OPEN"T"FOR INPUT AS#1:N=1:' + D, '30 CLOSE:OPEN"T"FOR APPEND AS#1:' + D, '40 CLOSE:OPEN"T"AS#1:' + D, "50 CLOSE:" + D + ":END", "RUN",
                    '20 OPEN"CRT:"FOR OUTPUT AS#1:N=1:' + D, '30 CLOSE:OPEN"GRP:"FOR OUTPUT AS#1:' + D, '40 CLOSE:OPEN"LPT:"FOR OUTPUT AS#1:' + D, "RUN"],
    # LPTPOS, the printer's column, after a TAB: 8 when it goes out as spaces, else 0 or 1
    "a TAB to the printer": ["PRINT PEEK(&HF415)", 'LPRINT CHR$(9);:PRINT PEEK(&HF415)', "LPRINT:PRINT PEEK(&HF415)", 'OPEN"LPT:"FOR OUTPUT AS#1:PRINT#1,CHR$(9);:PRINT PEEK(&HF415)', 'PRINT#1,"AB";:PRINT PEEK(&HF415)', "CLOSE"],
    # the version of an MSX-DOS 2 kernel: 0 without one, whatever the disk ROM does
    "the MSX-DOS version": ["PRINT PEEK(&HF313)", '10 A=1', 'SAVE"T.BAS":PRINT PEEK(&HF313)', "FILES", "PRINT PEEK(&HF313)", 'KILL"T.BAS":PRINT PEEK(&HF313)'],
    "during the statement": N + ['20 OPEN"CRT:"FOR OUTPUT AS#1', "30 PRINT#1,FNW(&HF864)-FNB(1);PEEK(&HF416)", '40 CLOSE:OPEN"T"FOR INPUT AS#1:LINE INPUT#1,A$:PRINT FNW(&HF864)', "50 END", "RUN",
                              '20 OPEN"CRT:"FOR OUTPUT AS#1:PRINT#1,1/0', "RUN", "20 PRINT#1,1/0", "RUN"],
}
# What both references answer (filecells_probe.out): (group, the step, counted from 0 -> a part of the screen after it).
EXPECT = {
    "a read inside PRINT#": {-1: "0  0 a / 0  0 b / AXX 0  14  14 XX 0 B 0  14  0"},
    "a read inside PRINT": {-1: "A 0  0 / 0  0  14  0  14  0 / C"},
    "a read inside INPUT#": {-1: "hello 11  14 / ABCDEFGH"},
    "a TAB to the printer": {1: ") / 8", 2: ") / 0", 3: ") / 8", 4: ") / 2"},
    "the MSX-DOS version": {0: ") / 0", 2: ") / 0", 4: ") / 0", 5: ") / 0"},
    "during the statement": {9: "0  0 / 0", 11: "11  20  0  0", 13: "59  20  0  0"},
}


def check(m):
    bad = 0
    with R.cf.ThreadPoolExecutor(5) as p: got = dict(zip(EXPECT, p.map(R.run, [(m, g) for g in EXPECT])))
    for g, rows in EXPECT.items():
        for i, want in rows.items():
            L = got[g]; full = len(L) == len(R.GROUPS[g]); ok = full and want in L[i]; bad += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {g}: {R.GROUPS[g][i]}" + ("" if ok else f"\n     want ... {want}\n     got  {L[i] if full else 'an incomplete run: ' + str(L[-1:])}"))
    print(f"RESULT: {bad} differ"); return bool(bad)


if __name__ == "__main__":
    a = R.sys.argv[1:]
    if a[:1] == ["--check"]: raise SystemExit(check(a[1] if a[1:] else "zerobas_MSX1_EU_DISK"))
    R.main()
