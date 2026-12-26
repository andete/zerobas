#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""keepix_probe.py -- do BASIC's entries for machine code keep IX and IY, and which flags does PTRGET leave?

    python3 evidence/keepix_probe.py [MACHINE...] > evidence/keepix_probe.out

A program pokes a routine at $D000 that is called with USR: IX := $1234, IY := $5678, HL := the text the program stored at $D100 (tokens,
taken from a line of its own through PEEK), then one entry: PTRGET $5EA4, FRMEVL $4C64, $542F or GETBYT $521C; IX, IY, F and VALTYP are kept.
The program prints them. The text is the rest of a REM-less line, `n X=<expression>`, found through the line links.
Result: the references keep IX and IY through all four, and so do ours. After PTRGET the references leave carry clear, and Z set for a
simple variable, clear for an element; ours leave other flags there, and no program is known that looks at them.
CLEAN-ROOM: typed lines go in, the text on the screen is read back; the entries and their registers are the MSX2 Technical Handbook's.
"""
import concurrent.futures, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fmstmt_probe import part  # noqa: E402

# LD IX,$1234 / LD IY,$5678 / LD HL,($D0F0) / CALL entry / PUSH AF / LD ($D0F2),IX / LD ($D0F4),IY / POP HL / LD ($D0F6),HL / the type to $D0F8, then 2 for USR / RET
CODE = [0xDD, 0x21, 0x34, 0x12, 0xFD, 0x21, 0x78, 0x56, 0x2A, 0xF0, 0xD0, 0xCD, None, None, 0xF5, 0xDD, 0x22, 0xF2, 0xD0,
        0xFD, 0x22, 0xF4, 0xD0, 0xE1, 0x22, 0xF6, 0xD0, 0x3A, 0x63, 0xF6, 0x32, 0xF8, 0xD0, 0x3E, 0x02, 0x32, 0x63, 0xF6, 0xC9]
ENT = {"PTRGET": 0x5EA4, "FRMEVL": 0x4C64, "542F": 0x542F, "GETBYT": 0x521C}
CASES = [("PTRGET", t) for t in ("A", "NW", "NW$", "Q(2)", "V(3)", "W$(1,2)", "Q(B+1)")] + \
        [("FRMEVL", t) for t in ("5", "A", "NW", "NW$", "A+B", "A*B", "A/B", "A#*B#", "A#/3", "2^A", "SIN(A)", "SQR(2)", "-A", "A=B", "NOT A", "A AND B", "A MOD 3",
                                 "Q(1)", "V(3)", "A$+\"X\"", "LEFT$(A$,1)", "MID$(A$,1,1)", "STR$(A)", "VAL(A$)", "LEN(A$)", "HEX$(A)", "STRING$(3,65)", "PEEK(0)",
                                 "FNA(2)", "RND(1)", "FRE(0)", "TIME", "&HFF", "1.5", "INKEY$", "VARPTR(A)", "POINT(1,1)", "A$<\"B\"", "A!*3", "TAN(A)", "LOG(A)", "EXP(A)", "ATN(A)", "INT(1.5)", "INSTR(A$,\"B\")")] + \
        [("542F", t) for t in ("5", "A*B", "&HF000", "A#+1", "40000")] + [("GETBYT", t) for t in ("5", "A", "A+B", "Q(1)")]


GROUP = 16                                      # cases per run: one screen


def prog(cases):
    code = [b or 0 for b in CODE]
    return ["10 CLEAR 200,&HCFFF:DEFINT A-C,I-K,N,Q:DIM Q(4):A=5:B=3:A#=5:B#=3:A!=5:A$=\"AB\":DEF FNA(X)=X+1",
            "20 FOR I=0 TO %d:READ J:POKE &HD000+I,J:NEXT:DEFUSR=&HD000:J=0:K=0:N=0" % (len(code) - 1),
            "30 L$=\"\":R$=\"\":I=PEEK(&HF676)+256*(PEEK(&HF677)-256):CLS",
            "40 K=PEEK(I)+256*(PEEK(I+1)-256):N=PEEK(I+2)+256*PEEK(I+3):IF N<1000 THEN I=K:GOTO 40",
            "50 IF N>8999 THEN END", "60 POKE &HD0F0,(I+6)AND 255",
            "65 J=((I+6)AND &HFF00)/256:POKE &HD0F1,J AND 255", "70 RESTORE 210:FOR J=1 TO N/1000:READ E:NEXT",
            "80 POKE &HD00D,INT(E/256):POKE &HD00C,E-256*INT(E/256)", "90 J=USR(0):PRINT N;",
            "100 FOR J=3 TO 0 STEP-1:PRINT RIGHT$(\"0\"+HEX$(PEEK(&HD0F2+J)),2);:NEXT",
            "110 J=PEEK(&HD0F6):PRINT\" \";CHR$(122+32*((J AND 64)=64));CHR$(99+32*((J AND 1)=1)):I=K:GOTO 40",
            "200 DATA " + ",".join(map(str, code)), "210 DATA " + ",".join(str(x) for x in ENT.values())] + \
        ["%d X=%s" % (1000 * (list(ENT).index(e) + 1) + n, t) for n, (e, t) in cases] + ["9000 END", "RUN"]


def one(m):
    runs = [list(enumerate(CASES))[i:i + GROUP] for i in range(0, len(CASES), GROUP)]
    out = {}
    for run, text in zip(runs, part((m, [prog(r) for r in runs]))):
        for a in re.finditer(r"(\d)(\d\d\d) ([0-9A-F]{8}) ([zZ][cC])", text):
            out[int(a[2])] = a[3] + " " + a[4]
        if len([n for n, _ in run if n in out]) < len(run):
            print("#", m, "incomplete:", text[-160:], file=sys.stderr)
    return [out.get(n, "?") for n in range(len(CASES))]


def main():
    machines = sys.argv[1:] or ["Philips_VG_8020", "Philips_NMS_8250", "zerobas_MSX1_EU", "zerobas_MSX2_EU"]
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        got = list(ex.map(one, machines))
    print("# command: python3 evidence/keepix_probe.py", *sys.argv[1:])
    print("# machines:", " ".join(machines))
    print("# per case: IY IX after the call (5678 1234 = kept), then Z and C (capital = set)")
    for i, (e, t) in enumerate(CASES):
        print(f"{e:7}{t:16} " + " | ".join(str(g[i]).strip()[-40:] for g in got))


if __name__ == "__main__":
    main()
