#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""diskdevname_probe.py -- names with a device in the disk's statements: which error?

    python3 evidence/diskdevname_probe.py [MACHINE...]        the answers of the references
    python3 evidence/diskdevname_probe.py --check MACHINE...  those machines against the recorded answers

KILL, FILES and the first name of NAME and COPY refuse the name of a device BASIC knows with 62 (Bad drive name), one it does not know with 56
(Bad file name). The turbo R knows CAS:, though it has no cassette. NAME looks for its first file before the second name: 70 without a disk. FIELD on such a device's file is 5 whatever
its mode. CLEAN-ROOM: typed programs in, the text screen out.
"""
import concurrent.futures, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
OUT = os.path.join(ROOT, "evidence", "diskdevname_probe.out")
REFS = ["REF_VG_8020_NMS_1200", "National_CF-3300", "Sony_HB-F700P", "Panasonic_FS-A1GT"]
NAMES = ["CAS:P", "CAS:", "GRP:P", "LPT:", "crt:x", ":P", "P:", "AB:P", "XYZW:P", "LONGNAME:P", "LONGNAMEX:P", "A.B:P", "C:P", "1:P", "A:B:C", "AB?:P", "CA S:P", " :P",
         "P:Q.R", "CAS", "A:CAS:X", ""]
STATEMENTS = ['KILL"%s"', 'FILES"%s"', 'NAME"%s" AS "Q"', 'NAME"P" AS "%s"', 'COPY"%s" TO "Q"']
FIELDS = ['10 MAXFILES=3:ON ERROR GOTO 90:OPEN"CRT:" FOR OUTPUT AS #1:OPEN"GRP:" AS #2:OPEN"LPT:" FOR OUTPUT AS #3', "20 FIELD#1,2 AS A$", "30 FIELD#2,2 AS A$", "40 FIELD#3,2 AS A$", "50 END",
          "90 PRINT ERR;:RESUME NEXT", "CLS:RUN"]
CASES = [(s, ["10 ON ERROR GOTO 90:GOTO 100", "90 PRINT ERR;:RESUME NEXT"] + [f"{100 + 10 * i} {s % n}" for i, n in enumerate(NAMES)] + ["CLS:RUN"]) for s in STATEMENTS] + [("FIELD", FIELDS)]


def run(job):
    machine, i = job
    td = tempfile.mkdtemp(prefix="diskdevname_")
    out, tcl = os.path.join(td, "o"), os.path.join(td, "s.tcl")
    keys = []
    for ln in CASES[i][1]:
        b = (ln + "\r").encode()
        keys += [b[k:k + 30] for k in range(0, len(b), 30)]
    with open(tcl, "w") as f:
        f.write("set throttle off\nset ::k {" + " ".join("{" + " ".join(map(str, x)) + "}" for x in keys) + "}\n" + omsx_repl.key_proc() + f"set ::out {{{out}}}\n" + """
proc __put {b} { set s {}; foreach c $b { append s [format %c $c] }; __key $s }
proc __empty {} { expr {[debug read memory 0xF3F8]==[debug read memory 0xF3FA] && [debug read memory 0xF3F9]==[debug read memory 0xF3FB]} }
proc __go {k} {
  if {$k >= [llength $::k]} { after time 45 __cap; return }
  if {![__empty]} { after time 0.1 "__go $k"; return }
  __put [lindex $::k $k]; after time 0.35 "__go [expr {$k+1}]" }
proc __cap {} { set f [open $::out w]; puts $f [get_screen]; close $f; exit }
after time 13 {__key "\\r"}
after time 17 {__key "SCREEN 0:WIDTH 40:KEY OFF:CLS\\r"}
after time 19 {__go 0}
""")
    try:
        subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-command", "set renderer none; set sound_driver null", "-script", tcl]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=55)
    except subprocess.TimeoutExpired:
        print(f"{machine}: stopped after 55 s, incomplete", file=sys.stderr)
    t = open(out, encoding="utf-8", errors="replace").read().split() if os.path.exists(out) else ["(nothing)"]
    return " ".join(x for x in t if x not in ("Ok", "ZB"))


def main():
    args = sys.argv[1:]
    check = args[:1] == ["--check"]
    machines = args[1:] if check else args or REFS
    jobs = [(m, i) for m in machines for i in range(len(CASES))]
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        res = dict(zip(jobs, ex.map(run, jobs)))
    if not check:
        print("names: " + " ".join(repr(n) for n in NAMES))
        for i, (s, _) in enumerate(CASES):
            for m in machines: print(f"{s:18s} | {m:20s} | {res[m, i]}")
        return 0
    want = {}
    for ln in open(OUT, encoding="utf-8"):
        if ln.count(" | ") == 2: s, _, r = ln.rstrip("\n").split(" | "); want.setdefault(s.strip(), set()).add(r)
    bad = 0
    for m in machines:
        d = [(s, res[m, i]) for i, (s, _) in enumerate(CASES) if res[m, i] not in want[s]]
        for s, g in d: print(f"{m}: {s}\n  got  {g}\n  want {' or '.join(sorted(want[s]))}")
        print(f"{'FAIL' if d else 'PASS'} {m}: {len(CASES) - len(d)} of {len(CASES)} statements as on the references")
        bad += len(d)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
