#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What the kanji input line (CTRL+SPACE after CALL KANJI) makes of Latin letters: the table from letters to kana of the machines with a dictionary.

    python3 probes/kanji/kanjiroma_probe.py [MACHINE...] > evidence/kanjiroma_probe.out     about 25 seconds for the four of them
    python3 probes/kanji/kanjiroma_probe.py --check MACHINE...                              compare with that file

Every input of one and two letters, consonant + consonant + vowel, and some of four letters is typed into LINE INPUT, accepted with Return, and printed as codes.

CLEAN-ROOM: keys go in and the text that was typed comes out through LPRINT; no word is converted and no ROM or RAM of an original is read."""
import itertools
import os
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
A = "abcdefghijklmnopqrstuvwxyz"; V = "aiueo"; C = [c for c in A if c not in V]
T = [a for a in A] + [a + b for a in A for b in A] + [a + b + v for a in C for b in C for v in V] + ["".join(x) for x in itertools.product(("k", "t", "s", "c", "p"), ("ky", "ty", "sy", "ch", "sh", "ts", "hy", "py"), V)] + ["n" + c + "a" for c in "'-1 "] + ["nnn", "nnna", "nna", "nnka"]
T = [t for t in dict.fromkeys(T) if " " not in t]; N = 8
P = ["10 LINEINPUTA$:LPRINT\"!\";", "20 FORI=1TOLEN(A$):LPRINTHEX$(ASC(MID$(A$,I)));", "30 NEXT:LPRINT:GOTO10"]
TCL = r"""
set save_settings_on_exit false
set throttle off
set printerlogfilename {%s}
plug printerport logger
proc ro_go {k} { if {$k >= [llength $::ro_c]} { after time 1 {unplug printerport; set ro_f [open {%s} w]; puts $ro_f "@@END"; close $ro_f; exit}; return }
  __key [lindex $::ro_c $k]; after time 0.7 "ro_go [expr {$k + 1}]" }
after time 14 {__key "\r"}
after time 17 {__key "SCREEN0:WIDTH40\r"}
"""
def ask(job):
    m, ts = job; td = tempfile.mkdtemp(prefix="ro_"); out, pr, sc = (os.path.join(td, x) for x in "ops"); q = lambda s: "".join("\\" + c if c in '"$[]\\' else c for c in s)
    s = omsx_repl.key_proc() + TCL % (pr, out); t = 19
    for l in P + ["CALL KANJI0", "RUN"]: s += f'after time {t} {{__key "{q(l[:30])}"}}\nafter time {t + 1} {{__key "{q(l[30:])}\\r"}}\n'; t += 2
    s += f"after time {t + 1} {{keymatrixdown 6 2; after time .1 {{keymatrixdown 8 1}}; after time .3 {{keymatrixup 8 1; keymatrixup 6 2}}}}\nset ::ro_c [list " + " ".join(f'"{q(x)}\\r\\r"' for x in ts) + f"]\nafter time {t + 3} {{ro_go 0}}\n"
    open(sc, "w").write(s)
    omsx_repl.run_to_end([omsx_preflight.find_omsx(), "-machine", m, "-command", "set renderer none", "-script", sc], out, 200)
    b = open(pr, "rb").read().replace(b"\x1bK", b"").replace(b"\x1bH", b"").replace(b"\0", b""); L = [x for x in b.replace(b"\r\n", b"").split(b"!")[1:]]
    return dict(zip(ts, (bytes.fromhex(x.decode()).decode("shift_jis", "replace") for x in L))) if len(L) == len(ts) else (len(L), len(ts), L[:5])
MACHINES = ["Panasonic_FS-A1WX", "Panasonic_FS-A1WSX", "Panasonic_FS-A1ST", "Panasonic_FS-A1GT"]
OUT = os.path.join(HERE, "..", "..", "evidence", "kanjiroma_probe.out")


def answers(machines):
    jobs = [(m, T[i::N]) for m in machines for i in range(N)]; R = {m: {} for m in machines}
    with ProcessPoolExecutor(N) as ex:
        for (m, _), r in zip(jobs, ex.map(ask, jobs)):
            if isinstance(r, tuple): sys.exit(f"{m}: {r[0]} answers to {r[1]} inputs, the first ones {r[2]}")
            R[m].update(r)
    return R


if __name__ == "__main__":
    a = sys.argv[1:]; check = "--check" in a; ms = [x for x in a if x != "--check"] or MACHINES; R = answers(ms)
    if check:
        want = dict(x.split(":") for l in open(OUT, encoding="utf-8") if l[0] not in "#=" for x in l.split()); bad = 0
        for m, r in R.items():
            d = [t for t in T if want.get(t) != r[t]]; bad += len(d)
            print(f"{m}: {len(T)} inputs, {len(d)} different", [(t, want.get(t), r[t]) for t in d[:8]] if d else "")
        sys.exit(1 if bad else 0)
    first = R[ms[0]]; print("# command: python3 probes/kanji/kanjiroma_probe.py " + " ".join(ms))
    print(f"# {len(T)} inputs, each with the text it gives")
    for m, r in R.items():
        d = [t for t in T if r[t] != first[t]]; print(f"== {m}: {len(d)} answers differ from {ms[0]}", d[:10] if d else "")
    for i in range(0, len(T), 12): print(" ".join(f"{t}:{first[t]}" for t in T[i:i + 12]))
