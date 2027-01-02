#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""drivehook_probe.py -- which of BASIC's file hooks each statement calls, in their order; and which a name with a drive in it reaches, and
the device number (A) they get.

    python3 probes/disk/drivehook_probe.py [--check] MACHINE[+EXTENSION]...      --check: fails when a machine is not as WANT (all six originals)

CLEAN-ROOM: the hooks are published addresses in RAM; read there: register A, and that it is called. Typed commands, our own names.
"""
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("cartridge",)]
import hookregs_probe as H  # noqa: E402
import msxrun  # noqa: E402
import omsx_repl  # noqa: E402

H.HOOKS = {"PARD": 0xFEB2, "NODE": 0xFEB7, "NOFO": 0xFE58, "NULO": 0xFE5D, "SAVE": 0xFE6C, "MERG": 0xFE67}
WANT = {                                    # NODE is called for a name without a device, not on the FS-A1GT, and left out here
    'OPEN"X"FOR OUTPUT AS#1': "PARD NOFO NULO=00", 'OPEN"A:X"FOR OUTPUT AS#1': "PARD NOFO NULO=01", 'OPEN"B:X"FOR OUTPUT AS#1': "PARD NOFO NULO=02",
    'OPEN"b:X"FOR INPUT AS#1': "PARD NOFO NULO=02", 'OPEN"B:X"AS#1': "PARD NOFO NULO=02", 'OPEN"C:X"FOR INPUT AS#1': "PARD",
    'LOAD"B:X': "PARD MERG=02 NULO=02", 'SAVE"B:X': "PARD SAVE=02 NULO=02", 'MERGE"B:X': "PARD MERG=02 NULO=02",
    'BSAVE"B:X",&HC000,&HC001': "PARD NULO=02", 'BLOAD"B:X': "PARD NULO=02", 'KILL"B:X': "PARD", 'FILES"B:X': "PARD", 'NAME"B:X"AS"B:Y"': "PARD"}
H.CASES = list(WANT)
# each statement, typed in this order on a disk of our own, and its hooks; a + is "more than once"
CALLS = [x.split(" -> ") for x in """OPEN"R"AS#1 LEN=16 -> PARD NODE NOFO NULO
FIELD#1,16 AS A$ -> FIEL GETP
LSET A$="X" -> -
PUT#1,1 -> GETP SETF DGET
GET#1,1 -> GETP SETF DGET
A=LOC(1) -> SAVD GETP LOC GETP
A=LOF(1) -> SAVD GETP LOF GETP
CLOSE -> GETP NTFL
OPEN"S"FOR OUTPUT AS#1 -> PARD NODE NOFO NULO
PRINT#1,"XY" -> GETP SETF FILO+
CLOSE -> GETP NTFL
OPEN"S"FOR APPEND AS#1 -> PARD NODE NOFO NULO
PRINT#1,"Z" -> GETP SETF FILO+
CLOSE -> GETP NTFL
OPEN"S"FOR INPUT AS#1 -> PARD NODE NOFO NULO
A$=INPUT$(1,#1) -> GETP SETF INDS
LINE INPUT#1,A$ -> GETP SETF INDS+
A=EOF(1) -> SAVD GETP EOF
CLOSE -> GETP NTFL
10 A=1 -> RUNC
SAVE"T" -> PARD NODE SAVE NULO BINS GETP NTFL
LOAD"T" -> PARD NODE MERG NULO BINL GETP NTFL
SAVE"U",A -> PARD NODE SAVE NULO FILO+ GETP NTFL
LOAD"U" -> PARD NODE MERG NULO RUNC GETP SETF INDS+ RUNC INDS+ GETP NTFL
BSAVE"V",&HC000,&HC003 -> PARD NODE NULO GETP NTFL
BLOAD"V" -> PARD NODE NULO GETP NTFL
KILL"V" -> PARD NODE
FILES -> -
RUN -> RUNC
RUN 10 -> -
NEW -> RUNC
10 A=1 -> RUNC
CLEAR -> -
MAXFILES=2 -> -
RUN"T" -> PARD NODE MERG NULO BINL GETP NTFL RUNC
LOAD"T",R -> PARD NODE MERG NULO BINL GETP NTFL RUNC
RUN"U" -> PARD NODE MERG NULO RUNC GETP SETF INDS+ RUNC INDS+ GETP NTFL RUNC
MERGE"U" -> PARD NODE MERG NULO GETP SETF INDS+ RUNC INDS+ GETP NTFL
DELETE 10 -> RUNC""".split("\n")]
HOOKS = {"RUNC": 0xFECB, "NULO": 0xFE5D, "GETP": 0xFE4E, "SETF": 0xFE53, "DGET": 0xFE80, "SAVD": 0xFE94, "FIEL": 0xFE2B, "NTFL": 0xFE62, "NOFO": 0xFE58, "LOC": 0xFE99,
         "LOF": 0xFE9E, "EOF": 0xFEA3, "NODE": 0xFEB7, "PARD": 0xFEB2, "INDS": 0xFE8A, "FILO": 0xFE85, "SAVE": 0xFE6C, "MERG": 0xFE67, "BINS": 0xFE71, "BINL": 0xFE76}
EXT = threading.local()
run_to_end = omsx_repl.run_to_end
omsx_repl.run_to_end = lambda cmd, *a: run_to_end(cmd[:3] + EXT.args + cmd[3:], *a)


def run(machine):
    name, _, ext = machine.partition("+")
    EXT.args = ["-ext", ext] if ext else []
    rows = []
    for calls in H.run(name):
        words = [(c.split(" ")[0], c.split(" ")[1][2:]) for c in calls if c.startswith(tuple(H.HOOKS))]
        rows.append(" ".join(n + ("=" + a if n in ("NULO", "SAVE", "MERG") else "") for n, a in words if n != "NODE"))
    return rows


def calls(machine):
    lines = ["!set ::hk {}; set ::all {}; " + "; ".join(f"debug set_bp {a} {{}} {{lappend ::hk {n}}}" for n, a in HOOKS.items())]
    for statement, _ in CALLS:
        lines += [statement, "!lappend ::all $::hk; set ::hk {}"]
    s = msxrun.session(machine, lines + ["!mr_note [join $::all |]"], disks={"a": bytes(msxrun.disk({"A.TXT": "a"}))}, limit=400, silent=5)
    rows = []
    for text in "".join(s.notes).split("|"):
        row = []
        for w in text.split():
            if row and row[-1].rstrip("+") == w:
                row[-1] = w + "+"
            else:
                row.append(w)
        rows.append(" ".join(row) or "-")
    return rows + [""] * (len(CALLS) - len(rows))


def main(argv):
    machines, bad = [a for a in argv if not a.startswith("--")], 0
    with ThreadPoolExecutor(8) as ex:
        for m, rows in zip(machines, ex.map(run, machines)):
            wrong = [(c, r) for c, r in zip(H.CASES, rows + [""] * len(H.CASES)) if r != WANT[c]]
            bad += bool(wrong)
            print(f"{m}: {len(WANT) - len(wrong)} of {len(WANT)} as WANT")
            print(*(f"   {c}: {r or 'NOTHING'}, not {WANT[c]}" for c, r in wrong), sep="\n", end="\n" if wrong else "")
        for m, rows in zip(machines, ex.map(calls, machines)):
            wrong = [(c, r, w) for (c, w), r in zip(CALLS, rows) if r != w]
            bad += bool(wrong)
            print(f"{m}: the hooks of {len(CALLS) - len(wrong)} of {len(CALLS)} statements as CALLS")
            print(*(f"   {c}: {r or 'NOTHING'}, not {w}" for c, r, w in wrong), sep="\n", end="\n" if wrong else "")
    return 1 if bad and "--check" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
