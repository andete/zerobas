#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What VDP(), BASE(), VPOKE and VPEEK do on MSX2 and up: the value or the error, and the cells, registers and VRAM they change.

CLEAN-ROOM: black box. Lines are typed at the prompt. The state is read at the OUT 46,0 behind the statement, or at the
hook H.ERRO in RAM when it is refused: published work-area cells, the VDP's registers and VRAM. Each run has its own
copy of the machine's saved clock memory. No ROM byte is read and no instruction of a ROM is followed.

usage: vdpstmt2_probe.py [--only TEXT] [MACHINE ...]
       vdpstmt2_probe.py --check MACHINE     that machine against the reference answers in vdpstmt2_probe.out; exit 1 on a difference.
       Left out: R#9, R#16, R#18 and R#19 (the machine's own settings and the palette's index), and what LEFT names.
"""
import concurrent.futures as cf, os, re, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib", "probes")]
import probe_tmp, omsx_preflight  # noqa: E401,F401
MACHINES = ["Philips_NMS_8250", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT", "zerobas_MSX2_EU"]
PARTS = 4
TESTS = """A=VDP(-10)|A=VDP(-9)|A=VDP(-8)|A=VDP(-1)|A=VDP(0)|A=VDP(1)|A=VDP(2)|A=VDP(7)|A=VDP(8)|A=VDP(9)|A=VDP(10)|A=VDP(12)|A=VDP(15)|A=VDP(16)|A=VDP(17)|A=VDP(24)|A=VDP(25)|A=VDP(26)
A=VDP(28)|A=VDP(29)|A=VDP(33)|A=VDP(47)|A=VDP(48)|A=VDP(64)|A=VDP(65)|A=VDP(255)|A=VDP(256)|A=VDP("A")|A=VDP()|A=VDP(1.6)|A=VDP(40000)|A=VDP(-1.5)|SCREEN 5:A=VDP(-2)
SCREEN 5:A=VDP(-1)|SCREEN 5:A=VDP(3)|SCREEN 5:A=VDP(9)|SCREEN 5:A=VDP(10)|SCREEN 5:A=VDP(11)|SCREEN 5:A=VDP(12)|SCREEN 5:A=VDP(15)|SCREEN 5:A=VDP(24)|VDP(-1)=5|VDP(0)=5|VDP(8)=5
VDP(15)=5|VDP(16)=5|VDP(17)=5|VDP(18)=5|VDP(19)=5|VDP(20)=5|VDP(21)=5|VDP(24)=5|VDP(25)=5|VDP(26)=5|VDP(27)=5|VDP(28)=5|VDP(33)=5|VDP(40)=5|VDP(47)=5|VDP(48)=5|VDP(49)=5|VDP(64)=5
VDP(65)=5|VDP(7)=245|VDP(7)=256|VDP(7)=-1|VDP(7)=70000|VDP(7)="A"|VDP(7)|VDP(7)=|VDP(7)=1.6|VDP(7)=245X|VDP 7=1|VDP(7)=245,1|VDP(2)=1|VDP(1)=0|VDP(10)=2|VDP(24)=8|VDP(9)=10
SCREEN 5:VDP(3)=63|SCREEN 5:VDP(24)=100|A=BASE(-1)|A=BASE(0)|A=BASE(1)|A=BASE(2)|A=BASE(3)|A=BASE(4)|A=BASE(5)|A=BASE(9)|A=BASE(10)|A=BASE(14)|A=BASE(15)|A=BASE(17)|A=BASE(19)
A=BASE(20)|A=BASE(24)|A=BASE(25)|A=BASE(26)|A=BASE(28)|A=BASE(29)|A=BASE(30)|A=BASE(34)|A=BASE(35)|A=BASE(39)|A=BASE(40)|A=BASE(43)|A=BASE(44)|A=BASE(45)|A=BASE(60)|A=BASE(64)
A=BASE(65)|A=BASE(255)|A=BASE(256)|BASE(0)=2048|BASE(1)=2048|BASE(2)=2048|BASE(5)=2048|BASE(7)=2048|BASE(8)=2048|BASE(9)=2048|BASE(10)=2048|BASE(12)=2048|BASE(14)=2048|BASE(15)=2048
BASE(17)=2048|BASE(19)=2048|BASE(20)=2048|BASE(22)=2048|BASE(25)=2048|BASE(28)=2048|BASE(40)=2048|BASE(44)=2048|BASE(45)=2048|BASE(-1)=2048|BASE(0)=1024|BASE(0)=1025|BASE(0)=0
BASE(0)=16384|BASE(0)=65535|BASE(0)=-1|BASE(0)=70000|BASE(0)="A"|BASE(0)|BASE(0)=|BASE(0)=2048X|BASE 0=1|BASE(2)=1024|BASE(5)=8192|BASE(6)=8256|BASE(10)=7168|BASE(13)=8192
SCREEN 1:BASE(5)=7168|SCREEN 1:BASE(8)=128|SCREEN 2:BASE(10)=8192|SCREEN 5:BASE(25)=32768|SCREEN 5:BASE(25)=0|SCREEN 5:BASE(28)=30208|SCREEN 5:A=BASE(25)|SCREEN 5:A=BASE(28)
SCREEN 5:A=BASE(29)|SCREEN 7:A=BASE(35)|SCREEN 7:A=BASE(38)|SCREEN 8:A=BASE(43)|WIDTH 80:A=BASE(0)|WIDTH 80:A=BASE(2)|WIDTH 80:BASE(0)=4096|BASE(5)=7168:SCREEN 1
BASE(5)=7168:A=BASE(5)|BASE(5)=-32768|BASE(5)=32768|VPOKE 0,65|VPOKE 0,256|VPOKE 0,-1|VPOKE 16383,7|VPOKE 16384,7|VPOKE 65535,7|VPOKE -1,7|VPOKE 65536,7|VPOKE 70000,7|VPOKE 0
VPOKE 0,|VPOKE ,1|VPOKE|VPOKE 0,1,2|VPOKE 0,1X|VPOKE "A",1|VPOKE 0,"A"|VPOKE 1.6,65.6|VPOKE &HFFFF,1|SCREEN 1:VPOKE 16384,7|SCREEN 4:VPOKE 16384,7|SCREEN 5:VPOKE 16384,7
SCREEN 5:VPOKE 32767,7|SCREEN 5:VPOKE 32768,7|SCREEN 5:VPOKE 65535,7|SCREEN 5:VPOKE -1,7|SCREEN 5:VPOKE 65536,7|SCREEN 7:VPOKE 53999,7|SCREEN 8:VPOKE 65535,9|WIDTH 80:VPOKE 16383,7
WIDTH 80:VPOKE 16384,7|A=VPEEK(0)|A=VPEEK(16383)|A=VPEEK(16384)|A=VPEEK(-1)|A=VPEEK(65535)|A=VPEEK(65536)|A=VPEEK()|A=VPEEK("A")|A=VPEEK(1.6)|VPOKE 5,77:A=VPEEK(5)
SCREEN 5:VPOKE 32767,77:A=VPEEK(32767)|SCREEN 5:A=VPEEK(32768)|SCREEN 5:A=VPEEK(16384)|SCREEN 5:A=VPEEK(-1)|SCREEN 8:VPOKE 54000,77:A=VPEEK(54000)
SCREEN 8:VPOKE -11536,77:A=VPEEK(-11536)|SCREEN 8:A=VPEEK(65535)|WIDTH 80:A=VPEEK(16384)|SCREEN 4:A=VPEEK(16384)|SCREEN 5:VDP(14)=1:A=VPEEK(0)
SCREEN 5:SET PAGE 1,1:VPOKE 0,77:A=VPEEK(0)|SCREEN 5:SET PAGE 0,1:VPOKE 0,77:SET PAGE 0,0:A=VPEEK(0)|SCREEN 5:SET PAGE 1,1:VPOKE 32767,77:A=VPEEK(32767)
VDP(0)=0|VDP(14)=0|VDP(22)=0|VDP(23)=0|VDP(29)=0|VDP(30)=0|VDP(31)=0|VDP(32)=0
A=VDP(-7)|A=VDP(-3)|A=VDP(-2)|A=VDP(11)|A=VDP(18)|A=VDP(27)
A=BASE(12)|A=BASE(18)|A=BASE(22)|A=BASE(33)|A=BASE(38)|A=BASE(42)|A=BASE(46)|A=BASE(49)|A=BASE(50)|A=BASE(55)|A=BASE(59)|A=BASE(61)
VDP(0)=1|VDP(0)=4|VDP(1)=99|VDP(8)=0|VDP(1.6)=3|VDP(8)="A"|VDP(99)="A"|VDP("A")=1|VDP()=1|VDP(7)=1:VDP(7)=2|SCREEN 1:BASE(6)=0|SCREEN 1:BASE(7)=2048|SCREEN 1:BASE(9)=0|SCREEN 1:BASE(5)=6144|SCREEN 1:BASE(12)=0
SCREEN 2:BASE(12)=8192|SCREEN 2:BASE(11)=8192|SCREEN 2:BASE(11)=1024|SCREEN 3:BASE(15)=3072|SCREEN 3:BASE(17)=2048|SCREEN 4:BASE(10)=7168|SCREEN 4:A=BASE(20)|SCREEN 4:BASE(20)=6144|BASE(0)=15360|BASE(2)=14336|BASE(1)=64|BASE(1)=0|BASE(3)=0|BASE(3)=128|BASE(4)=0|BASE(4)=128|BASE(16)=0|BASE(18)=128|BASE(11)=8192|BASE(11)=64|BASE(6)=64|BASE(6)=65|BASE(8)=127
COLOR=(15,1,2,3):BASE(0)=2048|COLOR=(15,1,2,3):BASE(5)=7168|SCREEN 1:COLOR=(15,1,2,3):BASE(5)=7168|SCREEN 2:COLOR=(15,1,2,3):BASE(13)=8192|SCREEN 3:COLOR=(15,1,2,3):BASE(15)=3072|BASE(10)=7168:A=BASE(20)|BASE(13)=8192:A=BASE(23)|BASE(20)="A"|BASE(4)="A"
SCREEN 5:VDP(6)=1:A=BASE(28)|WIDTH 80:A=BASE(1)|WIDTH 80:A=BASE(3)|WIDTH 80:BASE(0)=1024|WIDTH 80:BASE(0)=2048|WIDTH 80:BASE(0)=8192|WIDTH 80:BASE(1)=512|WIDTH 80:BASE(1)=4096|WIDTH 80:BASE(2)=2048|WIDTH 80:BASE(2)=8192|WIDTH 80:BASE(3)=128|WIDTH 80:BASE(0)=4096:A=BASE(0)|WIDTH 80:BASE(2)=8192:A=BASE(2)|SCREEN 1,2:BASE(8)=128|SCREEN 1:BASE(8)=8192|SCREEN 1:BASE(9)=2048|SCREEN 1:BASE(6)=64|SCREEN 2:BASE(13)=8192|SCREEN 2:BASE(14)=2048|SCREEN 3:BASE(18)=8192|SCREEN 3:BASE(19)=2048|A=BASE(13)|A=BASE(16)|A=BASE(21)|A=BASE(23)|A=BASE(27)|A=BASE(31)|A=BASE(32)|A=BASE(36)|A=BASE(37)|A=BASE(41)|A=BASE(1.6)|A=BASE("A")|A=BASE()|A=BASE
WIDTH 80:SCREEN 1:A=BASE(2)|WIDTH 80:SCREEN 1:BASE(2)=4096|WIDTH 80:SCREEN 5:A=BASE(2)|WIDTH 80:SCREEN 2:A=BASE(2)|WIDTH 80:SCREEN 1:SCREEN 0:A=BASE(2)|WIDTH 80:SCREEN 4:A=BASE(23)|COLOR=NEW:A=VDP(17)|COLOR=RESTORE:A=VDP(17)|COLOR=(3,1,2,3):A=VDP(17)|COLOR 1:A=VDP(17)""".replace("\n", "|").split("|")
CELLS = [("SCR", 0xFCAF, 1), ("PAGE", 0xFAF5, 2), ("NAME", 0xF922, 8), ("ATR", 0xF3F2, 1), ("COL", 0xF3E9, 3), ("BASES", 0xF3B3, 40), ("LIN", 0xF3B0, 1)]
SETUP = re.compile(r"((?:SCREEN \d(?:,\d)?|WIDTH 80):)?(.*)")            # a mode set first is not part of what is measured

NAME = "vdpstmt2_probe"                          # another probe with lines of its own sets these (sprstmt2_probe.py)
PRE = "SCREEN 0:"
POST = ""                                       # behind a statement that returns before the VDP is done: a wait
SUM = False                                     # a sum over all changed bytes, their places and values, when they are not all named
DISK = None                                     # a disk image: every run gets a copy of its own
FILL = ()                                       # SCREEN 5 to 8: rows of the picture that get eight bytes of dots at their left end
GAP = 4.5                                       # seconds of the machine's time for a line
WIPE = False                                    # the other pages and the rows below the screen emptied first
LATER = None                                    # lines that start so need a statement the machine under test does not have yet
SHOW = 3                                        # how many of the changed bytes of VRAM are named


def run(machine, only, part, again=None, pause=""):
    idx = again or [i for i, s in enumerate(TESTS) if not only or only in s][part::PARTS]
    td = tempfile.mkdtemp(); out = os.path.join(td, "o")
    pre = PRE + "WIDTH 37:KEY OFF:COLOR 15,4,7:CLEAR:A=0:"
    lines = " ".join((pre + (SETUP.fullmatch(TESTS[i])[1] or "").rstrip(":") + pause + ":OUT 46,1:" + SETUP.fullmatch(TESTS[i])[2] + POST + ":OUT 46,0:SCREEN 0:WIDTH 37").encode().hex() for i in idx)
    cells = " ".join(f"{{{n} {a} {k}}}" for n, a, k in CELLS)
    tcl = f'''set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; after realtime 240 exit
set L {{{lines}}}; set I {{{" ".join(map(str, idx))}}}; set o [open {{{out}}} w]; set i -1; set on 0; set vram {{}}; set buf {{}}
proc h2 {{a k}} {{ set r ""; for {{set j 0}} {{$j<$k}} {{incr j}} {{append r [format %02X [peek [expr {{$a+$j}}]]]}}; return $r }}
proc dbg {{n a k}} {{ set r ""; for {{set j $a}} {{$j<$k}} {{incr j}} {{append r [format %02X [debug read $n $j]]}}; return $r }}
proc snap {{w}} {{ set ::on 0; set r "[lindex $::I $::i]|$w"
  foreach c {{{cells}}} {{ append r " [lindex $c 0]=[h2 [lindex $c 1] [lindex $c 2]]" }}
  append r " SAV=[h2 0xF3DF 8][h2 0xFFE7 16]"
  append r " VDP=[dbg {{VDP regs}} 0 28]"; append r " PAL=[dbg {{VDP palette}} 0 32]"
  append r " A=[h2 [expr {{[peek16 0xF6C2]+3}}] 8]"
  set v [debug read_block VRAM 0 131072]; set n 0; set t {{}}; set q 0
  for {{set j 0}} {{$j<131072}} {{incr j 1024}} {{ set x [string range $v $j [expr {{$j+1023}}]]; set y [string range $::vram $j [expr {{$j+1023}}]]
    if {{$x ne $y}} {{ binary scan $x cu* X; binary scan $y cu* Y; for {{set k 0}} {{$k<1024}} {{incr k}} {{ if {{[lindex $X $k]!=[lindex $Y $k]}} {{ incr n; set q [expr {{($q*31+$j+$k+[lindex $X $k]*7)&0xFFFFFF}}]; if {{$n<={SHOW}}} {{append t [format /%05X:%02X [expr {{$j+$k}}] [lindex $X $k]]}} }} }} }} }}
  append r " VRAM=$n$t"; if {{{int(SUM)} && $n>{SHOW}}} {{append r [format /sum:%06X $q]}}; puts $::o $r; back }}
# what a line changed is put back, so that the next one starts from the same state
proc keep {{}} {{ if {{{int(WIPE)} && [peek 0xFCAF]>4}} {{ set a [expr {{[peek 0xFCAF]>6?65536:32768}}]; debug write_block VRAM $a [binary format x[expr {{131072-$a}}]]
    debug write_block VRAM [expr {{$a==65536?0xD400:0x6A00}}] [binary format x2816] }}
  if {{[peek 0xFCAF]>4}} {{ set a [expr {{[peek 0xFCAF]>6?256:128}}]
    foreach r {{{" ".join(map(str, FILL))}}} {{ for {{set j 0}} {{$j<8}} {{incr j}} {{ debug write VRAM [expr {{$r*$a+$j}}] [expr {{($r&15)*16+$j+1}}] }} }} }}
  set ::vram [debug read_block VRAM 0 131072]; set ::k1 [debug read_block memory 0xF3B3 52]; set ::k2 [debug read_block memory 0xFFE7 16]
  set ::k3 [debug read_block {{VDP regs}} 0 28] }}
proc back {{}} {{ debug write_block memory 0xF3B3 $::k1; debug write_block memory 0xFFE7 $::k2; debug write_block {{VDP regs}} 0 $::k3 }}
proc feed {{}} {{
  if {{[llength $::buf] && [peek16 0xF3F8]==[peek16 0xF3FA]}} {{
    set p [peek16 0xF3F8]
    foreach c [lrange $::buf 0 29] {{ poke $p $c; incr p; if {{$p>=0xFC18}} {{set p 0xFBF0}} }}
    set ::buf [lrange $::buf 30 end]; poke 0xF3F8 [expr {{$p&255}}]; poke 0xF3F9 [expr {{$p>>8}}]
  }}
  after time 0.03 feed
}}
proc next {{}} {{ if {{$::on}} {{snap "none"}}; incr ::i; if {{$::i>=[llength $::L]}} {{ close $::o; exit }}
  foreach {{a b}} [split [lindex $::L $::i]0D {{}}] {{ lappend ::buf [expr 0x$a$b] }}; after time {GAP} next }}
proc mark {{}} {{ if {{$::wp_last_value==1}} {{set ::on 1; keep}} elseif {{$::on}} {{snap ok}} }}
debug set_watchpoint write_io 46 {{}} mark
debug set_bp 0xFFB1 {{$::on}} {{snap "ERR[expr {{[reg de]&255}}]"}}
after time 30 {{ feed; next }}
'''
    f = os.path.join(td, "s.tcl"); open(f, "w").write(tcl)
    home = td + "/home"; os.mkdir(home); user = os.path.expanduser("~/.openMSX")
    os.symlink(os.environ.get("OPENMSX_USER_DATA") or user + "/share", home + "/share")
    env = {k: v for k, v in os.environ.items() if k != "OPENMSX_USER_DATA"}
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-script", f] + (["-diska", shutil.copy(DISK, td + "/d.dsk")] if DISK else [])), env=dict(env, OPENMSX_HOME=home), capture_output=True, text=True, timeout=260)
    res = {}
    for l in open(out).read().split("\n") if os.path.exists(out) else []:
        if "|" in l: k, v = l.split("|", 1); res[int(k)] = v
    lost = [i for i in idx if i not in res]
    if lost and again: print("#", machine, "incomplete", len(res), "of", len(idx), r.stderr[-300:])
    elif lost: res.update(run(machine, only, part, lost))       # a typed line that got lost is asked once more, in a run of its own
    # VDP(16)=5 leaves the VDP's interrupt unanswered, on a real machine too: when one falls before the OUT 46,0 the line takes
    # seconds. Such a line is asked again at another moment of the frame, behind the same lines as before.
    late = [i for i in res if res[i].startswith("none")]
    if late and not pause:
        more = run(machine, only, part, again, ":FORA=0TO6:NEXT:A=0")
        res.update((i, more[i]) for i in late if i in more)
    return res


# the value is the moment's or the machine's own, not the statement's
LEFT = {"A": ("A=VDP(-8)", "A=VDP(-2)", "A=VDP(10)", "SCREEN 5:A=VDP(-2)", "SCREEN 5:A=VDP(10)", "SCREEN 5:A=VPEEK(32768)")}


def fields(d):
    """what is compared, by name"""
    r = {k: v for k, v in d.items() if k not in ("SAV", "VDP")}; s, v = d["SAV"], d["VDP"]
    r.update((f"copy {i}", s[2 * i:2 * i + 2]) for i in range(24) if i not in (9, 16, 18, 19))
    r.update((f"R#{i}", v[2 * i:2 * i + 2]) for i in (*range(8), 14, 15))
    if not SUM and int(d["VRAM"].split("/")[0]) > max(9, SHOW): r["VRAM"] = "a new screen"
    return r


def state(words, base=None):
    if words == ["missing"]: return None
    d = dict(base or {})
    for w in words:
        if "=" in w: k, v = w.split("=", 1); d[k] = v
        elif w != "same": d["state"] = w
    return d


def check(m):
    want = {}; bad = n = 0
    for b in open(os.path.join(ROOT, "evidence", NAME + ".out")).read().split("\n\n")[1:]:
        L = b.strip("\n").split("\n"); one = state(L[1].split()[1:]); want[L[0]] = [fields(x) for x in [one] + [state(l.split()[1:], one) for l in L[2:4]] if x]
    with cf.ThreadPoolExecutor(PARTS) as p: got = {k: v for r in p.map(lambda k: run(m, None, k), range(PARTS)) for k, v in r.items()}
    for i, s in enumerate(TESTS):
        if LATER and s.startswith(LATER): continue
        n += 1; o = fields(state(got[i].split(" "))) if i in got else {"state": "missing"}
        d = {k: v for k, v in o.items() if s not in LEFT.get(k, ()) and v not in [r.get(k) for r in want[s]]}
        if d: bad += 1; print(f"DIFFERS {s}: " + ", ".join(f"{k} {v}, the references {sorted({str(r.get(k)) for r in want[s]})}" for k, v in d.items()))
    print(f"RESULT: {n} lines on {m}, {bad} differ from the NMS 8250, the FS-A1WSX and the FS-A1GT")
    return 1 if bad else 0


def main():
    a = sys.argv[1:]; only = None
    if a[:1] == ["--check"]: sys.exit(check(a[1]))
    if a[:1] == ["--only"]: only, a = a[1], a[2:]
    ms = a or MACHINES
    print(f"# command: python3 evidence/{NAME}.py" + "".join(" " + x for x in sys.argv[1:]))
    print("# state at the end of the statement or at its error; the first machine in full, the others where they differ")
    with cf.ThreadPoolExecutor(6) as p: P = list(p.map(lambda x: run(x[0], only, x[1]), [(m, k) for m in ms for k in range(PARTS)]))
    R = [{k: v for r in P[i * PARTS:(i + 1) * PARTS] for k, v in r.items()} for i in range(len(ms))]
    for i, s in enumerate(TESTS):
        if i not in R[0]: continue
        print("\n" + s); base = R[0][i].split(" "); print(f"   {ms[0][-9:]:9} {' '.join(base)}")
        for m, r in zip(ms[1:], R[1:]):
            q = r.get(i, "missing").split(" "); d = [x for x, y in zip(q, base) if x != y] if len(q) == len(base) else q
            print(f"   {m[-9:]:9} {' '.join(d) if d else 'same'}")


if __name__ == "__main__": main()
