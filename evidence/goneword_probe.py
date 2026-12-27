#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""H.GONE ($FF43), before each statement: which statements call it, and what the A it returns does. Our own handler returns another
A for `|`; H.CMD ($FE0D) holds a handler of ours that skips the rest of the statement.

    python3 evidence/goneword_probe.py > evidence/goneword_probe.out
    python3 evidence/goneword_probe.py --check           ours against the recorded answers

Each answer is the A at every call of H.GONE, `CMD` for a call of H.CMD, `error n`, and at the end what is on the screen.

CLEAN-ROOM: hooks, which are RAM and published, the registers at them, and the text on the screen.
"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402

REFS, OURS = ("Philips_VG_8020", "Philips_NMS_8250"), ("zerobas_MSX1_EU", "zerobas_MSX2_EU")
SKIP = [0xF1, 0x7E, 0xB7, 0xC8, 0xFE, 0x3A, 0xC8, 0x23, 0x18, 0xF8]       # pop af; to the end of the statement at HL; ret


def handler(*tail):
    return [0xFE, 0x7C, 0xC0, *tail, 0xC9]                                # cp '|'; ret nz; ...; ret


WORD = "10 |AB 1:PRINT 5"
CASES = {
    "empty statements": ("10 ::A=1: :PRINT 5:", None),
    "a word nobody knows": (WORD, None),
    "A = CMD's token, Z": (WORD, handler(0x3E, 0xD7)),
    "A = CMD's token, NZ and C": (WORD, handler(0x3E, 0xD7, 0xB7, 0x37)),
    "A = PRINT's token, Z": (WORD, handler(0x3E, 0x91)),
}


def run(tmp, machine, n):
    line, code = list(CASES.values())[n]
    base = os.path.join(tmp, f"{machine}_{n}")
    poke = []
    if code:
        for at, data in ((0xD000, SKIP), (0xD020, code), (0xFE0D, [0xC3, 0x00, 0xD0]), (0xFF43, [0xC3, 0x20, 0xD0])):
            poke += [f"{at + i} {b}" for i, b in enumerate(data)]
    with open(base + ".tcl", "w") as f:
        f.write(f"""set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off
set said {{}}
proc say {{text}} {{ global said; lappend said $text }}
after time 13 {{ type "CLS:NEW\\r" }}
after time 14 {{ type "{line}\\r" }}
after time 16 {{
    foreach {{a b}} {{{' '.join(poke)}}} {{ debug write memory $a $b }}
    debug set_bp 0xFF43 {{}} {{ say [format %02X [reg A]] }}
    debug set_bp 0xFE0D {{}} {{ say CMD }}
    debug set_bp 0xFFB1 {{}} {{ say "error [reg E]" }}
    type "GOTO 10\\r"
}}
after time 19 {{
    foreach w {{" 0" " 5" "Syntax error in 10"}} {{ if {{[regexp -line "^ *$w *$" [get_screen]]}} {{ say "'$w'" }} }}
    set f [open {{{base}.out}} w]; puts $f [join $said " "]; close $f; exit
}}
""")
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-script", base + ".tcl"]), capture_output=True, timeout=100)
    return open(base + ".out").read().strip()


def main():
    check = "--check" in sys.argv
    machines = OURS if check else REFS + OURS
    with tempfile.TemporaryDirectory(prefix="goneword_") as tmp, concurrent.futures.ThreadPoolExecutor(5) as pool:
        jobs = [(m, n) for m in machines for n in range(len(CASES))]
        got = dict(zip(jobs, pool.map(lambda j: run(tmp, *j), jobs)))
    if check:
        for line in open(os.path.join(HERE, "goneword_probe.out")):
            if line.startswith(REFS):
                machine, rest = line.rstrip("\n").split(None, 1)
                name, answer = rest.split(" | ")
                got[machine, list(CASES).index(name.strip())] = answer
    else:
        print("# command: python3 evidence/goneword_probe.py")
        for m in REFS:
            for n, name in enumerate(CASES):
                print(f"{m:18} {name:26} | {got[m, n]}")
    bad = sum("89" not in got[m, n] for m in REFS for n in range(len(CASES)))        # GOTO's own call must be there
    for ref, m in zip(REFS, OURS):
        unlike = [n for n in range(len(CASES)) if got[m, n] != got[ref, n]]
        bad += len(unlike)
        print(f"{m:18} {len(CASES) - len(unlike)} of {len(CASES)} as the {ref}" + "".join(f"; {list(CASES)[n]}: {got[m, n]}" for n in unlike))
    print("PASS" if not bad else f"FAIL: {bad} different")
    return bad != 0


if __name__ == "__main__":
    sys.exit(main())
