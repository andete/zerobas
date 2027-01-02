#!/usr/bin/env python3
"""The input line of CALL KANJI (CTRL+SPACE) in situations: what a program reads, what the screen shows, and the colours of its row.

    python3 probes/kanji/kanjiline_probe.py --record                    on the FS-A1WSX and the FS-A1GT, which have to agree
    python3 probes/kanji/kanjiline_probe.py --check [MACHINE...]        compares other machines with the recorded answers

Our own keys and programs. A kanji is written as 〓: which one comes first is the dictionary's business. probes/kanji/kanjikeys_probe.py
walks every key; this one has what programs do while the line is open (CLS, KEY OFF, SCREEN 0, CALL ANK, an error), and per cell of
its row the colours, for the four kanji modes. CLEAN-ROOM: only the keyboard, the printer, the picture, and published cells."""
import os
import re
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
ARGS = sys.argv[1:]; sys.argv[1:] = []
import kanjikeys_probe as K  # noqa: E402
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402

OUT = os.path.join(ROOT, "evidence", "kanjiline_probe.out")
REFS = ["Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX2P_JP", "zerobas_MSXTR_JP"]
ON, E, R, BS, SP, GS, L1 = ("CTRL", "SPACE"), ("", "SPACE"), ("", "RET"), ("", "BS"), ("", "SPACE"), ("GRAPH", "SELECT"), ("", "LEFT")


def P(*lines): return "NEW\r" + "".join(x + "\r" for x in lines) + "RUN\r"


H = "10 A$=INPUT$(1):LPRINTHEX$(ASC(A$));\" \";:GOTO10"
D = "10 A$=INPUT$(1):FORI=1TO600:NEXT:LPRINTHEX$(ASC(A$));\" \";:GOTO10"
C = "LPRINT PEEK(&HF3DE);PEEK(&HF3B1);PEEK(&HF3B2);PEEK(&HF3B0);PEEK(&HF3DC);CSRLIN;\"/\""
S = "watashihagakuseidesu "


def st(first, mid): return [first + "\r", P("5 A$=INPUT$(1):" + C, "6 IFA$=\"x\"THEN" + mid + ":" + C, "10 GOTO5")]


def keys(word): return [("", c) for c in word]


# A step: text to type, a key with the ones held, "?" = the screen, a number = seconds
T = {
 "CLS": [ON,"kaki",R,("SHIFT","HOME"),"?","kaki","?"],
 "print CLS": [P("10 A$=INPUT$(1):PRINTCHR$(12);\"abc\":GOTO10"),ON,"ka","?",R,"?","ki","?"],
 "KEYOFF": [P("10 A$=INPUT$(2):KEYOFF:GOTO10"),ON,"ka",R,"?","ki","?",R,"?",ON,"?",ON,"?"],
 "KEYON": ["KEYOFF\r",P("10 A$=INPUT$(2):KEYON:GOTO10"),"?",ON,"ka",R,"?","ki","?",R,"?",ON,"?"],
 "KEYOFF line": ["KEYOFF\r","?",ON,"?","kaki",R,"?",ON,"?"],
 "KEYOFF scroll": ["KEYOFF\r"+"\r"*12,"?",ON,"?","kaki",R,"?",R,"?",ON,"?"],
 "SCREEN0": [P("10 A$=INPUT$(2):SCREEN0:GOTO10"),ON,"ka",R,3,"?","ki",3,"?"],
 "CALLKANJI": [P("10 A$=INPUT$(2):CALLKANJI0:GOTO10"),ON,"ka",R,3,"?","ki",3,"?"],
 "CALLANK": [P("10 A$=INPUT$(2):CALLANK:CALLKANJI0:GOTO10"),ON,"ka",R,3,"?","ki",3,"?"],
 "error": [P("10 A$=INPUT$(2):ERROR5"),ON,"kaki",R,"?"],
 "scroll": ["\r"*10,"?",ON,"kaki",R,"?",R,R,R,"?"],
 "MID": [P("10 A$=INPUT$(2):PRINT1:GOTO10"),ON,"kaki",E,("CTRL","STOP"),1,"?","a","?"],
 "cells keyon": st("KEYON","PRINT")+["a",ON,"\r","\r",ON,"a"],
 "cells keyoff": st("KEYOFF","PRINT")+["a",ON,"\r","\r",ON,"a"],
 "cells keyon, KEYOFF": st("KEYON","KEYOFF")+["a",ON,"xa",("","F5"),ON,"a"],
 "cells keyon, KEYOFF 2": ["KEYON\r",P("5 A$=INPUT$(1):"+C,"6 IFA$=CHR$(13)THENKEYOFF:"+C,"10 GOTO5"),"a",ON,R,ON,"a",R,"a"],
 "cells keyoff, KEYON 2": ["KEYOFF\r",P("5 A$=INPUT$(1):"+C,"6 IFA$=CHR$(13)THENKEYON:"+C,"10 GOTO5"),"a",ON,R,ON,"a",R,"a"],
 "bottom": ["KEYOFF:LOCATE0,12\r",P("5 A$=INPUT$(1):"+C,"6 LOCATE0,12:PRINT\"b\";:"+C,"10 GOTO5"),"a","?",ON,"?",R,"?",ON,"?","a","?"],
 "COLOR": ["COLOR2,4,7\r",ON,"kanji ","?",("","ESC"),"?"],
 "full line": [ON,"terebi",("","F2"),"?",("","F3"),"?",GS,"?"],
 "INPUT": [P("10 INPUT A$:PRINTLEN(A$)"),ON,"ka",R,"?",R,"?"],
 "ON KEY": [P("10 ONKEYGOSUB30:KEY(1)ON","20 A$=INPUT$(1):LPRINTHEX$(ASC(A$));:GOTO20","30 LPRINT\"key\":RETURN"),ON,("","F1"),"a",("","F1"),R,"?"],
 "SHIFT+SPACE off": [P("20 A$=INPUT$(1):LPRINTHEX$(ASC(A$));:GOTO20"),("SHIFT","SPACE"),E,("CTRL","SPACE"),("","ESC"),("CTRL","SPACE"),("SHIFT","SELECT"),("","SELECT"),("GRAPH","SELECT"),("CTRL","a")],
 "BS to empty, toggle": [ON,"a",BS,"?",ON,"?"],
 "BS to empty, CTRL+N": [ON,"a",BS,("CTRL","n"),"?"],
 "BS to empty, space": [ON,"a",BS,SP,"?"],
 "BS to empty, BS": ["xy",ON,"a",BS,BS,"?"],
 "rest, CLS": [P("10 A$=INPUT$(2):PRINTCHR$(12);:GOTO10"),ON,S,"?",R,"?",("","ESC"),"?"],
 "rest, KEYOFF": [P("10 A$=INPUT$(2):KEYOFF:GOTO10"),ON,S,R,"?",("","LEFT"),"?"],
 "rest, KEYOFF KEYON": [P("10 A$=INPUT$(2):KEYOFF:KEYON:GOTO10"),ON,S,R,"?",SP,"?"],
 "rest, KANJI2": [P("10 A$=INPUT$(2):CALLKANJI2:GOTO10"),ON,S,R,"?",SP,"?"],
 "rest, WIDTH": [P("10 A$=INPUT$(2):WIDTH30:GOTO10"),ON,S,R,"?",SP,"?"],
 "KANJI2 open": [P("10 A$=INPUT$(2):CALLKANJI2:GOTO10"),ON,"ka",R,"?","ka","?",ON,ON,"?"],
 "width 26": ["WIDTH26\r",ON,"kakikukekokakikukekokakiku","?",("","LEFT"),("","LEFT"),"?"],
 "error with text": [P("10 A$=INPUT$(2):ERROR5"),ON,S,R,"?",SP,"?"],
 "NEW": [P("10 A$=INPUT$(2):GOTO10"),ON,"kaki",R,("CTRL","STOP"),"?","ka","?"],
 "slow program": [P(D), ON] + keys("kaki") + [R] + keys("kuke") + [R, 8],
 "slow program, latin": [P(D), ON] + keys("kaki") + [R] + keys("abc") + [R, 8, ON] + keys("xyz") + [4],
 "full key buffer": [P(D), ON] + keys("kakikukekokakikukekokakikuke") + [R] + keys("abcdefghijklmnopqrstu") + [35],
 "CTRL+A and a key": [P(H), ON, ("CTRL", "a"), "1", "?", "ka", ("CTRL", "a"), "2", "?", R, "?"],
 "nn": [ON, "nn", "?", ("SHIFT", "SPACE"), "?", "a", "?", ("", "ESC"), "nn,", "?", ("", "ESC"), "nn", ("CTRL", "n"), "?"],
 "wide space": [ON, "b", ("SHIFT", "SPACE"), "1,", "?", ("", "ESC"), "ka", ("SHIFT", "SPACE"), "1,", "?", ("", "ESC"), "b", ("CTRL", "n"), "a", "?", ("", "BS"), ("", "BS"), "a", "?"],
 "commas": [ON, "1,2", "?", ("", "ESC"), "b1,", "?", ("", "ESC"), "a1,", "?"],
}
for c_ in "bfgly[":
    T["CTRL+" + c_] = [P(H), ON, "ka", ("CTRL", c_), "?", "a", "?", R, "?"]
    T["CTRL+" + c_ + ", converted"] = [P(H), ON, "ka", E, ("CTRL", c_), "?", "a", "?", R, "?"]

# More of them, in short: capitals of two or more are keys (SP = the space key, ON = CTRL+SPACE, WAIT = a second), the rest is typed. The line is open.
MORE = {
 "letters kept": """b F2 ESC a ? ESC ON ON b F2 ESC , ? ESC ON ON kab F2 ESC a ?
b F2 LEFT WAIT a ? ESC ON ON b F2 LEFT WAIT , ? ESC ON ON kab F2 LEFT WAIT a ?
b F3 ESC a ? ESC ON ON b F3 ESC , ? ESC ON ON kab F3 ESC a ?
b F3 LEFT WAIT a ? ESC ON ON b F3 LEFT WAIT , ? ESC ON ON kab F3 LEFT WAIT a ?
b SP ESC a ? ESC ON ON b SP ESC , ?
kab SP F3 ? ESC ? a ?
kaB CTRL+F5 ? SHIFT+SPACE ? UP ?""",
 "F2, F3": """B F2 ? SHIFT+SPACE ? SHIFT+SPACE ?
kaB F2 ? SHIFT+SPACE ? SHIFT+SPACE ?
B F2 ? UP ? UP ?
kaB F2 ? UP ? UP ?
B F2 ? SP ? SP ?
kaB F2 ? SP ? SP ?
B F2 ? CTRL+n ? CTRL+n ?
kaB F2 ? CTRL+n ? CTRL+n ?
B F3 ? SHIFT+SPACE ? SHIFT+SPACE ?
kaB F3 ? SHIFT+SPACE ? SHIFT+SPACE ?
B F3 ? UP ? UP ?
kaB F3 ? UP ? UP ?
B F3 ? SP ? SP ?
kaB F3 ? SP ? SP ?
B F3 ? CTRL+n ? CTRL+n ?
kaB F3 ? CTRL+n ? CTRL+n ?""",
 "letters kept, more": """b SHIFT+SPACE b SP RET ESC ? a ? ESC ON ON ka1b SP RET ESC ? , ?
kab SHIFT+SPACE b SP RET ESC ? BS ? BS ? a ?
kak LEFT b CTRL+F5 ? a ? ESC ON ON kak LEFT b SP CTRL+F5 ESC ? a ?
kabk LEFT LEFT b CTRL+F5 ? a ?
b F1 F1 a ? ESC b F1 a ? F1 , ?
kab F2 RET a ? ESC ESC ON ON kabk SP RET ? ESC ? a ?
kab SP RET ESC , ?
kab LEFT SP ? ESC ? a ?
kabk LEFT F2 ? ESC ? a ?
bk F2 ESC BS a ?
b F2 RET a ? ESC ON ON b SP a ?
b1 SP ESC , ?""",
 "phrases, space": """ka SHIFT+SPACE ka SP ? RET ?
ka SHIFT+SPACE b SP ?
b SHIFT+SPACE ka SP ?
b SHIFT+SPACE SHIFT+SPACE b SP ?
SHIFT+SPACE ka SP ?
SHIFT+SPACE SHIFT+SPACE b SP ?
ka SHIFT+SPACE SP ?
b, b SP ?
b SHIFT+SPACE ,b SP ?
ka, SHIFT+SPACE b SP ?
ka SHIFT+SPACE SHIFT+SPACE ka SP ? RET ?
1 SHIFT+SPACE 2 SP ?
ka1 SHIFT+SPACE 2ka SP ?
b SHIFT+SPACE SP ?
ka. SHIFT+SPACE ka SP ? RET ?
[b] SHIFT+SPACE [b] SP ?
SHIFT+SPACE SHIFT+SPACE SP ?
SHIFT+SPACE ,ka SP ?""",
 "phrases, signs": """b1 SP ?
b1b SP ?
1b SP ?
1,b SP ?
1,1 SP ?
1.b.1 SP ?
b., SP ?
b(b) SP ?
b/b SP ?
b-b SP ?
bA SP ?
Ab,Ab.Ab SP ?
b, SHIFT+SPACE b,ka SP ?
SHIFT+SPACE 1 SP ?
SHIFT+SPACE (b SP ?
ka!b SP ?
ka!!b SP ?
ka(b) SP ?
!b SP ?
!ka SP ?
b! F2 ESC DEL ! SP ?
1+1 SP ?
b+1 SHIFT+SPACE 1 SP ?
1!b SP ?""",
 "the rest": """kabk1 SP F2 ? RET ? RET ?
kabk1 SP F3 ? RET ?
kabk1 SP CTRL+F5 ? RET ?
kabk1 SP SHIFT+RIGHT ? RET ?
kabk1a LEFT SP F2 ? RET ?
kabk1a LEFT SP SHIFT+RIGHT RET ?
kabk1 F2 SHIFT+LEFT ? RET ?
kabk1 SP F2 F5 ?
kabk1a LEFT SP F2 F5 ?
kabk1 SP F2 UP ? RET ?
kabk1 SP F2 a ?""",
 "the rest, back": """kab1a LEFT SP F3 ? RET ?
kab1a LEFT F2 F3 RET ?
kab1a LEFT F2 SP RET ?
kab1a LEFT SP ESC F2 RET ?
kab1a LEFT F2 ESC SP F2 RET ?
kab1a LEFT F2 SP F2 F5 ?
kaa LEFT SP F2 RET ?
kaa LEFT SP F3 RET ?
kab1a LEFT F2 F2 RET ?""",
 "a kanji that went to the next row": """LEFT ? e RET ? BS ?
LEFT e RET ON ? BS ?
ON abcdefghijklmnopqrstuvwxyz12345 ON ku RET ON ? BS ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 ON kuku RET ON ? BS ? BS ? BS ?
ON abcdefghijklmnopqrstuvwxyz12345 ON ku RET ON zz LEFT LEFT ? BS ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 ON ku RET ON LEFT LEFT ? LEFT ? RIGHT ? RIGHT ?
ON abcdefghijklmnopqrstuvwxyz12345 ON ku RET ON z LEFT LEFT ? BS ? BS ?
ON abcdefghijklmnopqrstuvwxyz1234 ON kuku RET ON BS ? BS ?
ON abcdefghijklmnopqrstuvwxyz12345 ON kuka RET ON LEFT LEFT LEFT LEFT LEFT ? DEL ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 ON ku RET ON zz LEFT LEFT LEFT LEFT LEFT ? DEL ? DEL ? DEL ?
ON abcdefghijklmnopqrstuvwxyz12345abcdefghijklmnopqrstuvwxyz12345y ON ku RET ON LEFT LEFT ? DEL ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 ON kuka RET ON LEFT LEFT ? BS ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 ON ku RET ON zz LEFT LEFT LEFT LEFT ? DEL ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 ON kuka RET ON LEFT LEFT LEFT LEFT ? DEL ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 ON ku RET ON LEFT LEFT ? DEL ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 ON ku RET ON zz LEFT LEFT LEFT ? DEL ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 ON ku RET ON zz LEFT LEFT LEFT ? BS ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 ON ku RET ON LEFT ? LEFT ? LEFT ? LEFT ? RIGHT ? RIGHT ? RIGHT ? RIGHT ?
ON abcdefghijklmnopqrstuvwxyz12345 ON ku RET ON LEFT LEFT x ? y ?
ON abcdefghijklmnopqrstuvwxyz12345 ON ku RET ON z LEFT LEFT LEFT LEFT ? x ? y ?
ON abcdefghijklmnopqrstuvwxyz12345 ON ku RET ON zz LEFT LEFT LEFT LEFT CTRL+u ?
ON abcdefghijklmnopqrstuvwxyz12345 ON ku RET ON zz LEFT LEFT LEFT LEFT CTRL+e ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 く く z LEFT LEFT LEFT LEFT LEFT Y ? BS ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 く く z LEFT LEFT LEFT LEFT LEFT Y LEFT ? DEL ? DEL ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 く yく LEFT LEFT LEFT LEFT LEFT ? DEL ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 く く z LEFT LEFT LEFT LEFT LEFT Y ? LEFT LEFT ? LEFT ?
ON abcdefghijklmnopqrstuvwxyz12345 く く z LEFT LEFT LEFT LEFT LEFT YZ ? LEFT LEFT ? DEL ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 く az LEFT LEFT LEFT LEFT YZ ? LEFT LEFT ? DEL ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 く az LEFT LEFT LEFT LEFT Y ? LEFT ? DEL ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 k abc LEFT LEFT LEFT ? DEL ? x ?
ON abcdefghijklmnopqrstuvwxyz12345 く く z LEFT LEFT LEFT LEFT LEFT Y LEFT LEFT X ?""",
 "keys on an empty line": """F1 ON ?
F1 F1 ON ?
F2 ON ?
CTRL+F5 ON ?
F3 ESC ON ?
F3 RET ? ON ?
F3 LEFT ?
F4 ON ?
F3 a BS ON ?
SHIFT+F1 ON ?
a RET F3 ON ?
F3 ON ?
a ESC F3 ON ?
a ESC ON ?
a BS F3 ON ?
au LEFT ESC F3 ? ON ?
au LEFT ESC ON ?
au LEFT " ESC ? ON ? ON ?
au LEFT ESC ? SP ? ON ?
a ESC F2 ON ?
a ESC F5 ON ?""",
 "the cursor on a wide sign": """ku[ RET ON LEFT ? LEFT ? LEFT ?
[ RET ON a LEFT ? LEFT ? LEFT ?""",
}
KEYS = {"SP": SP, "ON": ON, "WAIT": 1, **{k: ("", k) for k in "RET BS ESC DEL LEFT RIGHT UP DOWN F1 F2 F3 F4 F5".split()}}
for name_, lines_ in MORE.items():
    for l_ in lines_.split("\n"):
        T[f"{name_}: {l_}"] = [ON] + [KEYS.get(x) or (tuple(x.split("+")) if re.match(r"(SHIFT|CTRL)\+.", x) else x.encode("shift_jis").decode("latin-1")) for x in l_.split(" ")]

# The colours of the line's row: the commands, then the steps
ROWS = {f"KANJI{k} WIDTH{w}": ([f"SCREEN0:WIDTH40", f"CALLKANJI{k}", f"WIDTH{w}", "KEYON"], [ON, "?", "kanji", "?", E, "?"])
        for k in range(4) for w in ((32, 26) if k in (0, 2) else (64, 80))}
ROWS["cursor in the text"] = (["SCREEN0:WIDTH40", "CALLKANJI0", "KEYON"], [ON, "kanji", L1, "?", L1, "?", E, "?"])
ROWS["COLOR 2,7,1"] = (["SCREEN0:WIDTH40", "CALLKANJI0", "KEYON", "COLOR2,7,1"], [ON, "?", "kanji", "?", L1, "?", E, "?"])
ROWS["KANJI1 cursor"] = (["SCREEN0:WIDTH40", "CALLKANJI1", "KEYON"], [ON, "kanji", L1, "?", E, "?"])


# The bytes of a kanji go into the key buffer in the middle of a picture, never while the interrupt scans the keys: that would take it for keys
SAFE = r"""
rename __key kl_key
proc __key {s {t 0}} { set l [machine_info VDP_line_in_frame]; if {[regexp {[^\x01-\x7f]} $s] && ($l < 30 || $l > 180)} { after time 0.0005 [list __key $s $t] } else { kl_key $s $t } }
"""


def script(tests):
    c = []
    for l in K.LEARN: c += [(.8, K.typed((l + "\r")[i:i + 30])) for i in range(0, len(l) + 1, 30)]
    for i in range(len(K.SETS)): c += [(5, "set ::kk_x 0"), (.5, f"kk_snap g{i} {{}}"), (.5, K.typed("x"))]
    c += [(1.5, K.typed(x + "\r")) for x in ("CALLANK:KEYON", "NEW", "SCREEN0:WIDTH40", "CALLKANJI0")]
    T = []
    for n, (name, steps) in enumerate(tests):
        t = 0; s = []; k = 0
        for x in steps:
            if x == "?": s.append(f"after time {t:.2f} {{kk_snap {n}x{k} {{}}}}"); k += 1; t += .3
            elif isinstance(x, (int, float)): t += x
            elif isinstance(x, tuple): s.append(f"after time {t:.2f} {{{K.press(*x)}}}"); t += .7
            else:
                for i in range(0, len(x), 30): s.append(f"after time {t:.2f} {{{K.typed(x[i:i+30])}}}"); t += .12 * len(x[i:i+30]) + .5
        s.append(f"after time {t:.2f} {{puts $::f \"P{n} [kk_pr]\"; kk_next {n + 1}}}")
        T.append("; ".join(s))
    return "\nset ::kk_c {" + "\n".join("{%s {%s}}" % x for x in c) + "}\nset ::kk_t {" + "\n".join("{" + x + "}" for x in T) + "}\n"
def run(job):
    m, tests = job; td = tempfile.mkdtemp(prefix="zb_kanjiline_"); out, sc, pr = (os.path.join(td, x) for x in ("o", "s.tcl", "p"))
    tcl = K.TCL % dict(out=out, v=os.path.join(td, "v"), state=os.path.join(td, "state"))
    tcl = tcl.replace('proc kk_test {k} { uplevel #0 [lindex $::kk_t $k]; after time 1.1 "kk_snap $k {kk_next [expr {$k + 1}]}" }', 'proc kk_test {k} { set ::printerlogfilename $::kk_pf$k; plug printerport logger; set ::kk_n $k; uplevel #0 [lindex $::kk_t $k] }')
    tcl += f'\nset ::kk_pf {{{pr}}}\n' + 'proc kk_pr {} { unplug printerport; if {![file exists $::kk_pf$::kk_n]} {return ""}; set p [open $::kk_pf$::kk_n rb]; set d [read $p]; close $p; binary scan $d H* h; return $h }\n'
    open(sc, "w").write(omsx_repl.key_proc() + SAFE + script(tests) + tcl)
    text = omsx_repl.run_to_end([omsx_preflight.find_omsx(), "-machine", m, "-command", "set renderer none", "-script", sc], out, 100)
    shapes = {}; r = [[] for _ in tests]
    for l in text.split("\n"):
        if l.startswith("P"): n, *h = l[1:].split(); r[int(n)].append("printed " + repr(bytes.fromhex(h[0]).decode("shift_jis", "replace"))) if h else None; continue
        if not l.startswith("R"): continue
        k, *a = l[1:].split(); regs, csr, pal = (bytes.fromhex(x) for x in a); v = open(os.path.join(td, "v" + k), "rb").read()
        if k[0] == "g":
            lead, a, b = K.SETS[int(k[1:])]; grid = [c for line in K.cells(regs, v) for c in line]; n = 2 if lead else 1
            for i, code in enumerate(x for x in range(a, b + 1) if x != 127):
                ch = bytes([lead, code] if lead else [code]).decode("shift_jis", "replace"); s = K.ink(*grid[i * n:i * n + n])
                if "\ufffd" not in ch and any(len(set(h)) > 1 for h in s): shapes.setdefault(s, ch)
        else:
            try: r[int(k.split("x")[0])].append(f"{csr[1]},{csr[0]} {K.read(regs, v, pal, shapes)}".replace("///////////", "/~/"))
            except AssertionError as e: r[int(k.split("x")[0])].append(f"(picture: {e})")
    return m, r


def job(j):
    m, cmds, steps = j; td=tempfile.mkdtemp(prefix="zb_kanjiline_"); out,sc=os.path.join(td,"o"),os.path.join(td,"s.tcl")
    t=14; s=[f'after time {t} {{__key "\\r"}}']; t=17
    for c in cmds:
        c+="\r"
        for i in range(0,len(c),30): s.append(f"after time {t:.1f} {{{K.typed(c[i:i+30])}}}"); t+=.12*len(c[i:i+30])+.6
        t+=1.2
    n=0
    for x in steps:
        if x=="?": s.append(f'after time {t:.1f} {{kw_snap {n}}}'); n+=1; t+=.2
        elif isinstance(x,tuple): s.append(f"after time {t:.1f} {{{K.press(*x)}}}"); t+=1
        else: s.append(f"after time {t:.1f} {{{K.typed(x)}}}"); t+=.12*len(x)+1
    s.append(f'after time {t:.1f} {{puts $::f "@@END"; close $::f; exit}}')
    tcl="set save_settings_on_exit false\nset throttle off\nset ::f [open {%s} w]\n"%out+'''proc kw_hex {d a n} { binary scan [debug read_block $d $a $n] H* h; return $h }
proc kw_snap {n} { puts $::f "S$n [kw_hex {VDP regs} 0 [debug size {VDP regs}]] [kw_hex VRAM 0 131072]"; flush $::f }
'''
    open(sc,"w").write(omsx_repl.key_proc()+tcl+"\n".join(s)+"\n")
    text=omsx_repl.run_to_end([omsx_preflight.find_omsx(),"-machine",m,"-command","set renderer none","-script",sc],out,100)
    r=[]
    for l in text.split("\n"):
        if not l.startswith("S"): continue
        a=l[1:].split(); regs=bytes.fromhex(a[1]); v=bytes.fromhex(a[2]); r.append(show(regs,v))
    return r


def show(regs,v):
    mode=(regs[0]&0x0E)>>1; lace=regs[9]>>3&1; page=regs[2]>>5&3; w=512 if mode in(4,5) else 256
    if mode not in (3,4,5): return f"mode {mode}"
    line=256 if mode==5 else 128; h=(212 if regs[9]&128 else 192)
    def dot(y):
        pg=page&~1|(y&1) if lace and regs[9]&4 else page
        yy=((y>>1 if lace and regs[9]&4 else y)+regs[23])&255
        b=v[pg*(65536 if mode==5 else 32768)+yy*line:][:line]
        if mode==4: return [q>>s&3 for q in b for s in(6,4,2,0)]
        return [z for q in b for z in(q>>4,q&15)]
    H=h*2 if lace and regs[9]&4 else h
    px=[dot(y) for y in range(H)]
    # the lines whose background is not the screen's
    ground=max(range(16),key=lambda c:sum(r.count(c) for r in px)); o=[]
    rows=[y for y in range(H//2,H) if any(c!=ground for c in px[y])]
    if not rows: return f"mode {mode} lace {lace} ground {ground}: nothing below"
    blocks=[]; 
    for y in rows:
        if blocks and blocks[-1][1]==y-1: blocks[-1][1]=y
        else: blocks.append([y,y])
    for a,b in blocks[-2:]:
        cell=[]; 
        for c in range(0,w,8):
            q=[px[y][x] for y in range(a,b+1) for x in range(c,c+8)]; s=set(q); cell.append("." if s=={ground} else "%X"%next(iter(s)) if len(s)==1 else "".join("%X"%z for z in sorted(s)))
        o.append(f"lines {a}-{b}: "+" ".join(cell))
    return f"mode {mode} lace {lace} ground {ground} "+" | ".join(o)


def answers(machines):
    """{machine: {test: [answers]}}; a machine starts once for four situations"""
    names = list(T); parts = [names[i::11] for i in range(11)]
    with ProcessPoolExecutor(8) as ex:
        texts = {(m, i): ex.submit(run, (m, [(n, T[n]) for n in p])) for m in machines for i, p in enumerate(parts)}
        rows = {(m, n): ex.submit(job, (m, *ROWS[n])) for m in machines for n in ROWS}
        res = {m: {} for m in machines}
        for (m, i), f in texts.items(): res[m].update(zip(parts[i], f.result()[1]))
        for (m, n), f in rows.items(): res[m]["row " + n] = f.result()
    for m in machines:
        for n in T:
            want = T[n].count("?")
            got = sum(not x.startswith("printed") for x in res[m][n])
            if got != want or not res[m][n]: raise SystemExit(f"{m}: {n}: {got} of {want} pictures")
        for n in ROWS:
            if len(res[m]["row " + n]) != ROWS[n][1].count("?"): raise SystemExit(f"{m}: row {n}: {len(res[m]['row ' + n])} pictures")
    return res


def text(res): return "".join(f"== {n}\n" + "".join(f"  {x}\n" for x in a) for n, a in res.items())


if __name__ == "__main__":
    names = [a for a in ARGS if not a.startswith("-")]
    if "--record" in ARGS:
        res = answers(REFS); bad = [n for n in res[REFS[0]] if res[REFS[0]][n] != res[REFS[1]][n]]
        for n in bad: print("the originals differ:", n, *res[REFS[0]][n], "-----", *res[REFS[1]][n], sep="\n   ")
        if bad: sys.exit(1)
        with open(OUT, "w", encoding="utf-8") as f: f.write("# command: python3 probes/kanji/kanjiline_probe.py --record\n# " + " ".join(REFS) + ": the same answers\n" + text(res[REFS[0]]))
        print(len(res[REFS[0]]), "situations recorded")
    else:
        want = {}
        for b in open(OUT, encoding="utf-8").read().split("\n== ")[1:]: n, *a = b.strip("\n").split("\n"); want[n] = [x[2:] for x in a]
        machines = names or OURS; res = answers(machines); bad = 0
        for m in machines:
            d = [n for n in res[m] if res[m][n] != want.get(n)]; bad += len(d)
            print(f"{m}: {len(res[m]) - len(d)} of {len(res[m])} situations as recorded")
            for n in d: print("  " + n, *(f"     {x}\n       recorded: {y}" for x, y in zip(res[m][n], want.get(n, [""] * 9)) if x != y), sep="\n")
        sys.exit(1 if bad else 0)
