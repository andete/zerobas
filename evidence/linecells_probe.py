#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which published cells the line editor keeps its state in: the character under the cursor, and where the input began.

CLEAN-ROOM: black box. Read are the values of published RAM cells and the address and value of writes to them, while
lines are typed. No ROM byte is read. Each run has its own copy of the machine's saved memory.

usage: linecells_probe.py [MACHINE ...]
"""
import concurrent.futures as cf, os, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib", "probes")]
import probe_tmp, omsx_preflight  # noqa: E401,F401
MACHINES = ["Philips_VG_8020", "Philips_NMS_8250", "Sony_HB-F900", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT",
            "zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK"]
CELLS = {"FSTPOS": (0xFBCA, 0xFBCB), "CURSAV": (0xFBCC, 0xFBCC), "HIMEM": (0xFC4A, 0xFC4B), "MEMSIZ": (0xF672, 0xF673),
         "STKTOP": (0xF674, 0xF675), "EXBRSA": (0xFAF8, 0xFAF8)}
# what is typed (\x1d = cursor left), and what it shows
STEPS = [("AB\x1d", "AB, one left: the cursor is on B"), ("\x1d", "again: on A"), ("\r", "Enter"),
         ("10 REM\r", "a program line"), ('INPUT"AB";A\r', "INPUT waits after AB? "), ("5\r", "answered"),
         ("CLEAR 200,&HD000\r", "CLEAR"), ("MAXFILES=2\r", "MAXFILES")]


def run(m):
    td = tempfile.mkdtemp(); out = td + "/o"
    keys = " ".join(k.encode("latin-1").hex() for k, _ in STEPS)
    vals = " ".join(f"{k}=" + "".join(f"[format %02X [peek {a}]]" for a in range(b, a0 - 1, -1)) for k, (a0, b) in CELLS.items())
    tcl = f'''set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; after realtime 55 exit
set o [open {{{out}}} w]; set i 0; set L {{{keys}}}; array set n {{}}
proc vals {{}} {{ set s ""; foreach k [lsort [array names ::n]] {{ append s " $k:$::n($k)" }}
  puts $::o "{vals} row [peek 0xF3DC] column [peek 0xF3DD]; writes$s"; flush $::o; array unset ::n; array set ::n {{}} }}
proc wr {{k}} {{ if {{![info exists ::n($k)]}} {{ set ::n($k) 0 }}; incr ::n($k) }}
proc nxt {{}} {{ vals; if {{$::i>=[llength $::L]}} {{ close $::o; exit }}; type [binary format H* [lindex $::L $::i]]; incr ::i; after time 5 nxt }}
after time 28 {{ type "\\r"; after time 4 {{ {"".join(f"debug set_watchpoint write_mem {{{a} {b}}} {{}} {{wr {k}}}; " for k, (a, b) in CELLS.items())}nxt }} }}
'''
    f = td + "/s.tcl"; open(f, "w").write(tcl)
    home = td + "/home"; os.mkdir(home); user = os.path.expanduser("~/.openMSX")
    os.symlink(os.environ.get("OPENMSX_USER_DATA") or user + "/share", home + "/share")
    if os.path.isdir(f"{user}/persistent/{m}"): shutil.copytree(f"{user}/persistent/{m}", f"{home}/persistent/{m}")
    env = {k: v for k, v in os.environ.items() if k != "OPENMSX_USER_DATA"}
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", f]), env=dict(env, OPENMSX_HOME=home), capture_output=True, text=True, timeout=120)
    L = open(out).read().split("\n")[:-1] if os.path.exists(out) else []
    return L if len(L) == len(STEPS) + 1 else L + ["INCOMPLETE " + r.stderr[-300:]]


def main():
    ms = sys.argv[1:] or MACHINES
    print("# command: python3 evidence/linecells_probe.py " + " ".join(sys.argv[1:]))
    print("# after each step: the cells (hex, two-byte cells high byte first; FSTPOS = column, row), the cursor, and how often each cell was written")
    with cf.ThreadPoolExecutor(7) as p:
        for m, L in zip(ms, p.map(run, ms)):
            print("\n" + m)
            for t, x in zip(["at the prompt"] + [d for _, d in STEPS] + ["?"], L): print(f"  {t}:\n      {x}")


if __name__ == "__main__": main()
