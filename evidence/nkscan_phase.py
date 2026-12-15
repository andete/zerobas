# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: env -u ZEROBAS_TMP python3 evidence/nkscan_phase.py > evidence/nkscan_phase.out
"""When NEWKEY follows the keyboard, on the VG-8020 and on zerobas: the key-scan countdown SCNCNT
($F3F6) and NEWKEY ($FBE5) logged frame by frame next to the keyboard port itself.

A: a plain SPACE press and release (evidence/nkscan_a.asm), at six press times.
B: LPTOUT with no printer, left by CTRL + STOP (evidence/nkscan_b.asm), with F $00 / $44 / $FE on
   entry, at three press times each.

Reads only work-area RAM, the keyboard port and the probe's own buffer."""
import os
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "basic"))
import basic_probe_outdlp as o  # noqa: E402

SPACE = ((8, 0x01),)


def assemble(name):
    d = tempfile.mkdtemp(prefix="nkscan-")
    out = os.path.join(d, name + ".bin")
    subprocess.run(["pasmo", os.path.join(REPO, "evidence", name + ".asm"), out], check=True)
    return bytearray(open(out, "rb").read())


def prog(b):
    data = [b[i:i + 36] for i in range(0, len(b), 36)]
    return (["CLEAR 200,&HCFFF:FOR I=0 TO %d:READ X:POKE &HD000+I,X:NEXT" % (len(b) - 1),
             "FOR I=&HD0FE TO &HD17F:POKE I,255:NEXT:DEFUSR=&HD000:Q=USR(0)"]
            + ["DATA " + ",".join(str(x) for x in c) for c in data])


def decode(h):
    by = bytes.fromhex(h)
    head, s = by[:2], by[2:]
    ev, prev = [], None
    for f in range(64):
        v = s[2 * f]
        if v != prev:
            ev.append(f"f{f}:{'P' if v & 1 else '-'}{'N' if v & 2 else '-'}")
            prev = v
    cnt = "".join(str(s[2 * f + 1]) if s[2 * f + 1] < 10 else "?" for f in range(64))
    return head, " ".join(ev), cnt


def run(mach, b, key, lead):
    h = o.omsx_repl.run_cases(mach, [("stored", prog(b))], batch=False,
                              reset=("", "SCREEN 0:WIDTH 40"), step=1.0,
                              capture=("mem_abs", [(0xD0FE, 130)]),
                              holds=[key], hold_lead=lead, hold_secs=lead + 0.6)[0] or ""
    return decode(h)


print("# events: fN:XY from frame N on, X = P key down on the port, Y = N key down in NEWKEY")
print("# SCNCNT: its value after each frame's interrupt, frames 0..63")
a = assemble("nkscan_a")
print("\n## A: SPACE pressed and released")
for side, mach in o.MACHINES:
    for lead in (0.5, 0.55, 0.6, 0.65, 0.7, 0.75):
        _, ev, cnt = run(mach, a, SPACE, lead)
        print(f"{side} lead={lead:.2f}  {ev:28} SCNCNT {cnt[:12]}...", flush=True)
print("\n## B: LPTOUT left by CTRL + STOP; F on entry -> F on return, SCNCNT at the return")
for entry_f in (0x00, 0x44, 0xFE):
    b = assemble("nkscan_b")
    b[2] = entry_f
    for side, mach in o.MACHINES:
        for lead in (0.5, 0.6, 0.7):
            head, ev, cnt = run(mach, b, o.CTRL_STOP, lead)
            print(f"{side} F ${entry_f:02X} -> ${head[0]:02X}  lead={lead:.1f}  SCNCNT at return {head[1]}  "
                  f"{ev:28} SCNCNT {cnt[:12]}...", flush=True)
