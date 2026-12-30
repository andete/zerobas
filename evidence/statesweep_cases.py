# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The statements of statesweep.py: group -> (lines that prepare, statements), each statement a program line of its own; and the
cells it leaves out."""

# The cells that are not compared, by reason. The maths ones are not even read out of an original's answer.
SKIP = {
    "the interrupt, the keyboard and the random generator change them":
        "JIFFY REPCNT SCNCNT INTFLG PUTPNT GETPNT KEYBUF OLDKEY NEWKEY CLIKFL INTCNT CURLIN RNDX STATFL",
    "working memory of the maths routines":
        "DAC ARG HOLD HOLD2 HOLD8 DECTMP DECTM2 DECCNT FBUFFR FBUFF",
    "working memory while an expression or a name is read: ours keeps the constant and the cursor elsewhere":
        "CONTXT CONSAV CONTYP CONLO TEMP2 TEMP3 TEMPST DSCTMP ARYTA2",
    "after an error the originals name the failed statement until the handler's first one begins, ours the handler's line; CONT and RESUME agree":
        "SAVTXT",
    "text left behind in the line buffers":
        "KBUF BUFMIN BUF L_OP SX SY DX DY NX NY CDUMMY ARG_ LINWRK PATWRK FSTPOS",
    "working memory of a drawing statement":
        "MAXUPD MINUPD MINDEL MAXDEL CLOC CMASK CXOFF CYOFF CPCNT CPCNT8 CRCSUM CSAVEA CSAVEM XSAVE YSAVE",
    "an address inside the ROM, or a place on the stack":
        "MCLTAB SAVSP",
    "music plays on while the statement ends":
        "QUETAB QUEUEN MUSICF VCBA VCBB VCBC PLYCNT VLZDAT",
}
# (generation or "", statement, cell) that may differ
EXCEPT = {
    ("", "RUN 100", "TEMP"): "the place in the program, which the originals have in their ROM after a line number",
    ("1", "CLEAR200,&HD000", "FRETOP"): "the MSX1 machines give one byte too many here, the MSX2 machines and ours do not",
    ("1n", "CLEAR200,&HD000", "FRETOP"): "the same",
    **{(g, 'LOAD"Q"', "NLONLY"): "the tape is still being searched: ours marks the load at once, the originals when the file is found" for g in ("1n", "2n", "2pn")},
    ("", "RETURN{+1}", "TEMP"): "the same",
    **{("1n", x, c): "the MSX1 machines count the end from the first of the ten zeros, which can be inside the last line; the MSX2 machines and ours do not"
       for x, c in (('CLOAD"A"', "VARTAB"), ('CLOAD"A"', "ARYTAB"), ('CLOAD"A"', "STREND"), ('CSAVE"A",2', "SAVEND"))},
    ("", "J=PAD(0)", "RUNFLG"): "working memory of the BIOS's GTPAD",
    ("", "PAINT(100,90),15", "RUNFLG"): "working memory of the BIOS's SCANR",
}
# without a drive, where the program comes from tape
SKIP_N = {"the last byte of the keyboard buffer": "LIMPNT", "the slots of the machine": "SLTTBL", "SHIFT is held at the start, which chooses the function keys shown": "FNKSWI",
          "the length of a tape's cycles, which our BIOS measures in its own units": "LOWLIM WINWID",
          "HOKVLD, the last byte of this span: an original's disk ROM and the Panasonic's own programs set it": "LOGOPR"}
# on the MSX2+ and the turbo R also: where one machine has its slots and its disk ROM's memory, and the pin for the kana layout
SKIP_2P = {
    "the machine's slots": "EXPTBL SLTTBL SLTATR SLTWRK EXBRSA DRVINF",
    "the memory under the disk ROM's work area": "MEMSIZ STKTOP FRETOP SAVSTK FILTAB NULBUF HIMEM",
    "the keyboard's kana layout": "MODE KANAMD",
}

GROUPS = {
    "vars": (["CLEAR300:DEFSTRS:DIMA(5)"], [
        "REM", "I=1", "I%=2", "I!=1.5", "I#=1.25", "A$=\"AB\"", "B$=A$+\"C\"", "A(3)=7", "DIMB%(3,2)", "ERASEB%", "SWAPI,A(3)", "LETJ=I",
        "FORI=1TO2", "NEXT", "GOSUB7000", "IFI=1THENJ=2ELSEJ=3", "ONIGOTO{next},{next},{next}", "RESTORE", "READD,D$", "DATA5,XY", "DEFFNB=5", "PRINTFNB", "DEFFNC(X)=5", "PRINTFNC(3)", "DEFFND(X)=I", "PRINTFND(3)", "DEFFNE(X,Y$)=X+LEN(Y$)", "PRINTFNE(3,\"AB\")", "DEFFNA(X)=X*2",
        "PRINTFNA(3)", "DEFINTZ", "DEFSNGZ", "DEFDBLZ", "DEFSTRZ", "MID$(B$,1,1)=\"Z\"", "ERROR5", "ERROR200", "J=1/0", "J=\"A\"", "TRON", "TROFF",
        "DEFUSR=&HC100", "POKE&HC100,201", "J=USR(5)", "K=49408", "DEFUSR=K", "J%=K-49400.5", "SWAPI%,J%", "K=15", "COLORK", "IFKTHENJ=2", "FORI=1TO2STEP.5", "NEXT", "FORI%=1.5TO2", "NEXT",
        "OUT&HA8,INP(&HA8)", "WAIT&HA8,255", "GOTO{next}", "J=FRE(0)", "J=FRE(\"\")", "B$=A$+B$", "J=FRE(\"\")", "CLEAR200,&HD000", "ONERRORGOTO9000"]),
    "funcs": (["CLEAR300:A$=\"HELLO\""], [
        "J=ABS(-3)", "J=ASC(A$)", "J=ATN(1)", "J$=BIN$(5)", "J=CDBL(1)", "J$=CHR$(65)", "J=CINT(3.6)", "J=COS(1)", "J=CSNG(1.23456789)", "J=CSRLIN",
        "J=EXP(1)", "J=FIX(-2.5)", "J=FRE(\"\")", "J$=HEX$(255)", "J$=INKEY$", "J=INP(&HA8)", "J=INSTR(A$,\"L\")", "J=INSTR(3,A$,\"L\")", "J=INT(-2.5)",
        "J$=LEFT$(A$,2)", "J=LEN(A$)", "J=LOG(2)", "J=LPOS(0)", "J$=MID$(A$,2,2)", "J$=OCT$(8)", "J=PAD(0)", "J=PDL(1)", "J=PEEK(&HC000)", "J=POS(0)",
        "J$=RIGHT$(A$,2)", "J=RND(1)", "J=RND(-1)", "J=SGN(-2)", "J=SIN(1)", "J$=SPACE$(3)", "J=SQR(2)", "J=STICK(0)", "J$=STR$(12.5)", "J=STRIG(0)",
        "J$=STRING$(3,\"A\")", "J$=STRING$(3,65)", "J=TAN(1)", "J=TIME", "J=VAL(\"12.5\")", "J=VARPTR(A$)", "J=VPEEK(0)", "J=VDP(1)", "J=BASE(0)", "J=POINT(0,0)",
        "J=2^5", "J=2^-4", "J=2^2.5", "J=1.5^6", "J=2^40", "J=0^7", "J=3*4+2^3", "J=7\\2MOD3", "J=NOT1AND3OR4XOR5EQV6IMP7", "J=1<2", "J=A$<\"B\"", "J$=A$+J$", "J=ERR+ERL", "J=PLAY(0)"]),
    "screen": ([], [
        "CLS", "PRINT\"AB\"", "PRINT1;2,3", "PRINTTAB(5);\"X\";SPC(3);\"Y\"", "PRINTUSING\"##.#\";1.5", "LOCATE3,4", "LOCATE3,4,0", "LOCATE,,1", "WIDTH30", "WIDTH37",
        "COLOR15,4,4", "COLOR,1", "KEY1,\"AB\"", "KEYOFF", "KEYON", "BEEP", "SCREEN1", "PRINT\"Q\"", "WIDTH28", "VPOKE0,1", "SCREEN2", "PSET(10,20)", "PRESET(10,20)",
        "LINE(0,0)-(20,30)", "LINE-(40,10),3", "LINE(5,5)-(9,9),4,B", "LINE(5,5)-(9,9),4,BF", "LINE-STEP(3,3)", "CIRCLE(100,90),20", "CIRCLE(100,90),20,5,0,3,1.4",
        "CIRCLESTEP(5,5),9", "PAINT(100,90),15", "DRAW\"BM50,50U5R5D5L5\"", "DRAW\"A1S8C3E2\"", "J=POINT(50,50)", "SCREEN3", "PSET(10,20),3", "SCREEN1,2,0", "SPRITE$(0)=\"AB\"",
        "PUTSPRITE0,(10,20),3,0", "PUTSPRITE1,STEP(3,3)", "SPRITEON", "SPRITEOFF", "ONSPRITEGOSUB7000", "ONINTERVAL=60GOSUB7000", "INTERVALON", "INTERVALOFF", "ONSTOPGOSUB7000",
        "STOPON", "STOPOFF", "ONKEYGOSUB7000", "KEY(1)ON", "KEY(1)STOP", "KEY(1)OFF", "ONSTRIGGOSUB7000", "STRIG(0)ON", "STRIG(0)OFF", "SOUND1,2", "PLAY\"T255L64C\"",
        "PLAY\"C\",\"E\",\"G\"", "MOTORON", "MOTOROFF", "TIME=0", "VDP(7)=4", "BASE(0)=0", "SCREEN0", "WIDTH37"]),
    "disk": (["MAXFILES=3"], [
        "OPEN\"A.TXT\"FOROUTPUTAS#1", "PRINT#1,\"AB\";5", "PRINT#1,USING\"##\";5", "CLOSE#1", "OPEN\"S1.TXT\"FORINPUTAS#1", "INPUT#1,A$,B", "LINEINPUT#1,C$", "J=EOF(1)",
        "J=LOC(1)", "J=LOF(1)", "CLOSE", "OPEN\"S1.TXT\"FORINPUTAS#2", "A$=INPUT$(3,#2)", "CLOSE", "OPEN\"A.TXT\"FORAPPENDAS#1", "PRINT#1,\"Z\"", "CLOSE", "OPEN\"R.DAT\"AS#1LEN=32",
        "FIELD#1,8ASF$,8ASG$", "J=FPOS(1)", "LSETF$=\"AB\"", "RSETG$=\"CD\"", "PUT#1,3", "GET#1,2", "CLOSE#1", "FILES", "FILES\"*.TXT\"", "NAME\"A.TXT\"AS\"B.TXT\"", "COPY\"B.TXT\"TO\"C.TXT\"",
        "KILL\"C.TXT\"", "BSAVE\"B.BIN\",&HC100,&HC120,&HC108", "BLOAD\"B.BIN\"", "J=DSKF(0)", "J$=DSKI$(0,0)", "J$=DSKI$(0,700)", "DSKO$0,700", "J$=MKI$(5)", "J=CVI(J$)", "J=CVS(MKS$(1))",
        "J=CVD(MKD$(1))", "OPEN\"NO\"FORINPUTAS#1", "KILL\"NO\"", "OPEN\"CRT:\"FOROUTPUTAS#1", "PRINT#1,\"C\"", "CLOSE", "OPEN\"GRP:\"FOROUTPUTAS#1", "PRINT#1,\"C\"", "CLOSE",
        "CALLFORMATX", "MERGE\"NO\"", "MAXFILES=1"]),
    # {+N}: the line N further on. A subroutine and an error's handler come behind the line that goes on, so each is read once.
    "flow": ([], [
        "GOSUB{+2}", "GOTO{+2}", "RETURN", "GOSUB{+1}", "RETURN{+1}", "FORI=1TO2:GOSUB{+2}", "NEXT:GOTO{+2}", "RETURN", "ONERRORGOTO{+3}", "ERROR5", "GOTO{+2}", "RESUMENEXT",
        "ONERRORGOTO{+3}", "IFE=0THENERROR5", "GOTO{+2}", "E=1:RESUME", "ONERRORGOTO{+2}", "ERROR5", "RESUME{+1}", "ONERRORGOTO9000", "RETURN", "IPL", "CMD"]),
    "printer": ([], ["LPRINT\"AB\"", "LPRINTUSING\"##\";5", "LFILES", "KEYLIST", "J=LPOS(0)", "OPEN\"LPT:\"FOROUTPUTAS#1", "PRINT#1,\"X\"", "CLOSE"]),
}
# the statements of MSX2 BASIC, for the generations from MSX2 on
MSX2 = {
    "msx2": ([], [
        "SCREEN5", "COLOR15,0,0", "PSET(10,20),7", "LINE(0,0)-(20,30),8", "LINE(5,5)-(9,9),4,BF", "LINE(5,5)-(9,9),4,B,XOR", "CIRCLE(100,90),20,6", "PAINT(100,90),6,6",
        "COPY(0,0)-(20,20)TO(50,50)", "COPY(0,0)-(20,20),0TO(50,50),1,TPSET", "DIMA%(300)", "COPY(0,0)-(20,20)TOA%", "COPYA%TO(60,60)", "COPYA%,1TO(60,60),0,XOR",
        "SETPAGE1,1", "SETPAGE0,0", "COLOR=(3,1,2,3)", "COLOR=NEW", "COLOR=RESTORE", "SETSCROLL8,8", "SETSCROLL0,0", "SETVIDEO0", "J=POINT(10,20)", "SPRITE$(0)=\"AB\"",
        "COLORSPRITE(0)=5", "COLORSPRITE$(0)=\"ABCD\"", "PUTSPRITE0,(10,20),3,0", "VPOKE0,1", "J=VPEEK(0)", "VDP(9)=8", "J=VDP(-1)", "SCREEN7", "PSET(10,20),7", "SCREEN8",
        "PSET(10,20),77", "SCREEN4", "SCREEN0:WIDTH80", "PRINT\"AB\"", "WIDTH40", "GETDATEA$", "GETTIMEA$", "SETTIMEA$", "SETADJUST(0,0)", "SETBEEP1,2", "CALLMEMINI(4000)",
        "CALLMFILES", "CALLMKILL(\"A\")"]),
}
# typed at the prompt, each one read when the prompt is back
TYPED = {
    "typed": ["10 PRINT1", "20 GOTO30", "30 END", "LIST", "LIST 20", "LIST 10-20", "LLIST", "RENUM", "RENUM 100,10,5", "DELETE 105", "AUTO 200\r\x03", "RUN", "RUN 100", "CONT", "STOP",
              "END", "TRON", "TROFF", "SAVE\"Q\"", "SAVE\"Q\",A", "NEW", "LOAD\"Q\"", "MERGE\"Q\"", "RUN\"Q\"", "GOTO 100", "A=1/0", "FOOBAR", "PRINT 1", "BSAVE\"M\",0,9", "CLEAR 300",
              "MAXFILES=2", "FILES", "NEW", "A=5", "RESUME", "RETURN"],
}
# the same with a tape to write on, for the machines started without a drive: (what is typed, what happens to the tape before it, the seconds it takes)
TAPE = {
    "tape": [("10 PRINT1", "", 5), ("CSAVE\"A\"", "cassetteplayer new {@D@/w.wav}", 40), ("CLOAD?\"A\"", "cassetteplayer rewind", 40), ("CLOAD\"A\"", "cassetteplayer rewind", 40),
             ("CSAVE\"A\",2", "cassetteplayer new {@D@/x.wav}", 40), ("CLOAD", "cassetteplayer rewind", 40)],
}
TYPED.update({k: [x[0] for x in v] for k, v in TAPE.items()})
# what comes before each statement, for the ones that end the program or clear it
for _p, _s in list(GROUPS.values()) + list(MSX2.values()):
    _p += ["ONERRORGOTO9000", "GOTO100"]
