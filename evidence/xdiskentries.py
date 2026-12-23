#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which addresses in MS-BASIC a real disk ROM calls, and what each call takes and gives.

  python3 evidence/xdiskentries.py calls [MACHINE...]   the addresses per disk statement, and each program's screen
  python3 evidence/xdiskentries.py regs PROGRAM...      the registers and work-area cells at each call and at its return

The disk programs of `make loader-acceptance` and a few with the other disk statements run from AUTOEXEC.BAS.

CLEAN-ROOM: reference machines as black boxes. One breakpoint at the published BIOS entry CALBAS ($0159), one at the return
address on the stack; registers, published work-area cells and the BASIC text of our own programs are read. No ROM byte is.
"""
import collections
import concurrent.futures as cf
import os
import re
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "lib"), os.path.join(REPO, "probes", "basic")]
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402
import basic_probe_loader as loader  # noqa: E402

MACHINES = ["REF_VG_8020_NMS_1200", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F500", "Sony_HB-F700P"]
PROGRAMS = {k: v for k, v in loader.DISKS.items() if k not in ("copybig", "text")}
PROGRAMS["chan"] = {"AUTOEXEC.BAS": loader.bas(
    'SCREEN 0:WIDTH 40', 'MAXFILES=2:OPEN "T.TXT" FOR OUTPUT AS #1:PRINT #1,"AB";CHR$(13);"C,D":CLOSE',
    'OPEN "T.TXT" FOR INPUT AS #1:LINE INPUT #1,A$:INPUT #1,B$,C$:PRINT EOF(1);LOF(1);LOC(1):CLOSE',
    'OPEN "T.TXT" FOR APPEND AS #1:PRINT #1,"X":CLOSE', 'PRINT DSKF(0)', 'NAME "T.TXT" AS "U.TXT":KILL "U.TXT"', 'GOTO 70')}
PROGRAMS["rand"] = {"AUTOEXEC.BAS": loader.bas(
    'SCREEN 0:WIDTH 40', 'OPEN "R.DAT" AS #1 LEN=8:FIELD #1,2 AS A$,4 AS B$,2 AS C$',
    'LSET A$=MKI$(5):RSET B$=MKS$(1.5):LSET C$="Z":PUT #1,1', 'GET #1,1:PRINT CVI(A$);CVS(B$);C$:CLOSE', 'GOTO 50')}
PROGRAMS["save"] = {"AUTOEXEC.BAS": loader.bas(
    'SCREEN 0:WIDTH 40', 'BSAVE "B.BIN",&HC000,&HC010:BSAVE "B.BIN",&HC000,&HC010,&HC001:BSAVE "V.BIN",0,16,S', 'SAVE "P.BAS"')}
CELLS = [(0xF864, 2, "PTRFIL"), (0xF866, 11, "FILNAM"), (0xF663, 1, "VALTYP"), (0xF661, 1, "TTYPOS"), (0xF3DC, 2, "CSRY/X")]
ENV = {k: v for k, v in os.environ.items() if k != "OPENMSX_USER_DATA"}


def start(tmp, machine, name, body):
    d = os.path.join(tmp, f"{machine}_{name}")
    os.makedirs(d)
    for f, data in PROGRAMS[name].items():
        with open(os.path.join(d, f), "wb") as out:
            out.write(data)
    with open(d + ".tcl", "w") as f:
        f.write("set renderer none; set sound_driver null; set throttle off; set power on\n" + body)
    return subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-diska", d, "-script", d + ".tcl"]),
                          capture_output=True, text=True, env=ENV).stderr


def calls(tmp, machine, name):
    err = start(tmp, machine, name, """debug set_bp 0x0159 {} {puts stderr "CALL [format %04X [reg ix]]"}
after time 26 {set o ""; for {set i 0} {$i<960} {incr i} {append o [format %02X [debug read VRAM $i]]}; puts stderr "SCR $o"; exit}
""")
    scr = re.search(r"SCR (\w+)", err)
    if not scr:
        return None, err[-160:]
    text = "".join(chr(c) if 32 <= c < 127 else " " for c in bytes.fromhex(scr[1]))
    return set(re.findall(r"CALL (\w+)", err)) - {"0159"}, " ".join(text.split())


def regs(tmp, machine, name):
    cells = "; ".join(f'append o " {n}="; for {{set i 0}} {{$i<{k}}} {{incr i}} '
                      f'{{append o [format %02X [debug read memory [expr {{{a}+$i}}]]]}}' for a, k, n in CELLS)
    err = start(tmp, machine, name, """proc w {a} {expr {[debug read memory $a]+256*[debug read memory [expr {$a+1}]]}}
proc st {k} {set o "$k"; foreach r {af bc de hl sp} {append o " $r=[format %04X [reg $r]]"}
 """ + cells + """; puts stderr $o}
debug set_bp 0x0159 {} {set ix [format %04X [reg ix]]; st "IN  $ix"; set sp [reg sp]; set r [w $sp]
 debug set_bp -once $r "\\[reg sp\\] == [expr {$sp+2}]" "st {OUT $ix}"}
after time 26 exit
""")
    return [ln for ln in err.split("\n") if ln.startswith(("IN ", "OUT "))]


def main():
    tmp = tempfile.mkdtemp(prefix="zb_entries_")
    what, args = sys.argv[1], sys.argv[2:]
    if what == "regs":
        with cf.ThreadPoolExecutor(5) as pool:
            for n, lines in zip(args, pool.map(lambda n: regs(tmp, MACHINES[0], n), args)):
                seen = set()
                print("##", MACHINES[0], n)
                for ln in lines:
                    if ln not in seen:
                        print(ln)
                    seen.add(ln)
        return
    jobs = [(m, n) for m in args or MACHINES for n in PROGRAMS]
    with cf.ThreadPoolExecutor(6) as pool:
        got = dict(zip(jobs, pool.map(lambda j: calls(tmp, *j), jobs)))
    table = collections.defaultdict(lambda: collections.defaultdict(set))
    for (m, n), (found, text) in got.items():
        if found is None:
            print("NO READING", m, n, text)
        for a in found or ():
            table[a][n].add(m)
    machines = args or MACHINES
    for a in sorted(table):
        short = [f"{n} ({len(m)} of {len(machines)})" for n, m in table[a].items() if len(m) != len(machines)]
        print(f"${a}  {' '.join(n for n, m in table[a].items() if len(m) == len(machines))}" + (f"   not all: {', '.join(short)}" if short else ""))
    print("\nscreens")
    for n in PROGRAMS:
        texts = collections.defaultdict(list)
        for m in machines:
            texts[got[m, n][1]].append(m)
        for t, ms in texts.items():
            print(f"{n:7} {'all' if len(ms) == len(machines) else ', '.join(ms)}: {t}")


if __name__ == "__main__":
    main()
