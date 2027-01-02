# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""BASIC's own files and file calls through $F37D in one program: is every file whole afterwards?

CLEAN-ROOM: our own BASIC programs calling published BDOS functions, on disks built here (fcbcall_probe.py's). Of each file only its length,
a checksum of the bytes inside that length and the number of right lines are kept, and the count of free and lost clusters.

  python3 probes/disk/mixedfiles_probe.py --record          the originals -> evidence/mixedfiles_probe.out
  python3 probes/disk/mixedfiles_probe.py --check MACHINE...
"""
import hashlib
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import fcbcall_probe as calls  # noqa: E402
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "mixedfiles_probe.out")
REFS = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
# 710: call X reads into &HC400; 720: it writes from &HC500, 128 bytes of 85; 730: line J of T.TXT
PARTS = """4 FOR I=0 TO 127:POKE &HC500+I,85:NEXT:GOTO 10
710 D=&HC400:GOTO 722
720 D=&HC500
722 F=26:GOSUB 705:F=X:D=B:H=1:GOSUB 705:H=0:IF A THEN LPRINT X;":";A;
723 RETURN
730 PRINT#1,USING"###";J;:PRINT#1,STRING$(37,"t"):RETURN
"""
PROGRAMS = {
    "text out, random records of another": """10 N$="BIG     BIN":GOSUB 800:X=15:GOSUB 710:OPEN"T.TXT"FOR OUTPUT AS#1
11 FOR J=1 TO 90:GOSUB 730:IF J MOD 9=0 THEN POKE B+33,J:X=33:GOSUB 710:LPRINT PEEK(&HC400);:POKE B+33,J+100:X=34:GOSUB 720
14 NEXT:X=16:GOSUB 710:CLOSE#1:GOTO 990
""",
    "text out, a new file by calls": """10 OPEN"T.TXT"FOR OUTPUT AS#1:N$="NEW     BIN":GOSUB 800
11 FOR J=1 TO 150:GOSUB 730:IF J=20 THEN X=22:GOSUB 710
12 IF J>20 AND J<120 AND J MOD 4=0 THEN X=21:GOSUB 720
13 IF J=120 THEN X=16:GOSUB 710
14 NEXT:CLOSE#1:GOTO 990
""",
    "text out, delete and rename others": """10 OPEN"T.TXT"FOR OUTPUT AS#1
11 FOR J=1 TO 150:GOSUB 730
12 IF J=30 THEN N$="BIG     BIN":GOSUB 800:X=19:GOSUB 710
13 IF J=60 THEN N$="R1      TXT":GOSUB 800:N$="Z1      TXT":FOR I=1 TO 11:POKE B+16+I,ASC(MID$(N$,I,1)):NEXT:X=23:GOSUB 710
14 IF J=90 THEN N$="P2??    BIN":GOSUB 800:X=19:GOSUB 710
15 NEXT:CLOSE#1:GOTO 990
""",
    "one file both ways": """10 OPEN"BIG.BIN"AS#1 LEN=128:FIELD#1,2 AS X$,126 AS Y$:N$="BIG     BIN":GOSUB 800:X=15:GOSUB 710
11 FOR J=1 TO 60 STEP 7:LSET X$=MKI$(J-1):LSET Y$=STRING$(126,"r"):PUT#1,J:POKE B+33,J:X=34:GOSUB 720
12 POKE B+33,J-1:X=33:GOSUB 710:LPRINT PEEK(&HC402);:GET#1,J+1:LPRINT ASC(X$);ASC(Y$);:NEXT
13 X=16:GOSUB 710:CLOSE#1:GOTO 990
""",
    "text in, another file read, then text out": """10 OPEN"T.TXT"FOR OUTPUT AS#1:FOR J=1 TO 40:GOSUB 730:NEXT:CLOSE
11 N$="BIG     BIN":GOSUB 800:X=15:GOSUB 710:OPEN"T.TXT"FOR INPUT AS#1:W=0:FOR J=1 TO 40:LINE INPUT#1,L$:IF VAL(L$)<>J OR LEN(L$)<>40 THEN W=W+1
12 X=20:GOSUB 710:IF PEEK(&HC400)<>J-1 THEN W=W+100
13 NEXT:LPRINT W;"wrong";EOF(1):CLOSE:X=21:GOSUB 720:X=16:GOSUB 710:GOTO 990
""",
    "append, blocks behind another's end": """10 OPEN"T.TXT"FOR OUTPUT AS#1:FOR J=1 TO 30:GOSUB 730:NEXT:CLOSE
11 N$="P200    BIN":GOSUB 800:X=15:GOSUB 710:POKE B+14,128:POKE B+15,0:OPEN"T.TXT"FOR APPEND AS#1:FOR J=31 TO 100:GOSUB 730
12 IF J MOD 3=0 THEN POKE B+33,(J-30)/3:X=38:GOSUB 720
13 NEXT:X=16:GOSUB 710:CLOSE:GOTO 990
""",
    "text out, the disk reset and another file's search": """10 OPEN"T.TXT"FOR OUTPUT AS#1
11 FOR J=1 TO 120:GOSUB 730:IF J MOD 20=0 THEN X=13:GOSUB 710
12 IF J MOD 15=0 THEN N$="???????????":GOSUB 800:X=17:GOSUB 710:LPRINT CHR$(PEEK(&HC401));:X=18:GOSUB 710:LPRINT CHR$(PEEK(&HC401));
13 NEXT:CLOSE:GOTO 990
""",
    "random with PUT, and WRSEQ to a new file between the PUTs": """10 OPEN"BIG.BIN"AS#1 LEN=50:FIELD#1,50 AS X$:N$="NEW     BIN":GOSUB 800:X=22:GOSUB 710
11 FOR J=1 TO 40:LSET X$=STRING$(50,64+J):PUT#1,J*3:X=21:GOSUB 720:GET#1,J*3:IF X$<>STRING$(50,64+J) THEN LPRINT "bad";J;
12 NEXT:X=16:GOSUB 710:CLOSE:GOTO 990
""",
}
PRE = calls.PRE.replace("CLEAR 400,&HBFFF:", "MAXFILES=1:CLEAR 400,&HBFFF:").replace(":GOTO 10\n", "\n") + PARTS


def files(b):
    """the files in the image's directory, their contents by the FAT, and the clusters nobody has"""
    fat, out, used = b[512:4 * 512], [], {}

    def after(c):
        v = fat[c * 3 // 2] | fat[c * 3 // 2 + 1] << 8
        return v >> 4 if c & 1 else v & 0xFFF

    for e in range(calls.ROOT, calls.ROOT + 112 * 32, 32):
        if b[e] == 0:
            break
        if b[e] == 0xE5 or b[e + 11] & 0x18:
            continue
        name, size = b[e:e + 11].decode("latin-1"), int.from_bytes(b[e + 28:e + 32], "little")
        c, data = b[e + 26] | b[e + 27] << 8, b""
        while 2 <= c < 0xFF0 and c not in used:
            used[c] = name
            data += b[(14 + (c - 2) * 2) * 512:(14 + (c - 1) * 2) * 512]
            c = after(c)
        length = "" if (size + 1023) // 1024 * 1024 == len(data) else f" in {len(data)} bytes of clusters"
        data = data[:size]
        if name == "T       TXT":
            good = sum(x == b"%3d" % (i + 1) + b"t" * 37 for i, x in enumerate(data.split(b"\r\n")))
            out.append(f"T.TXT {size}, {good} good lines{length}")
        elif name != "T       BAS":
            out.append(f"{' '.join(name.split())} {size} {hashlib.md5(data).hexdigest()[:8]}{length}")
    lost = sum(after(c) != 0 and c not in used for c in range(2, 715))
    same = "the same" if b[512:4 * 512] == b[4 * 512:7 * 512] else "different"
    return ", ".join(out) + f"; free {sum(after(c) == 0 for c in range(2, 715))}, lost {lost}, the two FATs {same}"


def one(job):
    machine, name = job
    calls.PROGRAMS[name], calls.PRE = PROGRAMS[name], PRE
    s = msxrun.session(machine, ['RUN"T.BAS'], disks={"a": calls.image(name)}, limit=400, silent=100)
    shown = " ".join(s.printer.decode("latin-1").split())
    return (shown if shown.endswith("END") else "NOT ENDED " + shown[-200:]) + " | " + files(s.disks["a"])


def main(argv):
    record = argv[0] == "--record"
    machines = REFS if record else argv[1:]
    jobs = [(m, n) for n in PROGRAMS for m in machines]
    with ThreadPoolExecutor(8) as ex:
        got = dict(zip(jobs, ex.map(one, jobs)))
    if record:
        text = ["# BASIC's own files and file calls through $F37D in one program: name, length, checksum of each file afterwards",
                "# command: python3 probes/disk/mixedfiles_probe.py --record", "# machines: " + ", ".join(REFS)]
        for n in PROGRAMS:
            answers = {got[m, n] for m in machines}
            if len(answers) != 1 or "NOT ENDED" in str(answers):
                print(n, *sorted(answers), sep="\n   ")
                return "the originals differ or did not end: nothing recorded"
            text.append(f"{n}: {answers.pop()}")
        with open(OUT, "w") as f:
            f.write("\n".join(text) + "\n")
        print(f"{len(PROGRAMS)} programs recorded")
        return 0
    with open(OUT) as f:
        want = dict(x.rstrip("\n").split(": ", 1) for x in f if not x.startswith("#"))
    wrong = [j for j in jobs if got[j] != want[j[1]]]
    for m, n in wrong:
        print(f"FAIL {m}, {n}:\n  {got[m, n]}\n  recorded:\n  {want[n]}")
    print(f"mixedfiles: {len(jobs)} programs run, {len(wrong)} differ")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
