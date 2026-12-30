# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The calls of biossweep.py: group -> (first generation, calls). A call is "NAME address REG=value ... CELL:=hex ...".
base = the work area it leaves is the start of the calls after it; sub = through EXTROM, the address in IX; ei = called with interrupts on;
keys=TEXT = in the key buffer."""

P = "CLOC:=0520 CMASK:=10 "                     # a place in the middle of SCREEN 2


def rows(s):
    return [" ".join(x.split()) for x in s.strip().splitlines() if x.strip()]


GROUPS = {
    "text": ("1", rows("""
        CHGMOD 005F A=0 base
        OUTDO 0018 A=41
        OUTDO 0018 A=41 PRTFLG:=01
        GETYPR 0028 VALTYP:=02
        GETYPR 0028 VALTYP:=03
        GETYPR 0028 VALTYP:=04
        GETYPR 0028 VALTYP:=08
        DCOMPR 0020 HL=1234 DE=1234
        DCOMPR 0020 HL=1234 DE=1235
        INIFNK 003E
        DISSCR 0041
        ENASCR 0044
        WRTVDP 0047 B=04 C=07
        RDVRM 004A HL=0000
        WRTVRM 004D HL=1000 A=55
        SETRD 0050 HL=1000
        SETWRT 0053 HL=1000
        FILVRM 0056 HL=1000 BC=0010 A=33
        LDIRMV 0059 HL=1000 DE=C300 BC=0010
        LDIRVM 005C HL=C300 DE=1000 BC=0010
        CHGCLR 0062 A=00 FORCLR:=05 BAKCLR:=01 BDRCLR:=01
        CHSNS 009C
        CHSNS 009C keys=A
        CHSNS 009C ei
        CHGET 009F keys=A
        CHGET 009F keys=AB ei
        CHPUT 00A2 A=41
        CHPUT 00A2 A=0D
        CHPUT 00A2 A=0A CSRY:=18
        CHPUT 00A2 A=07
        CHPUT 00A2 A=08
        CHPUT 00A2 A=09
        CHPUT 00A2 A=0B
        CHPUT 00A2 A=0C
        CHPUT 00A2 A=1B
        CHPUT 00A2 A=78 ESCCNT:=FF
        CHPUT 00A2 A=35 ESCCNT:=01
        CHPUT 00A2 A=35 ESCCNT:=02
        CHPUT 00A2 A=35 ESCCNT:=04
        CHPUT 00A2 A=59 ESCCNT:=FF
        CHPUT 00A2 A=4B ESCCNT:=FF
        CHPUT 00A2 A=4C ESCCNT:=FF
        CHPUT 00A2 A=4D ESCCNT:=FF
        CHPUT 00A2 A=01
        CHPUT 00A2 A=41 GRPHED:=01
        CHPUT 00A2 A=7F
        CHPUT 00A2 A=41 CSRX:=25 CSRY:=18
        CHPUT 00A2 A=1C
        CHPUT 00A2 A=1D
        CHPUT 00A2 A=1E
        CHPUT 00A2 A=1F
        LPTOUT 00A5 A=41
        LPTSTT 00A8
        CNVCHR 00AB A=41
        CNVCHR 00AB A=01
        CNVCHR 00AB A=41 GRPHED:=01
        PINLIN 00AE keys=AB\\r
        INLIN 00B1 keys=AB\\r
        QINLIN 00B4 keys=AB\\r
        BREAKX 00B7
        CKCNTC 00BD
        BEEP 00C0
        CLS 00C3 F=40
        CLS 00C3 F=00
        POSIT 00C6 HL=0305
        POSIT 00C6 HL=5005
        POSIT 00C6 HL=0005
        POSIT 00C6 HL=1240
        FNKSB 00C9 CNSDFG:=00
        FNKSB 00C9 CNSDFG:=FF
        DSPFNK 00CF
        DSPFNK 00CF CSRY:=18
        DSPFNK 00CF CSRY:=18 CSRSW:=01
        ERAFNK 00CC CNSDFG:=FF
        TOTEXT 00D2
        INITXT 006C
        SETTXT 0078
        CHGCAP 0132 A=00
        CHGCAP 0132 A=01
        CHGSND 0135 A=00
        RSLREG 0138
        RDVDP 013E
        SNSMAT 0141 A=08
        ISFLIO 014A PTRFIL:=0000
        ISFLIO 014A PTRFIL:=00C3
        OUTDLP 014D A=41
        OUTDLP 014D A=09
        KILBUF 0156 keys=ABC
        CLRSPR 0069
        CALPAT 0084 A=03
        CALATR 0087 A=03
        GSPSIZ 008A
        """)),
    "devices": ("1", rows("""
        GICINI 0090
        WRTPSG 0093 A=07 E=B8
        RDPSG 0096 A=07
        STRTMS 0099
        STRTMS 0099 PLYCNT:=01
        GTSTCK 00D5 A=00
        GTSTCK 00D5 A=01
        GTTRIG 00D8 A=00
        GTTRIG 00D8 A=01
        GTPAD 00DB A=00
        GTPAD 00DB A=01
        GTPAD 00DB A=03
        GTPAD 00DB A=04
        GTPDL 00DE A=01
        GTPDL 00DE A=02
        TAPIOF 00E7
        TAPOON 00EA A=00
        TAPOON 00EA A=01
        TAPOUT 00ED A=55
        TAPOOF 00F0
        STMOTR 00F3 A=01
        STMOTR 00F3 A=00
        STMOTR 00F3 A=FF
        LFTQ 00F6 A=00
        PUTQ 00F9 A=00 E=12
        GETVCP 0150 A=00 L=02
        GETVC2 0153 VOICEN:=01 L=02
        CHGMOD 005F A=1 base
        CHPUT 00A2 A=41
        CLS 00C3 F=40
        INIT32 006F
        SETT32 007B
        CHGCLR 0062 A=01 FORCLR:=05 BAKCLR:=01 BDRCLR:=02
        CLRSPR 0069
        CALPAT 0084 A=03 RG1SAV:=E2
        GSPSIZ 008A RG1SAV:=E2
        TOTEXT 00D2
        """)),
    "graphics": ("1", rows(f"""
        CHGMOD 005F A=2 base
        CLS 00C3 F=40
        GRPPRT 008D A=41 GRPACX:=1000 GRPACY:=2000 FORCLR:=05
        GRPPRT 008D A=0D GRPACX:=1000 GRPACY:=2000
        SCALXY 010E BC=0140 DE=00D0
        SCALXY 010E BC=0040 DE=0050
        MAPXYC 0111 BC=0040 DE=0050
        FETCHC 0114 {P}
        STOREC 0117 HL=0520 A=10
        SETATR 011A A=05
        SETATR 011A A=10
        READC 011D {P}
        SETC 0120 {P} ATRBYT:=05
        NSETCX 0123 {P} ATRBYT:=05 HL=0009
        GTASPC 0126
        PNTINI 0129 A=05
        SCANR 012C {P} ATRBYT:=05 BRDATR:=05 B=01 DE=0003
        SCANR 012C {P} ATRBYT:=06 BRDATR:=06 B=00 DE=0003
        SCANL 012F {P} ATRBYT:=05 BRDATR:=05
        RIGHTC 00FC {P}
        LEFTC 00FF {P}
        UPC 0102 {P}
        TUPC 0105 {P}
        DOWNC 0108 {P}
        TDOWNC 010B {P}
        CALPAT 0084 A=03
        CALATR 0087 A=03
        CLRSPR 0069
        INIGRP 0072
        SETGRP 007E
        CHGCLR 0062 A=02 FORCLR:=05 BAKCLR:=01 BDRCLR:=02
        CHPUT 00A2 A=41
        TOTEXT 00D2 OLDSCR:=00
        TOTEXT 00D2 OLDSCR:=01
        POSIT 00C6 HL=0305
        CHGMOD 005F A=3 base
        CLS 00C3 F=40
        GRPPRT 008D A=41 GRPACX:=1000 GRPACY:=2000 FORCLR:=05
        MAPXYC 0111 BC=0040 DE=0050
        SETC 0120 CLOC:=0520 CMASK:=F0 ATRBYT:=05
        READC 011D CLOC:=0520 CMASK:=F0
        NSETCX 0123 CLOC:=0520 CMASK:=F0 ATRBYT:=05 HL=0009
        PNTINI 0129 A=05
        SCANR 012C CLOC:=0520 CMASK:=F0 ATRBYT:=05 BRDATR:=05 B=01 DE=0003
        SCANL 012F CLOC:=0520 CMASK:=F0 ATRBYT:=05 BRDATR:=05
        RIGHTC 00FC CLOC:=0520 CMASK:=F0
        LEFTC 00FF CLOC:=0520 CMASK:=F0
        TUPC 0105 CLOC:=0520 CMASK:=F0
        TDOWNC 010B CLOC:=0520 CMASK:=F0
        INIMLT 0075
        SETMLT 0081
        """)),
    "msx2": ("2", rows("""
        CHGMOD 005F A=0 base
        CHKNEW 0165
        EOL 0168 H=03 L=05
        BIGFIL 016B HL=1000 BC=0010 A=33
        NSETRD 016E HL=1000
        NSETWR 0171 HL=1000
        NRDVRM 0174 HL=1000
        NWRVRM 0177 HL=1000 A=12
        CLRTXT 0119 sub
        DSPFNK 011D sub
        DELLNO 0121 sub L=05 H=01
        INSLNO 0125 sub L=05 H=01
        PUTVRM 0129 sub H=03 L=05 C=41
        WRTVDP 012D sub B=04 C=07
        VDPSTA 0131 sub A=01
        PUTCHR 0139 sub A=41
        SETPAG 013D sub
        INIPLT 0141 sub
        RSTPLT 0145 sub
        GETPLT 0149 sub A=05 D=05
        SETPLT 014D sub D=05 A=12 E=03
        BEEP 017D sub
        PROMPT 0181 sub
        REDCLK 01F5 sub C=20
        WRTCLK 01F9 sub C=20 A=05
        NEWPAD 01AD sub A=08
        NEWPAD 01AD sub A=0C XSAVE:=0000 YSAVE:=0000
        NEWPAD 01AD sub A=0C XSAVE:=0000 YSAVE:=0000
        NEWPAD 01AD sub A=0D
        INSLNO 0125 sub L=18 H=01
        CHGCLR 0111 sub A=00
        GETPAT 0105 sub A=41
        CLS 0115 sub
        CHGMOD 005F A=5 base
        CHKNEW 0165
        CLS 00C3 F=40
        CHPUT 00A2 A=41
        MAPXYC 0111 BC=0040 DE=0050
        SETC 0120 CLOC:=4000 CMASK:=50 ATRBYT:=05
        READC 011D CLOC:=4000 CMASK:=50
        NSETCX 0123 CLOC:=4000 CMASK:=50 ATRBYT:=05 HL=0009
        GRPPRT 0089 sub A=41 GRPACX:=1000 GRPACY:=2000 FORCLR:=05
        DOGRPH 0085 sub BC=0010 DE=0020 GXPOS:=4000 GYPOS:=5000 ATRBYT:=05
        SCALXY 008D sub BC=0140 DE=00E0
        SETATR 0099 sub A=05
        SETATR 0099 sub A=10
        RIGHTC 00A5 sub CLOC:=4000 CMASK:=50
        LEFTC 00AD sub CLOC:=4000 CMASK:=50
        TDOWNC 00B1 sub CLOC:=4000 CMASK:=50
        TUPC 00B9 sub CLOC:=4000 CMASK:=50
        PNTINI 0129 A=05
        SCANR 012C CLOC:=4000 CMASK:=50 ATRBYT:=05 BRDATR:=05 B=01 DE=0003
        SCANL 012F CLOC:=4000 CMASK:=50 ATRBYT:=05 BRDATR:=05
        NVBXLN 00C9 sub BC=0010 DE=0020 GXPOS:=4000 GYPOS:=5000 ATRBYT:=05 LOGOPR:=00
        NVBXFL 00CD sub BC=0010 DE=0020 GXPOS:=4000 GYPOS:=5000 ATRBYT:=05 LOGOPR:=00
        CLRSPR 00F5 sub
        CALPAT 00F9 sub A=03
        CALATR 00FD sub A=03
        GSPSIZ 0101 sub
        BLTVV 0191 sub HL=F562 SX:=0000 SY:=0000 DX:=2000 DY:=2000 NX:=0800 NY:=0800 CDUMMY:=00 ARG_:=00 L_OP:=00
        CHGCLR 0111 sub A=05
        CHGMOD 005F A=8 base
        SETC 0120 CLOC:=4000 CMASK:=50 ATRBYT:=05
        CLS 00C3 F=40
        GRPPRT 0089 sub A=41 GRPACX:=1000 GRPACY:=2000 FORCLR:=05
        CHGMOD 00D1 sub A=0 base
        CHGMDP 01B5 sub A=5
        CHGMOD 005F A=0
        """)),
    "msx2p": ("2p", rows("""
        CHGMOD 005F A=0 base
        RDRES 017A
        CHGMOD 005F A=A base
        SETC 0120 CLOC:=4000 CMASK:=50 ATRBYT:=05
        CLS 00C3 F=40
        CHGMOD 005F A=C base
        SETC 0120 CLOC:=4000 CMASK:=50 ATRBYT:=05
        READC 011D CLOC:=4000 CMASK:=50
        CLS 00C3 F=40
        """)),
}

# What a call answers in: these registers' values are compared (CF and ZF: the flags). Of the others only whether they are kept.
OUT = {"GETYPR": "A CF ZF", "DCOMPR": "CF ZF", "RDVRM": "A", "CHSNS": "ZF", "CHGET": "A", "LPTOUT": "CF", "LPTSTT": "A ZF", "CNVCHR": "A CF ZF", "PINLIN": "H L CF",
       "INLIN": "H L CF", "QINLIN": "H L CF", "BREAKX": "CF", "RSLREG": "A", "RDVDP": "A", "SNSMAT": "A", "ISFLIO": "A ZF", "CALPAT": "H L", "CALATR": "H L", "GSPSIZ": "A CF",
       "RDPSG": "A", "GTSTCK": "A", "GTTRIG": "A", "GTPAD": "A", "GTPDL": "A", "TAPOON": "CF", "TAPOUT": "CF", "LFTQ": "H L", "PUTQ": "ZF", "GETVCP": "H L", "GETVC2": "H L",
       "SCALXY": "B C D E CF", "FETCHC": "A H L", "READC": "A", "GTASPC": "D E H L", "PNTINI": "CF", "SETATR": "CF", "SCANR": "D E H L", "SCANL": "H L", "TUPC": "CF",
       "TDOWNC": "CF", "NRDVRM": "A", "CHKNEW": "CF", "VDPSTA": "A", "GETPLT": "B C", "REDCLK": "A", "NEWPAD": "A",
       **dict.fromkeys(("CHGMOD", "INITXT", "INIT32", "INIGRP", "INIMLT"), "A CF ZF B C D E H L")}

# What ours leaves otherwise, and why it stays: (generations, call and what it is given, register or cell) -> the reason.
EXCEPT = {
    ("1", "INIFNK FNKSB DSPFNK", "A H L"): "only an MSX1 keeps these; on the MSX2 originals they change",
    ("1", "NSETCX SCANL", "D E IFF"): "SCREEN 3 on an MSX1 only; on the MSX2 originals they change",
    ("1 2 2p r", "GTPAD", "B H L IFF"): "the original uses them for no answer; keeping them costs 8 bytes in a full place, and no program is known to need it",
    ("1 2 2p r", "GTPAD SCANR SCANL", "RUNFLG"): "PAINT's and the touch pad's working memory in the file name's cells, read by nothing else",
    ("2 2p r", "SETTXT", "D E"): "as on ours of MSX1, by decision: not documented, and no program is known to read them",
    ("1", "CHGMOD INITXT INIT32 INIGRP INIMLT", "D E H L"): "as SETTXT's: no program is known to read them on an MSX1",
    ("2 2p r", "CHGCLR", "A"): "chance: the original answers 0 for the 0 it was given",
    ("2 2p r", "PUTCHR SETPAG CLS", "F"): "flags without a meaning",
    ("2 2p r", "PROMPT", "VALTYP"): "ours keeps the type of a value elsewhere",
    ("2 2p r", "GRPPRT DSPFNK CHGMDP", "IXH IXL"): "IX is the address of the call itself",
    ("2p r", "CHPUT", "IFF"): "after a scroll ours leaves interrupts on, as every MSX1 and MSX2",
    ("2p r", "CLRSPR", "H L"): "only an MSX2+ keeps them",
    ("2p r", "CHGMOD", "B C H L"): "SCREEN 10 and 12: only an MSX2+ keeps them",
    ("2", "NVBXFL CLRSPR CHGMOD", "STATFL"): "the video chip's status, by the moment of the interrupt",
}
