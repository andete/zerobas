#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: reads the active CPU, registers, the S1990's register 6 and the work-area byte $FCB1 when a disk's own
# boot sector is entered. No ROM byte is read and no ROM code is traced.
"""Which CPU a turbo R is in when it starts a disk: at each entry of the boot sector ($C01E), and after 25 seconds.

    python3 evidence/trdiskboot.py [DISK...]      (default: build/zerobas-dos-720k.dsk; each run gets a copy)
"""
import concurrent.futures
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("probes/lib", "tools"):
    sys.path.insert(0, os.path.join(REPO, d))
import omsx_preflight  # noqa: E402
import openmsx_paths  # noqa: E402
import probe_tmp  # noqa: E402,F401

MACHINES = ("Panasonic_FS-A1GT", "zerobas_CBIOS_MSXTR_JP_DISK")
TCL = r'''set throttle off
set o [open {@OUT@} w]
proc state {w} { puts $::o [format "  t=%6.3f %-12s cpu=%s R#6=$%02X $FCB1=$%02X" [machine_info time] $w [get_active_cpu] [debug read {S1990 regs} 6] [debug read memory 0xFCB1]]; flush $::o }
debug set_bp 0xC01E {} {state "boot sector"}
after time 25 { state "at 25 s"; close $::o; exit }
'''


def go(job):
    machine, disk = job
    td = tempfile.mkdtemp(prefix="trdisk_")
    try:
        with open(os.path.join(td, "s.tcl"), "w") as f:
            f.write(TCL.replace("@OUT@", os.path.join(td, "out")).replace("$FCB1=", "\\$FCB1=").replace("=$%", "=\\$%"))
        os.makedirs(os.path.join(td, "home"))
        cmd = [omsx_preflight.find_omsx(), "-machine", machine, "-diska", shutil.copy(disk, td),
               "-command", "set renderer none; set sound_driver null", "-script", os.path.join(td, "s.tcl")]
        env = dict(os.environ, OPENMSX_HOME=os.path.join(td, "home"), OPENMSX_USER_DATA=str(openmsx_paths.find_user_share()))
        subprocess.run(omsx_preflight.guarded(cmd), env=env, capture_output=True, text=True, timeout=300)
        out = os.path.join(td, "out")
        return open(out).read() if os.path.exists(out) else "  NO READING\n"
    finally:
        shutil.rmtree(td, ignore_errors=True)


def main():
    disks = sys.argv[1:] or [os.path.join(REPO, "build", "zerobas-dos-720k.dsk")]
    jobs = [(m, d) for d in disks for m in MACHINES]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for (m, d), text in zip(jobs, pool.map(go, jobs)):
            print(f"{m}, {os.path.basename(d)}:\n{text}", end="")


if __name__ == "__main__":
    main()
