#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: a BASIC program of our own, real key presses, the published cell INTFLG ($FC9B) and what the program prints. No ROM is read.
"""STOP pressed while a program waits for a key: is it paused after the key?

    python3 probes/bios/stopwait_probe.py --record                four originals, to evidence/stopwait_probe.out
    python3 probes/bios/stopwait_probe.py --check [MACHINE...]    ours against them

In each row the program starts to wait; STOP is pressed after 1 second, the space bar after 3 and 5, Return after 7. INTFLG is noted twice a wait: at 2 seconds and
2 seconds behind the key that ends the wait. `paused`: the two PRINTs behind the wait took longer than 2 seconds. The question for the other disk of a single drive is a wait too."""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(R, d) for d in ("probes/lib", "tools")]
import msxrun  # noqa: E402

REFS = ["National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]
OUT = os.path.join(R, "evidence", "stopwait_probe.out")
WAITS = [("INPUT$(1)", "A$=INPUT$(1)", 5), ("INPUT$(2)", "A$=INPUT$(2)", 7), ("LINE INPUT", "LINE INPUT A$", 9), ("CHGET", "A=USR(0)", 5),
         ("KILBUF, CHGET", "A=USR1(0):A=USR(0)", 5), ("question for B", "A=DSKF(2)", 5), ("question for A", "A=DSKF(1)", 5)]
KEYS = """proc wk_l {} { foreach {x n} [regexp -all -inline {GO([0-9]+)} [get_screen]] { if {$n > $::wk_n} { set ::wk_n $n;
 foreach {t r m} {1 7 16 3 8 1 5 8 1 7 7 128} { after time $t "keymatrixdown $r $m"; after time [expr $t+.15] "keymatrixup $r $m" };
 foreach t [list 2 [lindex $::wk_t $n]] { after time $t { mr_note [format {%d,} [peek 0xFC9B]] } } } }; after time 0.2 wk_l }""".replace("\n", "")


def machine(name):
    prog = ["10 SCREEN 0:WIDTH 37:KEY OFF:DEFUSR=&H9F:DEFUSR1=&H156:DIM U(9)"]
    for i, (_, wait, _) in enumerate(WAITS, 1):
        prog += [f'{i * 20} FOR I=1 TO 500:NEXT:CLS:PRINT"GO{i}":S=TIME:{wait}', f"{i * 20 + 5} T=TIME:PRINT 1;:PRINT 2:U({i})=TIME-T",
                 f'{i * 20 + 8} IF TIME-S<660 THEN {i * 20 + 8} ELSE A$=INKEY$:IF A$<>"" THEN {i * 20 + 8}']
    prog += [f"900 FOR I=1 TO {len(WAITS)}:LPRINT U(I)>100:NEXT"]
    start = "!set ::wk_n 0; set ::wk_t {0 %s}; %s; wk_l" % (" ".join(str(t) for *_, t in WAITS), KEYS)
    s = msxrun.session(name, [start, 'RUN"P.BAS"'], limit=300, silent=25, disks={"a": msxrun.disk({"P.BAS": "\r\n".join(prog) + "\r\n"})})
    cells, paused = re.findall(r"\d+", s.notes), bytes(s.printer).decode("latin1").split()
    if len(paused) != len(WAITS) or len(cells) != 2 * len(WAITS):
        return "no full answer"
    return "; ".join(f"{w}: INTFLG {cells[2 * i]} then {cells[2 * i + 1]}, {'paused' if paused[i] != '0' else 'not paused'}" for i, (w, *_) in enumerate(WAITS))


def main(argv):
    record = argv[:1] == ["--record"]
    names = REFS if record else argv[1:] or OURS
    with ThreadPoolExecutor(4) as pool:
        got = dict(zip(names, pool.map(machine, names)))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/bios/stopwait_probe.py --record\n" + "".join(f"{m}: {a}\n" for m, a in got.items()))
    want = {line.split(": ", 1)[1].rstrip("\n") for line in open(OUT) if line[0] != "#"}
    bad = 0
    for m, a in got.items():
        right = a in want and a != "no full answer"
        bad += not right
        print(f"{'ok   ' if right else 'WRONG'} {m}: {a}")
    return bad > 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
