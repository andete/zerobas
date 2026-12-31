#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""MSX-JE, the interface to a kanji dictionary: what the published description leaves open.

A BASIC program finds the dictionary and calls it. The terminal calls: keys go into the key buffer; the answer is the status of call 6, what it
wants drawn, and the accepted text. The dictionary calls: the number of a candidate at both ends, the groups, accepting, odd texts, adding and
deleting words that do not exist. The same
on the FS-A1WX, FS-A1WSX, FS-A1ST and FS-A1GT; their answers are in evidence/msxje_probe.out.

    python3 evidence/msxje_probe.py --record              the four originals; refuses when they differ
    python3 evidence/msxje_probe.py --check MACHINE ...   ours against that; rows that are in evidence/msxje_ours.out may be as there
    python3 evidence/msxje_probe.py --ours MACHINE        writes that file: every row where our dictionary answers something else

Our words are others, so a phrase can begin and end at other places and another word can be first. READ evidence/msxje_ours.out after writing it.

CLEAN-ROOM: our own programs, the published calls, and reads of our own buffers and of the work area that we lend to the dictionary, nothing
else. A few everyday words. A dictionary is its maker's: every kanji in an answer becomes a 〓 before it is shown, and a list of candidates is
only counted as none, one or more.
"""
import os
import pathlib
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "probes/lib"), str(ROOT / "evidence")]
import basrun  # noqa: E402
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402

REFS = ["Panasonic_FS-A1WX", "Panasonic_FS-A1WSX", "Panasonic_FS-A1ST", "Panasonic_FS-A1GT"]
OUT = ROOT / "evidence/msxje_probe.out"
OURS = ROOT / "evidence/msxje_ours.out"
HEAD = r'''
1 CLEAR 2000,&H9FFF:DEFINT A-Z:BLOAD"JE.BIN":DEFUSR=&HD003:DEFUSR1=&HD000:GOTO 3
2 D1=D:C1=C:POKE &HD100,F:POKE &HD106,D AND 255:POKE &HD107,(D AND &HFF00)\256 AND 255:POKE &HD108,C AND 255:POKE &HD109,(C AND &HFF00)\256 AND 255:U=USR1(0):A=PEEK(&HD111):RETURN
45 D=0:C=0:GOTO 2
3 S=(INP(&HA8)\64) AND 3:IF PEEK(&HFCC1+S)>127 THEN S=S+128+(((255-PEEK(&HFFFF))\64) AND 3)*4
4 POKE &HD006,S:U=USR(0):IF PEEK(&HD110)=0 THEN LPRINT"no dictionary":END
5 POKE &HD101,PEEK(&HD401):POKE &HD102,PEEK(&HD402):POKE &HD103,PEEK(&HD403):POKE &HD104,0:POKE &HD105,&HA0:GOTO 100
'''
# 50: what HL points to, only inside our work area; 60: K$ into the key buffer; 70: calls 6, 7 and 8
TERM = r'''
50 X=(PEEK(&HD117)-160)*256+PEEK(&HD116):IF X<0 OR X>2300 THEN LPRINT"elsewhere ";:RETURN
52 LPRINT"{";:Y=0:FOR I=0 TO 250:V=PEEK(&HA000+X):X=X+1:LPRINT RIGHT$("0"+HEX$(V),2);:IF V=0 AND Y<>18 AND Y<>24 THEN I=250
54 Y=V:NEXT:LPRINT"} ";:RETURN
60 FOR I=1 TO LEN(K$) STEP 2:POKE &HFBF0+I\2,VAL("&H"+MID$(K$,I,2)):NEXT:POKE &HF3FA,&HF0:POKE &HF3FB,&HFB:G=240+LEN(K$)\2:POKE &HF3F8,G AND 255:POKE &HF3F9,251-(G>255):RETURN
70 F=6:D=0:C=0:GOSUB 2:M=A:LPRINT"status";M;:IF M AND 1 THEN GOSUB 50
72 IF M AND 2 THEN F=7:GOSUB 2:LPRINT"text ";:GOSUB 50:F=8:GOSUB 2:LPRINT"reading ";:GOSUB 50
74 G=(PEEK(&HF3F8)-PEEK(&HF3FA)) AND 255:LPRINT"keys left";G;:RETURN
'''
# 20: W$ (hexadecimal) as a text at $D200; 30: call F with the buffers $D280 and $D300, V$ and R$ from them
DICT = r'''
20 T$="":FOR I=1 TO LEN(W$) STEP 2:IF LEN(W$)>0 THEN T$=T$+CHR$(VAL("&H"+MID$(W$,I,2)))
21 NEXT:POKE &HD200,LEN(T$):IF LEN(T$)>0 THEN FOR I=1 TO LEN(T$):POKE &HD200+I,ASC(MID$(T$,I,1)):NEXT
22 RETURN
30 FOR I=0 TO 69:POKE &HD280+I,238:POKE &HD300+I,238:NEXT:D=&HD280:C=&HD300:GOSUB 2
31 V$="":L=PEEK(&HD280):IF L=238 THEN V$="untouched" ELSE IF L>0 THEN FOR I=1 TO L:V$=V$+CHR$(PEEK(&HD280+I)):NEXT
32 R$="":L=PEEK(&HD300):IF L=238 THEN R$="untouched" ELSE IF L>0 THEN FOR I=1 TO L:R$=R$+CHR$(PEEK(&HD300+I)):NEXT
33 RETURN
40 F=&H47:D=&HD200:C=0:GOSUB 2:N=A:RETURN
'''


def h(s):
    return s.encode("latin-1").hex().upper()


def F(n):
    return f"013{n}"


UP, DOWN, LEFT, RIGHT, ESC, DEL, HOME, CLS, INS, TAB = "1E", "1F", "1D", "1C", "1B", "7F", "0B", "0C", "12", "09"
SESSIONS = {
    "without a key": [""],
    "one key at a time": [h("n"), h("i"), h("h"), h("o"), h("n"), h(" "), h(" "), h(" "), h("\r"), h("\r")],
    "a sentence": [h("toukyouniiku"), h(" "), h("\r"), h("\r")],
    "F keys": [h("nihon"), F(2), F(3), F(1), F(4), h(" "), F(5)],
    "F keys without a text": [F(1), F(2), F(3), F(4), F(5)],
    "editing": [h("abc"), h("\b"), DEL, LEFT, LEFT, h("ka"), RIGHT, HOME, ESC, h("kan"), ESC, h("ka"), h(" "), ESC, ESC],
    "more editing": [h("kakiku"), LEFT, h("\b"), DEL, HOME, INS, TAB, CLS, LEFT * 5, RIGHT * 5],
    "arrows": [h("nihon"), DOWN, DOWN, UP, UP, RIGHT, DOWN, LEFT],
    "typing on": [h("nihon"), h(" "), h("ka"), h("\r")],
    "BS behind a conversion": [h("kaku"), h(" "), h("\b"), h("\r")],
    "keys without a text": [h("a"), h("\r"), h(" "), h("-"), h("\r"), h("A1!"), h("\r"), DEL],
    "Return without a text": [h("\r")], "ESC without a text": [ESC], "an arrow without a text": [DOWN],
    "half-width kana": ["C6CECC", h("\r")], "hiragana of the MSX": ["E698F8", h(" ")],
    "the code 01 3F": [h("ka"), h("ki"), "013F", h("kan"), h(" "), "013F", "013F", h("\r"), h("ka"), "0132", "013F", h("\r")],
    "kana of a phrase, twice": [h("kan"), h(" "), F(2), F(2), "013F", F(2), F(3), F(2), h("\r"), h("\r")],
    "a long text": [h("a" * 14), h("i" * 14), h("u" * 14), h("e" * 14), h("\r")],
}
WORDS = ["にほん", "わたし", "とうきょうにいく"]
TEXTS = ["", "A", " ", "abc", "12", "ﾆﾎﾝ", "あ い", "ａｂｃ", "ａ", "１２", "ニホン", "。", "ー", "ん", "っ", "ゃ", "を", "亜", "あ亜", "亜あ", "　", "あ　い", "ａい", "いａ", "１い", "（い）", "い。",
         "きー", "、" * 32, "、" * 33]


def session(keys):
    p, n = TERM + "100 F=2:D=2560:C=0:GOSUB 2:F=4:GOSUB 45:LPRINT\"start\"\n", 200
    for k in keys:
        n += 10
        p += f'{n} K$="{k}":GOSUB 60\n{n + 2} GOSUB 70:IF G>0 OR (M AND 2) THEN Z=Z+1:IF Z<16 THEN LPRINT" | ";:GOTO {n + 2}\n{n + 4} Z=0:LPRINT\n'
    return p + f'{n + 10} F=3:GOSUB 45:LPRINT"END":END\n'


def sizes():
    return TERM + r'''100 F=1:GOSUB 45:LPRINT"sizes";PEEK(&HD116)+256*PEEK(&HD117);PEEK(&HD114)+256*PEEK(&HD115);PEEK(&HD112)+256*PEEK(&HD113)
110 F=2:D=2560:C=0:GOSUB 2:F=4:GOSUB 45:F=9:D=20:C=5*256+28:GOSUB 2:LPRINT"windows ";:GOSUB 50:LPRINT
120 K$="":GOSUB 60:F=10:GOSUB 45:LPRINT"call 10, no key";A
130 K$="61":GOSUB 60:F=10:GOSUB 45:LPRINT"call 10, a letter";A;"keys left";PEEK(&HF3F8)-PEEK(&HF3FA)
140 K$="05":GOSUB 60:F=10:GOSUB 45:LPRINT"call 10, CTRL+E";A;"keys left";PEEK(&HF3F8)-PEEK(&HF3FA)
150 K$="0131":GOSUB 60:F=10:GOSUB 45:LPRINT"call 10, F1";A;"keys left";PEEK(&HF3F8)-PEEK(&HF3FA)
160 F=0:GOSUB 45:LPRINT"0";A:F=11:GOSUB 45:LPRINT"11";A:F=&H51:GOSUB 45:LPRINT"$51";A:F=255:GOSUB 45:LPRINT"$FF";A:K$="":GOSUB 60:F=3:GOSUB 45:LPRINT"END":END
'''


def word(w):
    return DICT + f'''100 F=2:D=2560:C=0:GOSUB 2:F=&H46:GOSUB 45:LPRINT"open";A:W$="{w.encode("shift_jis").hex().upper()}":GOSUB 20:GOSUB 40''' + r'''
110 B=0:FOR J=1 TO N:F=&H48:GOSUB 30:B=B-(A<>J):NEXT:LPRINT"candidates with another number than expected";B
120 F=&H48:GOSUB 30:LPRINT"after the last";A;V$;" ";R$:F=&H48:GOSUB 30:LPRINT"again";A
130 F=&H49:GOSUB 30:LPRINT"then the previous one: one less than the last";A=N-1
140 F=&H4B:GOSUB 45:LPRINT"previous group at the first one: the same";A=N:F=&H48:GOSUB 30:LPRINT"its first candidate";A
150 F=&H49:GOSUB 30:LPRINT"before the first";A;V$
160 Q=0:F=&H48:GOSUB 40:F=&H48:GOSUB 30:A$=V$+R$
170 Q=Q+1:F=&H4A:GOSUB 45:F=&H48:GOSUB 30:IF V$+R$<>A$ AND Q<30 THEN 170 ELSE LPRINT"the groups go round";Q<30
180 GOSUB 40:F=&H4A:GOSUB 45:F=&H4A:GOSUB 45:F=&H4B:GOSUB 45:F=&H48:GOSUB 30:LPRINT"previous group from the third: the first";V$+R$=A$
190 GOSUB 40:FOR J=1 TO N:F=&H48:GOSUB 30:NEXT:B$=V$:FOR I=0 TO 69:POKE &HD300+I,238:NEXT
200 F=&H4D:D=N:C=&HD300:GOSUB 2:K=A:GOSUB 32:LPRINT"accept the last one: what it showed";R$=B$
210 GOSUB 40:LPRINT"asked again: candidates in the first group";N:F=&H48:GOSUB 30:LPRINT"the one accepted";V$=B$
220 F=&H4A:GOSUB 45:F=&H48:GOSUB 30:LPRINT"the next group has more than one or starts with another";A>0
230 F=&H4E:GOSUB 45:LPRINT"close";A:F=3:GOSUB 45:FOR I=&HA000 TO &HA9FF:POKE I,0:NEXT:F=2:D=2560:C=0:GOSUB 2:F=&H46:GOSUB 45
240 GOSUB 40:F=&H48:GOSUB 30:LPRINT"after an end and a start in an empty work area: the one accepted";V$=B$:LPRINT"END":END
'''


def text(w):
    return DICT + f'''100 F=2:D=2560:C=0:GOSUB 2:F=&H46:GOSUB 45:W$="{w.encode("shift_jis").hex().upper()}":GOSUB 20:GOSUB 40''' + r'''
110 IF N=0 OR N=255 THEN LPRINT N:END
120 F=&H48:GOSUB 30:LPRINT MID$("one more",1-4*(N>1),4);", bytes of the first and of the rest";LEN(V$);LEN(R$);", together the text itself";V$+R$=T$:END
'''


def cells():
    """The published cells of the work area, without the math scratch: what the calls change that a pass of this program itself does not."""
    ranges = [(0xF39A, 0xF55D), (0xF660, 0xF7C4), (0xF857, 0xF97F), (0xFAF5, 0xFBEF), (0xFC18, 0xFD08)]

    def every(line, what):
        return f"{line} O=0\n" + "".join(f"{line + 1 + i} FOR I=0 TO {b - a}:{what.replace('@', f'&H{a:X}')}:O=O+1:NEXT\n" for i, (a, b) in enumerate(ranges)) + f"{line + 8} RETURN\n"
    calls = ["X=1", "F=2:D=2560:C=0:GOSUB 2", "F=4:GOSUB 45", 'K$="61":GOSUB 60:F=6:GOSUB 45', 'K$="20":GOSUB 60:F=6:GOSUB 45', 'K$="0135":GOSUB 60:F=6:GOSUB 45', "F=7:GOSUB 45", "F=3:GOSUB 45"]
    p = TERM + "100 FOR I=0 TO 1999:POKE &HB800+I,0:NEXT\n"
    for i, c in enumerate(calls):
        p += f"{110 + 10 * i} GOSUB 800:{c}\n{115 + 10 * i} E=0:GOSUB {820 if i else 840}" + (f':LPRINT"cells changed by call";F;E' if i else "") + "\n"
    return (p + '300 LPRINT"END":END\n' + every(800, "POKE &HB000+O,PEEK(@+I)") + every(820, "IF PEEK(@+I)<>PEEK(&HB000+O) THEN E=E+1-PEEK(&HB800+O)")
            + every(840, "IF PEEK(@+I)<>PEEK(&HB000+O) THEN POKE &HB800+O,1"))


def battery(machine, code):
    """The word is asked for, a choice accepted, the power switched off and on, and the word asked for again."""
    p = HEAD + DICT + f'''100 F=2:D=2560:C=0:GOSUB 2:F=&H46:GOSUB 45:W$="{WORDS[0].encode("shift_jis").hex().upper()}":GOSUB 20:GOSUB 40:LPRINT"one candidate in the first group";N=1
110 F=&H4D:D=N:C=&HD300:GOSUB 2:F=&H4E:GOSUB 45:F=3:GOSUB 45:END
'''
    disk = msxrun.disk({"AUTOEXEC.BAS": basrun.START, "PROGRAM.BAS": p, "JE.BIN": code})
    return msxrun.session(machine, ["!set power off; set power on", ""], disks={"a": disk}, limit=60, silent=14).printer.decode().split("\r\n")[:-1]


# $40 to $45: letters and kana of other widths and kinds
WIDTHS = {
    0x40: ["ABC xyz", "019!~", "!\"#$%&'()", "*+,-./:;<", "=>?@[\\]^_`{|}", "ｱｲｳｴｵ", "ｶﾞｷﾞﾊﾟﾋﾞ", "ｳﾞ", "ｱﾞ", "ﾞ", "ﾟ", "｡｢｣､･ｰ", "ｧｨｩｪｫｬｭｮｯ", "ﾜｦﾝ", "あ", "漢a", "Aア", "", "aｱa"],
    0x41: ["ＡＢＣ　ｘｙｚ", "０１９！〜", "アイウ", "ガパヴ", "あいう", "がぱ", "ー。「」、・", "ヮヰヱ", "漢", "Ａ漢", "A", "ａ漢ｂ", "", "ゎゐゑ"],
    0x42: ["ka", "kakiku", "KA", "kya", "n", "nn", "nni", "kk", "kka", "shi", "tsu", "ltu", "xa", "q", "k", "a1", "-", "ｱｲ", "ｶﾞ", "か", "カ", "a", "ｋａ", "", "ba.", "a漢"],
    0x43: ["ka", "kakiku", "KA", "kya", "n", "nn", "nni", "kk", "kka", "ltu", "vu", "q", "k", "a1", "-", "ｱｲ", "ｶﾞ", "か", "カ", "ｋａ", "ba.", "a漢", ""],
    0x44: ["アイウ", "ガパヴ", "ヵヶ", "ヮヰヱン", "ー", "あ", "漢", "Ａ", "A", ""],
    0x45: ["あいう", "がぱ", "ゎゐゑん", "ー", "ア", "漢", "Ａ", "A", ""]}


def widths(f):
    p, n = DICT + f"""100 F=2:D=2560:C=0:GOSUB 2:F=&H46:GOSUB 45:GOTO 110
102 GOSUB 20:FOR I=0 TO 69:POKE &HD280+I,238:NEXT:F={f}:D=&HD200:C=&HD280:GOSUB 2:LPRINT A;:L=PEEK(&HD280):IF L=238 THEN LPRINT"untouched":RETURN
104 LPRINT"{{";:IF L>0 AND L<65 THEN FOR I=1 TO L:LPRINT RIGHT$("0"+HEX$(PEEK(&HD280+I)),2);:NEXT
105 LPRINT"00}}":RETURN
""", 110
    for w in WIDTHS[f]:
        p, n = p + f'{n} W$="{w.encode("shift_jis").hex().upper()}":GOSUB 102\n', n + 10
    return p + f'{n} LPRINT"END":END\n'


# each control code, F key and a few odd codes, in each state. Not asked, as the four hang: $A0, $FF and a 1 alone.
STATES = {"nothing typed": [], "kana": ["kaku"], "the cursor inside": ["kaku", "\x1d"], "a conversion": ["kaku "], "two phrases": ["toukyouniiku "], "a conversion of the front part": ["kaku", "\x1d", " "]}
ODD = [f"{c:02X}" for c in (*range(2, 32), 127)] + ["0131", "0132", "0133", "0134", "0135", "0136", "0141", "80", "90", "FE", "A1", "B0"]


def codes(state, part):
    keys = STATES[state]
    p, n = TERM + """100 DIM S$(9):GOTO 102
80 F=2:D=2560:C=0:GOSUB 2:F=4:GOSUB 45:FOR QQ=1 TO NS:K$=S$(QQ):GOSUB 60
81 F=6:D=0:C=0:GOSUB 2:IF PEEK(&HF3F8)<>PEEK(&HF3FA) THEN 81
82 NEXT:K$=K0$:GOSUB 60:LPRINT K0$;" ";:FOR ZZ=1 TO 4:GOSUB 70:IF M AND 7 THEN IF (M AND 4)=0 OR (M AND 2) THEN NEXT
83 LPRINT:RETURN
""" + f"102 NS={len(keys)}" + "".join(f':S$({i + 1})="{h(x)}"' for i, x in enumerate(keys)) + "\n", 110
    for c in ODD[part::3]:
        if keys or c != "0B":
            p, n = p + f'{n} K0$="{c}":GOSUB 80\n', n + 10
    return p + f'{n} LPRINT"END":END\n'


F1, F2, F3, F4, F5, LEFT1 = *(f"\x01{i}" for i in range(1, 6)), "\x1d"
ROWS = {
    "the last place": ["a" * 13 + "ka", "a" * 13 + "kya", "a" * 13 + "nka", "a" * 12 + "kya", "a" * 14 + "\x0e", "a" * 14 + LEFT1 + "i", "a" * 14 + "\xde", "a" * 13 + "n1", "a" * 13 + "n'"],
    "inside a text": ["kakiku\x1d\x1d\x7f", "kakiku\x1d\r", "kakiku\x1d" + F5, "kaku\x1d a", "kaku\x1d" + F2, "kaku\x1d" + F3, "kaku\x1d \r"],
    "two phrases": ["toukyouniiku " + x for x in (F2, F3, "\x1e", "  \x1b", "\r\x1b", "\r\r", F3 + "\r", F2 + "\r", F2 + F5, F3 + " ")],
    "signs": [".,/[]<>-*+", "!\"#$%&'()", "=~^\\|@`{}_:;?"],
    "F1": [F1 + "ka", F1 + F1 + "ka", F4 + "ka", F1 + F4 + "ka", F4 + F1 + "ka", "\x01Aka", "k" + F1 + "a", F1 + "k" + F1 + "a", F1 + "n1.,", F1 + "ka " + F2],
    "the cursor at the start": ["ka" + LEFT1 + x for x in (" ", F2, F3, "\r", F5, "\x08", "\x0e")],
    "runs of letters": ["k" + LEFT1 + "\x1ca", "kya" + LEFT1 * 2 + "k\x1ca", "nk\x08a", "ky\x08a", "n\x08a", "ka" + LEFT1 + "na", "ka" + LEFT1 + "nka", "kan" + LEFT1 + "a", "n ", "nka" + LEFT1 + "\x08"],
    "voice marks": ["ka\xde", "\xb6\xde", "\xca\xdf", "\xca\xde\xdf", "a\xde", "n\xde", "ka\xff", "\xb3\xde", "\x92\xfe"],
    "behind F2 and F3": ["kaku" + x for x in (F2 + " ", F2 + "\x1e", " " + F2 + "\x1e", F3 + "\r", F3 + F5, F2 + F2, F3 + F2)]}
LETTERS = """bdaka bdkka ktyaka qaka abka kaqka b1ka b-ka k1a nka1 nqa nqka nkya nnka nnya nna lkya nshi nchi nkka nkq nq1 n.ka n,ka kkq kkka kkkka nnna nnnna ntsu n1 n- nk1 k-a bd1ka
bd.a bdbda babda kykya kykyaka nky1 nqqa nqaa q1a xqa nxka nlya nltu lltu lya1 kyakya qba. qbaba shsha dhya gyya nyya nyyo nynya cka ckka tcha ttcha nttya nssha Ka kA KA nN Nna k'a kk'a nn'a""".split()


def rows(texts, whole=False):
    """what is drawn and accepted for each text; `whole`: only the text at the end, by F5"""
    p, n = TERM, 110
    p += "100 GOTO 110\n80 F=2:D=2560:C=0:GOSUB 2:F=4:GOSUB 45:LPRINT K$;\" \";:GOSUB 60:Z=0:RETURN\n"
    p += "85 F=6:D=0:C=0:GOSUB 2:M=A:Z=Z+1:IF Z<26 AND PEEK(&HF3F8)<>PEEK(&HF3FA) THEN 85\n86 F=7:GOSUB 2:GOSUB 50:LPRINT:RETURN\n"
    for t in texts:
        p += f'{n} K$="{h(t + F5 if whole else t)}":GOSUB 80' + (":GOSUB 85\n" if whole else f"\n{n + 2} GOSUB 70:Z=Z+1:IF Z<26 AND (G>0 OR (M AND 2)) THEN {n + 2}\n{n + 4} LPRINT\n")
        n += 10
    return p + f'{n} LPRINT"END":END\n'


NU, nu = "ヌネヌネ", "ぬねぬね"


def many(op, readings, words, kinds):
    return [(op, r, w, k) for r in readings for w in words for k in kinds]


# words of our own: + add, - delete: reading, word, kind; ? convert: a reading, and the text of ours that is looked for among the candidates of the first group
OWN = {
    "one word": [("?", nu, "亜亜"), ("+", NU, "亜亜", 1), ("?", nu, "亜亜"), ("+", NU, "亜亜", 1), ("?", nu, "亜亜"), ("-", NU, "亜亜", 1), ("?", nu, "亜亜"), ("-", NU, "亜亜", 1)],
    "kinds": many("+", [NU], ["亜亜"], [0, 1, 2, 3, 4, 5, 6, 255]) + many("-", [NU], ["亜亜"], range(7)),
    "delete kind": [("+", NU, "亜亜", 1), ("-", NU, "亜亜", 2), ("-", NU, "亜亜", 1), ("+", NU, "亜亜", 1), ("+", NU, "亜亜", 2), ("-", NU, "亜亜", 2), ("?", nu, "亜亜"),
                    ("-", NU, "亜亜", 1), ("?", nu, "亜亜")],
    "readings": many("+", ["", "ヌ", "ヌネ", *("ヌ" * n for n in (8, 16, 17, 24, 25, 28, 31, 32)), nu, "ＡＢ", "ヌー", "ーヌ", "ンヌ", "ヌ亜", "AB", "ﾇﾈ", "ヴヌ", "ヶヌ", "ヮヌ", "ッヌ", "ヌ　ネ"],
                     ["亜亜"], [1]),
    "words": many("+", [NU], ["", "亜", *("亜" * n for n in (4, 8, 10, 12, 14, 16, 17, 24, 31)), nu, NU, "ＡＢ", "AB", "ab亜", "亜　亜", "。", "亜a"], [1]),
    "order": [("+", NU, "亜", 1), ("+", NU, "唖", 1), ("?", nu, "亜"), ("?", nu, "唖"), ("+", NU, "娃", 1), ("?", nu, "娃"), ("?", nu, "亜"), ("-", NU, "亜", 1), ("?", nu, "亜"),
              ("?", nu, "唖"), ("?", nu, "娃")],
    "endings": [("+", NU, "亜亜", 1), ("?", nu + "は", "亜亜は"), ("?", nu + "さん", "亜亜さん"), ("?", nu + "する", "亜亜する"), ("+", NU, "唖唖", 5), ("?", nu + "する", "唖唖する"),
                ("?", nu + "は", "唖唖は"), ("+", NU, "娃娃", 2), ("?", nu + "さん", "娃娃さん"), ("+", NU, "阿阿", 4), ("?", nu + "し", "阿阿市")],
    "common words": [("+", "ニホン", "亜亜", 1), ("?", "にほん", "亜亜"), ("+", "カ", "亜", 1), ("?", "か", "亜")],
    "thirty words": many("+", [NU], "亜唖娃阿哀愛挨姶逢葵茜穐悪握渥旭葦芦鯵梓圧斡扱宛姐虻飴絢綾鮎", [1]),
}
DIGITS = ["２かい", "５ふん", "３にん", "かい", "あ２", "お金"]


def sj(t):
    return t.encode("shift_jis").hex().upper()


def own(ops):
    p = DICT + r'''
100 F=2:D=2560:C=0:GOSUB 2:F=&H46:GOSUB 45:GOTO 110
102 X$="":IF LEN(Y$)>0 THEN FOR I=1 TO LEN(Y$) STEP 2:X$=X$+CHR$(VAL("&H"+MID$(Y$,I,2))):NEXT
103 POKE &HD240,LEN(X$)+(KN>=0):IF LEN(X$)>0 THEN FOR I=1 TO LEN(X$):POKE &HD240+I,ASC(MID$(X$,I,1)):NEXT
104 RETURN
105 GOSUB 20:GOSUB 102:F=FF:D=&HD200:C=&HD240:GOSUB 2:LPRINT A:RETURN
106 GOSUB 20:KN=-1:GOSUB 102:GOSUB 40:NN=N:P0=0:IF N=0 OR N=255 THEN LPRINT N:RETURN
107 FOR J=1 TO NN:F=&H48:GOSUB 30:IF V$=X$ AND P0=0 THEN P0=J
108 NEXT:IF P0=0 THEN LPRINT"not there":RETURN ELSE IF P0=1 THEN LPRINT"the first"; ELSE LPRINT"there";
109 IF NN=1 THEN LPRINT", one candidate":RETURN ELSE LPRINT", more candidates":RETURN
'''
    n = 110
    for o in ops:
        p += f'{n} W$="{sj(o[1])}":Y$="{sj(o[2])}' + ('":GOSUB 106\n' if o[0] == "?" else f'{o[3]:02X}":KN={o[3]}:FF={0x4F if o[0] == "+" else 0x50}:GOSUB 105\n')
        n += 10
    return p + f'{n} LPRINT"END":END\n'


def digits():
    """the second candidate for the first phrase is accepted: does it stand alone the next time?"""
    p = DICT + r'''
100 F=2:D=2560:C=0:GOSUB 2:F=&H46:GOSUB 45:GOTO 200
120 GOSUB 20:GOSUB 40:F=&H48:GOSUB 30:GOSUB 30:Z$=V$:F=&H4D:D=2:C=&HD240:GOSUB 2:LPRINT"its length";A;
130 GOSUB 20:GOSUB 40:IF N=1 THEN LPRINT", alone";:ELSE LPRINT", not alone";
140 F=&H48:GOSUB 30:IF V$=Z$ THEN LPRINT", the same":RETURN ELSE LPRINT", another":RETURN
'''
    for i, t in enumerate(DIGITS):
        p += f'{200 + 10 * i} W$="{sj(t)}":GOSUB 120\n'
    return p + '300 LPRINT"END":END\n'


JOBS = {**{f"keys: {k}": session(v) for k, v in SESSIONS.items()}, "sizes, windows, other calls": sizes(), "the work area of BASIC": cells(), "power off and on": None, **{f"word: {w}": word(w) for w in WORDS},
        **{f"text: '{t}'": text(t) for t in TEXTS}, **{f"call ${f:02X}": widths(f) for f in WIDTHS}, **{f"codes: {s}, {i + 1}": codes(s, i) for s in STATES for i in range(3)},
        **{f"rows: {k}": rows(v) for k, v in ROWS.items()}, **{f"letters {i + 1}": rows(LETTERS[i::4], True) for i in range(4)},
        **{f"own words: {k}": own(v) for k, v in OWN.items()}, "digits": digits()}
LABELS = {**{f"own words: {k}": [" ".join(map(str, o)) for o in v] for k, v in OWN.items()}, "digits": DIGITS}
CODES = {5: "clear on", 8: "back", 12: "clear", 18: "reverse", 23: "window", 24: "column", 25: "line", 26: "colours"}


def show(m):
    b, o, i = bytes.fromhex(m[1])[:-1], "", 0
    while i < len(b):
        c = b[i]
        if c in CODES:
            two = c >= 18
            o += f"<{CODES[c]}{' %d' % b[i + 1] if two and i + 1 < len(b) else ''}>"
            i += 1 + two
        elif 0x81 <= c <= 0x9F or 0xE0 <= c <= 0xFC:
            o += "〓" if c >= 0x88 else b[i:i + 2].decode("shift_jis", "replace")
            i += 2
        else:
            o += chr(c) if 32 <= c < 127 else f"\\{c:02X}"
            i += 1
    return "{" + o + "}"


def ask(machines):
    out = probe_tmp.tmp("msxje.bin")
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", str(ROOT / "evidence/msxje.asm"), out], check=True, capture_output=True)
    code = pathlib.Path(out).read_bytes()
    jobs = [(m, k) for m in machines for k in JOBS]

    def one(j):
        if JOBS[j[1]] is None:
            return battery(j[0], code)
        a = basrun.run(HEAD + JOBS[j[1]], [j[0]], files={"JE.BIN": code}, limit=170)[j[0]]
        rows = [re.sub(r"\{([0-9A-F]*)\}", show, x).rstrip() for x in a.printer]
        labels = LABELS.get(j[1], [])
        rows = [f"{labels[i]} -> {r.strip()}" if i < len(labels) else r for i, r in enumerate(rows)]
        return rows if rows and not a.error else rows + [f"(stops: {a.error})"]
    with ThreadPoolExecutor(8) as ex:
        got = dict(zip(jobs, ex.map(one, jobs)))
    return {m: {k: got[m, k] for k in JOBS} for m in machines}


def parts(file):
    found = {}
    for part in file.read_text().split("== ")[1:]:
        k, *found[k] = part.rstrip("\n").split("\n")
    return found


def main():
    record = "--record" in sys.argv
    got = ask(REFS if record else [a for a in sys.argv[1:] if not a.startswith("--")])
    if record:
        first, bad = got[REFS[0]], 0
        for k in first:
            if any(r.startswith("(stops") for r in first[k]):
                bad += 1
                print(k, *first[k])
            for m in REFS[1:]:
                if got[m][k] != first[k]:
                    bad += 1
                    print(k, m, *[f"  {a}\n  {b}" for a, b in zip(first[k], got[m][k]) if a != b][:3], sep="\n")
        if not bad:
            OUT.write_text("# command: python3 evidence/msxje_probe.py --record\n# " + ", ".join(REFS) + "\n" + "".join(f"== {k}\n" + "\n".join(v) + "\n" for k, v in first.items()))
            print(f"{len(first)} programs recorded")
        return 1 if bad else 0
    want, ours, bad = parts(OUT), {}, 0
    if "--ours" in sys.argv:
        (m, answers), = got.items()
        stops = [k for k in JOBS if any(r.startswith("(stops") for r in answers[k]) or len(answers[k]) != len(want[k])]
        if stops:
            print("not written, these stop or have another number of rows:", *stops, sep="\n   ")
            return 1
        rows = {k: [f"{i + 1}: {b}" for i, (a, b) in enumerate(zip(want[k], answers[k])) if a != b] for k in JOBS}
        OURS.write_text("# command: python3 evidence/msxje_probe.py --ours MACHINE\n# our dictionary: the rows that are not as on the originals, by their number\n"
                        + "".join(f"== {k}\n" + "\n".join(v) + "\n" for k, v in rows.items() if v))
        print(sum(map(len, rows.values())), "rows of", sum(map(len, want.values())), "are other than on the originals")
        return 0
    if OURS.exists():
        ours = {(k, int(x.split(":", 1)[0]) - 1): x.split(": ", 1)[1] for k, v in parts(OURS).items() for x in v}
    for m in got:
        wrong = {k: [(a, b) for i, (a, b) in enumerate(zip(want[k] + [""] * 20, got[m][k] + [""] * (len(want[k]) + 20 - len(got[m][k])))) if a != b and ours.get((k, i)) != b] for k in JOBS}
        wrong = {k: v for k, v in wrong.items() if v}
        bad += len(wrong)
        for k, v in list(wrong.items())[:10]:
            print(f"{m}, {k}", *[f"   original {a}\n   here     {b}" for a, b in v][:3], sep="\n")
        print(f"{m}: {len(JOBS) - len(wrong)} of {len(JOBS)} programs as recorded")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
