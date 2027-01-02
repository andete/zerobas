"""What the MSX2 BIOS calls do in the cases a reader of their pages asked for: borders of video memory, pages, cells, interrupts, registers.

CLEAN-ROOM: our own cartridge calls published entries and stores registers, ports, published cells and its own video memory. The font is our own.
Nothing of a ROM is read.

  python3 probes/bios/msx2calls_probe.py --record              the originals -> evidence/msx2calls_probe.out
  python3 probes/bios/msx2calls_probe.py --check [OURS ...]
"""
import os
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
sys.path.insert(0, HERE)
import probe_tmp  # noqa: E402,F401
import msxrun  # noqa: E402
from chgcpuframe_probe import Code, SHIFT, store, w  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "msx2calls_probe.out")
REFS = ["Philips_NMS_8250", "Sony_HB-F700P", "Sony_HB-F900", "Panasonic_FS-A1WSX"]
OURS = {"zerobas_MSX2_EU": REFS[0], "zerobas_MSX2_JP": REFS[2], "zerobas_MSX2P_JP": REFS[3]}
RES = 0xC000
TMP = 0xCE00
ACPAGE, DPPAGE, SCRMOD, LINL40, LINLEN = 0xFAF6, 0xFAF5, 0xFCAF, 0xF3AE, 0xF3B0
CLOC, CMASK, GRPACX, GRPACY, ATRBYT, BRDATR = 0xF92A, 0xF92C, 0xFCB7, 0xFCB9, 0xF3F2, 0xFCB2
JIFFY = 0xFC9E
RG2SAV, RG7SAV, BDRCLR, LOGOPR, NAMBAS = 0xF3E1, 0xF3E6, 0xF3EB, 0xFB02, 0xF922
FONT = 0x6000


class Cart(Code):
    def __init__(self, org=0x4010):
        super().__init__(org)
        self.names, self.at = [], RES

    def poke(self, cell, v):
        return self(f"3E{v & 255:02X} 32", cell)

    def pokew(self, cell, v):
        return self("21", v)("22", cell)

    def sub(self, entry):
        return self("DD21", entry)("CD5F01")

    def mode(self, m, width=40):
        for cell in (ACPAGE, DPPAGE):
            self.poke(cell, 0)
        self.poke(LINL40, width)
        return self(f"3E{m:02X} CD5F00 F3")

    def out(self, name, n=1):
        """a place for N bytes of the answer NAME"""
        at = self.at
        self.names.append((name, n))
        self.at += n
        return at

    def a(self, name):
        return self("32", self.out(name))

    def cell(self, name, cell, n=1):
        for i in range(n):
            self("3A", cell + i)("32", self.at + i)
        self.out(name, n)

    def cellw(self, name, cell):
        return self("2A", cell)("22", self.out(name, 2))

    def vaddr(self, a, write):
        return self(f"F3 3E{a >> 14:02X} D399 3E8E D399 3E{a & 255:02X} D399 3E{(a >> 8 & 63) | (64 if write else 0):02X} D399 00000000")

    def vw(self, a, v):
        return self.vaddr(a, 1)(f"3E{v:02X} D398")

    def vr(self, name, a):
        self.vaddr(a, 0)("DB98 F5 AF D399 3E8E D399 F1")
        return self.a(name)

    def regs(self, name, call, state="F3", a=0x5A):
        """CALL with marked registers: which of them come back changed, A, F and the interrupts"""
        self("D9 08 21", 0x9191)("E5F1 08")
        self("01", 0x9292)("11", 0x9393)("21", 0x9494)("D9")
        self("FD21", 0x9696)("01", 10)("11", 20)("21", 0x1234)(f"3E{a:02X}")("DD21", call)(state)("CD5F01")
        store(self, TMP)
        at = self.out(name, 22)
        self("21", TMP)("11", at)("01", 22)("EDB0")


def bigfil(c):
    for m, width in ((0, 40), (0, 80), (1, 40), (2, 40), (3, 40), (4, 40)):
        c.mode(m, width).vw(0, 0x11).vw(0x4000, 0x11)
        c("21", 0x3FF8)("01", 16)("3EC7 CD6B01 F3")
        what = f"BIGFIL SCREEN {m} width {width}, $03FF8 length $10"
        c.vr(what + ": byte at $00000", 0).vr(what + ": byte at $04000", 0x4000)
    for page in (1, 3):
        c.mode(5).vw(0, 0x11).vw(0x10000, 0x11).poke(ACPAGE, page)
        c("21", 0x7FF8)("01", 16)("3EC7 CD6B01 F3")
        what = f"BIGFIL SCREEN 5 page {page}, $7FF8 length $10"
        c.vr(what + ": byte at $00000", 0).vr(what + ": byte at $10000", 0x10000)
    for hl in (0xC123, 0x1234):
        c.mode(6).vw(0x4123, 0x41).vw(0x9234, 0x43).vw(0x015A, 0x42).poke(ACPAGE, 1)
        for name, call in (("main", "CD7401"), ("sub", "DD210D01CD5F01")):
            c("21", hl)("1E5A")(call)("F3").a(f"NRDVRM ({name}) SCREEN 6 page 1 HL {hl:04X} E 5A: 41 = $04123, 42 = $0015A, 43 = $09234")


def timer(c):
    hook = bytes.fromhex("F5 3AF0C0 3C 32F0C0 DBA8 32F1C0 F1 C9".replace("C0 ", "CE ").replace("F0C0", "F0CE").replace("F1C0", "F1CE"))
    for i, x in enumerate(hook):
        c.poke(0xCEE0 + i, x)
    c.mode(8)
    c("DBA8 32", 0xCEF2)
    c("AF 32", 0xCEF0)
    c.poke(ATRBYT, 0x25).poke(LOGOPR, 0)
    c("3EC3 329FFD")("21", 0xCEE0)("22", 0xFDA0)
    c("21", 255)("22", 0xFCB3)("21", 211)("22", 0xFCB5)("01", 0)("11", 0)("FB").sub(0xCD)("F3 3EC9 329FFD")
    c("3A", 0xCEF0)("B7 2802 3E01").a("H.TIMI during NVBXFL of a whole SCREEN 8: 1 = called")
    c("3A", 0xCEF1)("E603 47 3A", 0xCEF2)("E603 B8 3E01 2801 AF").a("H.TIMI during NVBXFL: 1 = the main ROM in page 0")


def eol(c):
    for width, linlen in ((80, 80), (80, 40), (40, 40), (40, 80)):
        c.mode(0, width).poke(LINLEN, width)
        c("21", 0)("01", 2160)("3E55 CD6B01")
        c.poke(LINLEN, linlen)
        c("21", 0x0103)("CD6801 F3")
        c.vaddr(0, 0)("21", 0)
        c("DB98 FE55 2003 23 18F7 22", c.out(f"EOL SCREEN 0 width {width}, LINLEN {linlen}, row 3: first cleared place", 2))
        c("01", 0)("03 E3 E3 DB98 FE55 20F7 ED43", c.out("   how many", 2))


def grpprt(c):
    font = c.font
    font[0x41 * 8:0x42 * 8] = bytes([0x03, 0, 0, 0, 0, 0, 0, 0])
    for m in (5, 6, 7, 8):
        c.mode(m)("3E01 321FF9").pokew(0xF920, FONT).pokew(CLOC, 0x1234).poke(CMASK, 0x56).poke(LOGOPR, 0).poke(0xF3E9, 1).poke(0xF3EA, 2).poke(ATRBYT, 9)
        c.pokew(GRPACX, 20).pokew(GRPACY, 30)("3E41").sub(0x89)("F3")
        c.cellw(f"GRPPRT SCREEN {m} at 20,30: CLOC", CLOC)
        c.cell("   CMASK", CMASK)
        c.cell("   ATRBYT", ATRBYT)
    c.mode(8)("3E01 321FF9").pokew(0xF920, FONT).poke(0xF3E9, 5).poke(0xF3EA, 3).pokew(GRPACX, 250).pokew(GRPACY, 10)("3E41").sub(0x89)("F3")
    for y in (10, 11, 17):
        for x in (250, 251, 255):
            c.vr(f"GRPPRT SCREEN 8 at 250,10, row pattern 03 00..: dot {x},{y}", y * 256 + x)
    c.cellw("   GRPACX", GRPACX)
    c.cellw("   GRPACY", GRPACY)


def at(c, x, y):
    c("01", x)("11", y).sub(0x91)("F3")


def dot(c, x, y, v):
    c.poke(ATRBYT, v)
    at(c, x, y)
    c.sub(0x9D)("F3")


def scan(c):
    c.mode(8)("21", 0)("01", 0)("AF CD6B01 F3").poke(LOGOPR, 0)
    dot(c, 30, 50, 15)
    dot(c, 100, 50, 15)
    c.poke(BRDATR, 15).poke(ATRBYT, 5)
    at(c, 60, 50)
    c("11", 1).sub(0xC1)
    c("F3 22", c.out("SCANR SCREEN 8 from 60, borders 30 and 100: HL", 2))
    c.cellw("   CLOC", CLOC)
    c.sub(0xC5)("F3 22", c.out("SCANL at once after it: HL", 2))
    c("79").a("   C")
    c.cellw("   CLOC", CLOC)
    c("2A 42F9 22", CLOC)("3A 44F9 32", CMASK).sub(0xC5)("F3 22", c.out("SCANL from CSAVEA after that: HL", 2))
    c.cellw("   CLOC", CLOC)
    for m, border, values in ((6, 3, (3, 15, 7)), (5, 15, (15, 31)), (3, 15, (15, 31, 255))):
        for v in values:
            c.mode(m).poke(LOGOPR, 0)
            c("21", 0)("01", 0x3000 if m == 3 else 0)("AF CD6B01 F3")
            dot(c, 50, 20, border)
            c.poke(BRDATR, v).poke(ATRBYT, 5)
            at(c, 40, 20)
            c("11", 1).sub(0xC1)("F3 22", c.out(f"SCANR SCREEN {m} from 40, a dot of {border} at 50, BRDATR {v}: HL", 2))


def keep(c):
    for m in (5, 3):
        c.mode(m)
        for name, call, a in (("MAPXYC", 0x91, 0x5A), ("SCALXY", 0x8D, 0x5A), ("SETATR", 0x99, 3)):
            c.regs(f"{name} SCREEN {m} from DI", call, a=a)
            c.regs(f"{name} SCREEN {m} from EI", call, "FB", a)


def keep2(c):
    for name, call, m, a in (("CLS", 0x115, 5, 0), ("CHGCLR", 0x111, 5, 5), ("INIPLT", 0x141, 5, 0), ("GETPLT", 0x149, 5, 3), ("RSTPLT", 0x145, 5, 0), ("VDPSTA", 0x131, 5, 2),
                             ("SETTXT", 0xE5, 0, 0), ("SETGRP", 0xED, 2, 0)):
        c.mode(m).sub(0x141)
        c.regs(f"{name} SCREEN {m} from DI", call, a=a)
        c.regs(f"{name} SCREEN {m} from EI", call, "FB", a)


def step(c):
    for name, call, cases in (("TUPC", 0xB9, (0x1003, 0x1000, 0x0804, 0x0800, 0x0007)), ("TDOWNC", 0xB1, (0x14FF, 0x1507, 0x1500, 0x0804, 0x0807, 0x0007))):
        for v in cases:
            c.mode(3).pokew(0xF3D5, 0x1000).pokew(CLOC, v).poke(CMASK, 0xF0).sub(call)("F3 3E00 17")
            c.a(f"{name} SCREEN 3, MLTCGP $1000, CLOC ${v:04X}: carry")
            c.cellw("   CLOC", CLOC)


def putchr(c):
    def go(what, keys, mode, kanamd=0):
        c("F3").pokew(0xF3F8, 0xFBF0).pokew(0xF3FA, 0xFBF0).poke(0xFAFC, mode).poke(0xFCAD, kanamd).poke(0xFAF9, 0)
        for k in keys:
            c(f"AF 3C 3E{ord(k):02X}").sub(0x139)("F3")
        c.cell(f"PUTCHR {what}: MODE", 0xFAFC)
        c.cellw("   PUTPNT", 0xF3F8)
        c.cell("   the first byte", 0xFBF0)
    go("a, MODE 01", "a", 1)
    go("A, MODE 01", "A", 1)
    go("a, MODE 81", "a", 0x81)
    go("X, MODE 01", "X", 1)
    go("X, MODE 81", "X", 0x81)
    c("F3").pokew(0xF3F8, 0xFBF0).pokew(0xF3FA, 0xFBF0).poke(0xFAFC, 0)("3E41 BF").sub(0x139)("F5 E1 7D E640").a("PUTCHR with room: Z")
    c("F3").pokew(0xF3F8, 0xFBF0).pokew(0xF3FA, 0xFBF1).poke(0xFAFC, 0)("3E41 BF").sub(0x139)("F5 E1 7D E640").a("PUTCHR with a full buffer: Z")
    c.pokew(0xF3F8, 0xFBF0).pokew(0xF3FA, 0xFBF0)


def pages(c):
    for name, call, first in (("INITXT", "DD21D500CD5F01", 5), ("INIGRP", "DD21DD00CD5F01", 5), ("CHGMOD 0", "AF CD5F00", 5), ("CHGMOD 5", "3E05 CD5F00", 5), ("CHGMOD 2", "3E02 CD5F00", 0)):
        c.mode(first).poke(ACPAGE, 1).poke(DPPAGE, 1)(call)("F3")
        c.cell(f"{name} with ACPAGE = DPPAGE = 1: DPPAGE, ACPAGE", DPPAGE, 2)
        c.cell("   RG2SAV", RG2SAV)
    c.mode(0, 80)("AF DD21B501CD5F01 F3")
    c.mode(0, 40)("3E05").sub(0x149)("F3 ED43", c.out("GETPLT 5 after CHGMOD from 80 to 40 columns: C, B", 2))
    for m, call in ((5, 0x111), (2, 0x115), (2, 0x111), (0, 0x111)):
        c.mode(m).poke(RG7SAV, 0x0E).poke(BDRCLR, 3)(f"3E{m:02X} BF").sub(call)("F3")
        c.cell(f"{'CHGCLR' if call == 0x111 else 'CLS'} SCREEN {m}, RG7SAV $0E, BDRCLR 3: RG7SAV", RG7SAV)
    for m, width, base in ((1, 40, 0x2020), (0, 40, 0x400), (0, 80, 0xF00), (2, 40, 0x1B80)):
        c.mode(m, width).poke(LINLEN, width)
        places = {"+$0000": base + 10, "+$1000": base + 0x100A, "+$2000": base + 0x200A, "+$4000": base + 0x400A, "$0104": 0x104}
        for a in places.values():
            c.vw(a, 0x11)
        c.poke(ACPAGE, 1)("16053E731E04").sub(0x14D)("F3")
        for name, a in places.items():
            c.vr(f"SETPLT SCREEN {m} width {width}, ACPAGE 1: {name}", a)
    for m, cell in ((1, 0xF3BF),):
        c.mode(m).vw(0x2000, 0x11).vw(0x6000, 0x11).poke(ACPAGE, 1).poke(0xF3E9, 9).poke(0xF3EA, 6)("3E01").sub(0x111)("F3")
        c.vr("CHGCLR SCREEN 1, ACPAGE 1: $02000", 0x2000).vr("   $06000", 0x6000)
        c.poke(ACPAGE, 0).vw(0x2000, 0x11).vw(0x6000, 0x11).vw(0x0196, 0x11).poke(ACPAGE, 1)("1E 96 3E01 CD6200 F3")
        c.vr("CHGCLR of the main ROM, SCREEN 1, ACPAGE 1: $02000", 0x2000).vr("   $06000", 0x6000).vr("   $00196", 0x196)


def tables(c):
    def settxt(what, first, nam, page, call, cell):
        c.mode(first).pokew(cell, nam).poke(DPPAGE, page).sub(call)("F3 F5 E1 7D F6 28 6F 22", c.out(f"{what}: F with bits 3 and 5 set, A", 2))
        c.cell("   RG2SAV", RG2SAV)
    settxt("SETTXT, name table $0000", 0, 0, 0, 0xE5, 0xF3B3)
    settxt("SETTXT, name table $1000", 0, 0x1000, 0, 0xE5, 0xF3B3)
    settxt("SETTXT, page 1", 0, 0, 1, 0xE5, 0xF3B3)
    c.pokew(0xF3B3, 0)
    settxt("SETGRP, page 0", 2, 0x1800, 0, 0xED, 0xF3C7)
    settxt("SETGRP, page 1", 2, 0x1800, 1, 0xED, 0xF3C7)
    for m, cell, v, old in ((1, 0xF3BD, 0x1400, 0x1800), (2, 0xF3C7, 0x3800, 0x1800), (3, 0xF3D1, 0x2800, 0x0800)):
        c.pokew(cell, v).mode(m)
        c.cellw(f"CHGMOD {m} with the name table's cell at ${v:04X}: NAMBAS", NAMBAS)
        c.cell("   RG2SAV", RG2SAV)
        c.pokew(cell, old)


def keyline(c):
    for m, width in ((0, 40), (1, 32)):
        c.mode(m, width).poke(0xF3DE, 0)
        base = 0 if m == 0 else 0x1800
        w_ = 40 if m == 0 else 32
        for row in (1, 2, 23, 24):
            c.vw(base + (row - 1) * w_ + 3, 0x40 + row)
        c.poke(0xF3DC, 24).poke(0xF3DD, 7)
        for i in range(39):
            c.poke(0xFC18 + i, 0xA5)
        c.sub(0x11D)("F3")
        c.cell(f"DSPFNK SCREEN {m}, cursor on row 24: CSRY", 0xF3DC)
        for row in (1, 2, 22, 23):
            c.vr(f"   row {row}, column 4", base + (row - 1) * w_ + 3)
        c("21", 0xFC18)("01", 0x2700)("3EA5 BE 2801 0C 23 10F8 79 B7 2802 3E01").a("   1 = $FC18-$FC3E changed")
        c.cell("   CNSDFG", 0xF3DE)
        c.poke(0xF3DE, 0)


def adpage(c):
    """the page SETPAG shows: the sprites' tables and the number of lines"""
    c.mode(5)("3A E8FF E67F 32 E8FF 47 0E09 CD4700").poke(DPPAGE, 1).sub(0x13D)("F3")
    c.cell("SETPAG, page 1, SCREEN 5 set to 192 lines: RG9SAV", 0xFFE8)
    c.cell("   RG5SAV", 0xF3E4)
    c.cell("   RG11SA", 0xFFEA)
    c.cell("   RG6SAV", 0xF3E5)
    c.poke(DPPAGE, 0).sub(0x13D)
    c("0600 0E07 CD4700 78").a("WRTVDP (main) C 7, B 0: B")
    c("0633 0E07 CD4700 78").a("WRTVDP (main) C 7, B $33: B")
    c("0633 0E07").sub(0x12D)("78").a("WRTVDP (sub) C 7, B $33: B")


def kanji(c):
    for code in (0x3021, 0x5021, 0x7E7E):
        c.poke(0xF3EA, 4).mode(5).pokew(GRPACX, 16).pokew(GRPACY, 16).poke(ATRBYT, 15).poke(0xF3EA, 1).poke(LOGOPR, 0)("01", code)("AF").sub(0x1BD)("F3")
        c.cellw(f"KNJPRT ${code:04X}: GRPACX", GRPACX)
        c.vaddr(16 * 128 + 8, 0)("DB98 FE44 2804 3E01 1801 AF").a("   1 = its place was drawn")


def linehook(state, hook):
    def run(c):
        c("F3")
        if hook:                                            # H.KEYI: reads S#1, so the line interrupt goes away
            for i, x in enumerate(bytes.fromhex("3E01 D399 3E8F D399 DB99 AF D399 3E8F D399 C9".replace(" ", ""))):
                c.poke(0xCEE0 + i, x)
            c("3EC3 329AFD")("21", 0xCEE0)("22", 0xFD9B)
        c("3E64 D399 3E93 D399 3A DFF3 F610 32 DFF3 D399 3E80 D399")
        c(state + " 3E05 CD5F00 F3")
        c("3A DFF3 E6EF 32 DFF3 D399 3E80 D399 3EC9 329AFD 3E01")
        c.a(f"CHGMOD 5 with the line interrupt on, {'EI' if state == 'FB' else 'DI'}, {'an own' if hook else 'no'} H.KEYI: 1 = came back")
    return run


def mode_beyond(m):
    def run(c):
        c.mode(5).vw(0x100, 0x77)(f"3E{m:02X} CD5F00 F3")
        c.cell(f"CHGMOD ${m:02X} from SCREEN 5: SCRMOD", SCRMOD)
        c.cell("   RG0SAV", 0xF3DF)
        c.vr("   a byte in video memory", 0x100)
    return run


def more(c):
    c.pokew(0xF3C7, 0x3800).mode(4)
    c.cellw("CHGMOD 4 with the name table's cell at $3800: NAMBAS", NAMBAS)
    c.cell("   RG2SAV", RG2SAV)
    c.pokew(0xF3C7, 0x1800)
    c.poke(0xF3EA, 4).mode(5).pokew(GRPACX, 16).pokew(GRPACY, 16).poke(ATRBYT, 15).poke(0xF3EA, 1).poke(LOGOPR, 0)("FD21", 0x9696)("01", 0x3021)("AF").sub(0x1BD)
    c("F3 FDE5 E1 22", c.out("KNJPRT $3021: IY, was $9696", 2))("DDE5 E1 22", c.out("   IX, was the entry, $01BD", 2))
    c.poke(0xF3EA, 0).mode(6)
    for i, x in enumerate(w(4) + w(3) + bytes([0x1B, 0x1B, 0x1B])):         # each row the dots 0, 1, 2, 3
        c.poke(0xCF00 + i, x)
    for i, v in ((0, 0xCF00), (2, 0), (3, 8), (6, 0), (7, 0)):
        c.pokew(0xF562 + 2 * i, v)
    c("21", 0xF562).sub(0x195)("F3")
    for y in (8, 9, 10):
        c.vr(f"BLTVM SCREEN 6, 4 by 3, each row 1B: row {y - 7}", y * 128)


KNOWN = {"BLTVM SCREEN 6, 4 by 3": "the dots of the array", "BLTVD SCREEN 6, 4 by 2": "the dots of the array", "CHGMOD 5 with the line interrupt on, DI, no H.KEYI": "came back", "H.ERRO after BLTMD": "on",
         "   the file name's address in the block": "kept"}       # ours differs, on purpose or because it is our own memory
RUNS = {"bigfil": bigfil, "timer": timer, "eol": eol, "grpprt": grpprt, "scan": scan, "keep": keep, "keep2": keep2, "step": step, "putchr": putchr, "pages": pages, "tables": tables,
        "keyline": keyline, "adpage": adpage, "kanji": kanji, "line2": linehook("F3", 0), "line3": linehook("FB", 1), "line4": linehook("F3", 1), "more": more, "mode0D": mode_beyond(0x0D), "mode7F": mode_beyond(0x7F), "mode80": mode_beyond(0x80), "disk": None}


def longfill(c):
    """whether the clock goes on during a fill of many frames: not the exact ticks, which differ with the speed"""
    c.mode(5).pokew(JIFFY, 0)("21", 0)("01", 0)("AF FB CD6B01 F3 3A", JIFFY)("FE14 9F 3C").a("BIGFIL of 64 KB: 1 = the clock has gone on")
    for m in (2, 4):
        c.mode(m).pokew(JIFFY, 0)("FB 0610 C5 AF CDC300 FB C1 10F7 F3 3A", JIFFY)("FE40 9F 3C").a(f"16 times CLS in SCREEN {m}: 1 = the clock has gone on")


def setatr(c):
    c.mode(6)
    for v in (4, 17, 18, 31, 32, 33, 64, 127, 128, 200):
        for how, call in (("main", "CD1A01"), ("sub", "DD219900CD5F01")):
            c.poke(ATRBYT, 9)(f"3E{v:02X}")(call)("F3 F5 E1 22", c.out(f"SETATR ({how}) SCREEN 6 A {v}: AF", 2)).cell("   ATRBYT", ATRBYT)

    for m in (5, 6, 7, 8):
        c.mode(m).poke(ATRBYT, 1)("01", 10)("11", 20)("CD1101 219876 CD2001 F3 ED5B", 0xF92A)("B7 ED52 7C B5").a(f"SETC (main) SCREEN {m}: HL - CLOC afterwards")


def yaedraw(c):
    c.mode(8)
    c.poke(0xFFFA, 0x18)("3A FCFA E6DF 32", 0xFAFC)     # RG25SAV, MODE
    for op in (0, 3, 4):
        c.poke(LOGOPR, op).poke(ATRBYT, 5).pokew(0xFCB3, 40).pokew(0xFCB5, 20)
        for e, n in ((0x85, "DOGRPH"), (0xC9, "NVBXLN")):
            c("01", 10)("11", 20).sub(e)("F3").a(f"{n}, SCREEN 10 on an MSX2+, LOGOPR {op}: A")
            c.cell("   ATRBYT", ATRBYT)


def blt(c):
    pts = ((0, 0x8000), (0x69FF, 0xE9FF), (0x7600, 0xF600))
    for nx, ny in ((256, 212), (256, 213), (256, 256), (257, 1), (0, 4), (4, 0)):
        c.mode(5)("21", 0)("01", 0)("AF CD6B01 F3")
        for i, (a, _) in enumerate(pts):
            c.vw(a, 0x11 * (i + 1))
        for i, v in enumerate((0, 0, 0, 256, nx, ny, 0)):
            c.pokew(0xF562 + 2 * i, v)
        c("21", 0xF562)("37 FB").sub(0x191)("F3 9F").a(f"BLTVV of {nx} x {ny}, FF = carry")
        c("3E02 D399 3E8F D399 DB99 CB47 20FA AF D399 3E8F D399")       # until the command has ended
        for _, a in pts:
            c.vr(f"   ${a:05X}", a)


RUNS.update(longfill=longfill, setatr=setatr, yaedraw=yaedraw, blt=blt)


def cart(body):
    c = Cart()
    c.font = bytearray(2048)
    c("F3")("ED73", 0xCFFE)
    body(c)
    for cell in (ACPAGE, DPPAGE):
        c.poke(cell, 0)
    c("ED7B", 0xCFFE)("AF CD5F00 FB C9")
    assert len(c.b) < 0x1FF0, len(c.b)
    rom = (b"AB" + w(0x4010) + bytes(12) + c.b).ljust(FONT - 0x4000, b"\xff") + bytes(c.font)
    return rom.ljust(0x8000, b"\xff"), c


PICTURES = {"A.PIC": w(257) + w(1) + b"\x77" * 129, "B.PIC": w(4) + w(213) + b"\x77" * 426, "C.PIC": w(4) + w(212) + b"\x77" * 424, "D.PIC": w(4) + w(0) + b"\x77" * 4,
            "E.PIC": w(4) + w(2) + b"\x1B" * 2}
NAME = 0xCF00


def disk(c):
    """the block transfers with a file; everything they read or write is in page 3"""
    def go(entry, name, *words):
        for i, x in enumerate(b'"' + name.encode() + b'"\0'):
            c.poke(NAME + i, x)
        for i, v in enumerate(words):
            if v is not None:
                c.pokew(0xF562 + 2 * i, v)
        c("21", 0xF562)("37").sub(entry)("F3 3E00 17")

    c("F3")
    for name, what in (("A.PIC", "257 by 1"), ("B.PIC", "4 by 213"), ("C.PIC", "4 by 212")):
        c.mode(5).vw(0, 0x11)
        go(0x19D, name, NAME, None, 0, 0, None, None, 0, 0)
        c.a(f"BLTVD of a picture of {what}: carry")
        c.vr("   the first byte on the screen, 11 before", 0)
        c.cellw("   the file name's address in the block is still there ($CF00)", 0xF562)
    c.mode(5)
    for y, row in ((8, "123456"), (9, "789ABC"), (10, "DDEEFF")):
        for i, x in enumerate(bytes.fromhex(row)):
            c.vw(y * 128 + 125 + i, x)
        for i in range(5):
            c.vw(y * 128 + i, 0x10 * (y - 7) + i)
    go(0x1A1, "OUT.PIC", 250, 8, NAME, None, 16, 2, 0, 0)
    c.a("BLTDV of 16 by 2 from 250,8: carry")
    c.poke(0xF3EA, 0).mode(6)
    go(0x19D, "E.PIC", NAME, None, 0, 8, None, None, 0, 0)
    for y in (8, 9):
        c.vr(f"BLTVD SCREEN 6, 4 by 2, each row 1B: row {y - 7}", y * 128)
    c.vw(2 * 128, 0x1B).vw(3 * 128, 0xE4)
    go(0x1A1, "SIX.PIC", 0, 2, NAME, None, 4, 2, 0, 0)
    c.mode(5).vw(0, 0x11)
    go(0x19D, "D.PIC", NAME, None, 0, 0, None, None, 0, 0)
    c.a("BLTVD of a picture of 4 by 0: carry")
    c.vr("   the first byte on the screen, 11 before", 0)
    # after an error the program goes on in our hook
    c("3EC3 32B1FF ED73", 0xCFFC)("DBA8 32", 0xCEF0)("3AFFFF 32", 0xCEF1)("21", 0)
    at = len(c.b) - 2
    c("22", 0xFFB2)
    go(0x1A5, "NO.PIC", NAME, None, 0xC900, 0xC910)
    c("00")
    c.b = c.b[:at] + w(c.here) + c.b[at + 2:]
    c("F5 ED57 F5 E1 32", 0xCEF8)("7D E604")
    c("F3").a("H.ERRO after BLTMD of a missing file: interrupts (4 = on)")
    c("F1 7B").a("   E")
    c("DBA8 E603 47 3A", 0xCEF0)("E603 B8 3E01 2801 AF").a("   1 = page 0's slot as before the call")
    c("DBA8 E60C 47 3A", 0xCEF0)("E60C B8 3E01 2801 AF").a("   1 = page 1's slot as before the call")
    c("3AFFFF 47 3A", 0xCEF1)("B8 3E01 2801 AF").a("   1 = $FFFF as before the call")
    c("ED7B", 0xCFFC)("3EC9 32B1FF")


def saved(image, name):
    """a small file of a 720 KB image: its first cluster"""
    for i in range(7 * 512, 14 * 512, 32):
        e = image[i:i + 32]
        if e[:11] == name.encode():
            n, first = int.from_bytes(e[28:32], "little"), e[26] | e[27] << 8
            assert n <= 1024
            return image[14 * 512 + (first - 2) * 1024:][:n]
    return None


def with_disk(machine):
    c = Cart(0xC200)
    c("F3")("ED73", 0xCFFE)
    disk(c)
    c("ED7B", 0xCFFE)("AF CD5F00 FB C9")
    assert c.here < 0xCE00, hex(c.here)
    machine += "_DISK" if machine.startswith("zerobas") and "DISK" not in machine else ""
    n = c.at - RES
    image = msxrun.disk({"T.BIN": b"\xFE" + w(0xC200) + w(c.here - 1) + w(0xC200) + c.b, **PICTURES})
    typed = ["", "SCREEN0:WIDTH37:KEYOFF", "CLEAR200,&HBFFF", 'BLOAD"T.BIN",R', "CLS", f'FORI=0TO{n - 1}:PRINTRIGHT$("0"+HEX$(PEEK(&HC000+I)),2);:NEXT:PRINT"#"']
    s = msxrun.session(machine, typed, disks={"a": image}, silent=8, limit=90)
    shown = "".join("".join(x.split()) for x in s.screens[-1]) if s.screens else ""
    m = re.search(r"([0-9A-F]{%d})#" % (2 * n), shown)
    if not m:
        return ["disk: nothing: " + str(s.screens[-3:])[-600:]]
    b, out = bytes.fromhex(m[1]), []
    for what, k in c.names:
        out.append(show(what, b[:k]))
        b = b[k:]
    for name in ("OUT", "SIX"):
        f = saved(s.disks["a"], name.ljust(8) + "PIC")
        out.append(f"   the file {name}.PIC: " + (f.hex(" ").upper() if f is not None else "none"))
    return out



def paintat(c):
    """PAINT in the sub-ROM as X-BASIC calls it, from page 1 of a cartridge, in a box of colour 3"""
    for m in (5, 6, 7, 8):
        c.poke(0xF3EA, 4).mode(m).poke(LOGOPR, 0).poke(ATRBYT, 3)("01", 10)("11", 10).pokew(0xFCB3, 40).pokew(0xFCB5, 30).sub(0xC9)
        c("F3").poke(ATRBYT, 2).poke(BRDATR, 3)("01", 20)("11", 20)("21", 0x1234).sub(0x266E)("F3 22", TMP)
        c.cellw(f"PAINT, sub-ROM $266E, SCREEN {m}: HL, was 1234", TMP)
        for x, y in ((9, 20), (10, 20), (11, 20), (20, 11), (39, 29), (40, 30), (41, 20)):
            c.vr(f"   the byte of dot {x},{y}", y * (256 if m >= 7 else 128) + x // {5: 2, 6: 4, 7: 2, 8: 1}[m])
    for m, box, border in ((8, 100, 100), (8, 255, 255), (5, 5, 21)):     # a border above 15; in SCREEN 5 its low bits count
        c.poke(0xF3EA, 4).mode(m).poke(LOGOPR, 0).poke(ATRBYT, box)("01", 10)("11", 10).pokew(0xFCB3, 40).pokew(0xFCB5, 30).sub(0xC9)
        c("F3").poke(ATRBYT, 2).poke(BRDATR, border)("01", 20)("11", 20)("21", 0x1234).sub(0x266E)("F3 22", TMP)
        c.cellw(f"PAINT, sub-ROM $266E, SCREEN {m}, a box of {box}, the border {border}: HL, was 1234", TMP)
        for x, y in ((9, 20), (11, 20), (20, 11), (39, 29), (41, 20)):
            c.vr(f"   the byte of dot {x},{y}", y * (256 if m == 8 else 128) + x // (1 if m == 8 else 2))


RUNS["paintat"] = paintat

REGS = ("HL'", "DE'", "BC'", "AF'", "IY", "IX", "HL", "DE", "BC", "AF")          # as `store` pushes them, the last one first


def show(name, b):
    if len(b) != 22:
        return f"{name} {b[::-1].hex().upper() if len(b) == 2 and 'DPPAGE' not in name else b.hex(' ').upper()}"
    v = [b[i] | b[i + 1] << 8 for i in range(2, 22, 2)]
    old = (0x9494, 0x9393, 0x9292, 0x9191, 0x9696, None, 0x1234, 20, 10, None)
    diff = [f"{r}={x:04X}" for r, x, o in zip(REGS, v, old) if o is not None and x != o]
    return f"{name}: A={v[9] >> 8:02X} carry {v[9] & 1}, IX={v[5]:04X}, interrupts {'on' if b[0] & 4 else 'off'}; changed: {' '.join(diff) or 'none'}"


def one(job):
    machine, name = job
    if name == "disk":
        return with_disk(machine)
    rom, c = cart(RUNS[name])
    n = c.at - RES
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "c.rom")
        with open(path, "wb") as f:
            f.write(rom)
        typed = ["SCREEN0:WIDTH37:KEYOFF", "CLS", f'FORI=0TO{n - 1}:PRINTRIGHT$("0"+HEX$(PEEK(&HC000+I)),2);:NEXT:PRINT"#"']
        s = msxrun.session(machine, typed, args=["-cart", path], silent=4, before=SHIFT, limit=45)
    shown = "".join("".join(x.split()) for x in s.screens[-1]) if s.screens else ""
    m = re.search(r"([0-9A-F]{%d})#" % (2 * n), shown)
    if not m:
        return [f"{c.names[0][0].split(': 1 =')[0]}: never came back" if name.startswith("line") else f"{name}: nothing: {shown[-200:]}"]
    b, out = bytes.fromhex(m[1]), []
    for what, k in c.names:
        out.append(show(what, b[:k]))
        b = b[k:]
    return out


def subject(line):
    """what C-BIOS has to give too: of a call that changes registers only those that are kept on the original, and the interrupts"""
    if re.match("(CLS|CHGCLR|INIPLT|RSTPLT|VDPSTA|SETTXT|SETGRP) SCREEN . from", line):
        return re.sub("A=.. carry .", "", re.sub("changed:.*", "", line)) + " ".join(x for x in re.findall(r"(\S+)=", line.split("changed:")[1]) if x[0] == "I" or x[-1] == "'")
    return re.sub("^(SET..., .*: F with bits 3 and 5 set, A) .*", r"\1", line)


def main(argv):
    record = argv[0] == "--record"
    machines = REFS if record else argv[1:] or list(OURS)
    with ThreadPoolExecutor(7) as ex:
        got = list(ex.map(one, [(m, n) for m in machines for n in RUNS]))
    lines = {m: sum(got[i * len(RUNS):(i + 1) * len(RUNS)], []) for i, m in enumerate(machines)}
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/bios/msx2calls_probe.py --record\n# a line without a machine: the same on " + ", ".join(REFS) + "\n")
            for row in zip(*lines.values()):
                f.writelines([row[0] + "\n"] if len(set(row)) == 1 else [f"[{m}] {x}\n" for m, x in zip(REFS, row)])
        return 0
    bad = 0
    for m, have in lines.items():
        want = [x.split("] ", 1)[-1].rstrip("\n") for x in open(OUT) if not x.startswith("#") and (not x.startswith("[") or x.startswith(f"[{OURS.get(m, REFS[0])}]"))]
        wrong = [(a, b) for a, b in zip(want, have + ["missing"] * len(want)) if subject(a) != subject(b) and not a.startswith(tuple(KNOWN))]
        for a, b in wrong:
            print(f"{m}: {b}\n     the original: {a}")
        print(f"{m}: {len(want) - len(wrong)} of {len(want)} as the original")
        bad += len(wrong)
    return bool(bad)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("--record", "--check"):
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
