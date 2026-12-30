# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; published BIOS and sub-ROM entries are called and registers, work area and video memory looked at afterwards. No ROM byte is read.
"""bios2 -- the MSX2's BIOS entries in random order, in SCREEN 0 to 8: the MSX1's entries, the newer ones of the main ROM and those of the sub-ROM through EXTROM: gen(seed, n) -> a
BASIC program's text. What is printed is as in the kind bios."""
import bios

LINES, LIMIT = 12, 1500
MSX2 = True        # not for the MSX1s
X = bios.EXTROM
MAIN2 = {"BIGFIL": (0x16B, "", ""), "NRDVRM": (0x174, "BCDEHL", "A"), "NWRVRM": (0x177, "ABCDEHL", ""), "CHKNEW": (0x165, "BCDEHL", "c")}
SUB = {     # in IX: the address in the sub-ROM
    "DOGRPH": 0x85, "SETC": 0x9D, "READC": 0x95, "TRIGHT": 0xA1, "RIGHTC": 0xA5, "TLEFTC": 0xA9, "LEFTC": 0xAD, "TDOWNC": 0xB1, "DOWNC": 0xB5, "TUPC": 0xB9, "UPC": 0xBD,
    "SCANR": 0xC1, "SCANL": 0xC5, "NVBXLN": 0xC9, "NVBXFL": 0xCD, "CLRSPR": 0xF5, "CALPAT": 0xF9, "CALATR": 0xFD, "GSPSIZ": 0x101, "CLS": 0x115, "CLRTXT": 0x119, "DELLNO": 0x121,
    "INSLNO": 0x125, "PUTVRM": 0x129, "SETPAG": 0x13D, "INIPLT": 0x141, "RSTPLT": 0x145, "GETPLT": 0x149, "SETPLT": 0x14D, "BLTVV": 0x191, "BLTVM": 0x195, "BLTMV": 0x199, "CHGMDP": 0x1B5}
KEPT = {"DOGRPH": "BCDEHL", "SETC": "BCDEHL", "READC": "BCDEHL", "SCANR": "", "SCANL": "", "CLRSPR": "D", "CALPAT": "BCDE", "CALATR": "BCDE", "GSPSIZ": "BCDEHL", "SETPAG": "FBCDEHL",
        "INIPLT": "CHL", "RSTPLT": "HL", "GETPLT": "HL", "SETPLT": "BCDEHL", "PUTVRM": "BCHL"}
ANSWER = {"READC": "A", "TRIGHT": "c", "TLEFTC": "c", "TUPC": "c", "TDOWNC": "c", "SCANR": "DEHL", "SCANL": "HL", "CALPAT": "HL", "CALATR": "HL", "GSPSIZ": "Ac", "SETPAG": "A", "GETPLT": "BC",
          "BLTVV": "c", "BLTVM": "c", "BLTMV": "c"}
MOVES = "TRIGHT RIGHTC TLEFTC LEFTC TDOWNC DOWNC TUPC UPC".split()
ENTRY = {**bios.ENTRY, **MAIN2}
ENTRY.update({"s" + n: (X, KEPT.get(n, "BCDEHL" if n in MOVES else ""), ANSWER.get(n, "")) for n in SUB})
DRAW2 = "sDOGRPH sDOGRPH sNVBXLN sNVBXLN sNVBXFL sBLTVV sBLTVV sBLTVM sBLTMV sSETC sREADC sSCANR sSCANL sTDOWNC sDOWNC sTUPC sUPC".split()
LOW = "SETTXT SETT32 SETGRP SETMLT RIGHTC LEFTC".split()
SIDE = "sTRIGHT sRIGHTC sTLEFTC sLEFTC".split()               # half a block of SCREEN 3, in every mode
TEXT2 = "sDELLNO sINSLNO sPUTVRM sPUTVRM sCLRTXT sCLS".split()
ANY = "BIGFIL NRDVRM NWRVRM CHKNEW sCLRSPR sCALPAT sCALATR sGSPSIZ sSETPAG sSETPAG sINIPLT sRSTPLT sGETPLT sGETPLT sSETPLT sSETPLT sCHGMDP sCLS".split()
CURSOR2 = ["s" + n for n in MOVES + "SETC READC SCANR SCANL".split()]


class T(bios.T):
    modes = (0, 1, 2, 3, 4, 4, 5, 5, 6, 6, 7, 8, 8)
    entry, cursor = ENTRY, bios.CURSOR + CURSOR2
    cells = bios.CELLS + "FAF5 FAF6 FAFC FB02 FFE7 FFE8 FFE9 FFEA FFEB F3AE F3AF".split()
    modal = bios.T.modal + ["sCHGMDP"]
    start = "SCREEN 5:SCREEN 7:SCREEN 0:WIDTH 40:POKE &HF92A,0:POKE &HF92B,0:POKE &HF92C,0"     # the palette's place in video memory and the cursor get their values
    setrd, ready = "CD6E01", "IF M<5 THEN 605 ELSE IF VDP(-2) AND 1 THEN 600\r\n605 "

    def names(self):
        k = self.r.random()
        if self.mode > 4 and k < .4:
            return DRAW2
        if self.mode == 3 and k < .2:
            return SIDE
        if self.mode < 2 and k < .2:
            return TEXT2
        if k > .85:
            return ANY
        got = bios.T.names(self)
        # in SCREEN 5 to 8: SETTXT and the like leave SCRMOD, and drawing in another mode of the VDP than it says means nothing; RIGHTC and LEFTC take half a block of SCREEN 3
        return [n for n in got if n not in ("FNKSB", "TOTEXT") and not (self.mode > 4 and n in LOW)]

    def wide(self):
        return 512 if self.mode in (6, 7) else 256

    def point(self):
        r = self.r
        return r.choice([0, self.wide() - 1, r.randrange(self.wide()), r.randrange(self.wide())]), r.choice([0, 211, r.randrange(212), r.randrange(212)])

    def place(self):
        r = self.r
        return r.randrange(0, 0x3F00) if self.mode > 4 else 0x1800 + r.randrange(0, 700) if self.mode == 4 else bios.T.place(self)

    def call(self):
        self.sub = None
        self.first = []
        out = bios.T.call(self)
        return [":".join(self.first[i:i + 9]) for i in range(0, len(self.first), 9)] + out

    def pokes(self, *words):
        self.first += [f"POKE &H{a:04X},{b}" for at, v in words for a, b in ((at, v & 255), (at + 1, v >> 8 & 255))]

    def fix(self, n, v, pair):
        r = self.r
        colour = r.randrange(256) if self.mode == 8 else r.randrange(16)
        if n in ("MAPXYC", "SCALXY") and self.mode > 4:
            x, y = self.point()
            pair("BC", x)
            pair("DE", y)
        elif n == "STOREC" and self.mode > 4:
            x, y = self.point()
            pair("HL", x)
            v["A"] = y
        elif n == "NSETCX" and self.mode > 4:
            pair("HL", r.choice([1, 2, 9, 30]))
        elif n in ("SETATR", "PNTINI") and self.mode == 8:
            v["A"] = colour
        elif n == "GTASPC":
            pass
        elif n == "BIGFIL":
            pair("HL", self.place())
            pair("BC", r.choice([1, 8, 100, 256]))
        elif n in ("NRDVRM", "NWRVRM"):
            pair("HL", self.place())
        elif n[0] == "s":
            self.subrom(n[1:], v, pair, colour)

    def subrom(self, n, v, pair, colour):
        r = self.r
        v["i"], v["I"] = SUB[n] >> 8, SUB[n] & 255
        if n == "CHGMDP":
            v["A"] = r.choice(self.modes)
            self.go(v["A"])
        elif n in ("DOGRPH", "NVBXLN", "NVBXFL"):
            (x, y), (x2, y2) = self.point(), self.point()
            pair("BC", x)
            pair("DE", y)
            self.pokes((0xFCB3, x2), (0xFCB5, y2))
            self.first.append(f"POKE &HF3F2,{colour}:POKE &HFB02,{r.choice([0, 0, 1, 2, 3, 4, 8, 11])}")
        elif n in ("DELLNO", "INSLNO"):
            v["L"] = r.randrange(1, 25)
        elif n == "PUTVRM":
            v["C"], v["H"], v["L"] = r.randrange(32, 127), r.randrange(1, 33), r.randrange(1, 25)
        elif n == "CALPAT":
            v["A"] = r.randrange(64)
        elif n == "CALATR":
            v["A"] = r.randrange(32)
        elif n == "GETPLT":
            v["A"] = r.randrange(16)
        elif n == "SETPLT":
            v["D"], v["A"], v["E"] = r.randrange(16), r.randrange(8) * 16 + r.randrange(8), r.randrange(8)
        elif n == "CLS":
            v["F"] = 0x40
        elif n in ("SCANR", "SCANL"):
            v["B"] = 255
            pair("DE", r.choice([0, 1, 5, 300]))
        elif n in ("BLTVV", "BLTVM", "BLTMV"):
            pair("HL", 0xF562)
            nx, ny = r.randrange(1, 11), r.randrange(1, 5)
            sx, sy, dx, dy = r.randrange(200), r.randrange(200), r.randrange(200), r.randrange(200)
            if n == "BLTVV":
                nx, ny = r.randrange(1, 50), r.randrange(1, 12)
            elif n == "BLTVM":
                if self.mode == 6:                          # the MSX2's ROM draws the first dot of a picture from memory wrongly in SCREEN 6
                    nx, ny = 0, 0
                sx, sy = 0xC2FC, 0
                self.pokes((0xC2FC, nx), (0xC2FE, ny))
            else:
                dx, dy = 0xC2FC, 0
            self.pokes((0xF562, sx), (0xF564, sy), (0xF566, dx), (0xF568, dy), (0xF56A, nx), (0xF56C, ny), (0xF56E, 0))
            self.first.append(f"POKE &HF570,0:POKE &HF571,{r.choice([0, 0, 1, 2, 3, 4, 8])}")

    def screen(self):
        got = bios.T.screen(self)
        if self.mode == 0:
            return f"{got}:WIDTH {self.r.choice([40, 80])}"
        return got + (f":SET PAGE {self.r.choice([0, 1])},{self.r.choice([0, 0, 1])}" if self.mode > 4 and self.r.random() < .4 else "")

    def sums(self):
        return ["700 M=PEEK(&HFCAF):ON M+1 GOSUB 710,711,712,713,712,714,714,715,715:RETURN", "710 H=0:L=960:IF PEEK(&HF3B0)>40 THEN L=1920:GOTO 600 ELSE 600",
                "711 H=&H1800:L=896:GOSUB 600:H=&H2000:L=32:GOTO 600", "712 H=0:L=&H1B80:GOSUB 600:H=&H2000:L=&H1800:GOTO 600",
                "713 H=0:L=&H600:GOSUB 600:H=&H800:L=&H300:GOSUB 600:H=&H1B00:L=128:GOTO 600", "714 H=0:L=27136:GOSUB 600:H=&H7400:L=&H200:GOSUB 600:H=&H7680:L=32:GOTO 600",
                "715 H=0:L=27136:GOSUB 600:H=&H6A00:GOSUB 600:H=&HF800:L=&H200:GOSUB 600:H=&HFA80:L=32:GOTO 600"]


def gen(seed, n=LINES):
    return bios.gen(seed, n, T)
