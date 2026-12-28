#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""speedrest_probe.py -- how long statements take that the keyword timings do not cover, on a real machine and on ours.

    python3 evidence/speedrest_probe.py            the four generations, each beside its reference; exit 1 when one of ours is slower

A program of our own runs each statement in a FOR loop of integers and writes a number to $A000 between the loops; the time of the emulated
machine at each write is kept. The loop itself is in both. CLEAN-ROOM: programs are typed, and writes to one address in RAM are timed.
"""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_refcache  # noqa: E402

PAIRS = [("Philips_VG_8020", "zerobas_MSX1_EU"), ("Philips_NMS_8250", "zerobas_MSX2_EU_DISK"), ("Panasonic_FS-A1WSX", "zerobas_MSX2P_JP_DISK"),
         ("Panasonic_FS-A1GT", "zerobas_MSXTR_JP_DISK")]
LOOPS = [(400, 'A=FRE(0)'), (300, 'A=FRE("")'), (400, 'A=VDP(1)'), (300, 'VDP(7)=VDP(7)'), (200, 'SPRITE$(1)=B$'), (200, 'PUT SPRITE 0,(I,9),9,1'),
         (200, 'A$=SPRITE$(1)'), (150, 'INTERVAL ON:INTERVAL OFF'), (200, 'SPRITE ON:SPRITE STOP'), (300, 'A=BASE(5)'), (200, 'A$=INKEY$'),
         (200, 'A=STICK(0)+STRIG(0)'), (300, 'A=POS(0)+CSRLIN'), (200, 'SOUND 8,0'), (200, 'KEY 1,B$'), (200, 'A$=HEX$(I)+BIN$(I)'), (200, 'A$=MID$(B$,2,3)'),
         (200, 'A=INSTR(B$,"H")'), (200, 'SWAP A,D'), (400, 'A$=STR$(I)+"X"'), (400, 'A$=B$+"X"'), (400, 'A$=B$'), (400, 'A=I+I'), (300, 'A=I*3.5'),
         (30, 'A=SIN(1)'), (200, 'Q(I)=I'), (200, 'A=Q(I)+A'), (200, 'GOSUB 900'), (20, 'RESTORE 901:FOR J=1 TO 30:READ A%:NEXT'),
         (20, 'RESTORE 902:FOR J=1 TO 8:READ A$:NEXT')]


def program():
    ln = ['5 DEFINT Z', '6 SCREEN 1:DIM Q(400):B$="ABCDEFGH":D=2']
    ln += [f"{10 * k + 10} POKE &HA000,{k}:FOR I=1 TO {n}:{b}:NEXT" for k, (n, b) in enumerate(LOOPS)]
    return ln + [f"{10 * len(LOOPS) + 10} POKE &HA000,{len(LOOPS)}:END", "900 RETURN", "901 DATA " + ",".join(str(i * 37) for i in range(30)),
                 "902 DATA AA,BB,\"CC\",DD,EE,FF,GG,HH", "RUN"]


def run(m):
    d = tempfile.mkdtemp()
    out, tcl = os.path.join(d, "o"), os.path.join(d, "t.tcl")
    s = ["set renderer none; set sound_driver null; set throttle off; set save_settings_on_exit false", f"set f [open {{{out}}} w]", omsx_repl.key_proc(),
         f"proc mk {{}} {{ puts $::f \"$::wp_last_value [machine_info time]\"; flush $::f; if {{$::wp_last_value == {len(LOOPS)}}} {{ exit }} }}"]
    t = 9.0 if m.startswith("zerobas") else 18.0
    s.append('after time %g {__key "\\r"}' % (t - 2))            # the CF-3300's kind asks for a date
    for x in program():
        x += "\r"
        for a in range(0, len(x), 30):
            s.append("after time %g {__key [subst -nocommands -novariables {%s}]}" % (t, x[a:a + 30].replace("\\", "\\\\").replace("\r", "\\r")))
            t += .45
    s.append("after time %g {debug set_watchpoint write_mem 0xA000 {} mk}" % (t - .5))
    s.append("after time %g exit" % (t + 90))
    with open(tcl, "w") as f:
        f.write("\n".join(s))
    probe_refcache.launch([omsx_preflight.find_omsx(), "-machine", m, "-script", tcl], [out], timeout=200)
    ev = [(int(v), float(x)) for v, x in re.findall(r"(\d+) (\d+\.\d+)", open(out).read())]
    return {v: b - a for (v, a), (w, b) in zip(ev, ev[1:]) if w == v + 1}


def main():
    ms = [m for p in PAIRS for m in p]
    with ThreadPoolExecutor(4) as ex:
        got = dict(zip(ms, ex.map(run, ms)))
    print("# command: python3 evidence/speedrest_probe.py\n# seconds of the emulated machine for the whole loop: the reference, ours")
    print("# " + " | ".join(f"{a} {b}" for a, b in PAIRS))
    slow = 0
    for k, (n, b) in enumerate(LOOPS):
        cells = []
        for r, o in PAIRS:
            x, y = got[r].get(k), got[o].get(k)
            bad = x is None or y is None or y > x
            slow += bad
            cells.append(f"{x or 0:6.3f} {y or 0:6.3f}{'!' if bad else ' '}")
        print(f"{n:4d} x {b:40s} " + " | ".join(cells))
    print(f"# {len(LOOPS) * len(PAIRS)} pairs, {slow} where ours is slower or not measured")
    return bool(slow)


if __name__ == "__main__":
    raise SystemExit(main())
