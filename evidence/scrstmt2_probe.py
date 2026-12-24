#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What COLOR, SCREEN and WIDTH do on MSX2 and up: the error, the work area, the VDP's registers and the palette.

CLEAN-ROOM: black box. Lines are typed at the prompt. The state is read at the OUT 46,0 behind the statement, or at the
hook H.ERRO in RAM when it is refused: published work-area cells, the VDP's registers, its palette and the palette's copy in VRAM. Each run has its
own copy of the machine's saved clock memory. No ROM byte is read and no instruction of a ROM is followed.

usage: scrstmt2_probe.py [--only TEXT] [MACHINE ...]
       scrstmt2_probe.py --check MACHINE     that machine against the reference answers in scrstmt2_probe.out; exit 1 on a difference.
       Left out: R#8 and up but R#9's interlace (the machine's own clock chip and VDP), and VRAM where a text mode does not use it.
"""
import concurrent.futures as cf, os, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib", "probes")]
import probe_tmp, omsx_preflight  # noqa: E401,F401
MACHINES = ["Philips_NMS_8250", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT", "zerobas_MSX2_EU"]
PARTS = 4
TESTS = """COLOR 1,2,3|COLOR 5|COLOR ,6|COLOR ,,9|COLOR 5,,8|COLOR|COLOR ,|COLOR 1,|COLOR 1,2,|COLOR 16|COLOR ,16|COLOR ,,16|COLOR 255,1,1|COLOR 256|COLOR -1|COLOR 70000
COLOR "A"|COLOR 1,2,3,4|COLOR 1 2|COLOR 1.6|COLOR=|COLOR=NEW|COLOR=(1,2,3,4)|COLOR=(16,1,1,1)|COLOR=(1,8,1,1)|COLOR=(1,2,3)|COLOR=(1,,3,4)|COLOR=RESTORE|COLOR=1|COLOR NEW
SCREEN 8:COLOR 200,30,99|SCREEN 8:COLOR 256|SCREEN 5:COLOR 200|SCREEN 6:COLOR 3,2,31|SCREEN 6:COLOR 4|SCREEN 6:COLOR 1,1,32|SCREEN 7:COLOR 15,14,13|SCREEN 5:COLOR 3,4,5
SCREEN 0|SCREEN 1|SCREEN 2|SCREEN 3|SCREEN 4|SCREEN 5|SCREEN 6|SCREEN 7|SCREEN 8|SCREEN 9|SCREEN 10|SCREEN 12|SCREEN 13|SCREEN 255|SCREEN 256|SCREEN -1|SCREEN 70000|SCREEN "A"
SCREEN|SCREEN ,|SCREEN 1,|SCREEN 1,2|SCREEN 1,3|SCREEN 1,4|SCREEN ,1|SCREEN 5,2|SCREEN ,,0|SCREEN ,,2|SCREEN ,,,1|SCREEN ,,,2|SCREEN ,,,3|SCREEN ,,,0|SCREEN ,,,,1|SCREEN ,,,,,1
SCREEN ,,,,,2|SCREEN ,,,,,3|SCREEN ,,,,,4|SCREEN ,,,,,,1|SCREEN 5,,,,,3|SCREEN 5:SCREEN ,,,,,1|SCREEN 5,9|SCREEN 5:SCREEN 0
WIDTH 40|WIDTH 80|WIDTH 81|WIDTH 0|WIDTH 1|WIDTH 41|WIDTH 37|WIDTH 256|WIDTH|WIDTH "A"|WIDTH 1.6|SCREEN 1:WIDTH 32|SCREEN 1:WIDTH 33|SCREEN 1:WIDTH 29|SCREEN 5:WIDTH 80
SCREEN 5:WIDTH 32|SCREEN 2:WIDTH 40|WIDTH 80:SCREEN 1:SCREEN 0|WIDTH 80:WIDTH 40|KEY ON:WIDTH 80|KEY ON:SCREEN 1|KEY ON:SCREEN 5|WIDTH 80:SCREEN 5
SCREEN 6:COLOR ,,1|SCREEN 6:COLOR ,,5|SCREEN 6:COLOR ,,16|SCREEN 6:COLOR ,,17|SCREEN 6:COLOR ,,20|SCREEN 6:COLOR 15,7|SCREEN 6:COLOR 16|SCREEN 6:COLOR 3,2,31:SCREEN 5|SCREEN 6:COLOR 3,2,31:SCREEN 0
SCREEN 8:COLOR 200,30,99:SCREEN 5|SCREEN 8:COLOR 200,30,99:SCREEN 0|SCREEN 8:COLOR ,,255|COLOR 1,2,3:COLOR|COLOR 1,2,3:COLOR=NEW|COLOR=(1,2,3,4):COLOR|COLOR=(1,2,3,4):COLOR=NEW
COLOR=(1,2,3,4):COLOR=RESTORE|COLOR=(1,2,3,4):SCREEN 0|COLOR=(1,2,3,4):SCREEN 5|SCREEN 5:COLOR=(1,2,3,4)|SCREEN 8:COLOR=(1,2,3,4)|WIDTH 80:COLOR=(1,2,3,4)|SCREEN 4:COLOR=(1,2,3,4)|COLOR=(1,2,3,4)X
COLOR=(0,7,7,7)|COLOR=(1,2|COLOR=(1)|COLOR=(1,2)|COLOR=(1,,)|COLOR=(,1,1,1)|COLOR=(1,2,3,4,5)|COLOR=(1,1,1,8)|COLOR=(256,1,1,1)|COLOR=NEWX|COLOR=RESTORE 1|COLOR 1,,|COLOR ,,|COLOR 1,2,3X
SCREEN 5:WIDTH 40|SCREEN 5:WIDTH 41|SCREEN 5:WIDTH 37|SCREEN 2:WIDTH 41|SCREEN 2:WIDTH 32|SCREEN 8:WIDTH 80|WIDTH 37:SCREEN 0|SCREEN 1:WIDTH 80|WIDTH 40X|SCREEN 5:SCREEN 5|SCREEN 5:SCREEN ,2|SCREEN 1X|SCREEN 1,1X
SCREEN ,,,,5|SCREEN ,,,,255|SCREEN ,,,,256|SCREEN ,,3|SCREEN ,,255|SCREEN ,,,,,0|SCREEN 0,1,1,1,1,1|SCREEN ,,,,,|SCREEN 1,,|SCREEN 5,1,0,2,3,2|SCREEN 5,,,,,1:SCREEN 1|SCREEN 5,,,,,3:SCREEN 0|SCREEN 1:SCREEN 5,4
COLOR=(15,1)|COLOR=(15,1,2)|COLOR=(15,,3)|COLOR=(15,1,,3)|COLOR=(15,,,3)|COLOR=(15,1,2,)|COLOR=(15,1,)|COLOR=(15,1,2,3):WIDTH 40|COLOR=(15,1,2,3):WIDTH 80|SCREEN 5:COLOR=(15,1,2,3):WIDTH 32|COLOR=(15,1,2,3):SCREEN ,1
COLOR 3,5X|COLOR 3X|COLOR ,5X|SCREEN 6:COLOR 31|SCREEN 6:COLOR 32|SCREEN 6:COLOR ,31|SCREEN 6:COLOR ,32|SCREEN 6:COLOR ,,15|SCREEN 6:COLOR ,,8|SCREEN ,2:SCREEN 1|SCREEN ,2:SCREEN 5|SCREEN 5,1:SCREEN 5
LOCATE 5,5:WIDTH 37|LOCATE 5,5:WIDTH 36|LOCATE 5,5:SCREEN 0|SCREEN 5:VPOKE 1156,136:WIDTH 32|SCREEN 5:VPOKE 1156,136:WIDTH 37|SCREEN 2:VPOKE 1156,136:WIDTH 32|SCREEN 2:VPOKE 1156,136:WIDTH 37|SCREEN 5:VPOKE 1156,136:SCREEN 5
SCREEN 5:VPOKE 1156,136:COLOR 1,2,3|SCREEN 5:VPOKE 1156,136:SCREEN ,1|PRINT "AB";:WIDTH 36|PRINT "AB";:WIDTH 80|PRINT "AB";:SCREEN 0|WIDTH 80:WIDTH 80|WIDTH 80:LOCATE 60,2:WIDTH 80|WIDTH 80:SCREEN 5:WIDTH 80
WIDTH 80:COLOR=(15,1,2,3):WIDTH 40|WIDTH 80:COLOR=(15,1,2,3):WIDTH 70|SCREEN 1:COLOR=(15,1,2,3):WIDTH 28|COLOR=(15,1,2,3):WIDTH 36|SCREEN 5:COLOR=(15,1,2,3):WIDTH 80|SCREEN 2:COLOR=(15,1,2,3):WIDTH 80
WIDTH 13|WIDTH 14|WIDTH 27|WIDTH 28|WIDTH 42|WIDTH 55|WIDTH 56|WIDTH 69|WIDTH 70|SCREEN 1:WIDTH 13|SCREEN 1:WIDTH 14|SCREEN 1:WIDTH 27|SCREEN 1:WIDTH 28|SCREEN 5:WIDTH 14|SCREEN 5:WIDTH 28""".replace("\n", "|").split("|")
CELLS = [("LINL", 0xF3AE, 3), ("CRT", 0xF3B1, 1), ("NAME", 0xF922, 8), ("COL", 0xF3E9, 3), ("ATR", 0xF3F2, 1), ("CSR", 0xF3DC, 3), ("CLIK", 0xF3DB, 1), ("BAUD", 0xF3FC + 10, 5), ("NTMS", 0xF417, 1),
         ("SCR", 0xFCAF, 2), ("PAGE", 0xFAF5, 2), ("TTY", 0xF661, 1), ("CLM", 0xF3B2, 1), ("MLT", 0xF92A, 0)]


def run(machine, only, part, again=None):
    idx = again or [i for i, s in enumerate(TESTS) if not only or only in s][part::PARTS]
    td = tempfile.mkdtemp(); out = os.path.join(td, "o")
    pre = "SCREEN 0,0,1,1,0,0:WIDTH 37:KEY OFF:COLOR=NEW:COLOR 15,4,7:"
    lines = " ".join((pre + "OUT 46,1:" + TESTS[i] + ":OUT 46,0:SCREEN 0:WIDTH 37").encode().hex() for i in idx)
    cells = " ".join(f"{{{n} {a} {k}}}" for n, a, k in CELLS if k)
    tcl = f'''set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; after realtime 240 exit
set L {{{lines}}}; set I {{{" ".join(map(str, idx))}}}; set o [open {{{out}}} w]; set i -1; set on 0; set buf {{}}
proc h2 {{a k}} {{ set r ""; for {{set j 0}} {{$j<$k}} {{incr j}} {{append r [format %02X [peek [expr {{$a+$j}}]]]}}; return $r }}
proc dbg {{n a k}} {{ set r ""; for {{set j $a}} {{$j<$k}} {{incr j}} {{append r [format %02X [debug read $n $j]]}}; return $r }}
proc snap {{w}} {{ set ::on 0; set r "[lindex $::I $::i]|$w"
  foreach c {{{cells}}} {{ append r " [lindex $c 0]=[h2 [lindex $c 1] [lindex $c 2]]" }}
  append r " SAV=[h2 0xF3DF 8][h2 0xFFE7 16]"
  append r " VDP=[dbg {{VDP regs}} 0 24]"; append r " PAL=[dbg {{VDP palette}} 0 32]"
  set m [peek 0xFCAF]; set v [lindex {{0x400 0x2020 0x1B80 0x2020 0x1B80 0x7680 0x7680 0xFA80 0xFA80 0xFA80 0xFA80 0xFA80 0xFA80}} $m]; if {{$m==0 && [peek 0xF3B0]>40}} {{set v 0xF00}}
  append r " PX=[dbg VRAM 1156 1158]"
  append r " COPY=[dbg VRAM $v [expr {{$v+32}}]]"; puts $::o $r }}
proc feed {{}} {{
  if {{[llength $::buf] && [peek16 0xF3F8]==[peek16 0xF3FA]}} {{
    set p [peek16 0xF3F8]
    foreach c [lrange $::buf 0 29] {{ poke $p $c; incr p; if {{$p>=0xFC18}} {{set p 0xFBF0}} }}
    set ::buf [lrange $::buf 30 end]; poke 0xF3F8 [expr {{$p&255}}]; poke 0xF3F9 [expr {{$p>>8}}]
  }}
  after time 0.03 feed
}}
proc next {{}} {{ if {{$::on}} {{snap "none"}}; incr ::i; if {{$::i>=[llength $::L]}} {{ close $::o; exit }}
  foreach {{a b}} [split [lindex $::L $::i]0D {{}}] {{ lappend ::buf [expr 0x$a$b] }}; after time 4.5 next }}
proc mark {{}} {{ if {{$::wp_last_value==1}} {{set ::on 1}} elseif {{$::on}} {{snap ok}} }}
debug set_watchpoint write_io 46 {{}} mark
debug set_bp 0xFFB1 {{$::on}} {{snap "ERR[expr {{[reg de]&255}}]"}}
after time 30 {{ feed; next }}
'''
    f = os.path.join(td, "s.tcl"); open(f, "w").write(tcl)
    home = td + "/home"; os.mkdir(home); user = os.path.expanduser("~/.openMSX")
    os.symlink(os.environ.get("OPENMSX_USER_DATA") or user + "/share", home + "/share")
    if os.path.isdir(f"{user}/persistent/{machine}"): shutil.copytree(f"{user}/persistent/{machine}", f"{home}/persistent/{machine}")
    env = {k: v for k, v in os.environ.items() if k != "OPENMSX_USER_DATA"}
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-script", f]), env=dict(env, OPENMSX_HOME=home), capture_output=True, text=True, timeout=260)
    res = {}
    for l in open(out).read().split("\n") if os.path.exists(out) else []:
        if "|" in l: k, v = l.split("|", 1); res[int(k)] = v
    lost = [i for i in idx if i not in res]
    if lost and again: print("#", machine, "incomplete", len(res), "of", len(idx), r.stderr[-300:])
    elif lost: res.update(run(machine, only, part, lost))       # a typed line that got lost is asked once more, in a run of its own
    return res


def fields(state):
    """what is compared, by name"""
    w = state.split(" "); d = dict(x.split("=", 1) for x in w[1:]); s = d.pop("SAV"); d.pop("VDP")
    if int(d["SCR"][:2], 16) < 2: d.pop("PX")
    return dict(d, state=w[0], R0_7=s[:16], R9=int(s[18:20], 16) & 0x0C)


def answers():
    """per line the references' states, from the recorded output"""
    res = {}
    for b in open(os.path.join(ROOT, "evidence", "scrstmt2_probe.out")).read().split("\n\n")[1:]:
        L = b.strip("\n").split("\n"); base = L[1].split()[1:]; res[L[0]] = [fields(" ".join(base))]
        for l in L[2:4]:
            q = l.split()[1:]
            if q == ["missing"]: continue
            d = {x.split("=")[0]: x for x in q if "=" in x}; st = [x for x in q if "=" not in x and x != "same"]
            res[L[0]].append(fields(" ".join(st[:1] or base[:1]) + " " + " ".join(d.get(x.split("=")[0], x) for x in base[1:])))
    return res


def check(m):
    want = answers(); bad = 0
    with cf.ThreadPoolExecutor(PARTS) as p: got = {k: v for r in p.map(lambda k: run(m, None, k), range(PARTS)) for k, v in r.items()}
    for i, s in enumerate(TESTS):
        o = fields(got[i]) if i in got else {"state": "missing"}
        d = {k: v for k, v in o.items() if v not in [r.get(k) for r in want[s]]}
        if d: bad += 1; print(f"DIFFERS {s}: " + ", ".join(f"{k} {v}, the references {sorted({str(r.get(k)) for r in want[s]})}" for k, v in d.items()))
    print(f"RESULT: {len(TESTS)} lines on {m}, {bad} differ from the NMS 8250, the FS-A1WSX and the FS-A1GT")
    return 1 if bad else 0


def main():
    a = sys.argv[1:]; only = None
    if a[:1] == ["--check"]: sys.exit(check(a[1]))
    if a[:1] == ["--only"]: only, a = a[1], a[2:]
    ms = a or MACHINES
    print("# command: python3 evidence/scrstmt2_probe.py" + "".join(" " + x for x in sys.argv[1:]))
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
