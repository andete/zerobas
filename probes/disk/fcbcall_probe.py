#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause
"""File calls through $F37D from BASIC: what each leaves in the FCB, the data and the directory.

CLEAN-ROOM: our own BASIC programs calling published BDOS functions, on disks built here. What is printed is the answer in A, our
own FCB, our own DTA and the disk's directory afterwards; the rest of a file's last sector holds a mark put there by us.
One program per subject (PROGRAMS). `26:` and so on are the function numbers with the answer in A; [ex s1 s2 rc / size / cr r0 r1 r2
r3] is the FCB from +12, +16 and +32; < value x count > is the DTA.

usage: python3 probes/disk/fcbcall_probe.py MACHINE...              the first machine's lines, and where the others differ
       python3 probes/disk/fcbcall_probe.py --check MACHINE...      against the lines of the originals, evidence/fcbcall_probe.out
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402

RECORD = os.path.join(HERE, "..", "..", "evidence", "fcbcall_probe.out")
PRE = """1 CLEAR 400,&HBFFF:DEFINT A-Z:FOR I=0 TO 20:READ A$:POKE &HC000+I,VAL("&H"+A$):NEXT:DEFUSR=&HC000:ON ERROR GOTO 900
2 DATA 3A,F0,C0,4F,ED,5B,F2,C0,2A,F4,C0,CD,7D,F3,32,F6,C0,22,F8,C0,C9
3 B=&HC300:H=0:F=26:D=&HC400:GOSUB 705:GOTO 10
700 GOSUB 705:LPRINT F;":";A;:RETURN
705 POKE &HC0F0,F:POKE &HC0F2,PEEK(VARPTR(D)):POKE &HC0F3,PEEK(VARPTR(D)+1):POKE &HC0F4,PEEK(VARPTR(H)):POKE &HC0F5,PEEK(VARPTR(H)+1):U=USR(0):A=PEEK(&HC0F6):RETURN
800 FOR I=0 TO 36:POKE B+I,0:NEXT:FOR I=1 TO 11:POKE B+I,ASC(MID$(N$,I,1)):NEXT:RETURN
810 D=B:GOSUB 700:RETURN
820 LPRINT "[";:FOR I=12 TO 15:LPRINT PEEK(B+I);:NEXT:LPRINT"/";:FOR I=16 TO 19:LPRINT PEEK(B+I);:NEXT:LPRINT "/";:FOR I=32 TO 36:LPRINT PEEK(B+I);:NEXT:LPRINT"]":RETURN
830 FOR I=0 TO 127:POKE &HC400+I,85:NEXT:RETURN
840 LPRINT"<";:P=-1:C=0:FOR I=0 TO 127:V=PEEK(&HC400+I):IF V=P THEN C=C+1:NEXT:GOTO 846
844 IF C THEN LPRINT P;"x";C;
845 P=V:C=1:NEXT
846 LPRINT P;"x";C;">";:RETURN
850 LPRINT"<";:FOR I=0 TO 12:LPRINT PEEK(&HC400+I);:NEXT:LPRINT">":RETURN
900 LPRINT "E";ERR;ERL;:RESUME NEXT
990 LPRINT:LPRINT"END":END
"""
PROGRAMS = {
    "the volume label, a hidden file and a directory: drive byte 0, then $80": """10 FOR J=0 TO 1:N$="???????????":GOSUB 800:POKE B,J*128:F=17
11 GOSUB 810:IF A=0 THEN LPRINT CHR$(PEEK(&HC401));CHR$(PEEK(&HC402));PEEK(&HC40D);:F=18:GOTO 11
12 LPRINT:NEXT
13 N$="MYLABEL    ":GOSUB 800:F=17:POKE B,128:GOSUB 810:GOSUB 850
14 FOR J=0 TO 1:N$="MYLABEL    ":GOSUB 800:POKE B,J*128:F=15:GOSUB 810:F=35:GOSUB 810:F=19:GOSUB 810:LPRINT:NEXT:GOTO 990
""",
    "the last record of a file of 200 bytes": """10 N$="P200    BIN":GOSUB 800:F=15:GOSUB 810
11 FOR J=1 TO 3:GOSUB 830:F=20:GOSUB 810:GOSUB 840:GOSUB 820:NEXT:GOTO 990
""",
    "records past the first extent": """10 N$="BIG     BIN":GOSUB 800:F=15:GOSUB 810:GOSUB 820
11 POKE B+12,1:POKE B+32,0:F=20:GOSUB 810:LPRINT PEEK(&HC400);PEEK(&HC401);:GOSUB 820
12 POKE B+12,1:POKE B+32,5:F=36:GOSUB 810:GOSUB 820
13 POKE B+12,0:POKE B+32,127:FOR J=1 TO 3:F=20:GOSUB 810:LPRINT PEEK(&HC400);PEEK(&HC401);:GOSUB 820:NEXT
14 FOR J=0 TO 3:N$="BIG     BIN":GOSUB 800:POKE B+12,J:F=15:GOSUB 810:GOSUB 820:F=20:GOSUB 810:LPRINT PEEK(&HC400);PEEK(&HC401);:GOSUB 820:NEXT:GOTO 990
""",
    "record numbers of 8 MB and more": """10 N$="BIG     BIN":GOSUB 800:F=15:GOSUB 810:LPRINT
11 FOR J=0 TO 8:READ P,Q,R,S,X:POKE B+33,P:POKE B+34,Q:POKE B+35,R:POKE B+36,S:F=X:GOSUB 830:GOSUB 810:LPRINT PEEK(&HC400);PEEK(&HC401);:GOSUB 820:NEXT
12 F=16:GOSUB 810:LPRINT:F=35:GOSUB 810:GOSUB 820:GOTO 990
13 DATA 1,0,1,0,33,1,0,255,0,33,255,255,0,0,33,255,255,1,0,33,1,0,0,1,33,1,0,1,0,34,1,0,1,0,40,255,255,0,0,34,0,0,2,0,34
""",
    "a record written inside a file, with a record size at +14": """10 N$="BIG     BIN":GOSUB 800:F=15:GOSUB 810:GOSUB 830:POKE B+32,3:F=21:GOSUB 810:GOSUB 820
11 POKE B+14,128:POKE B+15,0:POKE B+33,2:POKE B+34,0:H=1:FOR J=1 TO 4:F=39:GOSUB 810:LPRINT PEEK(&HC400);PEEK(&HC401);:NEXT:H=0:F=16:GOSUB 810:LPRINT
12 N$="P200    BIN":GOSUB 800:F=15:GOSUB 810:POKE B+14,64:F=21:GOSUB 810:GOSUB 820:F=16:GOSUB 810:LPRINT
13 N$="P201    BIN":GOSUB 800:F=15:GOSUB 810:GOSUB 830:F=21:GOSUB 810:GOSUB 820:F=16:GOSUB 810:GOTO 990
""",
    "FCLOSE without FOPEN; FOPEN over other bytes": """10 N$="NONE    BIN":GOSUB 800:F=16:GOSUB 810:GOSUB 820:N$="P200    BIN":GOSUB 800:F=16:GOSUB 810:GOSUB 820
12 N$="P201    BIN":GOSUB 800:FOR I=12 TO 36:POKE B+I,238:NEXT:F=15:GOSUB 810:GOSUB 820:F=16:GOSUB 810:LPRINT
13 N$="P201    BIN":GOSUB 800:FOR I=13 TO 36:POKE B+I,238:NEXT:F=15:GOSUB 810:GOSUB 820:F=16:GOSUB 810:GOTO 990
""",
    "a rename to the name of a hidden file, a directory and the label": """10 FOR J=0 TO 128 STEP 128:RESTORE 90:FOR K=1 TO 4:READ M$:N$="R1      TXT":GOSUB 800:POKE B,J:FOR I=1 TO 11:POKE B+16+I,ASC(MID$(M$,I,1)):NEXT:F=23:GOSUB 810:NEXT:NEXT:GOTO 990
90 DATA "HIDDEN  TXT","DIR        ","MYLABEL    ","H?DDEN  TXT\"""",
    "a wildcard rename that meets an existing name": """10 N$="R?      TXT":GOSUB 800:N$="Q?      TXT":FOR I=1 TO 11:POKE B+16+I,ASC(MID$(N$,I,1)):NEXT:F=23:GOSUB 810:GOTO 990
""",
    "WRZER and WRRND past the end on a nearly full disk": """10 N$="NEW     BIN":GOSUB 800:F=22:GOSUB 810:LPRINT:FOR J=0 TO 4:READ P,X:POKE B+33,P:F=X:GOSUB 810:GOSUB 820:NEXT:F=16:GOSUB 810:GOTO 990
11 DATA 10,40,60,40,60,34,12,34,20,40
""",
    "SELDSK past the last drive": """10 FOR J=1 TO 9:READ D:LPRINT D;"->";:F=14:GOSUB 700:F=25:D=0:GOSUB 700:LPRINT:NEXT:GOTO 990
11 DATA 0,1,2,0,2,255,1,255,0
""",
    "SDATE: leap years, and the first and last year": """10 FOR J=1 TO 13:READ Y,E,G:LPRINT Y;E;G;:H=Y:D=E*256+G:F=43:GOSUB 700
11 IF Y<2080 THEN F=42:D=0:H=0:GOSUB 705:LPRINT "->";PEEK(&HC0F8)+256*PEEK(&HC0F9);
12 LPRINT:NEXT:GOTO 990
13 DATA 1984,2,29,1985,2,29,2000,2,29,2079,12,31,1979,12,31,1980,0,1,1980,13,1,1980,4,31,1980,1,0,1980,1,1,2080,1,1,2099,12,31,2100,1,1
""",
    "the cluster words (+26 to +31) after WRRND, RDRND and WRZER in a file of many clusters": """10 N$="BIG     BIN":GOSUB 800:F=15:GOSUB 810:GOSUB 860
11 FOR J=1 TO 9:READ X,Q:POKE B+33,Q AND 255:POKE B+34,Q\\256:F=X:GOSUB 810:LPRINT Q;:GOSUB 860:NEXT:F=16:GOSUB 810:LPRINT
12 N$="NEW     BIN":GOSUB 800:F=22:GOSUB 810:GOSUB 860
13 FOR J=1 TO 7:READ X,Q:POKE B+33,Q AND 255:POKE B+34,Q\\256:F=X:GOSUB 810:LPRINT Q;:GOSUB 860:NEXT:F=16:GOSUB 810:GOSUB 860:GOTO 990
14 DATA 34,3,33,3,34,20,33,40,34,40,34,41,34,390,33,0,34,420,34,0,34,7,34,8,34,40,33,8,34,1,40,60
860 LPRINT "[";:FOR I=16 TO 19:LPRINT PEEK(B+I);:NEXT:LPRINT "/";:FOR I=26 TO 32:LPRINT PEEK(B+I);:NEXT:LPRINT"]":RETURN
""",
    "LOC, LOF and EOF of a random file": """10 OPEN"R.DAT"AS#1 LEN=64:FIELD#1,64 AS A$:LPRINT LOC(1);LOF(1);EOF(1);
11 LSET A$="A":PUT#1,1:LPRINT LOC(1);LOF(1);:PUT#1,5:LPRINT LOC(1);LOF(1);:PUT#1:LPRINT LOC(1);LOF(1)
12 GET#1,2:LPRINT LOC(1);LOF(1);:GET#1:LPRINT LOC(1);LOF(1);:GET#1,40:LPRINT LOC(1);LOF(1);EOF(1)
13 CLOSE:OPEN"R.DAT"AS#1:LPRINT LOC(1);LOF(1);:GET#1:LPRINT LOC(1);LOF(1):CLOSE
14 OPEN"BIG.BIN"AS#1 LEN=100:LPRINT LOC(1);LOF(1);:GET#1,7:LPRINT LOC(1);LOF(1);:CLOSE:GOTO 990
""",
}
ROOT = 7 * 512                                                          # 720 KB: boot sector, two FATs of 3 sectors


def image(name):
    big = b"".join(bytes([i & 255, i >> 8]) + b"\x11" * 126 for i in range(400))
    files = {"T.BAS": PRE + PROGRAMS[name], "P200.BIN": b"\x22" * 200, "P201.BIN": b"\x33" * 201, "BIG.BIN": big}
    files.update({f"R{i}.TXT": "r" * i for i in (1, 2, 3)}, **{"Q2.TXT": "q"})
    if "full" in name:
        files["FILL"] = b"F" * ((713 - 64) * 1024)
    b = bytearray(msxrun.disk(files))
    for i in range(112):
        e = ROOT + 32 * i
        if b[e:e + 2] == b"P2":                                         # our mark behind the end of the two small files
            size, start = int.from_bytes(b[e + 28:e + 32], "little"), (14 + (b[e + 26] - 2 + 256 * b[e + 27]) * 2) * 512
            b[start + size:start + 512] = b"\x77" * (512 - size)
        if b[e] == 0:
            for n, attr in ((b"MYLABEL    ", 8), (b"HIDDEN  TXT", 2), (b"DIR        ", 16)):
                b[e:e + 32] = n + bytes([attr]) + bytes(20)
                e += 32
            break
    return bytes(b)


def run(job):
    machine, name = job
    s = msxrun.session(machine, ['RUN"T.BAS'], disks={"a": image(name)}, limit=200, silent=25)
    out = [" ".join(x.split()) for x in s.printer.decode("latin-1").replace("\r", "").split("\n") if x.strip()]
    if not out or out[-1] != "END":
        return out + [f"NOT ENDED: {s.screens[-1:]}"]
    b, names = s.disks["a"], []
    for e in range(ROOT, ROOT + 112 * 32, 32):
        if b[e] == 0:
            break
        if b[e] != 0xE5 and b[e:e + 5] not in (b"FILL ", b"T    "):
            names.append(f"{b[e:e + 11].decode('latin-1').strip()} {int.from_bytes(b[e + 28:e + 32], 'little')}")
    return out[:-1] + ["disk: " + ", ".join(names)]


def main(argv):
    machines = [a for a in argv if not a.startswith("--")]
    with ThreadPoolExecutor(9) as ex:
        parts = list(ex.map(run, [(m, n) for m in machines for n in PROGRAMS]))
    got = [sum((["== " + n] + p for n, p in zip(PROGRAMS, parts[len(PROGRAMS) * i:])), []) for i in range(len(machines))]
    want = got[0]
    if "--check" in argv:
        with open(RECORD, encoding="ascii") as f:
            want = [x for x in f.read().split("\n") if x and x[0] != "#"]
    else:
        print("\n".join(want))
    bad = 0
    for m, g in zip(machines, got):
        diff = [f"{i}: {b}   on the originals: {a}" for i, (a, b) in enumerate(zip(want, g)) if a != b]
        bad += len(diff) + (len(g) != len(want))
        if diff or len(g) != len(want) or "--check" in argv:
            print(f"{m}: {len(want) - len(diff)} of {len(want)} the same", *[d[:200] for d in diff[:8]], sep="\n  ")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
