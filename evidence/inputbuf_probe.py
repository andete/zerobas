#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What READ, INPUT, INPUT # and LINE INPUT # leave in the line buffer (BUF, $F55E) and in FLGINP ($F6A6).

CLEAN-ROOM: black box. A BASIC program runs; behind each statement it calls USR on a RET of its own at $E000, and there the
script reads the published work area: BUFMIN to BUF+14, and FLGINP. No ROM byte is read. The tape is one the same run recorded.

usage: inputbuf_probe.py [MACHINE ...]
"""
import concurrent.futures as cf, os, subprocess, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_preflight, omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
MACHINES = ["Philips_VG_8020", "Philips_NMS_8250", "zerobas_MSX1_EU"]
WHAT = ["(rewind)", "READ A(USR(1))", "READ B = 5", "READ B$ = HELLO", "INPUT A(USR(4))", "INPUT C,C$ : 7,KL", 'INPUT C$ : "M,N" ', "LINE INPUT C$ : O,P",
        "INPUT#1,A = 12", "INPUT#1,A$ = AB", 'INPUT#1,A$ = "Q,R" ', "INPUT#1,A$ = XYZ", "LINE INPUT#1,A$ = U,V W", "INPUT#1,A = 3 behind blanks", "INPUT#1,A$ = empty"]
PROG = ['1CLEAR200,&HE000:POKE&HE000,201:DEFUSR=&HE000:DIMA(9)', '2DATA 3,5,HELLO', '3Q$=CHR$(34):OPEN"CAS:T"FOROUTPUTAS#1', '4PRINT#1,"12,AB,"Q$"Q,R"Q$" ,XYZ"',
        '5PRINT#1,"U,V W":PRINT#1,"  3 ,,":CLOSE:X=USR(0)', '6READA(USR(1)):READB:X=USR(2)', '7READB$:X=USR(3)', '8INPUTA(USR(4)):INPUTC,C$:X=USR(5)', '9INPUTC$:X=USR(6)',
        '10LINEINPUTC$:X=USR(7)', '11OPEN"CAS:T"FORINPUTAS#1:INPUT#1,A:X=USR(8)', '12INPUT#1,A$:X=USR(9):INPUT#1,A$:X=USR(10)', '13INPUT#1,A$:X=USR(11)', '14LINEINPUT#1,A$:X=USR(12)',
        '15INPUT#1,A:X=USR(13):INPUT#1,A$:X=USR(14)']
TYPED = {3: "9\r", 4: "7,KL\r", 5: '"M,N" \r', 6: "O,P\r"}   # behind which statement each answer is typed


def run(m):
    td = tempfile.mkdtemp(); out = td + "/o"
    s = [f'''set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; after realtime 60 exit
set o [open {{{out}}} w]; fconfigure $o -buffering line; set n 0
cassetteplayer new {{{td}/t.wav}}
proc hit {{}} {{ set h ""; for {{set k 0xF55D}} {{$k<0xF56D}} {{incr k}} {{ append h [format "%02x " [peek $k]] }}
  puts $::o "$::n $h| [format %02x [peek 0xF6A6]]"
  if {{$::n==0}} {{ cassetteplayer rewind; cassetteplayer play }}
''' + "\n".join('  if {$::n==%d} { after time 1.5 {type "%s"} }' % (k, v.replace('"', '\\"').replace("\r", "\\r")) for k, v in TYPED.items()) + '''
  if {$::n==14} { after time 1 exit }
  incr ::n }
''', omsx_repl.key_proc()]
    t = 8.0 if m.startswith("zerobas") else 14.0
    s.append('after time %g {__key "\\r"}' % (t - 1))
    for x in PROG + ["RUN"]:
        while x:
            s.append("after time %g {__key {%s}}" % (t, x[:36])); x, t = x[36:], t + .4
        s.append('after time %g {__key "\\r"}' % t); t += .5
    s.append("after time %g {debug set_bp 0xE000 {} hit}" % (t - .7))
    f = td + "/s.tcl"; open(f, "w").write("\n".join(s))
    env = dict(os.environ, OPENMSX_HOME=td); env.setdefault("OPENMSX_USER_DATA", os.path.expanduser("~/.openMSX/share"))
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", m, "-script", f]), env=env, capture_output=True, text=True)
    return open(out).read().split("\n")[:-1]


if __name__ == "__main__":
    ms = sys.argv[1:] or MACHINES
    with cf.ThreadPoolExecutor(3) as ex:
        got = dict(zip(ms, ex.map(run, ms)))
    print("# command: python3 evidence/inputbuf_probe.py", *ms)
    print("# behind each statement: BUFMIN ($F55D) .. BUF+14 | FLGINP ($F6A6)")
    for i, w in enumerate(WHAT):
        for m in ms:
            r = [x for x in got[m] if x.split(" ")[0] == str(i)]
            print(f"{w if m == ms[0] else '':28} {m:18} {r[0].split(' ', 1)[1] if r else '-'}")
