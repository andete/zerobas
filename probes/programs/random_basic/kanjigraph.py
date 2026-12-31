# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read. Only blanks are printed, so no letter shape is in an answer.
"""kanjigraph -- PRINT on a graphics screen in the kanji mode, MSX2+ and turbo R: gen(seed, n) -> a BASIC program's text.

Blanks, control characters and ESC codes on a picture of coloured bands; after each line the place, now and then a sum over dots of the picture."""
import random
import re

LINES, LIMIT = 24, 2400
MSX2P = True        # only the machines with the kanji mode
HEAD = ['10 CALL KANJI0:CALL ANK:CLEAR 1000:ON ERROR GOTO 900:DEFINT A-Z:FOR I=1 TO 5:KEY I," ":NEXT']
TAIL = ["700 FOR I=0 TO 13:LINE(I*4,I*16)-(W-1,I*16+15),(I*7+1)AND C,BF:NEXT:RETURN",
        "750 T!=0:FOR Y=1 TO H STEP 7:FOR X=1 TO W-1 STEP V:T!=T!*3+POINT(X,Y):T!=T!-INT(T!/9973)*9973:NEXT:NEXT:LPRINT T!;:RETURN",
        "800 LPRINT CSRLIN;POS(0);PEEK(&HF3B0);PEEK(&HF3B1);:RETURN",
        '900 LPRINT"E";ERR;:RESUME NEXT']


def cut(printer):
    """the printer's lines without the codes of a kanji printer -> {test: answer}"""
    text = re.sub(r"\x1b.|\0", "", "\n".join(printer))
    return {m[1]: m[2].strip("\n") for m in re.finditer(r"(?ms)^(\d{3}):(.*?)(?=^\d{3}:|\Z)", text)}


def item(r):
    k = r.randrange(14)
    if k < 4:
        return f"SPC({r.choice([1, 1, 2, 3, 5, 9, 30, 70, 200])})"
    if k == 4:
        return "CHR$(&H81)+CHR$(&H40)"
    if k == 5:
        return f'CHR$({r.choice([0x81, 0x90, 0xE0])});" "'      # a first half, and what no kanji can end in
    if k < 9:
        return f"CHR$({r.choice([8, 8, 9, 9, 10, 11, 12, 13, 28, 29, 30, 31, 127])})"
    if k == 9:
        return f"STRING$({r.randrange(1, 9)},{r.choice([9, 10, 8, 127, 28, 30])})"
    if k < 13:
        return f'CHR$(27);"{r.choice("AABBCCDDHJKKLLMM")}"'
    return f'CHR$(27);"Y";CHR$({r.randrange(32, 60)});CHR$({r.randrange(32, 100)})'


def screen(r):
    s = r.choice([2, 3, 4, 5, 5, 5, 6, 7, 7, 8, 10, 11, 12])
    wide = s in (6, 7)
    colours = {6: 3, 8: 255, 11: 255, 12: 255}.get(s, 15)
    height = 191 if s < 5 else 211
    return s, colours, f"SCREEN {s}:W={512 if wide else 256}:V={23 if wide else 11}:C={colours}:H={height - 2}:GOSUB 700"


def gen(seed, n=LINES):
    r = random.Random(seed * 15485863)
    s, colours, start = screen(r)
    out = [f"SCREEN {r.randrange(2)}:CALL KANJI{r.randrange(4)}", start]
    since = 0
    for _ in range(n):
        k = r.randrange(20)
        if k == 0:
            s, colours, x = screen(r)
        elif k == 1:
            x = f"CALL KANJI{r.randrange(4)}"
        elif k == 2:
            x = r.choice(["CALL CLS", "CLS", f"WIDTH {r.choice([26, 32, 40, 80])}", "KEY ON", "KEY OFF"])
        elif k == 3 and s > 4:
            a = r.randrange(4 if s < 7 else 2)
            x = f"SET PAGE {a},{a}" + r.choice(["", ":GOSUB 700"])
        elif k < 7:
            x = f"COLOR {r.randrange(colours + 1)},{r.randrange(colours + 1)}"
        elif k < 11:
            x = "LOCATE " + r.choice([f"{r.randrange(34)},{r.randrange(26)}", f",{r.randrange(14)}", f"{r.randrange(90)}", f"{r.randrange(9)},{r.randrange(5)},{r.randrange(2)}"])
        else:
            x = "PRINT " + "".join(item(r) + ";" for _ in range(r.randrange(1, 4))) + r.choice(["", "TAB(%d);" % r.randrange(40), 'CHR$(13);'])
            if r.random() < .25:
                x = x[:-1]
        after = "GOSUB 800"
        since += 1
        if since > 6 and r.random() < .3 or len(out) == n + 1:
            after += ":GOSUB 750"
            since = 0
        out.append((x, after))
    p = [f"50 {out[0]}", f"60 {out[1]}"]
    for i, (x, after) in enumerate(out[2:]):
        t = 100 + 10 * i
        p += [f'{t - 5} LPRINT:LPRINT"{t}:";', f"{t} {x}", f"{t + 1} {after}"]
    return "\r\n".join(HEAD + p + ["690 LPRINT:SCREEN 0:KEY OFF:CALL ANK:END"] + TAIL) + "\r\n"
