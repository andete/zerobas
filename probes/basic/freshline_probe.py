#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""When an error or a break goes to a new line: the bytes to the screen and the hooks between them, after output that has ended in mid-line.

CLEAN-ROOM: the characters at CHPUT's hook and which published hooks are called. No ROM byte is read.

    python3 probes/basic/freshline_probe.py [MACHINE ...]    (default: Philips_VG_8020 Philips_NMS_8250)
    python3 probes/basic/freshline_probe.py --check MACHINE  the new line and the hooks against this file's .out
"""
import os
import re
import sys
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import msxrun  # noqa: E402

CASES = ['ERROR5', 'PRINT"A";:ERROR5', 'PRINT"A";:STOP', 'PRINT"A";:CLS:ERROR5', 'LOCATE5,5:ERROR5', 'PRINT"A";:LOCATE0:ERROR5',
         'PRINT"A";:POKE&HF661,0:ERROR5', 'POKE&HF661,3:ERROR5', 'PRINT"A";:SCREEN0:ERROR5', 'PRINT"A";:POKE&HF661,0:STOP', 'POKE&HF661,3:STOP']
HOOKS = {"ERRP": 0xFEFD, "ERRF": 0xFF02}


def read(m):
    """all cases in one start"""
    before = "set on 0\ndebug set_bp 0xFDA4 {} {if {$on} {mr_note [format %02X [reg A]]}}\n"
    before += "".join("debug set_bp 0x%04X {} {if {$on} {mr_note <%s>}}\n" % (v, k) for k, v in HOOKS.items())
    lines = []
    for case in CASES:
        lines += ["CLS", "10 " + case, "!set on 1", "RUN", "!set on 0; mr_note |"]
    got = msxrun.session(m, lines, before=before)
    out = dict.fromkeys(CASES, got.messages)
    for case, w in zip(CASES, got.notes.split("|")[:-1]):
        w = w.replace("<", " <").replace(">", "> ")
        w = "".join(x if x.startswith("<") else bytes.fromhex(x).decode("latin-1") for x in w.split())
        w = re.sub(r"\x1b[xy].", "", re.sub(r"\x1b[Kk]", "", re.sub(r"\x1bY..", "@", w)))
        out[case] = w.replace("\r\n", "/").replace("\n\r", "").replace("\x07", "*").replace("\x0c", "^").removeprefix("RUN")
    return out


def key(w):
    """whether a new line came, and where among the hooks (the beep's place and the prompt differ between the machines)"""
    g = re.search(r"(/?)((?:<ERRP>)?)(/?)<ERRF>(/?)", w)
    return g.groups() if g and " in 10/" in w else w


def main():
    a = sys.argv[1:]
    if a[:1] == ["--check"]:
        want = dict(ln.rstrip("\n").split("\t")[:2] for ln in open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "freshline_probe.out")) if "\t" in ln)
        got = read(a[1])
        bad = [c for c in CASES if key(got[c]) != key(want[c]) or isinstance(key(got[c]), str)]
        for c in bad:
            print(f"  DIFF {c}: reference {want[c]!r}, {a[1]} {got[c]!r}")
        print(f"RESULT: {len(CASES)} cases, {len(bad)} different" + ("" if bad else " -- PASS"))
        return 1 if bad else 0
    ms = a or ["Philips_VG_8020", "Philips_NMS_8250"]
    print("# command: python3 probes/basic/freshline_probe.py " + " ".join(ms))
    print("# / a new line, * the beep, ^ CLS, @ a cursor move, <ERRP> <ERRF> the hooks; a column per machine: " + " ".join(ms))
    got = [read(m) for m in ms]
    for c in CASES:
        print("\t".join([c] + [g[c] for g in got]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
