#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What stands on the machine stack while FOR works out its start, limit and step.

CLEAN-ROOM: black box. A program calls USR on a RET of its own at $E000 in each place, and there the script reads the stack from SP up to
the frame before (SAVSTK, $F6B1), which is RAM, and the published cells CURLIN and TEMP2. No ROM byte is read.

usage: forbuild_probe.py [MACHINE ...]
"""
import concurrent.futures as cf, os, subprocess, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_preflight, omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
MACHINES = ["Philips_VG_8020", "Philips_NMS_8250", "zerobas_MSX1_EU"]
PROG = ["1CLEAR200,&HE000:POKE&HE000,201:DEFUSR=&HE000:J=0:K%=0:A=USR(0)",
        "258FORJ=USR(1)TOUSR(2)STEPUSR(3):A=USR(4)", "259FORK%=USR(5)TOUSR(6)STEPUSR(7):A=USR(8)", "260END"]
WHAT = ["a plain statement", "FOR J: the start", "FOR J: the limit", "FOR J: the step", "in the loop", "FOR K%: the start", "FOR K%: the limit", "FOR K%: the step",
        "in both loops"]


def run(m):
    td = tempfile.mkdtemp()
    out = td + "/o"
    s = [f'''set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; after realtime 50 exit
set o [open {{{out}}} w]; fconfigure $o -buffering line; set n 0
proc w {{a}} {{ expr {{[peek $a] + 256*[peek [expr {{$a+1}}]]}} }}
proc hit {{}} {{ set h ""; set sp [reg SP]; set top [expr {{[w 0xF674]}}]
  for {{set k $sp}} {{$k<$top && $k<$sp+90}} {{incr k}} {{ append h [format "%02x " [peek $k]] }}
  puts $::o "[format %d [expr {{$top-$sp}}]] [format %04x [w 0xF6C2]] $h"
  incr ::n; if {{$::n=={len(WHAT)}}} exit }}''', omsx_repl.key_proc()]
    t = 8.0 if m.startswith("zerobas") else 14.0
    s.append('after time %g {__key "\\r"}' % (t - 1))
    for x in PROG + ["RUN"]:
        for i in range(0, len(x), 30):
            c = x[i:i + 30].replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("[", "\\[")
            s.append('after time %g {__key "%s"}' % (t, c + ("\\r" if i + 30 >= len(x) else "")))
            t += 1.2
    s.append("after time %g {debug set_bp 0xE000 {} hit}" % (t - 1.3))
    f = td + "/s.tcl"
    open(f, "w").write("\n".join(s))
    env = dict(os.environ, OPENMSX_HOME=td)
    env.setdefault("OPENMSX_USER_DATA", os.path.expanduser("~/.openMSX/share"))
    p = subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", m, "-script", f]), env=env, capture_output=True, text=True)
    return (open(out).read().split("\n")[:-1] if os.path.exists(out) else []) or [p.stderr[-300:]]


def main():
    machines = sys.argv[1:] or MACHINES
    print(" ".join(["# command: python3 evidence/forbuild_probe.py"] + sys.argv[1:]))
    print("# STKTOP - SP, VARTAB, then the stack from SP up")
    with cf.ThreadPoolExecutor(3) as ex:
        got = dict(zip(machines, ex.map(run, machines)))
    for i, w in enumerate(WHAT):
        print(w)
        for m in machines:
            print(f"    {m:18} {got[m][i] if i < len(got[m]) else 'INCOMPLETE'}")


if __name__ == "__main__":
    main()
