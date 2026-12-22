#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: breakpoints at two published hooks; six published work-area words are read, no ROM byte.
"""BASIC's memory pointers at H.STKE ($FEDA) and H.RUNC ($FECB) during a start-up without a disk: TXTTAB is 0 without a BASIC.

    python3 evidence/xhrunctxt_run.py > evidence/AE_xhrunctxt.out"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "lib"))
import omsx_preflight  # noqa: E402


def boot(m):
    with tempfile.TemporaryDirectory() as d:
        out=d+"/o"
        open(d+"/t.tcl","w").write(f'''set throttle off
set o [open {{{out}}} w]
proc shot n {{ set l "$n t=[format %.1f [machine_info time]]"; foreach {{k a}} {{BOTTOM 0xFC48 HIMEM 0xFC4A MEMSIZ 0xF672 STKTOP 0xF674 TXTTAB 0xF676 VARTAB 0xF6C2}} {{ append l " $k=[format %02X%02X [debug read memory [expr {{$a+1}}]] [debug read memory $a]]" }}; puts $::o $l; flush $::o }}
debug set_bp 0xFEDA {{}} {{ shot H.STKE }}
debug set_bp 0xFECB {{}} {{ shot H.RUNC }}
after time 22 {{ close $o; exit }}
''')
        env=dict(os.environ,OPENMSX_HOME=d); env.setdefault("OPENMSX_USER_DATA",os.path.expanduser("~/.openMSX/share"))
        subprocess.run([omsx_preflight.find_omsx(),"-machine",m,"-command","set renderer none","-script",d+"/t.tcl"],env=env,capture_output=True,timeout=200)
        return open(out).read()

M = ["National_CF-3300","Philips_NMS_8250","Panasonic_FS-A1WSX","zerobas_MSX1_EU_DISK","zerobas_CBIOS_MSX1_EU_DISK","zerobas_CBIOS_MSX2_EU_DISK","zerobas_CBIOS_MSX2+_JP_DISK"]
with ThreadPoolExecutor(3) as p:
    print("# command: python3 evidence/xhrunctxt_run.py")
    for m,t in zip(M,p.map(boot,M)): print(m); print("  "+"\n  ".join(t.splitlines()[:6]))
