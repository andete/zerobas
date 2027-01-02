#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""kanjistr_probe.py -- the string statements of the kanji ROM (AKCNV, KACNV, JIS, SJIS, KEXT, KINSTR, KLEN, KMID, KNJ, KTYPE): their results and errors.

    python3 probes/kanji/kanjistr_probe.py MACHINE...            # the answers of each machine; those of the second and later ones only where they differ from the first
    python3 probes/kanji/kanjistr_probe.py --check MACHINE...    # against the first machine of the recorded answers, evidence/kanjistr_probe.out

Two kinds of cases. SWEEPS put every byte from FROM to TO in one place of a string. LISTS are single statements. A small program does them and keeps the results in RAM
from $A000 on, which the probe reads at its end: a string's bytes in hexadecimal, a number as text, E and the number of an error.
The sweeps of the second bytes behind $82 and $83 stop at the last character: past its table of characters the reference answers with other bytes of its ROM.
OWN holds the answers in which zerobas differs on purpose.
CLEAN-ROOM: typed programs go in; read back are the bytes our own program stored.
"""
import concurrent.futures, os, re, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
OUT = os.path.join(ROOT, "evidence", "kanjistr_probe.out")

# name: (statement, FROM, TO); I is the byte, the result is in A for KLEN, KTYPE and KINSTR and in A$ for the others
SWEEPS = {
    "wide": ('AKCNV(A$,CHR$(I))', 0, 255), "wide, two marks": ('AKCNV(A$,CHR$(I)+CHR$(222)+CHR$(223))', 160, 224), "wide, the other mark": ('AKCNV(A$,CHR$(I)+CHR$(223))', 160, 224),
    "wide, between": ('AKCNV(A$,"A"+CHR$(129)+CHR$(I)+"B")', 0, 255), "narrow": ('KACNV(A$,CHR$(I))', 0, 255),
    **{f"narrow {h:02X}": (f'KACNV(A$,CHR$({h})+CHR$(I))', a, b) for h, a, b in ((0x81, 0, 255), (0x82, 0x4F, 0xF1), (0x83, 0x40, 0x96), (0x84, 0, 255), (0x88, 0, 255), (0xE0, 0, 255), (0xFC, 0, 255))},
    "jis": ('JIS(A$,CHR$(I))', 0, 255), "sjis": ('SJIS(A$,CHR$(I))', 0, 255),
    **{f"jis {h:02X}": (f'JIS(A$,CHR$({h})+CHR$(I))', 0, 255) for h in (0x81, 0x98, 0xE0, 0xFC)},
    **{f"jis of {t:02X}": (f'JIS(A$,CHR$(I)+CHR$({t}))', 0x81, 0xFC) for t in (0x40, 0x7F, 0x80, 0x9E, 0x9F, 0xFD)}, "sjis of 9F": ('SJIS(A$,CHR$(I)+CHR$(159))', 0x81, 0xFC),
    **{f"knj ??{t:02X}": (f'KNJ(A$,RIGHT$("0"+HEX$(I),2)+"{t:02X}")', 0, 255) for t in (0x21, 0x5F, 0x60, 0x7E, 0x9F)},
    **{f"knj {t:02X}??": (f'KNJ(A$,"{t:02X}"+RIGHT$("0"+HEX$(I),2))', 0, 255) for t in (0x21, 0x30, 0x4F, 0x74, 0x88)},
    "length": ('KLEN(A,CHR$(I)+"AB")', 0, 255), "length, second": ('KLEN(A,CHR$(129)+CHR$(I))', 0, 255), "type": ('KTYPE(A,CHR$(I)+"AB",1)', 0, 255),
    "part": ('KINSTR(A,CHR$(I)+"ABA","A")', 0, 255)}
M = '"A"+CHR$(136)+CHR$(159)+"B"+CHR$(136)+CHR$(160)+"C"'
# M$ and N$ hold M, N$ with $B1 and half a character behind it; K$ is the second kanji
LISTS = {
    "kmid": [f'KMID(A$,M$,{a})' for a in "1 2 3 4 5 6 7 0 -1 256 255 1,0 1,1 1,2 2,1 2,2 2,3 3,1 3,99 1,255 1,256 1,-1 1.6 6,1 40000".split()]
    + ['KMID(A$,CHR$(136),1)', 'KMID(A$,"A"+CHR$(136),2,1)', 'KMID(A$,"AB")', 'KMID(A$,"AB",1,1,1)', 'KMID(A$,"AB",1,)', 'KMID(A$,"AB","A")', 'KMID(A$,"AB",0,"A")', 'KMID(A,"A")'],
    "kext": ['KEXT(A$,N$,0)', 'KEXT(A$,N$,1)', 'KEXT(A$,N$,2)', 'KEXT(A$,N$,-1)', 'KEXT(A$,N$,256)', 'KEXT(A$,N$)', 'KEXT(A$,"",1)', 'KEXT(A$,"A",1.5)', 'KEXT(A$,"A",.4)', 'KEXT(A$,"A",40000)', 'KEXT(A$,"A",2,1)', 'KEXT(A,"A")'],
    "klen": ['KLEN(A,N$)', 'KLEN(A,N$,0)', 'KLEN(A,N$,1)', 'KLEN(A,N$,2)', 'KLEN(A,N$,3)', 'KLEN(A,"")', 'KLEN(A,N$,256)', 'KLEN(A,N$,-1)', 'KLEN(A,"AB",)', 'KLEN(A,"AB",0,0)', 'KLEN(A,5)', 'KLEN(5,"A")', 'KLEN (A,"AB")',
             'K LEN(A,"AB")', 'KLEN(A$,"AB",3)', 'KLEN(A$)', 'KLEN()', 'KLEN[A,"AB"]', 'KLEN(A;"AB")', 'KLEN(A,"AB"', 'KLEN(A,"AB",0,0):F=0', 'KLEN(A%,"AB"):A=A%', 'KLEN(X(3),"AB"):A=X(3)', 'KLEN(Z#,STRING$(255,"A")):A=Z#',
             'KLEN(Z!,STRING$(100,"A")):A=Z!', 'KLEN(Z!,STRING$(9,"A")):A=Z!'],
    "ktype": [f'KTYPE(A,N$,{x})' for x in "1 2 3 4 5 6 7 8 0 -1 256 1.6".split()] + ['KTYPE(A,"",1)', 'KTYPE(A,N$)', 'KTYPE(A,5,1)', 'KTYPE(A,5)', 'KTYPE(A,"AB",0,9)', 'KTYPE(A$,"A",0)', 'KTYPE(Q%(3),CHR$(129),1):A=Q%(3)'],
    "kinstr": [f'KINSTR(A,{a})' for a in ('M$,"A"', 'M$,"B"', 'M$,"C"', 'M$,K$', '2,M$,"A"', '3,M$,"B"', '4,M$,"B"', 'M$,""', '5,M$,""', '6,M$,""', '0,M$,"B"', '256,M$,"B"', '40000,M$,"B"', '-1,M$,"B"', '9,M$,"B"', '"",""', '"","A"',
               'M$,CHR$(159)', 'M$,CHR$(136)', 'M$,CHR$(159)+"B"', 'M$', '1,M$', 'M$,"B",1', '1.6,M$,"B"', '5', '"A",5', '0,"A"', '"AAB","AB"', 'CHR$(136)+"A","A"', '"A","AB"', 'M$+"DZ","CD"', 'M$+"DZ","C"+"D"')] + ['KINSTR(A$,5)', 'KINSTR(A)'],
    "knj": [f'KNJ(A$,{x})' for x in ('"41"', '"0041"', '"889f"', '"3021ZZ"', '"302"', '""', '"30 21"', '" 3021"', '"GG21"', '"30GG"', '3021', '"FFFF"', '"3021",1')] + ['KNJ(A$,"3021":F=0', 'KNJ(A,"30")'],
    "others": ['JIS(A$,"")', 'SJIS(A$,"")', 'JIS(A$,"BA")', 'SJIS(A$,M$)', 'SJIS(A$,MID$(M$,2))', 'JIS(A$)', 'JIS(A$,"",1)', 'AKCNV(A$,"")', 'KACNV(A$,"")', 'AKCNV(A$,STRING$(127,"A")):A$=STR$(LEN(A$))+RIGHT$(A$,3)', 'AKCNV(A$,STRING$(128,"A"))',
               'KMID(A$,A$,1)', 'AKCNV(Q$(5),"A"):A$=Q$(5)', 'AKCNV(A$,A$+K$+A$)', 'AKCNV ( A$ , "A" )', 'AKCNV(A$,"A",0):F=0', 'AKCNV A$,"A"', 'AKCNV("A","A")', 'KACNV(A)', 'KACNV(A,"A")', 'AKCNV(A$,1)',
               'KACNV(A$,CHR$(130)+CHR$(96)+CHR$(131)+CHR$(75)+"Z"+K$+CHR$(130))', 'KACNV(A$,STRING$(250,CHR$(131))):A$=STR$(LEN(A$))']}
# Ours by choice: the references let go of the first of two computed strings before they make the second, which then lies over its end: "...CDZ" is "...CCD" when they look
OWN = {'KINSTR(A,M$+"DZ","C"+"D")': "5"}
# many strings in little room, so that they move while a statement works on them
ROOM = ["10 GOTO100", "100 CLEAR 170,&H9FF0:DEFINTI-P:P=&HA000:DIMR$(4)", "110 FORI=1TO40:B$=CHR$(65+IMOD26)+STRING$(5,48+IMOD10):CALLAKCNV(R$(IMOD5),B$+\"x\"):CALLKACNV(C$,R$(IMOD5)+\"y\")",
        "120 CALLKINSTR(A,C$+\"z\",\"xy\"):A$=C$+STR$(A):GOSUB81:NEXT:GOTO9000"]
HEAD = ["10 CLEAR 900,&H9FF0:DEFINT I-P:P=&HA000:ONERRORGOTO90:GOTO94", "80 A$=MID$(STR$(A),1)", "81 IFFTHENPOKEP,254:POKEP+1,F:P=P+2:F=0:RETURN",
        "82 L=LEN(A$):POKEP,L:IFLTHENFORO=1TOL:POKEP+O,ASC(MID$(A$,O)):NEXT", "83 P=P+L+1:RETURN", "90 F=ERR:RESUMENEXT", "94 A$=\"\":A=0:F=0"]
TAIL = ["9000 POKE&H9FFD,PAND255:POKE&H9FFE,((P-(PAND255))/256)AND255:POKE&H9FFF,&H5A:END", "RUN"]
TCL = r"""
set save_settings_on_exit false
set throttle off
set ::f [open {%s} w]; set ::i 0; set ::w 0
proc empty {} { expr {[debug read memory 0xF3F8] == [debug read memory 0xF3FA] && [debug read memory 0xF3F9] == [debug read memory 0xF3FB]} }
proc go {k} { set c [lindex $::c $::i]
  if {$k >= [llength $c]} { set ::w 0; after time 1 done; return }
  if {![empty]} { after time 0.1 "go $k"; return }
  set s {}; foreach b [lindex $c $k] { append s [format %%c $b] }; __key $s; after time 0.35 "go [expr {$k + 1}]" }
proc done {} { incr ::w; if {[debug read memory 0x9FFF] != 0x5A && $::w < 120} { after time 1 done; return }
  set r {}; set n [expr {[debug read memory 0x9FFD] + 256 * [debug read memory 0x9FFE]}]
  for {set j 0xA000} {$j < $n} {incr j} { append r [format %%02X [debug read memory $j]] }; puts $::f "R$r"
  incr ::i; if {$::i >= [llength $::c]} { puts $::f "@@END"; close $::f; exit }; reload %s {after time 0.2 {go 0}} }
after time 13 {__key "\r"}
after time 17 {__key "SCREEN0:KEYOFF:CLEAR900,&H9FF0:POKE&H9FFF,0\r"}
after time 19 {savestate %s; go 0}
"""


def number(s):
    return s.replace(" ", "").startswith(("KLEN", "KTYPE", "KINSTR"))


def programs():
    """[(name, labels of its answers, lines)]"""
    r = []
    for name, (s, a, b) in SWEEPS.items():
        r.append((name, [f"{i:02X}" for i in range(a, b + 1)], HEAD + [f"100 FORI={a}TO{b}", f'110 A$="?":A=-9:CALL{s}', f"120 GOSUB{80 if number(s) else 81}:NEXT:GOTO9000"] + TAIL))
    for name, ss in LISTS.items():
        lines = [f"95 M$={M}", "96 K$=CHR$(136)+CHR$(160):N$=M$+CHR$(177)+CHR$(136)"]
        for i, s in enumerate(ss):
            lines += [f'{100 + 2 * i} A$="?":A=-9:CALL{s}', f"{101 + 2 * i} GOSUB{80 if number(s) else 81}"]
        r.append((name, ss, HEAD + lines + ["8999 GOTO9000"] + TAIL))
    r.append(("room", [str(i) for i in range(1, 41)], [x for x in HEAD if x[:2] in ("81", "82", "83")] + ROOM + TAIL))
    return r


def part(job):
    machine, progs = job
    td = tempfile.mkdtemp(prefix="kanjistr_")
    st, out, script = os.path.basename(td), os.path.join(td, "o"), os.path.join(td, "s.tcl")
    with open(script, "w") as f:
        f.write(omsx_repl.key_proc() + "\nset ::c {}\n")
        for _, _, lines in progs:
            keys = [b[i:i + 30] for b in ((x + "\r").encode() for x in lines) for i in range(0, len(b), 30)]
            f.write("lappend ::c {" + " ".join("{" + " ".join(map(str, k)) + "}" for k in keys) + "}\n")
        f.write(TCL % (out, st, st))
    text = omsx_repl.run_to_end([omsx_preflight.find_omsx(), "-machine", machine, "-command", "set renderer none", "-script", script], out, 300)
    got = []
    for (name, labels, _), row in zip(progs, [x for x in text.split("\n") if x.startswith("R")]):
        b, r, i = bytes.fromhex(row[1:]), [], 0
        while i < len(b) and len(r) < len(labels):
            if b[i] == 254:
                r.append(f"E{b[i + 1]}"); i += 2
            else:
                t = b[i + 1:i + 1 + b[i]]; i += 1 + b[i]
                r.append(t.decode().strip() if labels and name not in SWEEPS and number(labels[len(r)]) or name in SWEEPS and number(SWEEPS[name][0]) else t.hex() or "-")
        got.append((name, r + ["nothing"] * (len(labels) - len(r))))
    return got


def answers(machines):
    progs, n = programs(), 3
    jobs = [(m, progs[i::n]) for m in machines for i in range(n)]
    with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("KANJISTR_JOBS", "6"))) as ex:
        res = list(ex.map(part, jobs))
    return {m: {k: v for (mm, _), g in zip(jobs, res) if mm == m for k, v in g} for m in machines}


def recorded():
    d, name, out = {}, None, {}
    for line in open(OUT):
        if line.startswith("## "):
            name = line[3:].rstrip("\n"); d[name] = []
        elif line.startswith("== "):
            break
        elif name and line.strip():
            d[name].append(line.rstrip("\n"))
    for name, labels, _ in programs():
        out[name] = [x.split(" => ")[1] for x in d[name]] if name in LISTS else " ".join(d[name]).split()
    return out


def main():
    check = sys.argv[1:2] == ["--check"]
    machines = [a for a in sys.argv[1:] if a != "--check"]
    got = answers(machines)
    progs = programs()
    if check:
        want, bad = recorded(), 0
        for m in machines:
            n = 0
            for name, labels, _ in progs:
                w = want[name]
                assert len(w) == len(labels), name
                for lab, a, b in zip(labels, w, got[m][name]):
                    a = OWN.get(lab, a)
                    if a != b:
                        n += 1
                        if n <= 20:
                            print(f"{m}: {name}: {lab}: {b}, the reference {a}")
            print(f"{m}: {sum(len(p[1]) for p in progs)} answers, {n} different from the reference, {len(OWN)} by choice"); bad += n
        print("FAIL" if bad else "PASS"); sys.exit(bool(bad))
    print("# command: python3 probes/kanji/kanjistr_probe.py " + " ".join(machines))
    print(f"# the answers of {machines[0]}; behind them, under ==, those of the others that differ")
    first = got[machines[0]]
    assert all("nothing" not in r for r in first.values()), "a program did not end"
    for name, labels, _ in progs:
        print("## " + name)
        if name in LISTS:
            print("\n".join(f"{a} => {b}" for a, b in zip(labels, first[name])))
        else:
            print("\n".join(" ".join(first[name][i:i + 32]) for i in range(0, len(labels), 32)))
    for m in machines[1:]:
        for name, labels, _ in progs:
            x = [f"{lab}: {b}" for lab, a, b in zip(labels, first[name], got[m][name]) if a != b]
            print(f"== {m}: {name}: " + (f"{len(x)} different: " + ", ".join(x[:6]) + (" ..." if len(x) > 6 else "") if x else "the same"))


if __name__ == "__main__":
    main()
