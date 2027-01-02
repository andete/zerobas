#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What each character key types, in the states SHIFT, CTRL, GRAPH, CODE/KANA and CAPS LOCK make, and the BIOS call at $0F36.

CLEAN-ROOM: black box: keys pressed on the matrix, what INKEY$ gives, the published cell CAPST; registers after the call.

usage: keystates_probe.py --record              the originals, to keystates_probe.out
       keystates_probe.py --check [MACHINE ...] ours against that; exit 1 on a difference

A line is MACHINES|STATE|CAPST|codes: the codes of rows 0 to 5 in order, two hexadecimal digits for each byte of INKEY$, `-` for no
character. An international and a Japanese keyboard differ; the machines with the same one agree.
"""
import concurrent.futures
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "keystates_probe.out")
REFS = ["Philips_VG_8020", "Philips_NMS_8250", "Sony_HB-F700P", "National_CF-3300", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = {"zerobas_MSX1_EU": "Philips_VG_8020", "zerobas_MSX2_EU": "Philips_NMS_8250", "zerobas_MSXTR_JP": "Panasonic_FS-A1GT"}
SHIFT, CTRL, GRAPH, CODE = 1, 2, 4, 16      # row 6; CAPS is bit 3
STATES = {
    "plain": (0, 0), "shift": (0, SHIFT), "ctrl": (0, CTRL), "caps": (1, 0), "caps+shift": (1, SHIFT),
    "graph": (0, GRAPH), "graph+shift": (0, GRAPH + SHIFT), "code": (0, CODE), "code+shift": (0, CODE + SHIFT), "code+caps": (1, CODE),
}
# Not compared: our machine files have a keyboard without phantom keys, which the originals show with SHIFT and GRAPH or
# KANA held (kanakey_probe.py has GRAPH, and kana in Latin letters, without them).
LEFT_OUT = {("zerobas_MSXTR_JP", "code+shift"), ("zerobas_MSXTR_JP", "graph+shift")}
ACCENT = (2, 32)                                                # the accent key: pressed last, it changes the next letter
KEYS = [(r, 1 << b) for r in range(6) for b in range(8) if (r, 1 << b) != ACCENT] + [ACCENT]
PROGRAM = """10 K=0:DEFINT A-Z:POKE &HC000,0:POKE &HC001,77
20 A$=INKEY$:IF A$<>"" THEN FOR I=1 TO LEN(A$):LPRINT RIGHT$("0"+HEX$(ASC(MID$(A$,I))),2);:NEXT:GOTO 20
30 P=PEEK(&HC000):IF P=K THEN 20
40 K=P:LPRINT ";";:IF K<255 THEN 20
50 LPRINT HEX$(PEEK(&HFCAB))
RUN""".split("\n")
CALL = """10 CLEAR 200,&HBFF0:DEFUSR=&HC000:FOR I=0 TO 14:READ A$:POKE &HC000+I,VAL("&H"+A$):NEXT
20 FOR T=1 TO 3:A=INP(&HAA) AND 64:B=PEEK(&HFCAB):D=USR(0):E=INP(&HAA) AND 64:C=PEEK(&HC020)+256!*PEEK(&HC021)
30 LPRINT B;PEEK(&HFCAB);A;E;" HL ";HEX$(C);:NEXT:LPRINT
40 DATA CD,36,0F,22,20,C0,C9,0,0,0,0,0,0,0,0
RUN""".split("\n")


def keys(state):
    """Tcl: the state's keys, then each character key, with a mark at $C000 behind it."""
    caps, held = STATES[state]
    t, out = 0.3, []

    def add(wait, what):
        nonlocal t
        out.append(f"after time {t:.2f} {{{what}}}")
        t += wait
    if caps:
        add(.1, "keymatrixdown 6 8"), add(.1, "keymatrixup 6 8")
    if held:
        add(.1, f"keymatrixdown 6 {held}")
    add(.15, "debug write memory 0xC000 100")
    for i, (row, bit) in enumerate(KEYS):
        add(.08, f"keymatrixdown {row} {bit}"), add(.08, f"keymatrixup {row} {bit}")
        add(.06, f"debug write memory 0xC000 {101 + i if i < len(KEYS) - 1 else 255}")
    if held:
        add(0, f"keymatrixup 6 {held}")
    return """set ::gone 0
debug set_watchpoint write_mem 0xC001 {} { if {!$::gone && $::wp_last_value==77 && [machine_info time]>4} { set ::gone 1
""" + "\n".join(out) + "\n} }\n"


def run(job):
    machine, state = job
    if state == "$0F36":
        return " ".join(msxrun.session(machine, CALL, limit=60).printer.decode("latin1").split())
    text = msxrun.session(machine, PROGRAM, limit=60, silent=25, before=keys(state)).printer.decode("latin1")
    parts = "".join(text.split()).split(";")
    assert len(parts) == len(KEYS) + 2, f"{machine} {state}: {len(parts)} parts"
    return parts[-1] + "|" + " ".join(p or "-" for p in parts[1:-1])


def main(argv):
    record = argv[:1] == ["--record"]
    machines = REFS if record else argv[1:] or list(OURS)
    jobs = [(m, s) for m in machines for s in [*STATES, "$0F36"] if (m, s) not in LEFT_OUT]
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        got = dict(zip(jobs, ex.map(run, jobs)))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/bios/keystates_probe.py --record\n")
            for s in list(STATES) + ["$0F36"]:
                for text in dict.fromkeys(got[m, s] for m in REFS):
                    f.write(",".join(m for m in REFS if got[m, s] == text) + f"|{s}|{text}\n")
        return 0
    want = {}
    for x in open(OUT).read().split("\n"):
        if x and x[0] != "#":
            names, state, text = x.split("|", 2)
            want.update({(m, state): text for m in names.split(",")})
    bad = 0
    for m, s in jobs:
        ref = want[OURS.get(m, "Philips_VG_8020"), s]
        if got[m, s] != ref:
            bad += 1
            print(f"{m} {s}\n  original {ref}\n  here     {got[m, s]}")
    print(f"keystates: {len(jobs) - bad} of {len(jobs)} as on the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
