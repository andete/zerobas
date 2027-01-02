#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: addresses in the BASIC ROM that cartridges call are called from our own program in RAM; the registers after the return and
# published work-area cells ($F660-$F863) are read. No ROM byte is read and no code is followed.
"""cartentry_probe.py -- the addresses in the BASIC ROM that cartridges with a compiled program call: what goes in, what comes out.

    python3 probes/cartridge/cartentry_probe.py --record          the originals into cartentry_probe.out
    python3 probes/cartridge/cartentry_probe.py --check [OURS]    ours against them
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import basrun  # noqa: E402

REFS = ["Philips_VG_8020+Sony_HBD-F1", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX1_JP_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]
OUT = os.path.join(ROOT, "evidence", "cartentry_probe.out")

# LD (C8FE),SP / LD SP,C8F0 / POP AF,BC,DE,HL / LD SP,(C8FE) / XOR of nothing / CALL nn / LD (C8E8),SP / the registers to C8E0.. / the
# cells F660-F6E0 to C900 and F850-F870 to C980 / then what follows
IN = "ED73FEC8 31F0C8 F1C1D1E1 ED7BFEC8"
OUTR = "ED73E8C8 22E6C8 ED53E4C8 ED43E2C8 F5 E1 22E0C8 2160F6 1100C9 018000 EDB0 2150F8 1180C9 012000 EDB0"
BACK = "3E02 3263F6 FB C9"                                  # VALTYP = 2 for USR, EI, RET
RERUN = "3E01 32DFC8 FB 2A76F6 2B C30146"                   # the flag at C8DF, EI, HL = TXTTAB - 1, on at $4601 (NEWSTT)


def code(address, end):
    h = bytes.fromhex(IN.replace(" ", "")) + bytes([0xCD, address & 255, address >> 8]) + bytes.fromhex((OUTR + end).replace(" ", ""))
    return f"{len(h)}," + ",".join(map(str, h[:35])) + "\n91 DATA " + ",".join(map(str, h[35:]))


HEAD = """1 IF PEEK(&HC8DF)=1 THEN 200
2 CLEAR 300,&HC700:DEFINT I-L:MAXFILES=2:POKE &HC8DF,0
3 READ N:FOR I=0 TO N-1:READ J:POKE &HC800+I,J:NEXT:DEFUSR=&HC800
"""
WORD = "DEF FNW(A)=PEEK(&HC900+A)+256*PEEK(&HC901+A)"       # a word of the copied cells

# the registers come back: four sets of values
KEPT = HEAD + """10 FOR T=1 TO 4:READ A$:FOR I=0 TO 7:POKE &HC8F0+I,VAL("&H"+MID$(A$,I*2+1,2)):NEXT:X=USR(0)
20 LPRINT A$;" ->";:FOR I=0 TO 7:LPRINT RIGHT$("0"+HEX$(PEEK(&HC8E0+I)),2);:NEXT:LPRINT:NEXT:END
90 DATA @CODE@
100 DATA "0112345678ABCDEF","FE00000000000000","40E0010F88E7F3C0","01FFFFFFFFFFFFC0"
"""
# a variable by its name: where, whether one was made, how far HL went. The name is at CAD0: an interrupt during the POPs writes below C8F0
NAMES = """10 ON ERROR GOTO 900:E%=5:HS%=7:AB!=2:P#=3:A$="X"
15 E%=5:HS%=7:AB!=2:P#=3:A$="X":DIM P%(3):V=0:W=0:X=0:D=0:I=0:J=0:N$="":T$="":Q=0
20 READ T$:IF T$="*" THEN END
30 FOR I=1 TO LEN(T$):POKE &HCAD0+I-1,ASC(MID$(T$,I,1)):NEXT:POKE &HCAD0+I-1,0
40 POKE &HC8F0,0:POKE &HC8F1,41:POKE &HC8F6,&HD0:POKE &HC8F7,&HCA:POKE &HF6A5,0
50 V=PEEK(&HF6C4)+256*PEEK(&HF6C5):X=USR(0):W=PEEK(&HF6C4)+256*PEEK(&HF6C5):D=PEEK(&HC8E4)+256*PEEK(&HC8E5):Q=PEEK(&HC903)
60 LPRINT T$;TAB(8);"HL +";PEEK(&HC8E6)-&HD0;" made";W-V;" type";Q;:IF D=0 THEN LPRINT " DE = 0":GOTO 20
70 IF D<32768! THEN LPRINT " DE = ?":GOTO 20
80 LPRINT " DE ->";:J=D-32768!:LPRINT PEEK(&H8000+J);:J=J+1:IF Q=3 THEN LPRINT:GOTO 20 ELSE LPRINT PEEK(&H8000+J):GOTO 20
90 DATA @CODE@
110 DATA "E%","HS%","HS%)","E %","AB!","P#","A$","NEW%","ZZ","P%","P%(1)","N$","5","*"
900 LPRINT T$;TAB(8);"error";ERR:RESUME 20
"""
# WAIT's statement, HL at its text: with a bit that comes at once, and with what is wrong behind it
WAITS = HEAD + """10 ON ERROR GOTO 900
20 READ A$:IF A$="*" THEN END
30 FOR I=0 TO 7:POKE &HC8F0+I,0:NEXT:POKE &HC8F6,&HD0:POKE &HC8F7,&HCA
40 FOR I=1 TO LEN(A$):POKE &HCACF+I,ASC(MID$(A$,I,1)):NEXT:POKE &HCAD0+LEN(A$),0:X=USR(0)
50 LPRINT A$;" -> BC";PEEK(&HC8E2)+256*PEEK(&HC8E3);"DE ";HEX$(PEEK(&HC8E4)+256!*PEEK(&HC8E5));" HL +";PEEK(&HC8E6)-&HD0:GOTO 20
90 DATA @CODE@
100 DATA "170,255","170,255,0","170,3,1:","170,255)","170","170,","170,255 X",":","A$,1","170,256",")","*"
900 LPRINT A$;" ERR";ERR:RESUME 20
"""
# PLAY's statement: the queues before and after, and how far HL went
PLAYS = HEAD + """10 FOR I=0 TO 7:POKE &HC8F0+I,0:NEXT:POKE &HC8F6,&HD0:POKE &HC8F7,&HCA
20 A$=CHR$(34)+"T32L1C"+CHR$(34)+","+CHR$(34)+"T32L1E"+CHR$(34):FOR I=1 TO LEN(A$):POKE &HCACF+I,ASC(MID$(A$,I,1)):NEXT:POKE &HCAD0+LEN(A$),0
30 LPRINT PLAY(0);PLAY(1);PLAY(2):X=USR(0):LPRINT PLAY(0);PLAY(1);PLAY(2);" HL +";PEEK(&HC8E6)-&HD0:END
90 DATA @CODE@
"""
# RUN's clearing: the program is run on at NEWSTT, and line 200 shows what was copied right behind the call
CLEAR = HEAD + """10 A=5:B$="ABC"+CHR$(65):DIM C(9):GOSUB 20
20 FOR I=0 TO 7:POKE &HC8F0+I,&H55:NEXT:@BEFORE@:X=USR(0)
90 DATA @CODE@
200 @WORD@:LPRINT "SP = STKTOP";PEEK(&HC8E8)+256*PEEK(&HC8E9)-FNW(&H14):LPRINT "HL = TXTTAB";PEEK(&HC8E6)+256*PEEK(&HC8E7)-FNW(&H16)
210 @A@LPRINT "SAVSTK = STKTOP";FNW(&H51)-FNW(&H14)
220 LPRINT "ARYTAB = VARTAB";FNW(&H64)-FNW(&H62):LPRINT "STREND = VARTAB";FNW(&H66)-FNW(&H62):LPRINT "DATPTR = TXTTAB";FNW(&H68)-FNW(&H16)
230 LPRINT "FRETOP = MEMSIZ";FNW(&H3B)-FNW(&H12):LPRINT "MAXFIL =";PEEK(&HC98F):LPRINT "FILTAB = MEMSIZ";FNW(&H90)-FNW(&H12)
240 LPRINT "NULBUF = FILTAB";FNW(&H92)-FNW(&H90):LPRINT "HL = NULBUF";PEEK(&HC8E6)+256*PEEK(&HC8E7)-FNW(&H92)
250 LPRINT "MEMSIZ - STKTOP";FNW(&H12)-FNW(&H14):LPRINT "HIMEM - MEMSIZ";PEEK(&HFC4A)+256*PEEK(&HFC4B)-FNW(&H12):POKE &HC8DF,0:@AFTER@
"""
# a cartridge calls it with what ENASLT left in A
MANY = """1 IF PEEK(&HC8DF)=1 THEN 200
2 CLEAR 300,&HBFFF:DEFINT I-L:MAXFILES=2:POKE &HC8DF,0
3 READ N:FOR I=0 TO N-1:READ J:POKE &HC800+I,J:NEXT:DEFUSR=&HC800
4 FOR I=0 TO &H7FF:POKE &HC000+I,&H55:NEXT:FOR I=0 TO 7:POKE &HC8F0+I,&H55:NEXT:POKE &HC8F1,208:X=USR(0)
90 DATA @CODE@
200 POKE &HC8DF,0:F!=PEEK(&HF860)+256!*PEEK(&HF861):G!=F!+418:K=0
205 LPRINT HEX$(F!):IF F!<48640! OR F!>49152! THEN END
207 B=F!-48640!
210 D=B+2*K:IF PEEK(&HBE00+D)+256!*PEEK(&HBE01+D)=G!+267*K THEN K=K+1:IF K<200 THEN 210
220 LPRINT HEX$(F!);" entries";K
225 N=0:FOR I=0 TO &H7FF:IF PEEK(&HC000+I)<>&H55 THEN N=N+1:IF N<12 THEN LPRINT HEX$(&HC000+I);PEEK(&HC000+I);
230 NEXT:LPRINT:LPRINT "CHANGED";N
"""
CASES = {
    "$401B: what the registers are after it": KEPT.replace("@CODE@", code(0x401B, BACK)),
    "$401C: the WAIT statement. In: HL = its text": WAITS.replace("@CODE@", code(0x401C, BACK)),
    "$5F5D: a variable's place, not made. In: HL = the name": HEAD.replace("MAXFILES=2:", "") + NAMES.replace("@CODE@", code(0x5F5D, BACK)),
    "$629A: clear as RUN does": CLEAR.replace("@CODE@", code(0x629A, RERUN)).replace("@BEFORE@", "Y=1").replace("@AFTER@", "END"),
    "$629A: with the files' table somewhere else": CLEAR.replace("@CODE@", code(0x629A, RERUN)).replace(
        "@BEFORE@", "POKE &HF860,0:POKE &HF861,&HCA:POKE &HF862,&H19:POKE &HF863,&HCA:FOR I=0 TO 5 STEP 2:POKE &HCA00+I,&H10:POKE &HCA01+I,&HCA:NEXT:POKE &HCA10,0").replace(
        "@AFTER@", "LPRINT \"FILTAB \";HEX$(FNW(&H90)):END"),
    "$73E5: the PLAY statement. In: HL = its text": PLAYS.replace("@CODE@", code(0x73E5, BACK)),
    "$73E8: the PLAY statement, behind its hook": PLAYS.replace("@CODE@", code(0x73E8, BACK)),
    "$7E6B: MAXFILES's layout, A = 0": CLEAR.replace("@CODE@", code(0x7E6B, RERUN)).replace("@BEFORE@", "POKE &HC8F1,0").replace("@AFTER@", "END"),
    "$7E6B: MAXFILES's layout, A = 3": CLEAR.replace("@CODE@", code(0x7E6B, RERUN)).replace("@BEFORE@", "POKE &HC8F1,3").replace("@AFTER@", "END"),
    "$7E6B: A = 208: one block and one word in the files' table": MANY.replace("@CODE@", code(0x7E6B, RERUN)),
}
CASES = {name: p.replace("@WORD@", WORD).replace("@A@", 'LPRINT "A =";PEEK(&HC8E1):' if "$629A" in name else "") for name, p in CASES.items()}


def ask(machines, cases):
    """{case: {machine: the printed lines}}; a case that begins with MSX1: or MSX2: is for that generation (and the later ones) only"""
    out = {}
    for name, p in cases.items():
        ms = [m for m in machines if name[:5] not in ("MSX1:", "MSX2:") or (name[:5] == "MSX1:") == m.startswith(("Philips_VG", "National", "zerobas_MSX1_"))]
        out[name] = {m: a.printer or [f"nothing printed: {a.error} {' / '.join(a.screen)[-150:]}"] for m, a in basrun.run(p, ms, limit=300).items()} if ms else {}
    return out


def groups(answers):
    g = {}
    for m, lines in answers.items():
        g.setdefault(tuple(x.rstrip() for x in lines), []).append(m)
    return g


def main(cases, OUT, title):
    a = sys.argv[1:]
    if a[:1] == ["--record"]:
        with open(OUT, "w") as f:
            f.write(f"# command: python3 probes/cartridge/{title} --record\n")
            for name, answers in ask(REFS, cases).items():
                for lines, ms in groups(answers).items():
                    if any(x.startswith(("error", "nothing printed")) for x in lines):
                        sys.exit(f"{name}: a fault in the program on {' '.join(ms)}: {lines[-1]}")
                    f.write(f"== {name}\n-- {' '.join(ms)}\n" + "\n".join(lines) + "\n")
        print(open(OUT).read())
        return 0
    want, key = {}, None
    for x in open(OUT).read().split("\n")[1:]:
        if x.startswith("== "):
            name = x[3:]
        elif x.startswith("-- "):
            key = name, x[3:]
            want[key] = []
        elif key and x:
            want[key].append(x)
    bad = 0
    for name, answers in ask([m for m in a if not m.startswith("-")] or OURS, cases).items():
        for lines, ms in groups(answers).items():
            fits = [k[1] for k, v in want.items() if k[0] == name and v == [x for x in lines if x]]
            bad += not fits
            print("ok " if fits else "BAD", name, "|", " ".join(ms), "" if fits else "\n    " + "\n    ".join(lines))
    print("ALL AS THE ORIGINALS" if not bad else f"{bad} DIFFERENT")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main(CASES, OUT, "cartentry_probe.py"))
