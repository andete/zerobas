# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: black-box measurement only: both machines run the same BASIC program; the screen's text is read.
"""Which line counts as the current one after a bad DATA item (`READ A` on text) and RESUME [NEXT]: the line number of a
later error, of STOP, after GOSUB, FOR and GOTO on the same line. Each case is a program; the screens are compared.
  python3 evidence/data_error_line.py [REFERENCE OURS]
"""
import os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, "..", "probes", "lib"))
import omsx_preflight, probe_tmp
t = tempfile.mkdtemp(prefix="zb_dline_"); ms = sys.argv[1:3] or ["Philips_VG_8020", "zerobas_MSX1_EU"]
N = "90 ?ERR;ERL;:RESUME NEXT"; R = "90 ?ERR;ERL;:IF ERR=2 THEN RESTORE 80:RESUME ELSE RESUME NEXT"; D = "80 DATA 7,8"; X = "95 DATA QQ"
C = {
 "error behind it": ["20 RESTORE 95:READ A:ERROR 5:ERROR 6", "30 ERROR 7:END", N, X],
 "RESUME": ["20 RESTORE 95", "25 READ A:?A;:ERROR 5", "30 ERROR 7:END", D, R, X],
 "RESUME, READ inside the line": ["20 RESTORE 95", "25 ?1;:READ A:?A;:ERROR 5", "30 ERROR 7:END", D, R, X],
 "RESUME line": ["20 RESTORE 95:READ A", "30 ERROR 7:END", "90 ?ERR;ERL;:IF ERR=2 THEN RESUME 30 ELSE END", X],
 "STOP": ["20 RESTORE 95:READ A:STOP:ERROR 5", "30 ERROR 7:END", N, X],
 "STOP, CONT": ["20 RESTORE 95:READ A:STOP:ERROR 5", "30 ERROR 7:END", N, X, "=CONT"],
 "GOSUB": ["20 RESTORE 95:READ A:GOSUB 60:ERROR 5", "30 ERROR 7:END", "60 ERROR 8:RETURN", N, X],
 "FOR": ["20 RESTORE 95:READ A:FOR I=1 TO 2:ERROR 5:NEXT:ERROR 6", "30 ERROR 7:END", N, X],
 "FOR, NEXT elsewhere": ["20 RESTORE 95:READ A:FOR I=1 TO 2:ERROR 5", "30 NEXT:ERROR 7:END", N, X],
 "GOTO on": ["20 RESTORE 95:READ A:GOTO 60", "30 ERROR 7:END", "60 ERROR 8:END", N, X],
 "GOTO past the DATA": ["20 RESTORE 95:READ A:GOTO 99", "30 ERROR 7:END", N, X, "99 ERROR 9:END"],
 "GOTO back": ["12 IF B THEN ERROR 4:END", "20 B=1:RESTORE 95:READ A:GOTO 12", "30 ERROR 7:END", N, X],
 "DATA first, GOTO between": ["5 DATA QQ", "12 IF B THEN ERROR 4:END", "20 B=1:READ A:GOTO 12", "30 ERROR 7:END", N],
 "DATA first, GOTO on": ["5 DATA QQ", "20 READ A:GOTO 60", "30 ERROR 7:END", "60 ERROR 8:END", N],
 "DATA first, GOTO itself": ["5 DATA QQ", "12 B=B+1:IF B=3 THEN END ELSE ERROR 4:READ A:GOTO 12", N],
 "DATA first, GOSUB": ["5 DATA QQ", "20 READ A:GOSUB 60:ERROR 5", "30 ERROR 7:END", "60 ERROR 8:RETURN", N],
 "GOTO a missing line": ["20 RESTORE 95:READ A:GOTO 61", "30 ERROR 7:END", N, X],
 "IF ELSE": ["20 RESTORE 95:READ A:IF 0 THEN 60 ELSE ERROR 5", "30 ERROR 7:END", N, X],
 "good READ behind it": ["20 RESTORE 95:READ A:RESTORE 80:READ A:ERROR 5", "30 ERROR 7:END", D, N, X],
 "TRON": ["20 RESTORE 95:READ A:TRON:?1;:GOTO 30", "30 TROFF:ERROR 7:END", N, X],
 "LIST .": ["20 RESTORE 95:READ A:END", N, X, "=LIST."],
 "LIST . after the next error": ["20 RESTORE 95:READ A:ERROR 5:END", N, X, "=LIST."],
 "typed READ": ["=10", X, "=READ A:PRINT 1"],
 "typed READ, CONT": ["=10", X, "=READ A:PRINT 1", "=CONT"],
 "typed READ, trapped": ["20 END", N, X, "=READ A:ERROR 5:PRINT 1"],
 "REM behind it": ["20 RESTORE 95:READ A:REM X", "30 ERROR 7:END", N, X, "99 ERROR 9:END"],
 "' behind it": ["20 RESTORE 95:READ A 'X", "30 ERROR 7:END", N, X, "99 ERROR 9:END"],
 "a skipped ELSE": ["20 RESTORE 95:READ A:IF 1 THEN ?1; ELSE ?2;", "30 ERROR 7:END", N, X, "99 ERROR 9:END"],
 "DATA first, a skipped ELSE": ["5 DATA QQ", "12 ERROR 4", "20 READ A:IF 1 THEN ?1; ELSE ?2;", "30 ERROR 7:END", N],
 "DATA first, REM": ["5 DATA QQ", "12 ERROR 4", "20 READ A:REM", "30 ERROR 7:END", N],
 "DATA in the line itself": ["20 READ A:?1;:DATA QQ", "30 ERROR 7:END", N],
 "last line, REM": ["20 GOTO 97", N, X, "97 READ A:REM"],
 "no handler": ["=10", "20 RESTORE 95:READ A", X, "=CONT"],
 "second error in the handler": ["20 RESTORE 95:READ A", "90 ?ERR;ERL;:ERROR 9", X],
 "string READ": ["20 RESTORE 95:READ A$,B:ERROR 5", "30 END", N, "95 DATA A,QQ"],
 "last line": ["20 RESTORE 95:READ A", N, X],
}
def run(a):
    k, m = a; P = C[k]; L = ["SCREEN0:WIDTH39:KEYOFF"]
    if "=10" not in P: L.append("10 ONERRORGOTO90")
    L += [l for l in P if l[0] != "="] + ["CLS:RUN"] + [l[1:] for l in P if l[0] == "=" and l != "=10"]
    o = ("set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off\nafter realtime 80 exit\nset ::t 9\n"
         'proc cap {} { set s ""; for {set c 0} {$c<480} {incr c} { append s [format %02x [vpeek $c]] }; puts stderr "@@$s"; exit }\n')
    for l in L:
        e = l.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("[", "\\[")
        o += 'after time $::t [list type "%s"]; after time [expr {$::t+%g}] [list type "\\r"]; incr ::t %d\n' % (e, len(l) / 14 + 1, int(len(l) / 14) + 3)
    f = f"{t}/{list(C).index(k)}_{m}.tcl"; open(f, "w").write(o + "after time [expr {$::t+4}] cap\n")
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", f]), capture_output=True, text=True).stderr
    h = next((l[2:] for l in r.split("\n") if l.startswith("@@")), "")
    b = bytes.fromhex(h); s = "".join(chr(x) if 32 <= x < 127 else "." for x in b)
    s = " / ".join(x for x in (s[i:i + 40].strip() for i in range(0, 480, 40)) if x and x not in ("Ok", "ZB", "."))
    return a, s
with ThreadPoolExecutor(5) as p: V = dict(p.map(run, [(k, m) for k in C for m in ms]))
d = 0
print("# command: python3 evidence/data_error_line.py " + " ".join(ms))
for k in C:
    a, b = V[k, ms[0]], V[k, ms[-1]]; d += a != b
    print("==" if a == b else "<<", k, "=>", a if a == b else a + "  ||  " + b)
print(d, "differ of", len(C))
