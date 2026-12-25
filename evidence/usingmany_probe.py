# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""PRINT, STR$ and PRINT USING of many numbers in many formats: every character sent to the screen, compared between machines.

    python3 evidence/usingmany_probe.py [MACHINE...]        (the first one is the reference)

CLEAN-ROOM: a program of our own is typed; the characters are read from A at the hook H.CHPU ($FDA4). No ROM byte is read.
"""
import os
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402

R = random.Random(12)
VALUES = ["0", "1", "-1", "9", "12", "-12", "999", "1000", "-1234", "32767", "-32768", "40000", ".5", "-.5", ".05", "-.004", ".995", "9.995", "99.5", "-99.95", "1234.5", "-12345.678",
          "123456.789", "1234567890.12", "1E10", "1E13", "1E14", "9.9999999999999E14", "1E15", "-1E15", "9.9999999999999E15", "1E16", "-1E16", "1E17", "1.5E20", "-3E62", "1E-2", "1E-3", "1.25E-5", "-9.99E-64",
          "99999999999999", ".99999999999999", "1.005", "2.5", "3.5", "-.95"]
FORMATS = ["#", "##", "###", "######", "#.", "##.", "#.#", "##.##", ".#", ".##", "###.####", "#,###", "###,###", "#,", "#,#.#", "########,.##", "+#", "+##.##", "+.##", "##+", "##.##+", "##-", "###.#-", "+##-",
           "**#", "**", "**##.##", "**.##", "**#,###-", "$$", "$$#", "$$#.##", "$$.##", "$$#,###.##", "+$$##.#", "**$", "**$#.##", "**$#,###.##", "+**#.#", "+**$##", "**$##+", "$$##-",
           "#^^^^", "##^^^^", "##.##^^^^", ".##^^^^", "#.^^^^", "+#.##^^^^", "##.#^^^^-", "##.#^^^^+", "###,.##^^^^", "$$##.#^^^^", "**##^^^^", "####.###^^^^", "+^^^^", "#^^^", "##.##^^^^^",
           "################", "########.#######", "#.######################", "########################", "$$######################", "**$#####################", "+#######################",
           "#######################-", ".#######################", "#################,.#####"]


def cases():
    out = [(f, v) for f in FORMATS for v in R.sample(VALUES, 11)]
    for _ in range(260):
        n = R.randint(0, 8)
        f = R.choice(["", "", "", "+", "**", "$$", "**$", "+**", "+$$"]) + "#" * n + R.choice(["", "", ","])
        f += R.choice(["", "", ".", "." + "#" * R.randint(1, 6)]) + R.choice(["", "", "", "^^^^"]) + R.choice(["", "", "+", "-"])
        if "#" in f:
            out.append((f, "%s%dE%d" % (R.choice(["", "-"]), R.randint(1, 10 ** R.randint(1, 14)), R.choice([0, -1, -2, -3, -5, -9, 2, 4]))))
    return out


TCL = """set renderer none; set sound_driver null; set throttle off; set save_settings_on_exit false
set f [open {%s} w]
debug set_bp 0xFDA4 {} {puts -nonewline $f [format %%02X [reg a]]}
"""
CHUNK = 60


def run(job):
    m, cs = job
    d = tempfile.mkdtemp()
    out, tcl = os.path.join(d, "o"), os.path.join(d, "t.tcl")
    s = [TCL % out, omsx_repl.key_proc()]
    lines = ["10 ONERRORGOTO90", "20 READF$,A$:IFF$=\"*\"THENPRINT\"@E\":END", "30 A#=VAL(A$):PRINT\"@\";A#;STR$(A#);\"@\";:IFABS(A#)<1E60THENA!=A#:PRINTA!;", "40 PRINT\"@\";:PRINTUSINGF$;A#;:IFABS(A#)<1E60THENPRINT\"/\";:PRINTUSINGF$;A!;", "50 IFABS(A#)<32767THENA%=A#:PRINT\"/\";A%;STR$(A%);:PRINTUSINGF$;A%;", "60 GOTO20", "90 PRINT\"!\"ERR:RESUME20"]
    lines += [f'{100 + i} DATA"{f}",{v}' for i, (f, v) in enumerate(cs)] + ['900 DATA*,0', "RUN"]
    t = 8.0 if m.startswith("zerobas") else 24.0
    for x in lines:
        for k in range(0, len(x), 30):
            s.append('after time %g {__key "%s"}' % (t, x[k:k + 30].replace('"', '\\"').replace("$", "\\$")))
            t += 1.0
        s.append('after time %g {__key "\\r"}' % t)
        t += 0.5
    s.append("after time %g {close $f; exit}" % (t + 45))
    with open(tcl, "w") as f:
        f.write("\n".join(s))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", tcl]), capture_output=True, timeout=900)
    text = bytes.fromhex(open(out).read()).decode("latin1").replace("\r\n", "")
    text = text[text.rindex("RUN") + 3:] if "RUN" in text else text
    p = text.split("@E")[0].split("@")[1:]
    return ["|".join(p[i:i + 3]) for i in range(0, len(p), 3)]


if __name__ == "__main__":
    ms = sys.argv[1:] or ["Philips_VG_8020"]
    cs = cases()
    jobs = [(m, cs[i:i + CHUNK]) for m in ms for i in range(0, len(cs), CHUNK)]
    with ThreadPoolExecutor(5) as ex:
        res = list(ex.map(run, jobs))
    k = len(jobs) // len(ms)
    got = [sum(res[i * k:(i + 1) * k], []) for i in range(len(ms))]
    print("# command: python3 evidence/usingmany_probe.py " + " ".join(ms) + "\n# format, number: PRINT and STR$ of the double | PRINT of the single | PRINT USING of the double / the single / PRINT, STR$ and PRINT USING of the integer")
    bad = 0
    for i, (f, v) in enumerate(cs):
        row = [g[i] if i < len(g) else "NONE" for g in got]
        same = len(set(row)) == 1
        bad += not same
        print(f"{f}, {v}: [{row[0]}]" + ("" if same else "   DIFFERS " + " ".join(f"[{x}]" for x in row[1:])))
    print(f"# {len(cs)} cases, {bad} differ")
