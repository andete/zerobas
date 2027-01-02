#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""keytrap_probe.py -- KEY(n) traps with real key presses, and all traps in an error handler, on an original of each generation and on ours.

Each case is a program and the keys that are pressed while it runs: (seconds after RUN, key, seconds held).
The program writes a letter for each thing that happens into A$, and prints it with what INKEY$ got.

    python3 probes/bios/keytrap_probe.py --record          the originals into keytrap_probe.out
    python3 probes/bios/keytrap_probe.py --check [OURS]    ours against them
"""
import concurrent.futures as cf
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import msxrun  # noqa: E402

KEYS = {**{f"F{n}": [(6, 1 << (4 + n))] for n in (1, 2, 3)}, "F4": [(7, 1)], "F5": [(7, 2)], "A": [(2, 0x40)]}
KEYS |= {f"F{n + 5}": [(6, 1)] + KEYS[f"F{n}"] for n in (1, 2, 3, 4, 5)}
KEYS |= {"STOP": [(6, 2), (7, 16)], "SPACE": [(8, 1)], "CTRL+F1": [(6, 2)] + KEYS["F1"], "F1+F2+F3": KEYS["F1"] + KEYS["F2"] + KEYS["F3"], "F4+F5": KEYS["F4"] + KEYS["F5"], "CAPS+F1": [(6, 8)] + KEYS["F1"], "GRAPH+F1": [(6, 4)] + KEYS["F1"]}
# lines 100 up: the handlers; W loops till TIME has passed, collecting what is typed
HANDLERS = [f"{100 + n} A$=A$+\"{n % 10}\":RETURN" for n in range(1, 11)]
ALL = "ON KEY GOSUB 101,102,103,104,105,106,107,108,109,110"
ON = "FOR I=1 TO 10:KEY(I) ON:NEXT"
WAIT = "900 TIME=0\n905 B$=B$+INKEY$:IF TIME<{t} THEN 905\n910 RETURN"
END = "890 GOSUB 900:PRINT \"[\";A$;\"][\";B$;\"]\":END"
TAPS = [(0.6 + 0.4 * i, f"F{i + 1}", 0.1) for i in range(10)]
ONE = [(0.6, "F1", 0.1)]
LATE = [(at + 1.4, k, h) for at, k, h in TAPS[:2]]           # after a change of the screen
CASES = {
    "all ten": ([f"10 {ALL}:{ON}"], TAPS, 5),
    "no handler set": ([f"10 {ON}"], TAPS[:3], 2),
    "an empty place in the list": ([f"10 ON KEY GOSUB 101,,103:{ON}"], TAPS[:3], 2),
    "never on": ([f"10 {ALL}"], TAPS[:2], 2),
    "held, repeats": ([f"10 {ALL}:KEY(1) ON"], [(0.6, "F1", 2.0)], 3),
    "three in one frame": ([f"10 {ALL}:{ON}"], [(0.6, "F1+F2+F3", 0.1), (1.2, "F4+F5", 0.1)], 2),
    "STOP, then ON": ([f"10 {ALL}:KEY(1) ON:KEY(1) STOP:GOSUB 900:A$=A$+\"-\":KEY(1) ON"], ONE, 1),
    "STOP alone, then ON": ([f"10 {ALL}:KEY(1) STOP:GOSUB 900:A$=A$+\"-\":KEY(1) ON"], ONE, 1),
    "OFF forgets": ([f"10 {ALL}:KEY(1) ON:KEY(1) STOP:GOSUB 900:KEY(1) OFF:A$=A$+\"-\":KEY(1) ON"], ONE, 1),
    "pressed in its own handler": ([f"10 ON KEY GOSUB 50:KEY(1) ON:GOTO 890", "50 A$=A$+\"(\":IF N=0 THEN N=1:T=TIME+75:GOSUB 70", "60 A$=A$+\")\":RETURN"], [(0.6, "F1", 0.1), (1.0, "F1", 0.1), (1.3, "F1", 0.1)], 4),
    "ON in its own handler": ([f"10 ON KEY GOSUB 50:KEY(1) ON:GOTO 890", "50 KEY(1) ON:A$=A$+\"(\":IF N<2 THEN N=N+1:T=TIME+75:GOSUB 70", "60 A$=A$+\")\":RETURN"], [(0.6, "F1", 0.1), (1.0, "F1", 0.1), (1.3, "F1", 0.1)], 5),
    "another key in a handler": ([f"10 ON KEY GOSUB 50,102:{ON}:GOTO 890", "50 A$=A$+\"(\":T=TIME+75:GOSUB 70", "60 A$=A$+\")\":RETURN"], [(0.6, "F1", 0.1), (1.0, "F2", 0.1)], 4),
    "RETURN to a line": ([f"10 ON KEY GOSUB 50:KEY(1) ON:FOR I=0 TO 1E6:NEXT", "50 A$=A$+\"r\":RETURN 890"], [(0.6, "F1", 0.1), (1.2, "F1", 0.1)], 2),
    "INKEY$ takes other keys": ([f"10 {ALL}:{ON}"], [(0.6, "A", 0.1), (1.0, "F1", 0.1), (1.4, "A", 0.1)], 2),
    "INPUT$ waits": ([f"10 {ALL}:{ON}:B$=INPUT$(1)"], [(0.6, "F1", 0.1), (1.0, "A", 0.1), (1.6, "F2", 0.1)], 1),
    "a text that is empty": ([f"10 KEY 1,\"\":{ALL}:{ON}"], ONE, 1),
    "with CTRL, CAPS, GRAPH": ([f"10 {ALL}:{ON}"], [(0.6, "CTRL+F1", 0.1), (1.2, "CAPS+F1", 0.1), (1.8, "GRAPH+F1", 0.1), (2.4, "CAPS+F1", 0.1)], 3),
    "KEY OFF, SCREEN 2": ([f"10 SCREEN 2:{ALL}:{ON}:GOSUB 900:SCREEN 0"], LATE, 4),
    "SCREEN 1, the line on": ([f"10 SCREEN 1:KEY ON:{ALL}:{ON}:GOSUB 900:SCREEN 0"], LATE + [(2.8, "F6", 0.3)], 4),
    "during PLAY": ([f"10 {ALL}:{ON}:PLAY\"L4CDEF\""], TAPS[:4], 3),
    "with INTERVAL": ([f"10 {ALL}:{ON}:ON INTERVAL=30 GOSUB 80:INTERVAL ON:GOTO 890", "80 N=N+1:RETURN"], TAPS[:4], 3),
    "the cell cleared by POKE": ([f"10 {ALL}:{ON}:POKE &HFBCE,0"], TAPS[:2], 2),
    "the cell set by POKE": ([f"10 {ALL}:POKE &HFBCE,1"], TAPS[:2], 2),
    "CLEAR ends it": ([f"10 {ALL}:{ON}:CLEAR"], TAPS[:2], 2),
    "an error handler": ([f"10 ON ERROR GOTO 60:{ALL}:{ON}:ERROR 200", "50 GOTO 890", "60 T=TIME+75:GOSUB 70:A$=A$+\"e\":RESUME NEXT"], ONE, 3),
}
# in an error handler a trap waits for RESUME
ERR = "ON ERROR GOTO 60:ON INTERVAL=30 GOSUB 80"
LATER = "60 T=TIME+75:GOSUB 70:A$=A$+\"e\":RESUME NEXT"
CASES |= {
    "error handler, INTERVAL": ([f"10 {ERR}:INTERVAL ON:ERROR 200:INTERVAL OFF", "80 A$=A$+\"i\":RETURN", LATER], [], 3),
    "error handler, STOP": (["10 ON ERROR GOTO 60:ON STOP GOSUB 80:STOP ON:ERROR 200", "80 A$=A$+\"s\":RETURN", LATER], [(0.6, "STOP", 0.1)], 3),
    "error handler, STRIG": (["10 ON ERROR GOTO 60:ON STRIG GOSUB 80:STRIG(0) ON:ERROR 200", "80 A$=A$+\"b\":RETURN", LATER], [(0.6, "SPACE", 0.1)], 3),
    "error handler, RESUME to a line": ([f"10 {ERR}:INTERVAL ON:ERROR 200", "30 T=TIME+45:GOSUB 70:INTERVAL OFF", "80 A$=A$+\"i\":RETURN", LATER.replace("NEXT", "30")], [], 3),
    "error handler, left with GOTO": ([f"10 {ERR}:INTERVAL ON:ERROR 200", "30 T=TIME+75:GOSUB 70:INTERVAL OFF", "80 A$=A$+\"i\":RETURN", "60 A$=A$+\"e\":GOTO 30"], [], 3),
}
MSX2 = {
    "SCREEN 5": ([f"10 SCREEN 5:{ALL}:{ON}:GOSUB 900:SCREEN 0"], LATE, 4),
    "SCREEN 7, page 1": ([f"10 SCREEN 7:SET PAGE 1,1:{ALL}:{ON}:GOSUB 900:SCREEN 0"], LATE, 4),
    "WIDTH 80, the line on": ([f"10 WIDTH 80:KEY ON:{ALL}:{ON}"], LATE + [(2.8, "F6", 0.3)], 4),
    "MOUSE and PAD asked": ([f"10 {ALL}:{ON}:FOR I=0 TO 60:P=PAD(12):NEXT"], TAPS[:2], 2),
}
# the keys count from the moment a line of the program runs: CURLIN is not $FFFF
GO = "proc kt_go {keys} { if {[peek16 0xF41C] == 0xFFFF} { after time 0.02 [list kt_go $keys] } else { eval $keys } }\n"
PAIRS = (("Philips_VG_8020+Sony_HBD-F1", "zerobas_MSX1_EU_DISK"), ("National_CF-3300", "zerobas_MSX1_JP_DISK"), ("Philips_NMS_8250", "zerobas_MSX2_EU_DISK"), ("Sony_HB-F700P", "zerobas_MSX2_EU_DISK"),
         ("Panasonic_FS-A1WSX", "zerobas_MSX2P_JP_DISK"), ("Panasonic_FS-A1GT", "zerobas_MSXTR_JP_DISK"))
OUT = os.path.join(ROOT, "evidence", "keytrap_probe.out")


def program(lines, t):
    p = sorted(lines + HANDLERS + [END] + WAIT.format(t=t * 60).split("\n") + ["5 CLEAR 2000", "40 GOTO 890", "70 IF TIME<T THEN 70 ELSE RETURN"], key=lambda x: int(x.split()[0]))
    return "\n".join(p) + "\n"


def run(machine):
    """{case: what was printed} for one machine, all cases in one session."""
    cases = {**CASES, **({} if "VG_8020" in machine or "CF-3300" in machine or "MSX1" in machine else MSX2)}
    files, lines = {}, []
    for i, (lns, keys, t) in enumerate(cases.values()):
        files[f"P{i}"] = program(lns, t)
        tcl = "".join(f"after time {at:.2f} {{{';'.join(f'keymatrixdown {r} {m}' for r, m in KEYS[k])}}}\n"
                      f"after time {at + held:.2f} {{{';'.join(f'keymatrixup {r} {m}' for r, m in KEYS[k])}}}\n" for at, k, held in keys)
        lines += ["CLS:KEY 1,\"one\":KEY 2,\"two\"", f"LOAD\"P{i}\"", "!kt_go {" + tcl.replace("\n", "; ") + "}", "RUN"]
    s = msxrun.session(machine, lines, disks={"a": msxrun.disk(files)}, limit=2500, silent=9, before=GO)
    out = [next((r.strip() for r in reversed(scr) if r.strip().startswith("[") or " in " in r), "?") for scr in s.screens[-4 * len(cases):][3::4]]
    return dict(zip(cases, out)), s


def main(a):
    if a[:1] == ["--show"]:
        r, s = run(a[1])
        for k, v in r.items(): print(f"{k:30} {v}")
        return 0
    refs = [r for r, _ in PAIRS]
    if a[:1] == ["--record"]:
        with cf.ThreadPoolExecutor(3) as ex: got = dict(zip(refs, ex.map(lambda m: run(m)[0], refs)))
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/bios/keytrap_probe.py --record\n")
            for m in refs:
                f.write(f"== {m}\n" + "".join(f"{k}\t{v}\n" for k, v in got[m].items()))
        return 0
    want, at = {}, None
    for ln in open(OUT):
        if ln.startswith("== "): at = want.setdefault(ln[3:].strip(), {})
        elif at is not None and "\t" in ln: k, v = ln.rstrip("\n").split("\t"); at[k] = v
    ours = [o for o in dict.fromkeys(o for _, o in PAIRS) if not a[1:] or o in a[1:]]
    with cf.ThreadPoolExecutor(3) as ex: got = dict(zip(ours, ex.map(lambda m: run(m)[0], ours)))
    bad = n = 0
    for o in ours:
        rs = [r for r, x in PAIRS if x == o]
        for k in want[rs[0]]:
            n += 1
            v = got[o].get(k, "(no answer: the machine stopped before it)")
            # the number of repeats while a key is held may be one more or less
            if v not in [want[r][k] for r in rs] and not (k == "held, repeats" and min(abs(len(v) - len(want[r][k])) for r in rs) < 2):
                bad += 1; print(f"{o}: {k}\n    original {want[rs[0]][k]}\n    ours     {v}")
    print(f"keytrap: {n - bad} of {n} as an original of the same generation")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
