#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which published cells hold the state of a run: the line that runs, a typed line, where CONT goes on, the line of an error.

CLEAN-ROOM: black box. Read are the values of published RAM cells and the text on the screen, after lines are typed.
Some steps POKE such a cell first, to see whether the interpreter goes by it. No ROM byte is read.

usage: runcells_probe.py [MACHINE ...] [=GROUP ...]
"""
import concurrent.futures as cf, os, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib", "probes")]
import probe_tmp, omsx_preflight  # noqa: E401,F401
MACHINES = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "zerobas_MSX1_EU_DISK"]
CELLS = {"CURLIN": 0xF41C, "SAVTXT": 0xF6AF, "OLDLIN": 0xF6BE, "OLDTXT": 0xF6C0, "ERRLIN": 0xF6B3, "ERRTXT": 0xF6B7, "DOT": 0xF6B5}
P = ["NEW", "10 A=1:STOP:B=2", "20 END:C=3", "30 REM"]
STOPKEY = "<CTRL-STOP>"
PRE = ""  # Tcl for the start of a session; it may collect a string in H, emptied at each step
EXTRA = ""  # Tcl text behind the cells
GROUPS = {
    "stop, END, the end": P + ["RUN", "PRINT 1", "STOP", "NEXT", "CONT", "CONT", "CONT", "CONT"],
    "what ends CONT": P + ["RUN", "CLEAR", "CONT", "RUN", "20 END", "CONT", "RUN", "MAXFILES=1", "CONT", "RUN", "NEW", "CONT"],
    "OLDTXT poked": P + ["RUN", "POKE &HF6C0,0:POKE &HF6C1,0", "CONT", "RUN", "POKE &HF6BE,99", "CONT",
                         "CLS:RUN", "POKE &HF6C1,0", "CONT"],
    "an error": ["NEW", "10 A=1:ERROR 5:PRINT 7", "RUN", "CONT", "5 ON ERROR GOTO 40", "40 PRINT ERL:STOP", "RUN", "CONT", "NEXT"],
    "CURLIN poked": ["NEW", "PRINT PEEK(&HF41C);PEEK(&HF41D)", "10 POKE &HF41C,99:ERROR 5", "RUN", "10 POKE &HF41C,99:STOP", "RUN",
                     "NEW", "10 PRINT 1:IF A THEN END", "20 A=1:POKE &HF41C,0:GOTO 10", "RUN", "20 A=1:GOTO 10", "RUN",
                     "10 POKE &HF41D,255:ERROR 5", "RUN", "10 POKE &HF41C,255:POKE &HF41D,255:ERROR 5", "RUN",
                     "10 POKE &HF41C,255:POKE &HF41D,255:STOP", "RUN", "CONT"],
    "the end of a line": ["NEW", "10 REM AAAA", "20 PRINT 2", "POKE &H8007,0", "RUN", "NEW", "10 IF 0=0 THEN A=1 ELSE B=256:PRINT 5", "20 PRINT 2", "RUN",
                          "NEW", "10 A=1:DATA AAAA", "20 PRINT 3", "RUN"],
    "nothing to run": ["NEW", "RUN", "CONT", "GOTO 10", "CONT", "10 A=1", "GOTO 10", "CONT", "GOSUB 10", "CONT"],
    "TRON": ["NEW", "10 A=1:STOP:A=2", "20 A=3", "TRON", "RUN", "CONT", "10 ON ERROR GOTO 40", "20 IF B=0 THEN ERROR 5", "30 END", "40 B=1:RESUME", "RUN",
             "40 B=1:RESUME NEXT", "RUN", "30 GOTO 30", "RUN", STOPKEY, "TROFF"],
    "TRON and a trap": ["NEW", "10 ON INTERVAL=30 GOSUB 90:INTERVAL ON", "300 FOR I=1 TO 400:NEXT", "310 A=1", "320 IF B=0 THEN 310", "330 END", "90 B=1:INTERVAL OFF:RETURN",
                        "TRON", "RUN", "TROFF", "300 REM", "310 GOTO 310", "90 STOP", "RUN", "CONT", STOPKEY],
    "a trap at a program's end": ["NEW", "10 ON INTERVAL=1 GOSUB 90:GOTO 100", "90 C=A+1:INTERVAL OFF:RETURN", "100 INTERVAL ON:A=1.1^1.1^1.1^1.1^1.1^1.1", "RUN", "PRINT C",
                                  "110 A=99", "RUN", "PRINT C", "TRON", "RUN", "TROFF"],
    "the key": ["NEW", "10 GOTO 10", "RUN", STOPKEY, "CONT", STOPKEY, "10 INPUT A", "RUN", STOPKEY, "CONT", STOPKEY],
}


def run(job, pre=None):
    m, g = job
    td = tempfile.mkdtemp(); out = td + "/o"; steps = GROUPS[g]
    keys = " ".join("STOP" if s == STOPKEY else (s + "\r").encode().hex() for s in steps)
    vals = " ".join(f"{k}=[format %02X%02X [peek {a + 1}] [peek {a}]]" for k, a in CELLS.items()) + EXTRA
    tcl = f'''set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; after realtime 60 exit; {PRE if pre is None else pre}
set o [open {{{out}}} w]; set i 0; set L {{{keys}}}
proc txt {{}} {{ set b [expr {{[peek 0xF922]+256*[peek 0xF923]}}]; set w [expr {{[peek 0xFCAF]==0 ? ([peek 0xF3B0]>40 ? 80 : 40) : 32}}]; set r {{}}
  for {{set y 0}} {{$y<24}} {{incr y}} {{ set s ""; for {{set x 0}} {{$x<$w}} {{incr x}} {{ set c [vpeek [expr {{$b+$y*$w+$x}}]]
    append s [expr {{$c>32 && $c<127 ? [format %c $c] : " "}}] }}; set s [string trim $s]; if {{$s ne ""}} {{ lappend r $s }} }}
  return [join [lrange $r end-4 end-1] " / "] }}
proc nxt {{}} {{ if {{$::i}} {{ puts $::o "{vals}\\t[txt]"; flush $::o }}
  if {{$::i>=[llength $::L]}} {{ close $::o; exit }}; set ::H {{}}; set k [lindex $::L $::i]; incr ::i
  if {{$k eq "STOP"}} {{ keymatrixdown 6 2; keymatrixdown 7 16; after time 0.3 {{ keymatrixup 7 16; keymatrixup 6 2 }} }} else {{ type [binary format H* $k] }}
  after time [expr {{4 + [string length $k]/20 + ($k eq "52554E0d" || $k eq "52554e0d" ? 9 : 0)}}] nxt }}
after time 20 {{ type "\\r"; after time 4 nxt }}
'''
    f = td + "/s.tcl"; open(f, "w").write(tcl)
    home = td + "/home"; os.mkdir(home); user = os.path.expanduser("~/.openMSX")
    os.symlink(os.environ.get("OPENMSX_USER_DATA") or user + "/share", home + "/share")
    if os.path.isdir(f"{user}/persistent/{m}"): shutil.copytree(f"{user}/persistent/{m}", f"{home}/persistent/{m}")
    env = {k: v for k, v in os.environ.items() if k != "OPENMSX_USER_DATA"}
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", f]), env=dict(env, OPENMSX_HOME=home), capture_output=True, text=True, timeout=150)
    L = open(out).read().split("\n")[:-1] if os.path.exists(out) else []
    return L if len(L) == len(steps) else L + ["INCOMPLETE " + r.stderr[-300:]]


def main():
    only = [a[1:] for a in sys.argv[1:] if a[0] == "="]
    for g in list(GROUPS):
        if only and g not in only: del GROUPS[g]
    ms = [a for a in sys.argv[1:] if a[0] != "="] or MACHINES
    print(f"# command: python3 evidence/{os.path.basename(sys.argv[0])} " + " ".join(f"'{a}'" if " " in a else a for a in sys.argv[1:]))
    print("# after each step: the cells (hex, high byte first), then the last lines on the screen")
    jobs = [(m, g) for g in GROUPS for m in ms]
    with cf.ThreadPoolExecutor(6) as p: R = dict(zip(jobs, p.map(run, jobs)))
    for g, steps in GROUPS.items():
        print(f"\n=== {g}")
        for i, s in enumerate(steps):
            print(f"  {s}")
            for m in ms:
                L = R[m, g]; print(f"      {m:22} {L[i] if i < len(L) else 'INCOMPLETE ' + (L[-1] if L else '')}")


if __name__ == "__main__": main()
