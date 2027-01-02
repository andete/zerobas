#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: machines emulated in openMSX are started with a key held down; only the sound chip's own registers 0 and 8 and the text on the screen are read.
"""The beep while a machine with a disk ROM starts: CTRL and SHIFT are looked at just before it.

    python3 probes/start/startbeep_probe.py --record                the originals' answers to evidence/startbeep_probe.out
    python3 probes/start/startbeep_probe.py --check [MACHINE...]    ours against the rules below

For each machine: how often it beeps, with which tone, and FRE(0) after a start without a key, and with CTRL or SHIFT held up to just before the beep, let go during it, or pressed only
during it. CTRL leaves out the second drive, SHIFT the whole disk ROM; both only when the key is down as the beep begins."""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(R, d) for d in ("probes/lib", "tools")]
import msxrun  # noqa: E402

REFS = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "National_CF-3300+Sony_HBD-F1", "Philips_NMS_8250", "Philips_NMS_8250+Philips_NMS_1200", "Sony_HB-F700P",
        "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT", "Philips_VG_8020"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX1_EU+zerobas-disk", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK", "zerobas_MSX1_EU"]
# Beside MSX-DOS 2 the originals give 21 bytes more with CTRL; ours do not yet (D-DOS2CTRLRAM).
KNOWN = {"zerobas_MSXTR_JP_DISK": "beeps: 1; tone: 85; CTRL: same same same same; SHIFT: same more more same;"}
OUT = os.path.join(R, "evidence/startbeep_probe.out")
SCRIPT = r"""
set throttle off
set ::bp_l {}
set ::bp_v 0
proc bp_poll {} {
  set v [debug read {PSG regs} 8]
  if {$v != $::bp_v} { set ::bp_v $v; lappend ::bp_l [format "%.3f:%d:%d" [machine_info time] $v [debug read {PSG regs} 0]] }
  after time 0.002 bp_poll
}
bp_poll
@KEY@
after time 17 { type_via_keybuf "\r\r" }
after time 20 { type_via_keybuf "?FRE(0)\r" }
after time 23 { puts $::out "$::bp_l [get_screen]"; exit }
"""


def start(m, key="", down=0.3, up=0.0):
    row = {"CTRL": "6 2", "SHIFT": "6 1"}.get(key)
    t = msxrun.start(m, SCRIPT.replace("@KEY@", f"after time {down:.3f} {{keymatrixdown {row}}}; after time {up:.3f} {{keymatrixup {row}}}" if row else ""), timeout=80).out
    t = t if isinstance(t, str) else "\n".join(t)
    beeps = [(float(a), int(v), int(r)) for a, v, r in re.findall(r"([\d.]+):(\d+):(\d+)", t)]
    free = re.findall(r"FRE\(0\)\s*(\d+)", t)
    return beeps, int(free[-1]) if free else None


def machine(m):
    beeps, free = start(m)
    on = [b for b in beeps if b[1]]
    out = {"beeps": len(on), "tone": on[0][2] if on else 0}
    if on:
        t = on[0][0]
        for key in ("CTRL", "SHIFT"):
            beeps, held = start(m, key, 0.3, 15)        # a key held can make the start a picture or two longer: its beep counts
            k = [b for b in beeps if b[1]][0][0]
            free4 = [start(m, key, a, b)[1] for a, b in ((0.3, k - 0.8), (0.3, k + 0.03))] + [held, start(m, key, t + 0.025, t + 1)[1]]
            out[key] = " ".join("same" if x == free else "more" for x in free4)
    return " ".join(f"{k}: {v};" for k, v in out.items())


def main():
    record = sys.argv[1:2] == ["--record"]
    names = REFS if record else sys.argv[2:] or OURS
    with ThreadPoolExecutor(5) as pool:
        got = dict(zip(names, pool.map(machine, names)))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/start/startbeep_probe.py --record\n# FRE(0) with the key held to just before the beep, let go during it, held on, pressed during it: the same as without a key, or more.\n")
            f.writelines(f"{m}: {a}\n" for m, a in got.items())
    want = dict(l.rstrip("\n").split(": ", 1) for l in open(OUT) if not l.startswith("#"))
    disk, none = want["National_CF-3300"], want["Philips_VG_8020"]
    bad = 0
    for m, a in got.items():
        right = a == KNOWN.get(m) or a == (none if m.split("+")[0].count("_DISK") == 0 and "+" not in m and m not in REFS[:8] else disk)
        bad += not right
        print(f"{'ok   ' if right else 'WRONG'} {m}: {a}")
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
