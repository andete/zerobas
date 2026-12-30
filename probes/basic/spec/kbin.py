#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of BLOAD and BSAVE (docs/keywords; docs/spec-method.md §3a): BASIC programs with ON ERROR on a disk with our own small files. Each case starts with
&HD000-&HD1FF full of dots and Q = 256, and works there or in the unused video memory at &H1000. An @ in a file's name stands for two letters of the case's own. What is kept:
the errors, V (-1 before), V$, the bytes at &HD000 and &HD100, and the case's own files on the disk afterwards.

    python3 probes/basic/spec/kbin.py [WORD ...]     both machines, into scratch/KBI_run1.out, and where they differ

Clean room: our own BASIC, our own files, our own bytes in memory and the few instructions in the files; the printer out.
"""
import sys

import kfil
import kgfx
import kopn
from kgfx import basrun, kauto, os  # noqa: F401

RUN = "KBI_run1.out"
PART = 20
MACHINES = kfil.MACHINES
WORDS = kfil.WORDS


def saved(start, data, end=None, run=None):
    """a file as BSAVE makes it"""
    end = start + len(data) - 1 if end is None else end
    return bytes([254]) + b"".join(x.to_bytes(2, "little") for x in (start, end, start if run is None else run)) + data


COUNT = bytes([0x21, 0, 0xD1, 0x34, 0xC9])          # adds 1 to the byte at &HD100
TEXT = b"ABCDEFGH"
FILES = {"A": saved(0xD000, TEXT), "R": saved(0xD000, COUNT), "X": saved(0xD000, b"XYZ" + COUNT, run=0xD003), "N": saved(0xD000, COUNT, run=0xD008), "V": saved(0x1000, TEXT), "W": saved(0x5000, TEXT),
         "T": b"HELLO", "Z": b"", "H": bytes([254]), "J": saved(0xD000, b""), "K": saved(0xD000, b"abc", end=0xD007), "L": saved(0xD000, TEXT + b"MORE", end=0xD003), "O": saved(0xD000, b"q"),
         "B": saved(0xD000, TEXT, end=0xCFFF), "S": saved(0xD000, bytes(65 + i % 26 for i in range(300))), "P": bytes([255]) + TEXT}
PEEKS = "V=PEEK(&HD100)"
DOTS = ":FORI=0TO7:VPOKE&H1000+I,46:NEXT"
SEE = ":FORI=0TO7:V$=V$+CHR$(VPEEK(&H1000+I)):NEXT"
SET = 'BLOAD"A":'

CASES = {
    "BLOAD": [("place", x) for x in ('BLOAD"A"', 'BLOAD"O"', 'BLOAD"S"', 'BLOAD"A":BLOAD"O"', 'BLOAD"A:A"', 'X$="A":BLOADX$', 'BLOAD"A":V=1', 'BLOAD"a"', 'BLOAD"R":' + PEEKS, 'OPEN"@W"FOROUTPUTAS#1:PRINT#1,"one":BLOAD"A":PRINT#1,"two"', 'OPEN"A"FORINPUTAS#1:BLOAD"A":V=LOF(1)')]
    + [("length", x) for x in ('BLOAD"K"', 'BLOAD"L"', 'BLOAD"J"', 'BLOAD"B"')]
    + [("offset", f'BLOAD"A",{x}') for x in ("256", "&H100", "Q", "-256+512", "3.9", "0", "65535", "-1", "65280+512", "(Q)", "Q+1", "-65280", "E", "F")] + [("offset", x) for x in ('BLOAD"X",R,256:' + PEEKS, 'BLOAD"R",R,16:' + PEEKS)]
    + [("run", x) for x in ('BLOAD"R",R:' + PEEKS, 'BLOAD"R",R:BLOAD"R",R:' + PEEKS, 'BLOAD"X",R:' + PEEKS, 'BLOAD"R", R :' + PEEKS, 'FORI=1TO3:BLOAD"R",R:NEXT:' + PEEKS, 'BLOAD"R",r:' + PEEKS, 'BLOAD"R",R,0:' + PEEKS)]
    + [("video", x + SEE) for x in (f'V=1{DOTS}:BLOAD"V",S', f'V=1{DOTS}:BLOAD"V",S,2', f'V=1{DOTS}:BLOAD"W",S', f'V=1{DOTS}:BLOAD"V",S,&H4000', f'V=1{DOTS}:BLOAD"A",S', f'V=1{DOTS}:BLOAD"V",S,-2', f'V=1{DOTS}:BLOAD"L",S,&H4000')]
    + [("head", x) for x in ('BLOAD"T"', 'BLOAD"Z"', 'BLOAD"P"', 'BLOAD"T",R', 'BLOAD"T",S')]
    + [("name", x) for x in ('BLOAD"NO"', 'BLOAD""', 'BLOAD"A*"', 'BLOAD"Q:A"', 'BLOAD"XY:A"', 'BLOAD"CRT:"', 'BLOAD"LPT:"', 'BLOAD"GRP:"', "BLOAD5", "BLOADQ", 'BLOAD"A"+""', 'BLOAD("A")', "BLOAD1/0")]
    + [("number", f'BLOAD"NO",{x}') for x in ("65535", "65536", "-32768", "-32769", "70000", '"A"', "V$", "1/0", "1E9")]
    + [("form", x) for x in ("BLOAD", 'BLOAD"A",', 'BLOAD"A",,', 'BLOAD"A",,R', 'BLOAD"R",R,', 'BLOAD"R",R,S', 'BLOAD"A",256,R', 'BLOAD"A",256,S', 'BLOAD"A",256,1', 'BLOAD"A";R', 'BLOAD"A"R', 'BLOAD"A"256', 'BLOAD"R",RR', 'BLOAD"A",R+1', 'BLOAD"A",S+1', 'BLOAD"R",RX', 'BLOAD"A",256X',
                             'BLOAD"A"X', 'BLOAD"A",R%', 'BLOAD"A",(R)', 'BLOAD"A",S1', 'BLOAD#1,"A"', 'BLOAD"R",R:' + PEEKS + 'X')]
    + [("order", x) for x in ('BLOAD"NO","A"', 'BLOAD"NO",R,1/0', 'BLOAD"NO",X Y', 'BLOAD"",1/0', 'BLOAD"Q:A",1/0', 'BLOAD"T",1/0', 'BLOAD"A",1/0', 'BLOAD"A",256,1/0', 'BLOAD"R",R,1/0')],
    "BSAVE": [("file", x) for x in (f'{SET}BSAVE"@W",&HD000,&HD007', f'{SET}BSAVE"@W",&HD000,&HD000', f'{SET}BSAVE"@W",&HD002,&HD004', f'{SET}BSAVE"@W",&HD000,&HD007:V=1', 'BLOAD"S":BSAVE"@W",&HD000,&HD12B', f'{SET}BSAVE"@C",&HD000,&HD001', f'{SET}BSAVE"A:@W",&HD000,&HD001',
                                    f'{SET}BSAVE"@W",&HD000,&HD007:BLOAD"O":BLOAD"@W"', f'{SET}OPEN"@V"FOROUTPUTAS#1:PRINT#1,"one":BSAVE"@W",&HD000,&HD001:PRINT#1,"two"', f'{SET}OPEN"@C"FORINPUTAS#1:BSAVE"@C",&HD000,&HD001:LINEINPUT#1,V$')]
    + [("exec", f'{SET}BSAVE"@W",&HD000,&HD001,{x}') for x in ("&HD001", "0", "-1", "65535", "Q", "3.9", "E", "R", "40000", "(S)")]
    + [("video", f'V=1{DOTS}:VPOKE&H1000,65:BSAVE"@W",{x}') for x in ("&H1000,&H1007,S", "&H1000,&H1000,S", "&H1001,&H1000,S", "&H5000,&H5003,S", "&H1000,&H1003, S ", "-28672,-28669,S", "&H1000,&H1003,s")]
    + [("range", x) for x in ('BSAVE"@W",&HD001,&HD000', 'BSAVE"@W",0,&HD000', 'BSAVE"@W",&H7FFF,&HD000', 'BSAVE"@W",32767,32767', 'BSAVE"@W",&HD000,0', 'BSAVE"@W",0,0', 'BSAVE"@W",&HD000,-2E4')]
    + [("number", x) for x in [f'BSAVE"@W",{x},&HD001' for x in ("53248", "-12288", "53248.9", "65536", "-32769", '"A"', "V$", "1/0")] + [f'BSAVE"@W",&HD000,{x}' for x in ("53249", "-12287", "53249.9", "65536", "-32769", '"A"', "V$", "1/0")]
       + [f'BSAVE"@W",&HD000,&HD001,{x}' for x in ("65536", "-32768", "-32769", '"A"', "V$", "1/0")]]
    + [("name", x) for x in [f'BSAVE{x},&HD000,&HD001' for x in ('""', '"@*"', '"Q:@"', '"XY:@"', '"CRT:"', '"LPT:"', '"GRP:"', "5", "Q", "1/0", '"@"+"W"', '("@W")', '"@LONGNAMES"', '"@W.BIN"')]]
    + [("form", x) for x in ("BSAVE", 'BSAVE"@W"', 'BSAVE"@W",', 'BSAVE"@W",&HD000', 'BSAVE"@W",&HD000,', 'BSAVE"@W",&HD000,&HD001,', 'BSAVE"@W",&HD000,&HD001,,', 'BSAVE"@W",&HD000,&HD001,&HD000,S', 'BSAVE"@W",&HD000,&HD001,&HD000,', 'BSAVE"@W",&HD000,&HD001,S,&HD000',
                             'BSAVE"@W",&HD000,&HD001,SX', 'BSAVE"@W",&HD000,&HD001,S+1', 'BSAVE"@W",&HD000,&HD001,S%', 'BSAVE"@W",&HD000,&HD001 5', 'BSAVE"@W",&HD000,&HD001X', 'BSAVE"@W",&HD000,&HD001,Q 5', 'BSAVE"@W";&HD000,&HD001', 'BSAVE"@W",&HD000;&HD001', 'BSAVE"@W"&HD000,&HD001',
                             'BSAVE"@W",,&HD001', 'S=53248:E=53249:BSAVE"@W",S,E', 'BSAVE"@W",(&HD000),(&HD001)')]
    + [("order", x) for x in ('BSAVE"",1/0,1', 'BSAVE"Q:A",1/0,1', 'BSAVE"@W",1/0,"A"', 'BSAVE"@W",1,1/0', 'BSAVE"@W",0,0,1/0', 'BSAVE"@W",&HD001,&HD000X', 'BSAVE"@C",&HD001,&HD000', 'BSAVE"@C",&HD000,&HD001,1/0', 'BSAVE"@C",&HD000,&HD001,5X', 'BSAVE"@W",0,0,S,1')],
}
OUTPUTS = ["err", "value", "string", "memory", "files"]


def program(number, part):
    fill = [0x21, 0, 0xD0, 0x36, 46, 0x11, 1, 0xD0, 1, 255, 1, 0xED, 0xB0, 0xC9]
    out = ["10 MAXFILES=2:CLEAR2500,&HCFFF:H%=100:DEFUSR=&HD300", f"20 FORI=0TO{len(fill) - 1}:READA:POKE&HD300+I,A:NEXT:GOTO100",
           '60 ONERRORGOTO90:CLOSE:V$="":X$="":V=-1:Q=256:E=0:F=4:R=1:S=2:E1=0:X=USR(0):X=0:RETURN',
           '70 LPRINT"~|";E1;V;"|";:IFV$>""THENFORI=1TOLEN(V$):LPRINTRIGHT$("0"+HEX$(ASC(MID$(V$,I))),2);:NEXT', '71 LPRINT"|";:FORI=0TO15:LPRINTRIGHT$("0"+HEX$(PEEK(&HD000+I)),2);:NEXT',
           '72 FORI=0TO7:LPRINTRIGHT$("0"+HEX$(PEEK(&HD100+I)),2);:NEXT:LPRINT:CLOSE:RETURN', "90 E1=E1*H%+ERR:RESUMENEXT", "95 DATA " + ",".join(map(str, fill))]
    for i, (_, s) in enumerate(part):
        n = 100 + 5 * i
        out += [f"{n} GOSUB60", f"{n + 1} {s.replace('@', 'Q' + chr(65 + i))}", f"{n + 2} GOSUB70"]
    return out + [f'{100 + 5 * len(part)} LPRINT"END":CLOSE:CLS:END']


def measure(job):
    who, word, part = job
    files = {**FILES, **{f"Q{chr(65 + i)}C": b"OLD\r\n" for i, (_, s) in enumerate(part) if '"@C"' in s}}
    a = basrun.one(dict(MACHINES)[who], program(0, part), files, 110)
    got = [x for x in a.printer if x.startswith("~|")]
    if a.error or len(got) != len(part):
        raise SystemExit(f"kbin: {who} {word}: {len(got)} of {len(part)} cases; {a.error} {a.screen[-6:]} {part[len(got)] if len(got) < len(part) else ''}")
    out, disk = [], kopn.files_on(a.disk)
    for i, x in enumerate(got):
        numbers, text, memory = x[2:].split("|")
        e, v = numbers.split()
        out.append({"err": int(e), "value": float(v), "string": text, "memory": f"{memory[:32]} {memory[32:]}", "files": disk.get(f"Q{chr(65 + i)}", [])})
    return out


def everything(whos):
    return kgfx.everything(whos, CASES, PART, measure)


def live_copy(run_file, td):
    return kgfx.live_copy(run_file, td, everything, __file__)


def load():
    return kgfx.load(RUN, CASES)


def shown(x):
    return f"{x['err']:4d} {x['value']:g} '{kfil.text(x["string"])}' {'  '.join(kfil.text(y).rstrip('.') for y in x['memory'].split())} | {' '.join(x['files'])}".replace("\t", ",")


if __name__ == "__main__":
    raise SystemExit(kgfx.main(sys.argv[1:], RUN, CASES, PART, __file__, measure, shown))
