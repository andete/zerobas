#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Where a file on tape keeps its state: its block's header and buffer, after every step of writing and reading one.

CLEAN-ROOM: black box. BASIC lines are typed; read are the file's block in RAM (the header and the first bytes of its
buffer), PTRFIL, PRTFLG, CASPRV and the text on the screen. The tape is one that the same machine has just recorded. No ROM byte is read.

usage: tapecells_probe.py [MACHINE ...]
       tapecells_probe.py --check [MACHINE]     (tapecells-acceptance: ours against the references' answers in EXPECT)
"""
import concurrent.futures as cf, os, subprocess, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_preflight  # noqa: E402
MACHINES = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "zerobas_MSX1_EU_DISK"]
# (seconds to wait, what is typed; "!" = a command for the recorder)
GROUPS = {
  "a file of two blocks": [
    (3, "!new"), (4, "CLEAR 600"), (15, 'OPEN"CAS:T"FOR OUTPUT AS#1'), (3, 'PRINT#1,"abc";'), (3, 'PRINT#1,STRING$(250,"d");'), (3, 'PRINT#1,"ef";'), (12, 'PRINT#1,"g";'),
    (3, 'PRINT#1,"h"'), (3, 'PRINT#1,"ij,kl"'), (12, "CLOSE"), (3, "!rewind"), (30, 'OPEN"CAS:T"FOR INPUT AS#1'), (12, "PRINT EOF(1)"), (4, "PRINT INPUT$(1,#1);EOF(1)"), (3, "PRINT INPUT$(2,#1)"),
    (3, 'A$=INPUT$(250,#1):PRINT RIGHT$(A$,1);"."'), (3, "PRINT INPUT$(1,#1)"), (3, "PRINT INPUT$(1,#1)"), (12, "PRINT EOF(1)"), (4, "PRINT INPUT$(1,#1)"), (12, "INPUT#1,A$:PRINT A$"), (4, "INPUT#1,A$:PRINT A$"),
    (4, "PRINT EOF(1)"), (4, "INPUT#1,A$:PRINT A$"), (4, "PRINT EOF(1)"), (4, "INPUT#1,A$:PRINT A$"), (4, "PRINT EOF(1)"), (4, "PRINT INPUT$(1,#1)"), (4, "INPUT#1,A$"), (4, "CLOSE"),
  ],
  # a lone LF, a zero byte, a CR without an LF
  "control characters": [
    (3, "!new"), (4, "CLEAR 600"), (15, 'OPEN"CAS:T"FOR OUTPUT AS#1'), (3, 'PRINT#1,"A"+CHR$(10)+"B"'), (3, 'PRINT#1,"C"+CHR$(10)+"D"'), (3, 'PRINT#1,CHR$(0)+"E"'), (3, 'PRINT#1,"F"+CHR$(13)+"G"'), (3, 'PRINT#1,CHR$(10)+"H"'), (3, 'PRINT#1,CHR$(0)+"I"'),
    (12, "CLOSE"), (3, "!rewind"), (30, 'OPEN"CAS:T"FOR INPUT AS#1'), (12, "LINE INPUT#1,A$:PRINT LEN(A$)"), (4, "INPUT#1,A$:PRINT LEN(A$)"), (4, "PRINT EOF(1);ASC(INPUT$(1,#1))"), (4, "INPUT#1,A$:PRINT A$"),
    (4, "LINE INPUT#1,A$:PRINT A$"), (4, "LINE INPUT#1,A$:PRINT A$"), (4, "INPUT#1,A$:PRINT LEN(A$)"), (4, "LINE INPUT#1,A$:PRINT LEN(A$)"), (4, "PRINT EOF(1)"), (4, "CLOSE"),
  ],
  "zero bytes": [
    (3, "!new"), (4, "CLEAR 600"), (15, 'OPEN"CAS:T"FOR OUTPUT AS#1'), (4, 'FOR I=1 TO 2:PRINT#1,CHR$(0)+"I":PRINT#1,"A"+CHR$(0)+"B":PRINT#1,"C"+CHR$(0):NEXT'), (4, 'PRINT#1,CHR$(34);"Q";CHR$(0);"R";CHR$(34)'), (12, "CLOSE"),
    (3, "!rewind"), (30, 'OPEN"CAS:T"FOR INPUT AS#1'), (12, "FOR I=1 TO 3:LINE INPUT#1,A$:PRINT LEN(A$);:NEXT"), (5, "FOR I=1 TO 4:INPUT#1,A$:PRINT LEN(A$);:NEXT"),
  ],
}


def run(job):
    m, g = job; STEPS = GROUPS[g]
    td = tempfile.mkdtemp(); out = td + "/o"
    st = " ".join(f"{{{w} {k[1:] if k[:1] == '!' else '-'} {(k + chr(13)).encode().hex()}}}" for w, k in STEPS)
    tcl = f'''set save_settings_on_exit false; set renderer none; set throttle off; after realtime 50 exit
set o [open {{{out}}} w]; set i 0; set L {{{st}}}
proc w {{a}} {{ expr {{[peek $a]+256*[peek [expr {{$a+1}}]]}} }}
proc txt {{}} {{ set b [w 0xF922]; set n [expr {{[peek 0xFCAF]==0 ? 40 : 32}}]; set r {{}}
  for {{set y 0}} {{$y<24}} {{incr y}} {{ set s ""; for {{set x 0}} {{$x<$n}} {{incr x}} {{ set c [vpeek [expr {{$b+$y*$n+$x}}]]
    append s [expr {{$c>=32 && $c<127 ? [format %c $c] : " "}}] }}; set s [string trim $s]; if {{$s ne "" && ![string match "color*" $s]}} {{ lappend r $s }} }}; join [lrange $r end-2 end] " / " }}
proc nxt {{}} {{ if {{$::i}} {{ set b [w [expr {{[w 0xF860]+2}}]]; set h ""; for {{set k 0}} {{$k<9}} {{incr k}} {{ append h [format "%02x " [peek [expr {{$b+$k}}]]] }}
    append h "| "; foreach k {{9 10 11 12 262 263 264}} {{ append h [format "%02x " [peek [expr {{$b+$k}}]]] }}
    puts $::o "$h| [format %02X [peek 0xFCB1]] | [format %04X [w 0xF864]] [format %02X [peek 0xF416]]\\t[txt]"; flush $::o }}
  if {{$::i>=[llength $::L]}} {{ close $::o; exit; return }}; set l [lindex $::L $::i]; set t [lindex $l 0]; set c [lindex $l 1]; set k [lindex $l 2]; incr ::i
  if {{$c eq "new"}} {{ cassetteplayer new {{{td}/t.wav}} }} elseif {{$c eq "rewind"}} {{ cassetteplayer rewind; cassetteplayer play }} else {{ type [binary format H* $k] }}
  after time $t nxt }}
after time 20 {{ type "\\r"; after time 4 nxt }}
'''
    f = td + "/s.tcl"; open(f, "w").write(tcl)
    env = dict(os.environ, OPENMSX_HOME=td); env.setdefault("OPENMSX_USER_DATA", os.path.expanduser("~/.openMSX/share"))
    p = subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", m, "-script", f]), env=env, capture_output=True, text=True)
    return (open(out).read().split("\n")[:-1] if os.path.exists(out) else []) + ([p.stderr[-300:]] if p.stderr else [])


# What the three references answer alike (tapecells_probe.out): (step -> +6 of the block, CASPRV, a part of the screen).
EXPECT = {
    "a file of two blocks": {3: ("03", "00", ""), 5: ("ff", "00", ""), 6: ("00", "00", ""), 8: ("0a", "00", ""), 11: ("00", "00", "Found:T"), 12: ("01", "61", "/ 0"), 13: ("02", "62", "a 0"), 14: ("03", "00", "bc"), 17: ("ff", "00", "f"), 18: ("00", "67", "/ 0"),
                             19: ("00", "00", "g"), 20: ("03", "00", "h"), 21: ("06", "00", "ij"), 23: ("0a", "00", "kl"), 24: ("0b", "1A", "-1"), 25: ("0b", "1A", "Input past end"), 26: ("0b", "1A", "-1"), 27: ("0b", "1A", "Input past end")},
    "control characters": {12: ("05", "00", "/ 3"), 13: ("0a", "00", "/ 2"), 14: ("0c", "00", "0  69"), 16: ("11", "47", "F"), 17: ("13", "00", "G"), 18: ("17", "00", "/ 1"), 19: ("1b", "00", "/ 1"), 20: ("1c", "1A", "-1")},
    "zero bytes": {8: ("0d", "00", "1  2  1"), 9: ("21", "00", "1  2  1  2")},
}


def check(m):
    """EXPECT's steps, and after every CLOSE no byte given back and an empty buffer"""
    bad = 0
    with cf.ThreadPoolExecutor(3) as p: got = dict(zip(GROUPS, p.map(run, [(m, g) for g in GROUPS])))
    for g, rows in EXPECT.items():
        for i, (pos, held, text) in rows.items():
            L = got[g][i] if i < len(got[g]) else ""; f = L.split("|")
            ok = len(f) == 4 and f[0].split()[6] == pos and f[2].strip() == held and text in f[3]; bad += not ok
            if not ok: print(f"FAIL {g}: {GROUPS[g][i][1]}\n     want +6 {pos}, CASPRV {held}, {text}\n     got  {L or got[g][-1:]}")
    closed = [(g, i) for g in GROUPS for i, x in enumerate(GROUPS[g]) if x[1] == "CLOSE"]
    for g, i in closed:
        f = [x.strip() for x in (got[g][i] if i < len(got[g]) else "").split("|")]
        ok = f[1:3] == ["00 00 00 00 00 00 00", "00"]; bad += not ok
        if not ok: print(f"FAIL {g}: CLOSE leaves {f[1:3]}")
    print(f"RESULT: {sum(map(len, EXPECT.values())) + len(closed)} steps, {bad} differ"); return bool(bad)


def main():
    if sys.argv[1:2] == ["--check"]: raise SystemExit(check(sys.argv[2] if sys.argv[2:] else "zerobas_MSX1_EU_DISK"))
    ms = sys.argv[1:] or MACHINES
    print("# command: python3 probes/tape/tapecells_probe.py" + "".join(" " + a for a in sys.argv[1:]))
    print("# after each step: the block of file 1, +0..+8 | its buffer's first four and last three bytes | CASPRV | PTRFIL PRTFLG, then the last lines on the screen")
    jobs = [(m, g) for g in GROUPS for m in ms]
    with cf.ThreadPoolExecutor(6) as p: R = dict(zip(jobs, p.map(run, jobs)))
    for g, steps in GROUPS.items():
        print(f"\n=== {g}")
        for i, (_, s) in enumerate(steps):
            print(f"  {s}")
            for m in ms: L = R[m, g]; print(f"      {m:22} {L[i] if i < len(L) else 'INCOMPLETE ' + (L[-1] if L else '')}")


if __name__ == "__main__": main()
