#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long `LOAD"CAS:"` takes for a program saved as text: evidence/asctok_end.bas, all of it and its first 15 lines.

    python3 evidence/asctapeload_probe.py > evidence/asctapeload_probe.out

The time is the emulated machine's own, from Enter to the next prompt; a tenth of a second is the finest it sees.

CLEAN-ROOM: the text on the screen and the clock.
"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import cas_encode  # noqa: E402
import omsx_preflight  # noqa: E402

MACHINES = ("Philips_VG_8020", "zerobas_MSX1_EU", "zerobas_MSX2_EU")


def one(tmp, machine, count, lines):
    base = os.path.join(tmp, f"{machine}_{count}")
    with open(base + ".cas", "wb") as f:
        f.write(cas_encode.build_cas_ascii("T", "\r\n".join(lines) + "\r\n"))
    with open(base + ".tcl", "w") as f:
        f.write(f"""set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off
proc prompts {{}} {{ regexp -all {{(?n)^ *Ok *$}} [get_screen] }}
proc poll {{start before}} {{
    if {{[prompts] > $before}} {{ set f [open {{{base}.out}} w]; puts $f [expr {{[machine_info time] - $start}}]; close $f; exit }}
    after time 0.1 [list poll $start $before]
}}
after time 7 {{ cassetteplayer insert {{{base}.cas}} }}
after time 8 {{ type "LOAD\\"CAS:\\"\\r"; after time 1 [list poll [machine_info time] [prompts]] }}
after time 600 {{ exit }}
""")
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-script", base + ".tcl"]), capture_output=True, timeout=200)
    return float(open(base + ".out").read())


def main():
    program = [s.rstrip() for s in open(os.path.join(HERE, "asctok_end.bas")) if not s.startswith("1 REM @")]
    print("# command: python3 evidence/asctapeload_probe.py")
    jobs = [(m, n) for n in (15, len(program)) for m in MACHINES]
    with tempfile.TemporaryDirectory(prefix="asctape_") as tmp, concurrent.futures.ThreadPoolExecutor(3) as pool:
        for (m, n), secs in zip(jobs, pool.map(lambda j: one(tmp, *j, program[:j[1]]), jobs)):
            print(f"{n:4} lines  {m:18} {secs:6.1f} s")


if __name__ == "__main__":
    main()
