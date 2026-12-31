# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""fm -- FM music, for the MSX2+ and the turbo R: gen(seed, n) -> a BASIC program's text.

A program starts with one of the forms of CALL MUSIC. A test is a PLAY # with one string or more, for FM, drums and PSG, some with a mistake in the last one, or a CALL
statement with a mistake in its text. It prints the error, or T and how long the music took, and whether each string still plays when the first one has ended.
Left out: CALL VOICE COPY into an array, which gives a maker's voices; X with music behind it and CALL MUSIC(0), after which an FS-A1GT hangs
(docs/concepts/fm-music.md); a `*` in a CALL, where the originals stop.
"""
import random
import re

import mistakes
import play

LINES, LIMIT = 24, 1500
MSX2P = True
same = play.same
MODES = [("CALL MUSIC", 3, 1), ("CALL MUSIC(1,0,1,1,1)", 3, 1), ("CALL MUSIC(0,0,2,1,3)", 3, 0), ("CALL MUSIC(0,0,1,1,1,1,1,1,1,1,1)", 9, 0), ("CALL MUSIC(1,0,6)", 1, 1),
         ("CALL MUSIC(1,0)", 0, 1), ("CALL MUSIC(0,0,9)", 1, 0), ("CALL MUSIC(1,0,2,2)", 2, 1)]
CALLS = """CALL VOICE(@1)|CALL VOICE(@0,@6,@12)|CALL VOICE(,@3)|CALL VOICE(@I,@J)|CALL PITCH(440)|CALL PITCH(I+410)|CALL TRANSPOSE(100)|CALL TRANSPOSE(-1200)|CALL TEMPER(9)|CALL TEMPER(J)|CALL BGM(1)
CALL PLAY(0,I)|CALL PLAY(1,J)|CALL PLAY(2,A!)|CALL STOPM|CALL AUDREG(48,16)|CALL AUDREG(56,J,0)|CALL VOICE(@63)|CALL VOICE(D%)|CALL VOICE(@1,D%)|CALL TEMPER(21):CALL TEMPER(9)|CALL PLAY(J,I)""".replace("\n", "|").split("|")
WRONG = ["H", "O0", "O9", "V16", "@V128", "@64", "Q0", "Q9", "T31", "T256", "L0", "L65", "N97", "A65", "R0", "R65", "V=", "V=A", "X", "XA$", "=A;", "E#", "B#", "F-", "C-", "O-1", "V 9", "N", "O", "L", "T",
         "@", "@W", "@W65", "@W0", "Q", "Y", "Y56", "Y57,1", "Y48,256", "Y 48,1", "{CDE", "}", "{}", "{C}65", "{C}0", "{{C}}", "{R}", "3", "!", "S16", "M0", "Z", "&&", "O8>", "O1<", "A.64", "A&3", "XZ;", "V=Z$;", "@A", "{O4C}", "@V=A"]


def fm(r, wrong, long):
    c = lambda *a: r.choice(a)  # noqa: E731
    p = [c("T255", "T240L16", "L32T255", "T255L64")]
    for _ in range(r.randrange(1, long)):
        k = r.randrange(26)
        if k < 9:
            p.append(r.choice("ABCDEFG") + c("", "", "#", "+", "-") + c("", "", "8", "16", "32", "64", "24", "7") + c("", "", "", ".", ".."))
        elif k < 11:
            p.append(c("&", "&C16", "C16&D16", "C&C"))
        elif k == 11:
            p.append("{" + "".join(r.choice("CDEFG") + c("", "", "+", "8") for _ in range(r.randrange(1, 7))) + "}" + c("", "8", "4", "16", "8."))
        elif k == 12:
            p.append(f"Q{r.randrange(1, 9)}")
        elif k == 13:
            p.append(f"@{r.randrange(64)}")
        elif k == 14:
            p.append(f"@V{r.randrange(128)}")
        elif k == 15:
            p.append("@W" + c("16", "64", "", "8."))
        elif k == 16:
            p.append(c("Y48,16", "Y56,0", "Y=A;,1"))
        elif k == 17:
            p.append(c("=A;", " ", "c32", "o4", "v=A;", "L=A%;", "N=A;", "O=B(1);", "r64"))
        elif k == 18:
            p.append(c(">", "<"))
        elif k == 19:
            p.append(f"O{r.randrange(1, 9)}")
        elif k == 20:
            p.append(f"N{r.randrange(97)}")
        elif k == 21:
            p.append(f"V{r.randrange(16)}")
        elif k == 22:
            p.append("R" + c("", "16", "64", "8."))
        elif k == 23:
            p.append(f"L{r.randrange(8, 65)}")
        elif k == 24:
            p.append(f"T{r.randrange(150, 256)}")
        elif wrong:
            p.append(r.choice(WRONG))
    return "".join(p) + ("XA$;" if r.random() < .06 else "")


def drums(r, wrong, long):
    p = ["T255"]
    for _ in range(r.randrange(1, long)):
        p.append("".join(r.choice("BSMCH") + r.choice(["", "", "", "!"]) for _ in range(r.randrange(1, 5))) + r.choice(["8", "16", "4", "32", "8.", "64"]))
        if r.random() < .3:
            p.append(r.choice(["V9", "@V99", "@A5", "R16", "R8", "T200", "@A15", "V=A;", "Y48,2"]))
        if wrong and r.random() < .1:
            p.append(r.choice(["B", "A8", "B0", "B65", "@A16", "@A", "L8", "O4", "B8!", "!8", "BH", "Q4", ">", "R", "{B8}", "N5", "B H8"]))
    return "".join(p)


def psg(r, wrong, long):
    p = ["T255L32"]
    for _ in range(r.randrange(1, long)):
        p.append(r.choice(["C", "D16", "E8.", "F#", ">", "<", "&", "C&D", "@W16", "N0", "N36", "R16", "Q4", "@3", "@V9", "Y48,0", "V9", "S1M500", "O5", "L16"] + (["{CDE}8", "V16", "S16", "@V200", "@W0"] if wrong else [])))
    return "".join(p)


def gen(seed, n=LINES):
    r = random.Random(seed * 32452843)
    start, voices, drum = r.choice(MODES)
    main, subs = [], []
    for i in range(n):
        at = 10000 + 10 * i
        main.append(f'{100 + i} LPRINT"{100 + i}:";:GOSUB {at}:LPRINT')
        if r.random() < .25:
            while True:
                s = mistakes.mistake(r, r.choice(CALLS))
                if s.startswith(("CALL", "_")) and "COPY" not in s and "*" not in s and not re.search(r"BGM\(0|MUSIC|KANJI|SYSTEM|FORMAT", s.upper()) and not mistakes.surplus(s[4:]):
                    break
            subs += [f"{at} I=1:J=2:A!=3:{s}", f'{at + 1} LPRINT"=";I;J;A!;:CALL STOPM:RETURN']
            continue
        kinds = [fm] * voices + [drums] * drum + [psg] * 3
        number = r.choice(["#2,", "#2,", "#2,", "#3,", "#0,", "", "#J,"])
        if number in ("#0,", ""):
            kinds = [psg] * 3
        most = r.choice([1, 1, 2, 3, len(kinds)])
        p, wrong = [], r.random() < .5
        for j, k in enumerate(kinds[:most]):
            p.append('"' + ("" if r.random() < .1 else k(r, wrong and j == min(most, len(kinds)) - 1, 9 if most == 1 else 6)) + '"')
        if r.random() < .04:
            p += ['"C"'] * (len(kinds) + 1 - len(p))
        while len(x := f"{at} J=2:TIME=0:PLAY {number}" + ",".join(p)) > 250:
            p.pop()
        subs += [x, f"{at + 1} GOSUB 800:RETURN"]
    tail = ['800 CALL PLAY(0,P):IF P THEN 800', '810 LPRINT"T";TIME;:FOR K=1 TO 3:CALL PLAY(K,P):LPRINT P;:NEXT:CALL STOPM:RETURN', '9000 LPRINT"E";ERR;:RESUME NEXT']
    head = [f"5 CLEAR 900:{start}", "10 ON ERROR GOTO 9000:DIM B(3),D%(15)", '20 A=12:A%=48:A$="C32E32":B(1)=6:B$="H":C=500:Z=5:Z$="5"']
    return "\r\n".join([*head, *main, f"{100 + n} END", *tail, *subs]) + "\r\n"
