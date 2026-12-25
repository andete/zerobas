#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How many bytes each part of our BASIC takes in the main ROM and in our overflow ROM, from the symbols of a build.

A label counts up to the next label, to the file that defines it; runs of 8 or more 00 or FF are left out.
CLEAN-ROOM: reads our own ROMs, symbol files and sources only.

usage: basic_sizes.py    (after make basic-reloc)
"""
import re,glob,os,collections
own={}
for d in ("basic","overflow","cbios/src","disk"):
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
# the overflow ROM's own files, and the ones of basic/ that these include (a constant of another file can look like an address)
IN_OVF={i for f in glob.glob("overflow/*.asm") for i in re.findall(r'^\s+include\s+"(basic/[^"]+)"',open(f,errors="replace").read(),re.M)}
T=collections.Counter(); W={}
for rom,s,pref in (("build/zerobas-main-eu.rom","build/zerobas-main-eu.sym",("basic/","cbios/")),("build/overflow.rom","build/overflow.sym",("overflow/","basic/"))):
    b=open(rom,"rb").read(); A={}
    for n,a in sym(s).items():
        fs=[f for f in own.get(n,[]) if f.startswith(pref) and (pref[0]!="overflow/" or f.startswith("overflow/") or f in IN_OVF)]
        # a name in two files counts for the tenant's, not for the table that jumps to it
        if fs and a<len(b): A.setdefault(a,sorted(fs,key=lambda f:([f.startswith(q) for q in pref].index(True),f=="overflow/overflow.asm"))[0])
    k=sorted(A); C=collections.Counter()
    for x,y in zip(k,k[1:]+[len(b)]):
        g=b[x:y]; e=sum(len(m.group()) for m in re.finditer(rb"\x00{8,}|\xff{8,}",g,re.S)); C[A[x]]+=len(g)-e
    W[rom]=C
    print("==",rom,sum(C.values()))
    for f,n in C.most_common(60): print(f"{n:6} {f}",end=" | ")
    print()
G=[("Running a program: dispatch, GOTO/FOR/IF, program store, CLEAR","basic/(interp|main|program|clear|locate|swap|onerror|field|fat|catalias|tokskip-body|tokpay-body|repl|basicrom|usr|mschan|biosfnk).*|overflow/(overflow|lineno|errtrap|mathwrap).asm|basic/(ovfcall|pubent.*)"),
("Typing and listing: line editor, tokeniser, LIST, keyword table, RENUM","overflow/(lineedit|edctrl|cursor|pgmedit|keystr|readline).asm|basic/(list|tokenise|keyword|kwpack|edscreen|linestore|linerange|linerefs|renum|auto).*"),
("Expressions, variables, arrays, DEF FN","basic/(expr|vars|varfind|arrays|deffn).asm|overflow/(deftype).asm|basic/sv-.*"),
("Strings and their storage","basic/(str-engine|strvar|strmake|strjoin|strstore|strspace).asm"),
("Numbers: arithmetic, conversion, SIN..RND","basic/(float|float-arith|dacmath|format|nisrc|number|numtext|numwrite).*|overflow/(fp_|math).*"),
("PRINT, PRINT USING, INPUT, READ","basic/(print|printusing|input|read|data).*|overflow/(readdata).asm"),
("Drawing and sprites","basic/(graphics|screen).asm|overflow/(grstmt|paint|grpprt).asm"),
("Screen settings: SCREEN, COLOR, WIDTH, KEY, VDP, BASE","overflow/scrstmt.asm|basic/vdpio.asm"),
("DRAW's and PLAY's strings, SOUND, BEEP","basic/(play|soundstmt).*|overflow/(mcl|beep).asm"),
("Files, tape and cartridge devices","basic/(files|cload|filename|fileopen|filestmt|save|bload|casmatch|extdev|cal-refill|grpdev).*|overflow/(fatprim|loadsave|tapeprog|casmatch|save|bload|loadwalk).asm"),
("ON ... GOSUB traps, error messages","basic/(traps|trapstmt|title|errtext).*")]
a,b=[c for c in W.values()]; left=set(f for c in W.values() for f in c if not f.startswith("cbios/")); ta=tb=0
print()
for n,p in G:
    fs=[f for f in left if re.fullmatch(p,f)]; x=sum(a[f] for f in fs); y=sum(b[f] for f in fs); left-=set(fs); ta+=x; tb+=y
    print(f"{n:70} main {x:6} overflow {y:6} total {x+y:6}")
x=sum(a[f] for f in left); y=sum(b[f] for f in left); ta+=x; tb+=y
print(f"{'Glue and the rest':70} main {x:6} overflow {y:6} total {x+y:6}")
assert (ta,tb)==tuple(sum(n for f,n in c.items() if not f.startswith("cbios/")) for c in (a,b))
print(f"{'Total':70} main {ta:6} overflow {tb:6} total {ta+tb:6}")
print("the rest:",", ".join(f"{f} {a[f]+b[f]}" for f in sorted(left)),"| C-BIOS's own part of the main ROM",sum(n for f,n in a.items() if f.startswith("cbios/")))
