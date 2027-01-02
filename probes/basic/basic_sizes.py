#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How many bytes each part of our BASIC takes in the main ROM, from the symbols of a build.

A label counts up to the next label, to the file that defines it; runs of 8 or more 00 or FF are left out.
CLEAN-ROOM: reads our own ROMs, symbol files and sources only.

usage: basic_sizes.py    (after make basic-reloc)
"""
import re,glob,os,collections
own={}
for d in ("basic","cbios/src","disk"):
    for f in glob.glob(d+"/**/*.asm",recursive=True)+glob.glob(d+"/**/*.inc",recursive=True):
        for l in open(f,errors="replace"):
            m=re.match(r"([A-Za-z_][\w.]*):(?!\s*equ)",l)
            if m: own.setdefault(m[1],[]).append(f)
def sym(p):
    o={}
    for l in open(p):
        m=re.match(r"(\w+)\s+EQU\s+0?([0-9A-Fa-f]+)H",l,re.I)
        if m: o[m[1]]=int(m[2],16)
    return o
b=open("build/zerobas-main-eu.rom","rb").read(); A={}; pref=("basic/","cbios/")
for n,a in sym("build/zerobas-main-eu.sym").items():
    fs=[f for f in own.get(n,[]) if f.startswith(pref)]
    if fs and a<len(b): A.setdefault(a,sorted(fs,key=lambda f:[f.startswith(q) for q in pref].index(True))[0])
k=sorted(A); C=collections.Counter()
for x,y in zip(k,k[1:]+[len(b)]):
    g=b[x:y]; e=sum(len(m.group()) for m in re.finditer(rb"\x00{8,}|\xff{8,}",g,re.S)); C[A[x]]+=len(g)-e
print("== build/zerobas-main-eu.rom",sum(C.values()))
print(" | ".join(f"{n:6} {f}" for f,n in C.most_common(60)))
G=[("Running a program: dispatch, GOTO/FOR/IF, program store, CLEAR","basic/(interp|main|program|clear|locate|swap|onerror|field|fat|catalias|tokskip-body|tokpay-body|repl|basicrom|usr|mschan|biosfnk).*|basic/pubent.*"),
("Typing and listing: line editor, tokeniser, LIST, keyword table, RENUM","basic/(list|tokenise|keyword|kwpack|edscreen|linestore|linerange|linerefs|renum|auto).*"),
("Expressions, variables, arrays, DEF FN","basic/(expr|vars|varfind|arrays|deffn).asm|basic/sv-.*"),
("Strings and their storage","basic/(str-engine|strvar|strmake|strjoin|strstore|strspace).asm"),
("Numbers: arithmetic, conversion, SIN..RND","basic/(float|float-arith|dacmath|math-|format|number|numtext|numwrite).*"),
("PRINT, PRINT USING, INPUT, READ","basic/(print|printusing|input|read|data).*"),
("Drawing and sprites","basic/(graphics|circle|line|linefill|lineseg|paint).asm"),
("Screen settings: SCREEN, COLOR, WIDTH, KEY, VDP, BASE","basic/(screen|screenmsx1|key|vdpio).asm"),
("DRAW's and PLAY's strings, SOUND, BEEP","basic/(play|soundstmt|mcl).*"),
("Files, tape and cartridge devices","basic/(fileitem|nisrc|files|cload|filename|fileopen|filestmt|tape|csave|extdev|grpdev).*"),
("ON ... GOSUB traps, error messages","basic/(traps|trapstmt|title|errtext).*")]
left={f for f in C if not f.startswith("cbios/")}; T=0
print()
for n,p in G:
    fs=[f for f in left if re.fullmatch(p,f)]; x=sum(C[f] for f in fs); left-=set(fs); T+=x
    print(f"{n:70} {x:6}")
x=sum(C[f] for f in left); T+=x
print(f"{'Glue and the rest':70} {x:6}")
assert T==sum(n for f,n in C.items() if not f.startswith("cbios/"))
print(f"{'Total':70} {T:6}")
print("the rest:",", ".join(f"{f} {C[f]}" for f in sorted(left)),"| C-BIOS's own part of the main ROM",sum(n for f,n in C.items() if f.startswith("cbios/")))
