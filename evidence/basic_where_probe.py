#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Where each BASIC statement and function runs: in the main ROM, the sub-ROM, or another ROM. And how long it takes.

CLEAN-ROOM: black box. Lines are typed at the prompt. OUT 46,1 and OUT 46,0 around the statement mark its start and end.
Read are the slots selected in pages 0 and 1 after each write to the slot registers ($A8, $FFFF), whether a published
sub-ROM entry is reached, and the clock. Each run has its own copy of the machine's saved clock memory. No ROM byte is read and no instruction of a ROM is followed.

usage: basic_where_probe.py [--only TEXT] [MACHINE ...]
       basic_where_probe.py --turbor [MACHINE ...]      the turbo R's own CALL statements instead (basic_where_turbor.out)
"""
import concurrent.futures as cf, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib", "probes")]
import probe_tmp, omsx_preflight  # noqa: E401,F401
REFS = ["Philips_VG_8020", "Philips_NMS_8250", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
TR = "--turbor" in sys.argv
PARTS = 4       # each machine's list in this many runs, side by side
SUBS = sorted({int(a, 16) for a in re.findall(r"^\| \$([0-9A-F]{4}) \| [^|]+ \| sub \|", open(ROOT + "/docs/msx2/index.md").read(), re.M)})
PROG = ["10 RETURN", "20 DATA 5,A", "30 REM"]
ANY = """A=1|A$="AB"|A=B+C|A=B*C|A=B/C|A=B^C|A=SIN(B)|A=ATN(B)|A=LOG(C)|A=EXP(B)|A=SQR(C)|A=RND(1)|A=INT(B)|A%=B|A=VAL(B$)|A=ABS(B)
A$=B$+B$|A$=MID$(B$,2,1)|A$=LEFT$(B$,1)|A$=STR$(B)|A$=HEX$(9)|A$=CHR$(65)|A$=STRING$(9,65)|A$=SPACE$(9)|A=INSTR(B$,"C")|A=LEN(B$)|A=ASC(B$)
MID$(A$,1,1)="Z"|SWAP B,C|DIM Q(9)|ERASE Q|A=FRE(0)|A=FRE("")|FORI=1TO9:NEXT|GOSUB10|IF B THEN A=2|READ A|RESTORE|DEFINTZ|CLEAR
PRINT B;|PRINT B$;|PRINT USING "##.#";B;|LOCATE 1,1|WIDTH 37|CLS|KEY OFF|KEY ON|KEY 1,"A"|COLOR 15,4,7|SCREEN 0|SCREEN 1|SCREEN ,2|BEEP|SOUND 7,184|PLAY "L64C"
A$=INKEY$|A=STICK(0)|A=STRIG(0)|A=PDL(1)|A=PAD(0)|A=PEEK(0)|POKE 53248,1|A=INP(168)|OUT 47,0|A=TIME|TIME=0|INTERVAL OFF|ON INTERVAL=9 GOSUB 10|ON KEY GOSUB 10
A=VDP(1)|VDP(7)=244|A=BASE(2)|BASE(2)=2048|VPOKE 0,1|A=VPEEK(0)|A=POS(0)|A=CSRLIN|A=VARPTR(B)|A=USR(0)|MOTOR OFF
LIST|LIST 10|RENUM|DELETE 30|CLOSE|MAXFILES=1""".replace("\n", "|").split("|")
MSX2 = """A=VDP(9)|VDP(24)=0|A=BASE(20)|COLOR=NEW|COLOR=(1,2,3,4)|COLOR=RESTORE|SET BEEP 1,4|SET ADJUST(0,0)|SET PROMPT "Ok"|SET SCREEN|GET DATE A$|GET TIME A$
SET DATE "24/12/24"|SET TITLE "A"|CALL MEMINI|CALL MFILES|WIDTH 80""".replace("\n", "|").split("|")
DRAWN = """PSET(9,9)|PSET(9,9),2|PRESET(9,9)|A=POINT(9,9)|LINE(0,0)-(99,50)|LINE(0,0)-(99,50),2,B|LINE(0,0)-(99,50),2,BF|CIRCLE(90,90),20|PAINT(5,5),1,1
DRAW "R9D9"|PUT SPRITE 0,(9,9),1,0|SPRITE$(1)="A"|A$=SPRITE$(1)|CLS|VPOKE 0,1|A=VPEEK(0)|SCREEN {m}""".replace("\n", "|").split("|")
BITMAP = """COPY(0,0)-(9,9) TO (20,20)|COPY(0,0)-(9,9) TO D%|COPY D% TO (20,20)|SET PAGE 0,1|COLOR SPRITE(0)=4|COLOR SPRITE$(0)="A"|LINE(0,0)-(99,50),2,BF,XOR""".replace("\n", "|").split("|")
V2P = ["SET SCROLL 8,8", "SCREEN 12", "SCREEN 10"]
TURBOR = ["CALL PAUSE(1)", "CALL PCMREC(@&HD000,&HD100,0)", "CALL PCMPLY(@&HD000,&HD100,0)", "CALL MEMINI", "CALL FOO", "BEEP"]
SETUP = 'B=1.5:C=2.5:B$="BC":A$="AB":'


def tests():
    if TR: return [("-", s, SETUP) for s in TURBOR]
    t = [("-", s, SETUP) for s in ANY + MSX2]
    for m in (2, 3, 5, 8):
        pre = f"DIM D%(99):SCREEN {m}:" if m > 4 else f"SCREEN {m}:"
        t += [(str(m), s.format(m=m), pre) for s in DRAWN + (BITMAP if m > 4 else [])]
    return t + [("-", s, SETUP) for s in V2P]


def run(machine, only=None, part=0):
    T = [x for x in tests() if not only or only in x[1]]
    if "VG_8020" in machine or "MSX1" in machine: T = [x for x in T if x[0] in "-23" and x[1] not in MSX2 + V2P]
    T = T[part::PARTS]; lines = []
    for m, s, pre in T:
        q = "ERASE Q:" if s == "ERASE Q" else ""
        extra = {"ERASE Q": "DIM Q(9):", "COPY D% TO (20,20)": "COPY(0,0)-(9,9) TO D%:", "PAINT(5,5),1,1": "LINE(0,0)-(30,30),1,B:"}.get(s, "")
        head = "CLEAR 200:SCREEN 0:RESTORE:" + pre + extra
        lines.append((head + "OUT 46,1:" + s + ":OUT 46,0").encode().hex())
    td = tempfile.mkdtemp(); out = os.path.join(td, "o")
    subs = " ".join(map(str, SUBS))
    prog = ("\r" + "\r".join(["NEW"] + PROG) + "\r").encode().hex()
    tcl = f'''set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; after realtime 500 exit
set L {{{" ".join(lines)}}}; set o [open {{{out}}} w]; set i -1; set on 0; set buf {{}}; array set W {{}}; set hits {{}}; set cur ""
proc pg {{n}} {{ set s [get_selected_slot $n]; set a [lindex $s 0]; set b [lindex $s 1]; if {{$b eq "X"}} {{return $a}}; return $a-$b }}
proc num {{s}} {{ lassign [split $s -] a b; if {{$b eq ""}} {{return $a}}; expr {{128|($b<<2)|$a}} }}
proc acc {{}} {{ set t [machine_info time]; if {{$::cur ne ""}} {{ if {{![info exists ::W($::cur)]}} {{set ::W($::cur) 0}}; set ::W($::cur) [expr {{$::W($::cur)+$t-$::t1}}] }}; set ::t1 $t; set ::cur "[pg 0]/[pg 1]" }}
proc ev {{}} {{ if {{$::on}} {{after time 0.0000005 {{if {{$::on}} acc}}}} }}
proc hit {{}} {{ if {{[peek 0xFAF8] && [num [pg 0]]==[peek 0xFAF8]}} {{ set h [format %03X [reg pc]]; if {{[lsearch $::hits $h]<0 && [llength $::hits]<8}} {{lappend ::hits $h}} }} }}
proc feed {{}} {{
  if {{[llength $::buf] && [peek16 0xF3F8]==[peek16 0xF3FA]}} {{
    set p [peek16 0xF3F8]
    foreach c [lrange $::buf 0 29] {{ poke $p $c; incr p; if {{$p>=0xFC18}} {{set p 0xFBF0}} }}
    set ::buf [lrange $::buf 30 end]; poke 0xF3F8 [expr {{$p&255}}]; poke 0xF3F9 [expr {{$p>>8}}]
  }}
  after time 0.03 feed
}}
proc put {{hex}} {{ foreach {{a b}} [split $hex {{}}] {{ lappend ::buf [expr 0x$a$b] }} }}
proc next {{}} {{
  incr ::i; if {{$::i>=[llength $::L]}} {{ close $::o; exit }}
  poke 0xF414 0; put "[lindex $::L $::i]0D"; after time 9 [list late $::i]
}}
proc mark {{}} {{
  if {{$::wp_last_value==1}} {{ array unset ::W; set ::hits {{}}; set ::cur ""; set ::t0 [machine_info time]; acc; set ::on 1
  }} elseif {{$::on}} {{ rep [expr {{round(([machine_info time]-$::t0)*3579545)}}] }}
}}
proc rep {{c}} {{ acc; set ::on 0; set r {{}}
  foreach k [lsort [array names ::W]] {{ lappend r $k=[expr {{round($::W($k)*3579545)}}] }}
  puts $::o "$::i|$c|[peek 0xF414]|[join $r ,]|[join $::hits ,]"; flush $::o; set j $::i; after time 1.5 [list go $j] }}
proc go {{j}} {{ if {{$j==$::i}} next }}
proc late {{j}} {{ if {{$j==$::i}} {{ if {{$::on}} {{rep -}} else {{ if {{[peek 0xF414]}} {{puts $::o "$j|before|[peek 0xF414]||"}} else {{puts $::o "$j|none|0||"}}; put 0D; after time 1 [list go $j] }} }} }}
debug set_watchpoint write_io 46 {{}} mark
debug set_watchpoint write_io 0xA8 {{}} ev; debug set_watchpoint write_mem 0xFFFF {{}} ev
foreach a {{{subs}}} {{ debug set_bp $a {{$::on}} hit }}
after time 30 {{ puts $o "sub [format %02X [peek 0xFAF8]] main [peek 0xFCC1]"; feed; put {prog}; after time 6 next }}
'''
    f = os.path.join(td, "s.tcl"); open(f, "w").write(tcl)
    home = td + "/home"; os.mkdir(home); user = os.path.expanduser("~/.openMSX")
    os.symlink(os.environ.get("OPENMSX_USER_DATA") or user + "/share", home + "/share")
    env = {k: v for k, v in os.environ.items() if k != "OPENMSX_USER_DATA"}
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-script", f]), env=dict(env, OPENMSX_HOME=home), capture_output=True, text=True, timeout=560)
    L = open(out).read().split("\n") if os.path.exists(out) else [""]
    res = {}
    for l in L[1:]:
        p = l.split("|")
        if len(p) == 5: res[T[int(p[0])][:2]] = p[1:]
    if len(res) != len(T): print("#", machine, "incomplete", len(res), "of", len(T), r.stderr[-300:])
    return L[0], res


def main():
    a = [x for x in sys.argv[1:] if x != "--turbor"]; only = None
    if a[:1] == ["--only"]: only, a = a[1], a[2:]
    ms = a or REFS
    print("# command: python3 evidence/basic_where_probe.py", " ".join(sys.argv[1:]))
    print("# per machine: cycles from OUT to OUT (- = does not come back), ERR n = BASIC error n, slots of page 0/page 1 = cycles, [sub-ROM entries]")
    with cf.ThreadPoolExecutor(7) as p: P = list(p.map(lambda x: run(x[0], only, x[1]), [(m, k) for m in ms for k in range(PARTS)]))
    R = [(P[i * PARTS][0], {k: v for _, r in P[i * PARTS:(i + 1) * PARTS] for k, v in r.items()}) for i in range(len(ms))]
    for m, (h, _) in zip(ms, R): print("#", m, h)
    for t in tests():
        if only and only not in t[1]: continue
        print(f"\nSCREEN {t[0]:2} {t[1]}")
        for m, (_, r) in zip(ms, R):
            if t[:2] in r:
                c, e, w, h = r[t[:2]]
                print(f"   {m[:22]:22} {c:>8}{'' if e == '0' else ' ERR ' + e}  {w}  [{h}]")


if __name__ == "__main__": main()
