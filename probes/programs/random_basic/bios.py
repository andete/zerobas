# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; published BIOS entries are called and registers, work area and video memory looked at afterwards. No ROM byte is read.
"""bios -- the MSX1's BIOS entries in random order, each called with what the one before it left behind: gen(seed, n) -> a BASIC program's text.

R$ = entry and registers (AF BC DE HL IX IY), K$ = the bytes the entry has to keep, O$ = the bytes it answers in, c and z the flags. After each call come the answers, `!n` for a
register that was not kept, the cells that changed, and now and then a sum over the screen's tables (in the text modes without the letters' shapes)."""
import random

LINES, LIMIT = 16, 1500
REGS = "FACBEDLHIiJj"           # as they lie in memory; I, i = IX and J, j = IY, low byte first
CELLS = ("FCAF FCB0 F3DC F3DD F3DE F3DF F3E0 F3E1 F3E2 F3E3 F3E4 F3E5 F3E6 F3E9 F3EA F3EB F3F2 F3B0 F3B1 F3B2 F922 F923 F924 F925 F926 F927 F928 F929 F92A F92B F92C "
         "F942 F943 F944 FCA6 FCA7 FCA8 FCA9 FCAA FCAB FBCE FCB2").split()
IDX = "IiJj"
EXTROM = 0x15F                  # a call into the MSX2's sub-ROM, its address in IX
# name: (address, the registers kept, the answers)
ENTRY = {
    "DISSCR": (0x41, "DEHL", ""), "ENASCR": (0x44, "DEHL", ""), "WRTVDP": (0x47, "CDEHL", ""), "RDVRM": (0x4A, "BCDEHL", "A"), "WRTVRM": (0x4D, "AFBCDEHL", ""),
    "FILVRM": (0x56, "ABDEHL", ""), "LDIRMV": (0x59, "BDHL", ""), "LDIRVM": (0x5C, "BL", ""), "CHGMOD": (0x5F, "", ""), "CHGCLR": (0x62, "DE", ""), "CLRSPR": (0x69, "D", ""),
    "INITXT": (0x6C, "", ""), "INIT32": (0x6F, "", ""), "INIGRP": (0x72, "", ""), "INIMLT": (0x75, "", ""), "SETTXT": (0x78, "", ""), "SETT32": (0x7B, "", ""),
    "SETGRP": (0x7E, "", ""), "SETMLT": (0x81, "", ""), "CALPAT": (0x84, "BC", "HL"), "CALATR": (0x87, "ABC", "HL"), "GSPSIZ": (0x8A, "BCDEHL", "Ac"),
    "GICINI": (0x90, "AFBCDEHL", ""), "WRTPSG": (0x93, "AFBCDEHL", ""), "RDPSG": (0x96, "FBCDEHL", "A"), "CHSNS": (0x9C, "BCDEHL", "z"), "CHPUT": (0xA2, "AFBCDEHL", ""),
    "CNVCHR": (0xAB, "BCDEHL", "Acz"), "BREAKX": (0xB7, "BCDEHL", "c"), "BEEP": (0xC0, "DHL", ""), "CLS": (0xC3, "HL", ""), "POSIT": (0xC6, "BCDEHL", ""),
    "FNKSB": (0xC9, "", ""), "ERAFNK": (0xCC, "BCHL", ""), "DSPFNK": (0xCF, "", ""), "TOTEXT": (0xD2, "", ""), "GTSTCK": (0xD5, "C", "A"), "GTTRIG": (0xD8, "DEHL", "A"),
    "RIGHTC": (0xFC, "BCDEHL", ""), "LEFTC": (0xFF, "BCDEHL", ""), "UPC": (0x102, "BCDEHL", ""), "TUPC": (0x105, "BCDEHL", "c"), "DOWNC": (0x108, "BCDEHL", ""),
    "TDOWNC": (0x10B, "BCDEHL", "c"), "SCALXY": (0x10E, "HL", "BCDEc"), "MAPXYC": (0x111, "BCE", ""), "FETCHC": (0x114, "FBCDE", "AHL"), "STOREC": (0x117, "AFBCDEHL", ""),
    "SETATR": (0x11A, "ABCDEHL", "c"), "READC": (0x11D, "BCDEHL", "A"), "SETC": (0x120, "BCDE", ""), "NSETCX": (0x123, "", ""), "GTASPC": (0x126, "AFBC", "DEHL"),
    "PNTINI": (0x129, "BCDEHL", "c"), "SCANR": (0x12C, "", "DEHL"), "SCANL": (0x12F, "", "HL"), "CHGCAP": (0x132, "BCDEHL", ""), "KILBUF": (0x156, "AFBCDE", ""),
}
DRAW = "RIGHTC LEFTC UPC TUPC DOWNC TDOWNC SCALXY MAPXYC MAPXYC MAPXYC FETCHC STOREC SETATR SETATR READC READC SETC SETC NSETCX NSETCX GTASPC PNTINI SCANR SCANL".split()
CURSOR = "RIGHTC LEFTC UPC TUPC DOWNC TDOWNC FETCHC READC SETC NSETCX SCANR SCANL".split()
TEXT = "CHPUT CHPUT CHPUT CHPUT CHPUT CHPUT CHPUT POSIT POSIT CNVCHR FNKSB ERAFNK DSPFNK CLS KILBUF CHSNS".split()
MODE = "CHGMOD CHGMOD INITXT INIT32 INIGRP INIMLT SETTXT SETT32 SETGRP SETMLT TOTEXT DISSCR ENASCR WRTVDP CHGCLR CHGCLR".split()
REST = "RDVRM WRTVRM FILVRM LDIRMV LDIRVM CLRSPR CALPAT CALATR GSPSIZ GICINI WRTPSG RDPSG BREAKX BEEP GTSTCK GTTRIG CHGCAP".split()
# DI / the registers / the call / the registers again / RET; at $C040 a sum: BC bytes of video memory from HL on, the address set by the BIOS
STUB = ("ED73F0C0 F3 31A0C0 F1C1D1E1DDE1FDE1 ED7BF0C0 FB CD0000 F3 ED73F0C0 31CCC0 FDE5DDE5E5D5C5F5 ED7BF0C0 FB C9").replace(" ", "")
CALL = STUB.index("CD0000") // 2 + 1
SUM = "2AE0C0 CD5000 ED4BE2C0 210000 F3 545D29 19 DB98 5F 1600 19 0B 78B1 20F2 22E4C0 FB C9".replace(" ", "")


class T:
    modes = (0, 1, 2, 2, 2, 3, 3)
    entry, cells, cursor = ENTRY, CELLS, CURSOR
    modal = "CHGMOD INITXT INIT32 INIGRP INIMLT TOTEXT".split()
    counted = False
    start = ""
    setrd, ready = "CD5000", ""     # SETRD; what to do before a sum
    init = {"INITXT": 0, "INIT32": 1, "INIGRP": 2, "INIMLT": 3}

    def __init__(self, seed):
        self.r = random.Random(seed * 32452843)
        self.mode = self.old = 0
        self.at = None                  # the mode MAPXYC or STOREC was called in

    def go(self, m):
        self.mode = m
        if m < 2:
            self.old = m

    def names(self):
        k = self.r.random()
        if self.mode > 1:
            return DRAW if k < .6 else MODE if k < .75 else TEXT if k < .85 else REST
        return TEXT if k < .6 else MODE if k < .8 else REST

    def place(self):
        """an address in a table of the screen, not in the letters' shapes"""
        r = self.r
        return {0: r.randrange(0, 900), 1: 0x1800 + r.randrange(0, 700), 2: r.choice([0, 0x2000]) + r.randrange(0, 0x1700), 3: r.randrange(0, 0x580)}.get(self.mode, r.randrange(0, 0x6000))

    def call(self):
        r, w = self.r, {}
        n = r.choice(self.names())
        if n in self.cursor and self.at != self.mode:            # the graphics cursor of another mode means nothing here
            n = r.choice(["MAPXYC", "MAPXYC", "STOREC"])
        if n.endswith("SCANL") and not self.counted:               # SCANL paints what the last SCANR counted as well
            n = n.replace("SCANL", "SCANR")
        self.counted = n.endswith("SCANR") or self.counted and n not in self.modal
        if n in ("MAPXYC", "STOREC"):
            self.at = self.mode
        v = {x: r.randrange(256) for x in REGS}
        pre = ""

        def pair(p, x):
            v[p[0]], v[p[1]] = x >> 8 & 255, x & 255
        if n == "CHGMOD":
            v["A"] = r.choice(self.modes)
            self.go(v["A"])
        elif n in self.init:
            self.go(self.init[n])
        elif n == "TOTEXT":
            self.mode = self.old
        elif n == "WRTVDP":
            v["C"], v["B"] = r.choice([(7, r.randrange(256)), (1, r.choice([0xE0, 0xE1, 0xE2, 0xE3, 0xA0]))])
        elif n == "CHGCLR":
            v["A"] = self.mode
            pre = ":".join(f"POKE &H{c},{r.randrange(16)}" for c in ("F3E9", "F3EA", "F3EB"))
        elif n in ("RDVRM", "WRTVRM", "FILVRM"):
            pair("HL", self.place())
            pair("BC", r.choice([1, 8, 100, 256, 300 if self.mode == 2 else 40]))
        elif n in ("LDIRMV", "LDIRVM"):
            a, b = ("HL", "DE") if n == "LDIRMV" else ("DE", "HL")
            pair(a, self.place())
            pair(b, 0xC300)
            pair("BC", r.choice([1, 7, 64]))
            w["after"] = "GOSUB 580" if n == "LDIRMV" else ""
        elif n == "CALATR":
            v["A"] = r.randrange(32)
        elif n == "CALPAT":
            v["A"] = r.randrange(64)
        elif n == "WRTPSG":
            v["A"] = r.choice([0, 1, 2, 3, 4, 5, 6, 11, 12])
        elif n == "RDPSG":
            v["A"] = r.choice([0, 2, 4, 11, 12])
        elif n == "CHPUT":
            v["A"] = r.choice([r.randrange(32, 127), r.randrange(32, 127), r.randrange(32, 127), 1, 8, 9, 10, 11, 13, 27, 27, 28, 29, 30, 31, 127, 12, ord(r.choice("ABCDEHJKLMxyY45j"))])
        elif n == "CNVCHR":
            v["A"] = r.randrange(1, 128)
        elif n == "CLS":
            v["F"] = r.choice([0x40, 0x40, 0])
        elif n == "POSIT":
            v["H"], v["L"] = r.randrange(1, 33), r.randrange(1, 25)
        elif n == "GTSTCK":
            v["A"] = r.randrange(3)
        elif n == "GTTRIG":
            v["A"] = r.randrange(5)
        elif n == "SCALXY":
            pair("BC", r.choice([r.randrange(256), r.randrange(-300, 600)]))
            pair("DE", r.choice([r.randrange(192), r.randrange(-300, 600)]))
        elif n == "MAPXYC":
            wide, h = (64, 48) if self.mode == 3 else (256, 192)      # SCREEN 3: blocks
            pair("BC", r.choice([0, wide - 1, r.randrange(wide), r.randrange(wide)]))
            pair("DE", r.choice([0, h - 1, r.randrange(h), r.randrange(h)]))
        elif n == "STOREC":
            pair("HL", self.place() & 0x17FF)
            v["A"] = r.choice([0xF0, 0x0F]) if self.mode == 3 else 1 << r.randrange(8)
        elif n in ("SETATR", "PNTINI"):
            v["A"] = r.choice([r.randrange(16), r.randrange(16), r.randrange(16), r.randrange(16, 256)])
        elif n == "NSETCX":
            pair("HL", r.choice([1, 2, 7, 8, 9, 30, r.randrange(1, 256)]))
        elif n in ("SCANR", "SCANL"):
            v["B"] = r.choice([0, 255])
            pair("DE", r.choice([0, 1, 5, 300]))
        self.fix(n, v, pair)
        at, kept, ans = self.entry[n]
        s = f"{at:04X}" + "".join(f"{v[x]:02X}" for x in REGS)
        k = "".join(f"{REGS.index(x):X}" for x in kept + (IDX if at != EXTROM else ""))
        o = "".join(x if x in "cz" else f"{REGS.index(x):X}" for x in ans)
        return [x for x in (pre, f'N$="{n}":R$="{s}":K$="{k}":O$="{o}":GOSUB 500', w.get("after", "")) if x]

    def fix(self, n, v, pair):
        pass

    def screen(self):
        self.counted, self.at = False, None
        m = self.r.choice(self.modes)
        self.go(m)
        return f"SCREEN {m}"

    def sums(self):
        return ["700 M=PEEK(&HFCAF):ON M+1 GOSUB 710,711,712,713:RETURN", "710 H=0:L=960:GOTO 600", "711 H=&H1800:L=896:GOSUB 600:H=&H2000:L=32:GOTO 600",
                "712 H=0:L=&H1B80:GOSUB 600:H=&H2000:L=&H1800:GOTO 600", "713 H=0:L=&H600:GOSUB 600:H=&H800:L=&H300:GOSUB 600:H=&H1B00:L=128:GOTO 600"]


def data(at, h):
    out = []
    for i in range(0, len(h), 64):
        out.append(f'FOR I=0 TO {len(h[i:i + 64]) // 2 - 1}:POKE &H{at + i // 2:X}+I,VAL("&H"+MID$("{h[i:i + 64]}",I*2+1,2)):NEXT')
    return out


def gen(seed, n=LINES, kind=T):
    t = kind(seed)
    total = SUM.replace("CD5000", t.setrd)
    out = ["10 CLEAR 1000,&HBFFF:DEFINT A-Z:DIM C(60),D(60):COLOR 15,4,4:SCREEN 2:SCREEN 1:WIDTH 32:SCREEN 0:WIDTH 40:KEY OFF:FOR I=1 TO 10:KEY I,CHR$(64+I)+CHR$(96+I):NEXT"]
    out += [f"{20 + i} {x}" for i, x in enumerate(data(0xC000, STUB) + data(0xC040, total))]
    out += ["30 DEFUSR=&HC000:DEFUSR1=&HC040", "40 " + ":".join(f"D({i})={int(c, 16) - 0xF39A}" for i, c in enumerate(t.cells[:18])),
            *(f"{41 + k} " + ":".join(f"D({i})={int(c, 16) - 0xF39A}" for i, c in enumerate(t.cells) if 18 + 18 * k <= i < 36 + 18 * k) for k in range((len(t.cells) - 1) // 18)),
            f"50 FOR I=0 TO 63:POKE &HC300+I,I*5 AND 255:NEXT:Q={len(t.cells) - 1}:GOSUB 560"]
    if t.start:
        out.append("15 " + t.start)
    subs = []
    for i in range(n):
        at = 10000 + 40 * i
        out.append(f'{100 + i} LPRINT"{100 + i}:";:GOSUB {at}:GOSUB 700:LPRINT')
        body = [t.screen() + ":GOSUB 550"]
        for _ in range(t.r.randrange(3, 9)):
            body += t.call()
            if t.r.random() < .2:
                body.append("GOSUB 700")
        subs += [f"{at + k} {x}" for k, x in enumerate(body + ["RETURN"])]
    out.append(f"{100 + n} SCREEN 0:WIDTH 40:KEY OFF:COLOR 15,4,4:CLS:END")
    out += [f'500 POKE &HC000+{CALL},VAL("&H"+MID$(R$,3,2)):POKE &HC000+{CALL + 1},VAL("&H"+LEFT$(R$,2)):FOR I=0 TO 11:POKE &HC0A0+I,VAL("&H"+MID$(R$,I*2+5,2)):NEXT:X=USR(0):LPRINT N$;" ";',
            '505 IF O$="" THEN 525',
            '510 FOR J=1 TO LEN(O$):A$=MID$(O$,J,1):IF A$="c" THEN LPRINT PEEK(&HC0C0) AND 1; ELSE IF A$="z" THEN LPRINT PEEK(&HC0C0) AND 64; ELSE I=VAL("&H"+A$):LPRINT PEEK(&HC0C0+I);',
            '520 NEXT',
            '525 IF K$="" THEN 550 ELSE FOR J=1 TO LEN(K$):I=VAL("&H"+MID$(K$,J,1)):IF PEEK(&HC0A0+I)<>PEEK(&HC0C0+I) THEN LPRINT"!";I;',
            "530 NEXT", '550 FOR I=0 TO Q:W=D(I):X=PEEK(&HF39A+W):IF X<>C(I) THEN C(I)=X:LPRINT HEX$(&HF39A+W);X;', "555 NEXT:RETURN", "560 FOR I=0 TO Q:W=D(I):C(I)=PEEK(&HF39A+W):NEXT:RETURN",
            '580 S!=0:FOR I=0 TO 63:S!=S!+PEEK(&HC300+I)*(I+1):NEXT:LPRINT"R";S!;:RETURN',
            '600 ' + t.ready + 'POKE &HC0E0,H AND 255:POKE &HC0E1,(H AND &HFF00)\\256 AND 255:POKE &HC0E2,L AND 255:POKE &HC0E3,L\\256:X=USR1(0):LPRINT"S";PEEK(&HC0E4)+256!*PEEK(&HC0E5);:RETURN']
    out += t.sums()
    return "\r\n".join(sorted(out + subs, key=lambda x: int(x.split(" ")[0]))) + "\r\n"
