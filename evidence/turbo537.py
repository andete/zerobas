#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: times our own loop in RAM and reads I/O ports $40 / $41; nothing of a ROM is read.
"""The 5.37 MHz mode of the Panasonic MSX2+ (switched device 8, port $41): does the BIOS switch it on, by itself or for a key held at start?

    python3 evidence/turbo537.py MACHINE [keys]      keys: also one start for each of the 88 keys, held from power-on

Speed: 256 x (OUT ($2F),A; DJNZ), 26 T-states a turn: 26 at 3.58 MHz, 17.3 at 5.37 MHz, in units of 1 / 3.579545 MHz."""
import collections
import concurrent.futures
import os
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, "probes/lib"), os.path.join(ROOT, "tools")]
import probe_tmp                                      # noqa: E402,F401
import tempfile                                       # noqa: E402
import omsx_preflight                                 # noqa: E402

TCL = """set throttle off
proc speed {next} {
  set a 0xD000; foreach b {F3 06 00 D3 2F 10 FC 00 18 FE} { debug write memory $a 0x$b; incr a }
  set ::next $next; reg SP 0xD800; reg PC 0xD000
  set ::b1 [debug set_bp 0xD003 {[reg B] == 0} { set ::t0 [machine_info time] }]
  set ::b2 [debug set_bp 0xD007 {} { puts $::o [format %.1f [expr {([machine_info time] - $::t0) * 3579545 / 256}]]; debug remove_bp $::b1; debug remove_bp $::b2; after time 0.01 $::next }]
}
KEY
after time 14 { set o [open OUT w]; debug write ioports 0x40 8; puts $o [format "%02X %02X" [debug read ioports 0x40] [debug read ioports 0x41]]
  speed { debug write ioports 0x41 0; speed { close $o; exit } } }
set power on
"""


def run(machine, key=None):
    with tempfile.TemporaryDirectory(prefix="t537_") as td:
        hold = f"keymatrixdown {key[0]} {1 << key[1]}\nafter time 12 {{ keymatrixup {key[0]} {1 << key[1]} }}" if key else ""
        with open(td + "/t.tcl", "w") as f:
            f.write(TCL.replace("OUT", td + "/o", 1).replace("KEY", hold))
        env = dict(os.environ, OPENMSX_HOME=td)
        env.setdefault("OPENMSX_USER_DATA", os.path.expanduser("~/.openMSX/share"))
        p = subprocess.Popen(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-command", "set renderer none; set sound_driver null",
                                                     "-machine", machine, "-control", "stdio", "-script", td + "/t.tcl"]),
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        try:
            said = p.communicate(timeout=30)[0].decode("latin-1")
        except subprocess.TimeoutExpired:
            p.kill()
            said = "time-out " + p.communicate()[0].decode("latin-1")
        got = open(td + "/o").read().split("\n")[:3] if os.path.exists(td + "/o") else []
        return tuple(got) if len(got) == 3 and got[2] else ("no reading", said[-200:], "")


if __name__ == "__main__":
    m = sys.argv[1]
    print("# command: python3 evidence/turbo537.py " + " ".join(sys.argv[1:]))
    a = run(m)
    print(f"{m}: ports $40 $41 after OUT ($40),8: {a[0]}; a turn takes {a[1]}, after OUT ($41),0 {a[2]}")
    if sys.argv[2:] == ["keys"]:
        keys = [(r, b) for r in range(11) for b in range(8)]
        with concurrent.futures.ThreadPoolExecutor(5) as ex:
            by = collections.defaultdict(list)
            for k, g in zip(keys, ex.map(lambda k: run(m, k), keys)):
                by[g].append(f"{k[0]}.{k[1]}")
        for g, ks in by.items():
            print(f"  {len(ks)} keys held at start: {g}" + ("" if len(ks) > 40 else ": row.bit " + " ".join(ks)))
