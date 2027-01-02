#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: BASIC's SET BEEP and BEEP on machines emulated in openMSX; only the sound chip's own registers 0, 1 and 8 are read over time.
"""How long the four sounds of BEEP last on a turbo R, with the Z80 and with the R800.

    python3 probes/basic/beeplength_probe.py --record                the original's times to evidence/beeplength_probe.out
    python3 probes/basic/beeplength_probe.py --check [MACHINE...]    ours against them: the same tones and volumes, each sound's length within 5 %"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(R, d) for d in ("probes/lib", "tools")]
import msxrun  # noqa: E402

OUT = os.path.join(R, "evidence/beeplength_probe.out")
SOUNDS = ("1,4", "2,4", "2,2", "3,4", "4,4", "4,1")
SCRIPT = r"""
set throttle off
set ::bl_l {}
set ::bl_v {}
proc bl_poll {} {
  set v "[debug read {PSG regs} 8]/[expr {[debug read {PSG regs} 0] + 256 * [debug read {PSG regs} 1]}]"
  if {$v ne $::bl_v} { set ::bl_v $v; lappend ::bl_l [format "%.4f:%s" [machine_info time] $v] }
  after time 0.0005 bl_poll
}
after time 17 { type_via_keybuf "\r\r" }
after time 18.2 { type_via_keybuf "POKE&HC000,62:POKE&HC001,@CPU@\r" }
after time 18.6 { type_via_keybuf "POKE&HC002,195:POKE&HC003,128\r" }
after time 19 { type_via_keybuf "POKE&HC004,1:DEFUSR=&HC000\r" }
after time 20 { type_via_keybuf "X=USR(0)\r" }
after time 21 { type_via_keybuf "SET BEEP @SOUND@\r" }
after time 22.5 bl_poll
after time 23 { type_via_keybuf "BEEP\r" }
after time 27 { puts $::out $::bl_l; exit }
"""


def sound(job):
    m, cpu, s = job
    t = msxrun.start(m, SCRIPT.replace("@CPU@", str(cpu)).replace("@SOUND@", s), timeout=80).out
    p = [(float(a), int(v), int(tone)) for a, v, tone in re.findall(r"([\d.]+):(\d+)/(\d+)", t if isinstance(t, str) else " ".join(t))]
    on = [(b[0] - a[0], a[1], a[2]) for a, b in zip(p, p[1:]) if a[1] and b[0] - a[0] > .001]      # a shorter one is a look between two writes to the chip
    return round(1000 * sum(x[0] for x in on)), " ".join(f"{v}/{tone}" for _, v, tone in on)


def main():
    record = sys.argv[1:2] == ["--record"]
    names = ["Panasonic_FS-A1GT"] if record else sys.argv[2:] or ["zerobas_MSXTR_JP"]
    jobs = [(m, cpu, s) for m in names for cpu in (128, 130) for s in SOUNDS]
    with ThreadPoolExecutor(6) as pool:
        got = dict(zip(jobs, pool.map(sound, jobs)))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/basic/beeplength_probe.py --record\n# Panasonic FS-A1GT: CHGCPU's value (128 Z80, 130 R800), SET BEEP's, milliseconds, then volume/tone of each step\n")
            f.writelines(f"{cpu} {s} {ms} {steps}\n" for (_, cpu, s), (ms, steps) in got.items())
        return 0
    want = {tuple(x[:2]): (int(x[2]), x[3]) for x in (l.rstrip("\n").split(" ", 3) for l in open(OUT) if not l.startswith("#"))}
    bad = 0
    for (m, cpu, s), (ms, steps) in got.items():
        w = want[str(cpu), s]
        right = steps == w[1] and abs(ms - w[0]) <= max(2, w[0] * .05)
        bad += not right
        print(f"{'ok   ' if right else 'WRONG'} {m} {'Z80 ' if cpu == 128 else 'R800'} SET BEEP {s}: {ms} ms, the original {w[0]}" + ("" if steps == w[1] else f"; steps {steps}"))
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
