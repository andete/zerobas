#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: BASIC programs of our own; read are published cells, POINT and VPEEK of a picture the program drew itself. No letter shapes: blanks and a plain block only.
"""PRINT on a graphics screen in the kanji mode: places, sizes, colours, pages, scrolling and statements, on MSX2+ and turbo R.

    probes/kanji/kanjigraph_probe.py --record                the originals answer; they have to agree
    probes/kanji/kanjigraph_probe.py --check [MACHINE...]    ours against the record (standard: both generations)

In the kanji mode a blank has no dots, so no letter shape is in an answer. A place is found by the background of blanks on a picture of one colour. `v` rows: the colour at lines 3, 7, 11 ... of a column. After `|` stand
POS(0), CSRLIN and the scroll register's copy.
"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import basrun  # noqa: E402

REFS = ["Panasonic_FS-A1WSX", "Panasonic_FS-A1FX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]
OUT = os.path.join(ROOT, "evidence", "kanjigraph_probe.out")
HEAD = "5 CALL KANJI0:CALL ANK:CLEAR 2000\n10 ON ERROR GOTO 900:DEFINT A-Z\n"
TAIL = """700 C=-1:D=-1:FOR Y=0 TO 211:IF POINT(VX,Y)<>3 THEN D=Y:IF C<0 THEN C=Y
710 NEXT:A=-1:B=-1:Y=(C+D)\\2:IF C<0 THEN L$=L$+" nothing":RETURN
720 FOR X=Q TO Q+90:IF POINT(X,Y)<>3 THEN B=X:IF A<0 THEN A=X
730 NEXT:L$=L$+" dots"+STR$(A)+STR$(B)+" lines"+STR$(C)+STR$(D)+" colour"+STR$(POINT(A,C)):RETURN
750 L$=L$+" v":FOR Y=3 TO 211 STEP 4:L$=L$+HEX$(POINT(200,Y)):NEXT:RETURN
800 LPRINT L$;"|";POS(0);CSRLIN;PEEK(&HFFF6):L$="":RETURN
850 L$=L$+STR$(PEEK(&HFCAF))+STR$(PEEK(&HF3B0))+STR$(PEEK(&HF3B1))+STR$(PEEK(&HF3DC))+STR$(PEEK(&HF3DD))+STR$(PEEK(&HFFE7))+STR$(PEEK(&HFFE8)):RETURN
860 LPRINT L$:L$="":RETURN
900 L$=L$+"E"+STR$(ERR):RESUME NEXT
"""
END = '\n300 CALL ANK:LPRINT"END":END\n'
BLOCK, ONE = "CHR$(&H81)+CHR$(&HA1)", "100 SCREEN 0:CALL KANJI0:SCREEN 5:COLOR 15,4,4:LINE(0,0)-(255,211),3,BF:"
BANDS = "100 SCREEN 0:CALL KANJI0:SCREEN 5:FOR I=0 TO 13:LINE(150,I*16)-(255,I*16+15),1+I,BF:NEXT:COLOR 15,4\n"
BOTH = "FOR I=0 TO 1:SET PAGE I,I:LINE(0,0)-(255,211),3,BF:NEXT:SET PAGE 0,0:"
LINES = "FOR I=0 TO 255 STEP 4:L$=L$+HEX$(VPEEK(I*128+8) AND 15):NEXT:GOSUB 800"


def programs():
    p = {}
    for k, s, row, col in ((0, 5, 0, 0), (0, 5, 2, 4), (1, 5, 2, 4), (2, 5, 3, 4), (0, 7, 2, 4), (1, 7, 2, 4), (0, 8, 2, 4), (0, 6, 2, 4), (1, 6, 2, 4), (0, 12, 2, 4), (1, 8, 2, 5), (0, 5, 11, 30), (0, 5, 12, 30), (3, 5, 23, 2)):
        w = 511 if s in (6, 7) else 255
        p[f"a blank: KANJI{k}, SCREEN {s}, row {row}, column {col}"] = (f'100 SCREEN 0:CALL KANJI{k}:SCREEN {s}:LINE(0,0)-({w},211),3,BF:COLOR 15,4:LOCATE {col},{row}:PRINT"  ";:Q={max(0, (col - 4) * 6)}:VX={col * (6 if k & 1 else 8) + 3}:GOSUB 700:GOSUB 800')
    for s in (2, 3, 4, 5, 6, 7, 8, 10, 12):
        p[f"size in SCREEN {s}"] = "100 FOR K=0 TO 3:SCREEN 0:IF K=0 THEN CALL KANJI0\n" + "".join(f"{100 + k} IF K={k} THEN CALL KANJI{k}\n" for k in (1, 2, 3)) + (
            f'104 SCREEN {s}:L$=STR$(K)+" SCREEN":GOSUB 850:PRINT"";:L$=L$+" empty":GOSUB 850:PRINT"A";:L$=L$+" A":GOSUB 850:GOSUB 800:NEXT')
    p["past the last row"] = BANDS + '110 LOCATE 0,12:PRINT"a";:GOSUB 750:GOSUB 800:PRINT:GOSUB 750:GOSUB 800:PRINT:GOSUB 750:GOSUB 800'
    p["CHR$(12), ESC K, J, L, M"] = BANDS + ('110 LOCATE 0,6:PRINT CHR$(27);"K";:GOSUB 750:GOSUB 800:LOCATE 0,9:PRINT CHR$(27);"J";:GOSUB 750:GOSUB 800:LOCATE 0,2:PRINT CHR$(27);"L";:GOSUB 750:GOSUB 800\n'
                                              '120 LOCATE 0,4:PRINT CHR$(27);"M";:GOSUB 750:GOSUB 800:PRINT CHR$(12);:GOSUB 750:GOSUB 800')
    p["CLS, CALL CLS, WIDTH"] = ONE + 'PRINT"abc";:CLS:L$=L$+"CLS":GOSUB 850:GOSUB 800:PRINT"abc";:CALL CLS:L$=L$+"CALL CLS":GOSUB 850:GOSUB 800\n' + "".join(f'{110 + i} WIDTH {w}:L$=L$+" WIDTH{w}":GOSUB 850:GOSUB 800\n' for i, w in enumerate((0, 26, 32, 40, 64)))[:-1]
    p["CALL KANJI on a graphics screen"] = "100 SCREEN 5:FOR I=0 TO 13:LINE(150,I*16)-(255,I*16+15),1+I,BF:NEXT:LOCATE 3,3:CALL KANJI0:GOSUB 850:GOSUB 750:GOSUB 800:PRINT\"abc\";:CALL KANJI1:GOSUB 850:GOSUB 800:PRINT\"a\";:GOSUB 850:GOSUB 800"
    p["CALL ANK on a graphics screen"] = '100 SCREEN 0:CALL KANJI0:SCREEN 5:PRINT"a";:CALL ANK:L$=STR$(PEEK(&HFCAF)):GOSUB 800:SCREEN 1:CALL KANJI0:SCREEN 5:PRINT"a";:CALL ANK:L$=STR$(PEEK(&HFCAF)):GOSUB 800'
    for k in (0, 2):
        p[f"the active page, KANJI{k}"] = (f'100 SCREEN 0:CALL KANJI{k}:SCREEN 5:COLOR 15,4,4:FOR A=0 TO 3:FOR I=0 TO 3:SET PAGE 0,I:LINE(0,0)-(60,60),3,BF:NEXT:SET PAGE 0,A:LOCATE 2,2:PRINT" ";:L$="page"+STR$(A)+":"\n'
                                           '110 FOR I=0 TO 3:SET PAGE 0,I:L$=L$+STR$(POINT(17,20))+"/"+STR$(POINT(17,40)):NEXT:GOSUB 800:NEXT')
    p["the active page, KANJI2, SCREEN 7"] = '100 SCREEN 0:CALL KANJI2:SCREEN 7:COLOR 15,4,4:FOR I=0 TO 1:SET PAGE I,I:LINE(0,0)-(511,211),3,BF:NEXT:LOCATE 2,2:PRINT" ";:FOR I=0 TO 1:SET PAGE 0,I:L$=L$+STR$(POINT(17,18)):NEXT:GOSUB 800'
    p["PSET's operation, colours 0 and 9"] = ONE + 'PSET(200,200),1,XOR:LOCATE 2,2:PRINT"  ";:L$=STR$(POINT(17,36)):GOSUB 800:COLOR 9,0:PRINT"  ";:L$=STR$(POINT(33,36)):GOSUB 800'
    p["half a kanji"] = ONE + (f'LOCATE 0,1:PRINT {BLOCK};:GOSUB 200:LOCATE 1,1:PRINT" ";:GOSUB 200:LOCATE 0,1:PRINT {BLOCK};:LOCATE 0,1:PRINT" ";:GOSUB 200\n110 LOCATE 31,1:PRINT {BLOCK};:GOSUB 200:PRINT CHR$(127);:GOSUB 200:PRINT CHR$(9);:GOSUB 200\n'
                               '120 CALL ANK:LPRINT"END":END\n200 L$=STR$(POINT(4,25))+STR$(POINT(12,25))+STR$(POINT(252,25))+STR$(POINT(4,41))+STR$(POINT(12,41)):GOSUB 800:RETURN')
    p["the cursor"] = ONE + 'LOCATE 3,3,1:PRINT"";:L$=STR$(POINT(25,56)):LOCATE 5,3,1:PRINT" ";:L$=L$+STR$(POINT(41,56))+STR$(POINT(49,56))+STR$(POINT(49,63)):GOSUB 800'
    p["the graphics cursor"] = ONE + 'PSET(77,88):FOR I=0 TO 7:POKE &HD000+I,PEEK(&HFCB3+I):NEXT:Q=PEEK(&HF3F2):PRINT"abc";CHR$(12);"x"\n110 FOR I=0 TO 7:IF PEEK(&HD000+I)<>PEEK(&HFCB3+I) THEN L$=L$+HEX$(I)\n120 NEXT:L$=L$+STR$(Q)+STR$(PEEK(&HF3F2)):GOSUB 800'
    p["the function keys"] = ('100 SCREEN 0:KEY ON:CALL KANJI0:SCREEN 5:COLOR 15,4,4:FOR I=0 TO 13:PRINT I:L$=L$+STR$(CSRLIN):NEXT:LOCATE 0,20:PRINT"a";:L$=L$+STR$(CSRLIN):GOSUB 800:SCREEN 0:KEY OFF')
    p["the scroll register: rows"] = ONE + 'SET PAGE 1,1:LINE(0,0)-(255,211),3,BF:SET PAGE 0,0:VDP(24)=40:FOR R=0 TO 11:LOCATE 2,R:PRINT" ";:NEXT:FOR I=0 TO 211 STEP 4:L$=L$+HEX$(POINT(17,I)):NEXT:GOSUB 800:PRINT CHR$(12);:FOR I=0 TO 211 STEP 4:L$=L$+HEX$(POINT(17,I)):NEXT:GOSUB 800:VDP(24)=0'
    p["the scroll register: past the last row"] = '100 SCREEN 0:CALL KANJI0:SCREEN 5:COLOR 15,4,4:FOR I=0 TO 251:VPOKE I*128+8,(I\\16)*17:NEXT:VDP(24)=40:LOCATE 0,12:PRINT:FOR I=0 TO 247 STEP 4:L$=L$+HEX$(VPEEK(I*128+8) AND 15):NEXT:GOSUB 800:VDP(24)=0'
    p["the scroll register: SCREEN 4"] = '100 SCREEN 0:CALL KANJI0:SCREEN 4:COLOR 15,4:LINE(0,0)-(255,191),3,BF:VDP(24)=40:LOCATE 2,1:PRINT" ";:FOR I=0 TO 191 STEP 4:L$=L$+HEX$(POINT(17,I)):NEXT:GOSUB 800:VDP(24)=0'
    for n, w in (("a blank", 'PRINT" "'), ("a letter", 'PRINT"H"'), ("ESC K", 'PRINT CHR$(27);"K"'), ("a kanji without dots", "PRINT CHR$(&H81)+CHR$(&H40)")):
        p[f"past the page's end: {n}"] = f"100 SCREEN 0:CALL KANJI0:SCREEN 5:COLOR 15,4,4:{BOTH}VDP(24)=104:LOCATE 0,9:{w};:VDP(24)=0:FOR J=0 TO 1:SET PAGE 0,J:FOR I=4 TO 9:L$=L$+HEX$(POINT(0,I)):NEXT:L$=L$+\" \":NEXT:GOSUB 800"
    for s in (2, 4):
        p[f"tiles: SCREEN {s}"] = (f'100 SCREEN 0:CALL KANJI0:SCREEN {s}:COLOR 15,4:LINE(0,0)-(255,191),3,BF:LOCATE 4,2:PRINT"  ";{BLOCK};" ";:FOR I=0 TO 6:FOR Y=32 TO 40 STEP 7:L$=L$+" "+HEX$(VPEEK((Y\\8)*256+24+I*8+(Y AND 7)))+"/"+HEX$(VPEEK(8192+(Y\\8)*256+24+I*8+(Y AND 7))):NEXT:NEXT:GOSUB 800\n'
                                   '110 FOR Y=30 TO 50:L$=L$+HEX$(POINT(33,Y)):NEXT:GOSUB 800:LOCATE 0,11:PRINT:FOR Y=2 TO 191 STEP 4:L$=L$+HEX$(POINT(33,Y)):NEXT:GOSUB 800:LOCATE 0,22:PRINT"x":GOSUB 800')
        p[f"tiles, 6 dots: SCREEN {s}"] = f'100 SCREEN 0:CALL KANJI1:SCREEN {s}:COLOR 15,4:LINE(0,0)-(255,191),3,BF:LOCATE 5,2:PRINT" ";:FOR X=20 TO 50:L$=L$+HEX$(POINT(X,33)):NEXT:GOSUB 800'
    for k in (0, 1, 2):
        p[f"blocks: SCREEN 3, KANJI{k}"] = f'100 SCREEN 0:CALL KANJI{k}:SCREEN 3:COLOR 15,4:LINE(0,0)-(255,191),3,BF:LOCATE 2,1:PRINT"  ";:FOR X=0 TO 252 STEP 4:L$=L$+HEX$(POINT(X,100)):NEXT:GOSUB 800:LOCATE 0,2:PRINT:FOR Y=0 TO 188 STEP 4:L$=L$+HEX$(POINT(66,Y)):NEXT:GOSUB 800'
    p["CHR$(12) in SCREEN 2, 3, 4"] = '100 FOR S=2 TO 4:SCREEN 0:CALL KANJI0:SCREEN S:COLOR 9,6,1:LINE(0,0)-(200,150),3,BF:PRINT CHR$(12);:FOR I=0 TO 6000 STEP 1501:L$=L$+" "+HEX$(VPEEK(I))+"/"+HEX$(VPEEK(I+8192)):NEXT:GOSUB 800:NEXT'
    p["colours in SCREEN 6"] = f'100 SCREEN 0:CALL KANJI0:SCREEN 6:COLOR 3,1,1:LINE(0,0)-(511,211),2,BF:LOCATE 4,2:PRINT"  ";{BLOCK};:L$=STR$(POINT(33,40))+STR$(POINT(56,40)):GOSUB 800:COLOR 15,6:PRINT" ";{BLOCK};:L$=STR$(POINT(65,40))+STR$(POINT(80,40)):GOSUB 800'
    dots = 'FOR X=32 TO 47:L$=L$+HEX$(POINT(X,Y)):NEXT:L$=L$+" ":'
    for k in (0, 1):
        p[f"SCREEN 6, colours set before it: KANJI{k}"] = (f'100 FOR B=4 TO 15:SCREEN 0:CALL KANJI{k}:COLOR 19-B,B:SCREEN 6:LINE(0,0)-(511,211),0,BF:LOCATE 4,1:PRINT"   ";:Y=24:{dots}LOCATE 4,1:PRINT {BLOCK};:Y=17:{dots}\n'
                                                           f'110 LOCATE 0,3:PRINT CHR$(27);"K";:Y=56:{dots}LOCATE 5,4:PRINT CHR$(27);"K";:Y=70:{dots}LOCATE 0,30:PRINT:Y=200:{dots}PRINT CHR$(12);:Y=100:{dots}GOSUB 800:NEXT')
    for s in (8, 12):
        p[f"colours in SCREEN {s}"] = f'100 SCREEN 0:CALL KANJI0:SCREEN {s}:COLOR 200,17:LINE(0,0)-(255,211),3,BF:LOCATE 4,2:PRINT"  ";{BLOCK};:L$=STR$(VPEEK(10273))+STR$(VPEEK(10296)):GOSUB 800:PRINT CHR$(12);:L$=STR$(VPEEK(25443)):GOSUB 800'
    for s in (10, 11):
        p[f"colours in SCREEN {s}"] = (f'100 SCREEN 0:CALL KANJI0:SCREEN {s}:FOR I=0 TO 15:VPOKE 47*256+I,I*16+I:VPOKE 40*256+I,I*16+I:NEXT:COLOR 9,6:LOCATE 0,2:PRINT" ";{BLOCK};:FOR I=0 TO 7:L$=L$+" "+HEX$(VPEEK(47*256+I)):NEXT:GOSUB 800\n'
                                       '110 FOR I=12 TO 15:L$=L$+" "+HEX$(VPEEK(40*256+I)):NEXT:GOSUB 800:LOCATE 0,12:PRINT:L$=HEX$(VPEEK(31*256+3)):GOSUB 800:PRINT CHR$(12);:L$=HEX$(VPEEK(25800)):GOSUB 800')
    p["INPUT"] = ONE + 'LOCATE 0,3:POKE &HFBF0,65:POKE &HFBF1,13:POKE &HF3FA,&HF0:POKE &HF3F8,&HF2:INPUT"Q";A$:L$=A$+STR$(PEEK(&HFCAF)):GOSUB 800'
    at, free = 'L$=L$+STR$(CSRLIN)+STR$(PEEK(&HF3DD))+" /":', "CHR$(&H81)+CHR$(&H40)"
    for where, start in (("SCREEN 5", ONE), ("the text screen", "100 SCREEN 0:CALL KANJI0:WIDTH 32:")):
        p[f"a place a kanji left free: {where}"] = start + (f'LOCATE 31,2:PRINT {free};:{at}FOR I=0 TO 4:PRINT CHR$(8);:{at}NEXT:GOSUB 860:LOCATE 31,2:PRINT" ";:LOCATE 0,3:PRINT CHR$(8);:{at}LOCATE 31,2:PRINT {free};\n'
                                                            f'105 LOCATE 30,2:PRINT CHR$(28);:{at}LOCATE 0,3:PRINT CHR$(29);:{at}LOCATE 0,3:PRINT CHR$(127);:{at}GOSUB 860:PRINT CHR$(12);:LOCATE 0,3:PRINT CHR$(8);:{at}FOR R=1 TO 5:LOCATE 31,R:PRINT {free};:NEXT:GOSUB 860\n'
                                                            f'110 LOCATE 0,3:PRINT CHR$(27);"M";:FOR R=1 TO 6:LOCATE 0,R:PRINT CHR$(8);:{at}NEXT:GOSUB 860:LOCATE 0,3:PRINT CHR$(27);"L";:FOR R=1 TO 6:LOCATE 0,R:PRINT CHR$(8);:{at}NEXT:GOSUB 860\n'
                                                            f'115 LOCATE 4,2:PRINT CHR$(27);"K";:LOCATE 0,3:PRINT CHR$(8);:{at}LOCATE 0,5:PRINT CHR$(27);"J";:LOCATE 0,6:PRINT CHR$(8);:{at}GOSUB 860')
    p["another SCREEN: the first character"] = "100 SCREEN 0:CALL KANJI0:FOR I=0 TO 7:READ A,B:SCREEN A:PRINT:PRINT:PRINT\" \";:SCREEN B:" + at + 'PRINT" ";:' + at + "GOSUB 860:NEXT:SCREEN 0:LOCATE 3,3:PRINT\" \";:SCREEN 5:LOCATE 4:PRINT\" \";:" + at + "GOSUB 860:DATA 5,5,5,8,8,10,10,12,5,7,6,6,2,4,4,4"
    rows = 'FOR I=2 TO H STEP 8:L$=L$+HEX$(POINT(9,I)):NEXT:L$=L$+" ":FOR I=2 TO H STEP 8:L$=L$+HEX$(POINT(W-3,I)):NEXT:GOSUB 800'
    for k, s in ((0, 5), (1, 5), (3, 5), (1, 7), (0, 4), (1, 4), (1, 3)):
        w, h, low = 512 if s == 7 else 256, 191 if s < 5 else 211, 2 if s == 3 else 11
        start = f'100 SCREEN 0:KEY OFF:FOR I=1 TO 5:KEY I," ":NEXT:CALL KANJI{k}:SCREEN {s}:COLOR 15,4:W={w}:H={h}:FOR I=0 TO H\\16:LINE(0,I*16)-(W-1,I*16+15),(I MOD 13)+1,BF:NEXT:'
        p[f"up to the right edge: KANJI{k}, SCREEN {s}"] = start + f'LOCATE 1,{low // 3}:PRINT CHR$(27);"K";:{rows}:LOCATE 1,{low // 3}:PRINT CHR$(27);"M";:{rows}:PRINT CHR$(27);"L";:{rows}:LOCATE 0,{low}:PRINT CHR$(27);"J";:{rows}:LOCATE 0,30:PRINT:PRINT:{rows}'
        p[f"KEY ON, KEY OFF: KANJI{k}, SCREEN {s}"] = start + f'KEY OFF:{rows}:LOCATE 3,30:PRINT" ";:KEY ON:{at}{rows}:PRINT:{at}{rows}:KEY OFF:{rows}'
    p["KEY ON with the cursor on the last row: the text screen"] = ('100 SCREEN 0:KEY OFF:FOR I=1 TO 5:KEY I," ":NEXT:CALL KANJI0:WIDTH 32:FOR I=0 TO 12:COLOR 15,I+1:LOCATE 5,I:PRINT"  ";:NEXT:COLOR 15,14\n'
                                                                    '110 KEY ON:S=PEEK(&HFFF6):FOR I=6 TO 207 STEP 16:L$=L$+HEX$(VPEEK(((I+S)AND 255)*128+20)AND 15):NEXT:L$=L$+STR$(CSRLIN):LPRINT L$:L$="":KEY OFF')
    words = ["COLOR=(3,1,2,3)", "COLOR=NEW", "COLOR=RESTORE", "COLOR", "KEY ON", "KEY OFF", "LOCATE 3,4", "BEEP", "SET PAGE 0,0", "SET SCROLL 8,8", "PUT KANJI(9,9),&H3021", "PUT SPRITE 0,(9,9),1,1", "SCREEN ,2", "SCREEN 5,2", "SCREEN 5,,,,,3", "SCREEN 6"]
    for i in (0, 8):
        p[f"statements {i // 8 + 1}"] = '100 SCREEN 0:CALL KANJI2:SCREEN 5:PRINT"ab";\n' + "".join(f'{101 + 2 * k} L$="{x}":{x}\n{102 + 2 * k} GOSUB 850:GOSUB 800\n' for k, x in enumerate(words[i:i + 8]))[:-1]
    return p


def split(text):
    """A line of more than 200 characters becomes several, broken between statements; an IF keeps the rest of its line."""
    out = []
    for line in text.split("\n"):
        if len(line) < 200:
            out.append(line)
            continue
        n, _, body = line.partition(" ")
        n, parts, quoted, now = int(n), [], False, ""
        for ch in body:
            quoted ^= ch == '"'
            if ch == ":" and not quoted and not now.startswith("IF"):
                parts.append(now)
                now = ""
            else:
                now += ch
        row = ""
        for x in parts + [now]:
            if row and len(row) + len(x) > 180:
                out.append(f"{n} {row}")
                n, row = n + 1, x
            else:
                row = row + ":" + x if row else x
        out.append(f"{n} {row}")
    return "\n".join(out)


def ask(job):
    name, machine = job
    a = basrun.run(HEAD + split(PROGRAMS[name]) + END + TAIL, [machine], limit=150)[machine]
    rows = [re.sub(r"\s+", " ", re.sub(r"\x1b.|\0", "", x)).strip() for x in a.printer]
    if not rows or rows[-1] != "END":
        return "\n".join(rows) + "\n(stops)"
    return "\n".join(rows[:-1])


PROGRAMS = programs()


def main(argv):
    record = argv[:1] == ["--record"]
    machines = REFS if record else argv[1:] or OURS
    with ThreadPoolExecutor(8) as ex:
        jobs = [(n, m) for n in PROGRAMS for m in machines]
        got = dict(zip(jobs, ex.map(ask, jobs)))
    if record:
        bad = [n for n in PROGRAMS if "(stops)" in got[n, REFS[0]] or any(got[n, m] != got[n, REFS[0]] for m in REFS)]
        for n in bad:
            print("==", n, *(f"\n{m}\n{got[n, m]}" for m in REFS))
        if bad:
            return 1
        with open(OUT, "w") as f:
            f.write(f"# command: python3 probes/kanji/kanjigraph_probe.py --record\n# the same answers on {', '.join(REFS)}\n" + "".join(f"== {n}\n{got[n, REFS[0]]}\n" for n in PROGRAMS))
        print(len(PROGRAMS), "programs recorded")
        return 0
    want = {b.split("\n", 1)[0]: b.split("\n", 1)[1].rstrip("\n") for b in open(OUT).read().split("\n== ")[1:]}
    red = 0
    for m in machines:
        wrong = [n for n in PROGRAMS if got[n, m] != want.get(n)]
        for n in wrong:
            for a, b in zip((want.get(n) or "").split("\n") + ["-"] * 9, got[n, m].split("\n")):
                if a != b:
                    print(f"  {m} {n}\n    original {a}\n    ours     {b}")
        print(f"{m}: {len(PROGRAMS) - len(wrong)} of {len(PROGRAMS)} programs as the originals")
        red += len(wrong)
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
