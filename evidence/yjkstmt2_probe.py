#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What SCREEN 10 to 12 and SET SCROLL do on MSX2+ and up: the error, the work area and the VDP's registers.

CLEAN-ROOM: black box. Lines are typed at the prompt. The state is read at the OUT 46,0 behind the statement, or at the
hook H.ERRO in RAM when it is refused: published work-area cells and the VDP's registers. Each run has its own copy of the
machine's saved clock memory. No ROM byte is read and no instruction of a ROM is followed.

usage: yjkstmt2_probe.py [--only TEXT] [MACHINE ...]
       yjkstmt2_probe.py --check MACHINE     that machine against the reference answers in yjkstmt2_probe.out; exit 1 on a difference
"""
import concurrent.futures as cf, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib", "probes")]
import probe_tmp, omsx_preflight  # noqa: E401,F401
MACHINES = ["Panasonic_FS-A1WSX", "Sony_HB-F1XV", "Panasonic_FS-A1GT", "zerobas_MSX2P_JP"]
PARTS = 4
TESTS = """SCREEN 9|SCREEN 10|SCREEN 11|SCREEN 12|SCREEN 13|SCREEN 10,2|SCREEN 11,1,1|SCREEN 12,,,,,3|SCREEN 10,4|SCREEN 12:SCREEN 8|SCREEN 12:SCREEN 10|SCREEN 10:SCREEN 11|SCREEN 11:SCREEN 10|SCREEN 11:SCREEN 0
SCREEN 12:SCREEN 5|SCREEN 8:SCREEN 11|SCREEN 10:SCREEN ,1|SCREEN 12:WIDTH 40|SCREEN 10:COLOR 200,30,99|SCREEN 12:COLOR 200,30,99|SCREEN 10:COLOR 15,4,7:LINE(0,4)-(255,4):A=POINT(0,0)|SCREEN 11:COLOR 15,4,7:LINE(0,4)-(255,4):A=POINT(0,0)
SCREEN 12:COLOR 15,4,7:LINE(0,4)-(255,4):A=POINT(0,0)|SCREEN 10:COLOR 15,4,7:CLS|SCREEN 11:COLOR 15,4,7:CLS|SCREEN 10:LINE(0,4)-(255,4),16:A=POINT(0,0)|SCREEN 11:LINE(0,4)-(255,4),16:A=POINT(0,0)|SCREEN 10:PSET(132,4),9|SCREEN 10:COLOR=(15,1,2,3)|SCREEN 12:COLOR=(15,1,2,3)
SCREEN 12:SET PAGE 1,1|SCREEN 12:SET PAGE 0,1:SCREEN 12|SCREEN 10X|SCREEN 12.6|SCREEN 11.4|SCREEN 5:SCREEN 9|SCREEN 5:SCREEN 13|SCREEN 8:SET SCROLL 1,1:SCREEN 12
SET SCROLL 0|SET SCROLL 1|SET SCROLL 7|SET SCROLL 8|SET SCROLL 9|SET SCROLL 10,20|SET SCROLL 255|SET SCROLL 256|SET SCROLL 511|SET SCROLL 512|SET SCROLL -1|SET SCROLL 70000|SET SCROLL ,20|SET SCROLL ,255|SET SCROLL ,256|SET SCROLL ,-1
SET SCROLL|SET SCROLL ,|SET SCROLL 1,|SET SCROLL ,,1|SET SCROLL ,,0|SET SCROLL ,,2|SET SCROLL ,,,1|SET SCROLL ,,,2|SET SCROLL 1,2,1,1|SET SCROLL 1,2,1|SET SCROLL 1,2,0,1|SET SCROLL ,,1,1:SET SCROLL ,,0|SET SCROLL 1,2,1,1:SET SCROLL 5
SET SCROLL 1,2,3,4,5|SET SCROLL 1,2,1,1,1|SET SCROLL 1,2X|SET SCROLL "A"|SET SCROLL 1.6|SET SCROLL (1,2)|SET SCROLL 1,,1|SET SCROLL 1,2,,|SET SCROLL 1,2,1,|SET SCROLL 1,2,256|SET SCROLL ,,,255|SET SCROLL ,,255|SET SCROLL 9,2,1,1:SCREEN 5
SCREEN 5:SET SCROLL 9,2,1,1|SCREEN 5:SET SCROLL 9,2,1,1:SCREEN 5|SCREEN 5:SET SCROLL 9,2,1,1:SCREEN 1|SCREEN 6:SET SCROLL 9,2|SCREEN 6:SET SCROLL 511|SCREEN 7:SET SCROLL 1|SCREEN 7:SET SCROLL 256|SCREEN 8:SET SCROLL 300,100|SCREEN 12:SET SCROLL 9,2,1,1
SCREEN 1:SET SCROLL 9,2|SCREEN 2:SET SCROLL 9,2|SCREEN 5:SET PAGE 1,1:SET SCROLL 256,0,1,1|SCREEN 5:SET PAGE 3,3:SET SCROLL ,,,1|SCREEN 5:SET PAGE 2,2:SET SCROLL ,,,1|SCREEN 5:SET SCROLL ,,,1:SET PAGE 1,1|SCREEN 5:SET SCROLL 9,2:CLS|SET SCROLL 9,2:WIDTH 40
SET SCROLL 2|SET SCROLL 3|SET SCROLL 4|SET SCROLL 15|SET SCROLL 16|SET SCROLL 17|SET SCROLL 248|SET SCROLL 249|SET SCROLL 257|SET SCROLL 9:SET SCROLL ,5|SET SCROLL 9,5:SET SCROLL ,,1|SET SCROLL 5,6:SET SCROLL 7|SET SCROLL 1 2|SET SCROLL ,,1X
SCREEN 8:SET PAGE 0,1:SCREEN 8|SCREEN 8:SET PAGE 0,1:SCREEN 12|SCREEN 8:SET PAGE 1,0:SCREEN 12|SCREEN 8:SET PAGE 1,1:SCREEN 10|SCREEN 5:SET PAGE 0,1:SCREEN 12|SCREEN 12:SET PAGE 0,1:SCREEN 8|SCREEN 12:SET PAGE 0,1:SCREEN 10
SCREEN 12:SET PAGE 1,1:SCREEN 12|SCREEN 5:SET PAGE 0,1:SCREEN 5|SCREEN 8:VPOKE 1156,136:SCREEN 12|SCREEN 12:VPOKE 1156,136:SCREEN 12|SCREEN 12:VPOKE 1156,136:SCREEN 10|SCREEN 12:VPOKE 1156,136:SCREEN 8|SCREEN 10:SCREEN 10|SCREEN 11:SCREEN 12
SCREEN 12:COLOR=(15,1,2,3):SCREEN 12|SCREEN 12:LOCATE 5,5:SCREEN 12|SCREEN 12:SET SCROLL 9,2:SCREEN 12|SCREEN 8:SET SCROLL 9,2:SCREEN 8|SCREEN 11:SCREEN 12:SCREEN 10|SCREEN 10:SCREEN 12:SCREEN 10
SET SCROLL 9,2:WIDTH 37|SET SCROLL 9,2:WIDTH 80|SET SCROLL 9,2:SCREEN 0|SCREEN 1:SET SCROLL 9,2:WIDTH 28|SCREEN 1:SET SCROLL 9,2:WIDTH 40|SCREEN 5:SET SCROLL 9,2:WIDTH 40|SCREEN 5:SET SCROLL 9,2:WIDTH 80|SCREEN 5:SET SCROLL 9,2:COLOR 1,2,3
WIDTH 80:SET SCROLL 9,2:WIDTH 40|WIDTH 80:SET SCROLL 9,2:WIDTH 70|SET SCROLL ,,,,|SET SCROLL ,,,,1|SET SCROLL ,,,|SCREEN 12:WIDTH 80|SCREEN 11:WIDTH 80|SCREEN 12:CIRCLE(100,4),30,300|SCREEN 10:PAINT(0,0),16|SCREEN 10:COLOR ,16|SCREEN 10:COLOR ,,16
SCREEN 8:VPOKE 1156,175:SET PAGE 0,1:VPOKE 1156,175:SET SCROLL 9,2:COLOR=(15,1,2,3):SCREEN 8|SCREEN 8:VPOKE 1156,175:SET PAGE 0,1:VPOKE 1156,175:SET SCROLL 9,2:COLOR=(15,1,2,3):SCREEN 10|SCREEN 8:VPOKE 1156,175:SET PAGE 0,1:VPOKE 1156,175:SET SCROLL 9,2:COLOR=(15,1,2,3):SCREEN 11|SCREEN 8:VPOKE 1156,175:SET PAGE 0,1:VPOKE 1156,175:SET SCROLL 9,2:COLOR=(15,1,2,3):SCREEN 12|SCREEN 10:VPOKE 1156,175:SET PAGE 0,1:VPOKE 1156,175:SET SCROLL 9,2:COLOR=(15,1,2,3):SCREEN 8|SCREEN 10:VPOKE 1156,175:SET PAGE 0,1:VPOKE 1156,175:SET SCROLL 9,2:COLOR=(15,1,2,3):SCREEN 10
SCREEN 10:VPOKE 1156,175:SET PAGE 0,1:VPOKE 1156,175:SET SCROLL 9,2:COLOR=(15,1,2,3):SCREEN 11|SCREEN 10:VPOKE 1156,175:SET PAGE 0,1:VPOKE 1156,175:SET SCROLL 9,2:COLOR=(15,1,2,3):SCREEN 12|SCREEN 11:VPOKE 1156,175:SET PAGE 0,1:VPOKE 1156,175:SET SCROLL 9,2:COLOR=(15,1,2,3):SCREEN 8|SCREEN 11:VPOKE 1156,175:SET PAGE 0,1:VPOKE 1156,175:SET SCROLL 9,2:COLOR=(15,1,2,3):SCREEN 10|SCREEN 11:VPOKE 1156,175:SET PAGE 0,1:VPOKE 1156,175:SET SCROLL 9,2:COLOR=(15,1,2,3):SCREEN 11|SCREEN 11:VPOKE 1156,175:SET PAGE 0,1:VPOKE 1156,175:SET SCROLL 9,2:COLOR=(15,1,2,3):SCREEN 12
SCREEN 12:VPOKE 1156,175:SET PAGE 0,1:VPOKE 1156,175:SET SCROLL 9,2:COLOR=(15,1,2,3):SCREEN 8|SCREEN 12:VPOKE 1156,175:SET PAGE 0,1:VPOKE 1156,175:SET SCROLL 9,2:COLOR=(15,1,2,3):SCREEN 10|SCREEN 12:VPOKE 1156,175:SET PAGE 0,1:VPOKE 1156,175:SET SCROLL 9,2:COLOR=(15,1,2,3):SCREEN 11|SCREEN 12:VPOKE 1156,175:SET PAGE 0,1:VPOKE 1156,175:SET SCROLL 9,2:COLOR=(15,1,2,3):SCREEN 12|SCREEN 12:VPOKE 1156,175:VPOKE 54020,175:VPOKE 54276,175:VPOKE 65284,175:SET PAGE 1,1:VPOKE 1156,175:VPOKE 54020,175:VPOKE 54276,175:VPOKE 65284,175:SET PAGE 1,1:SCREEN 10|SCREEN 12:VPOKE 1156,175:VPOKE 54020,175:VPOKE 54276,175:VPOKE 65284,175:SET PAGE 1,1:VPOKE 1156,175:VPOKE 54020,175:VPOKE 54276,175:VPOKE 65284,175:SET PAGE 0,1:SCREEN 10
SCREEN 12:VPOKE 1156,175:VPOKE 54020,175:VPOKE 54276,175:VPOKE 65284,175:SET PAGE 1,1:VPOKE 1156,175:VPOKE 54020,175:VPOKE 54276,175:VPOKE 65284,175:SET PAGE 1,0:SCREEN 10|SCREEN 12:COLOR 200,30,99:SCREEN 10|SCREEN 12:COLOR 200,30,99:SCREEN 11|SCREEN 10:COLOR 5,6,7:SCREEN 12|SCREEN 12,2:SCREEN 10|SCREEN 12:SCREEN 10,2
SCREEN 12,,,,,3:SCREEN 10|SCREEN 12:VDP(10)=0:SCREEN 12|VPOKE 2568,175:WIDTH 40|SCREEN 1:VPOKE 520,175:WIDTH 28|WIDTH 80:VPOKE 4616,175:WIDTH 70|SCREEN 1:VPOKE 8200,99:WIDTH 28
KEY ON:SET SCROLL 9,2:WIDTH 40|SCREEN 1,2:PUT SPRITE 0,(9,9),1,1:WIDTH 28|SET SCROLL 9,2:CLS|VDP(24)=5:WIDTH 40
SCREEN 12:VPOKE 54020,175:VPOKE 48900,175:VPOKE 54276,175:VDP(10)=0:SCREEN 10""".replace("\n", "|").split("|")
CELLS = [("SCR", 0xFCAF, 2), ("MODE", 0xFAFC, 1), ("PAGE", 0xFAF5, 2), ("NAME", 0xF922, 8), ("COL", 0xF3E9, 3), ("ATR", 0xF3F2, 1), ("LINLEN", 0xF3B0, 1), ("CLM", 0xF3B2, 1)]


def run(machine, only, part, again=None):
    idx = again or [i for i, s in enumerate(TESTS) if not only or only in s][part::PARTS]
    td = tempfile.mkdtemp(); out = os.path.join(td, "o")
    pre = "SCREEN 0,0,1,1,0,0:WIDTH 37:KEY OFF:COLOR=NEW:COLOR 15,4,7:"
    lines = " ".join((pre + "OUT 46,1:" + TESTS[i] + ":OUT 46,0:SCREEN 0:WIDTH 37").encode().hex() for i in idx)
    cells = " ".join(f"{{{n} {a} {k}}}" for n, a, k in CELLS)
    tcl = f'''set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; after realtime 110 exit
set L {{{lines}}}; set I {{{" ".join(map(str, idx))}}}; set o [open {{{out}}} w]; fconfigure $o -buffering line; set i -1; set on 0; set buf {{}}
proc h2 {{a k}} {{ set r ""; for {{set j 0}} {{$j<$k}} {{incr j}} {{append r [format %02X [peek [expr {{$a+$j}}]]]}}; return $r }}
proc dbg {{n a k}} {{ set r ""; for {{set j $a}} {{$j<$k}} {{incr j}} {{append r [format %02X [debug read $n $j]]}}; return $r }}
proc far {{}} {{ set r ""; foreach a {{520 2568 54020 54276 65284 48900 66692 119556 119812 130820}} {{ append r [format %02X [debug read VRAM $a]] }}; return $r }}
proc snap {{w}} {{ set ::on 0; set r "[lindex $::I $::i]|$w"
  foreach c {{{cells}}} {{ append r " [lindex $c 0]=[h2 [lindex $c 1] [lindex $c 2]]" }}
  append r " SAV=[h2 0xF3DF 8][h2 0xFFE7 16] SAV25=[h2 0xFFFA 3]"
  append r " VDP=[dbg {{VDP regs}} 0 24] VDP25=[dbg {{VDP regs}} 25 28] PAL=[dbg {{VDP palette}} 0 32] PX=[dbg VRAM 1156 1160][dbg VRAM 4096 4100] FAR=[far]"
  puts $::o $r }}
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
    env = {k: v for k, v in os.environ.items() if k != "OPENMSX_USER_DATA"}
    r = subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-script", f]), env=dict(env, OPENMSX_HOME=home), capture_output=True, text=True, timeout=130)
    res = {}
    for l in open(out).read().split("\n") if os.path.exists(out) else []:
        if "|" in l and " PX=" in l: k, v = l.split("|", 1); res[int(k)] = v
    lost = [i for i in idx if i not in res]
    if lost and again: print("#", machine, "incomplete", len(res), "of", len(idx), (r.stderr or r.stdout)[-300:])
    elif lost: res.update(run(machine, only, part, lost))       # a typed line that got lost is asked once more, in a run of its own
    return res


def fields(state):
    """what is compared, by name: R#8 to R#23 but the machine's own clock chip and VDP settings, and of MODE only bit 5"""
    w = state.split(" "); d = dict(x.split("=", 1) for x in w[1:]); s = d.pop("SAV"); v = d.pop("VDP")
    d["FAR"] = " ".join(x if x in ("AF", "A7") else "--" for x in (d["FAR"][i:i + 2] for i in range(0, len(d["FAR"]), 2)))   # what a test wrote there
    return dict(d, MODE=int(d["MODE"], 16) & 0x20, state=w[0], SAV0_7=s[:16], SAV23=s[46:48], SAV9=int(s[18:20], 16) & 0x8C, VDP0_7=v[:16], R9=int(v[18:20], 16) & 0x8C, R23=v[46:48])


def main():
    a = sys.argv[1:]; only = None; check = "--check" in a
    if "--only" in a: i = a.index("--only"); only = a[i + 1]; del a[i:i + 2]
    a = [x for x in a if x != "--check"]; ms = a or MACHINES
    for m in ms: omsx_preflight.preflight(m)
    with cf.ThreadPoolExecutor(4 if len(ms) == 1 else 8) as ex:
        fs = {(m, p): ex.submit(run, m, only, p) for m in ms for p in range(PARTS)}
        got = {m: {k: v for p in range(PARTS) for k, v in fs[m, p].result().items()} for m in ms}
    if check:
        want = {}
        for l in open(os.path.join(ROOT, "evidence", "yjkstmt2_probe.out")):
            if l.startswith("Panasonic_FS-A1WSX|"): _, s, st = l.rstrip("\n").split("|", 2); want[s] = st
        bad = 0; n = 0
        for i, s in enumerate(TESTS):
            if only and only not in s: continue
            n += 1; w = fields(want[s]); g = fields(got[ms[0]][i]) if i in got[ms[0]] else {}
            diff = {k: (w[k], g.get(k)) for k in w if w[k] != g.get(k)}
            if diff: bad += 1; print("DIFF", s, diff)
        print(f"yjkstmt2: {ms[0]}: {n - bad} of {n} statements as the FS-A1WSX"); return 1 if bad or not n else 0
    for i, s in enumerate(TESTS):
        for m in ms:
            if i in got[m]: print(f"{m}|{s}|{got[m][i]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
