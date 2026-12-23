#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: times our own loop in RAM on each machine with openMSX's clock; nothing of a ROM is read.
"""What an OUT to the VDP costs: 256 x OUT ($98),A against 256 x OUT ($2F),A, a port nothing uses, on the Z80 with interrupts off.

    python3 evidence/vdpwait.py MACHINE ..."""
import concurrent.futures
import os
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, "probes/lib"), os.path.join(ROOT, "tools")]
import probe_tmp                                      # noqa: E402,F401
import tempfile                                       # noqa: E402
import omsx_preflight                                 # noqa: E402

LOOP = "F3 06 00 D3 PORT 10 FC 00 18 FE"                # DI; LD B,0; OUT (n),A; DJNZ; NOP; JR $
TCL = """set throttle off
proc go {port next} {
  set a 0xD000; foreach b [split [string map [list PORT $port] {%s}]] { debug write memory $a 0x$b; incr a }
  set ::next $next; reg SP 0xD800; reg PC 0xD000
  set ::b1 [debug set_bp 0xD003 {[reg B] == 0} { set ::t0 [machine_info time] }]
  set ::b2 [debug set_bp 0xD007 {} { puts $::o [expr {([machine_info time] - $::t0) * 3579545 / 256}]; flush $::o; debug remove_bp $::b1; debug remove_bp $::b2; after time 0.01 $::next }]
}
after time 12 { set o [open OUT w]; catch {set_active_cpu z80}; go 2F {go 98 {close $::o; exit}} }
set power on
""" % LOOP


def run(machine):
    with tempfile.TemporaryDirectory(prefix="vw_") as td:
        with open(td + "/t.tcl", "w") as f:
            f.write(TCL.replace("OUT", td + "/o"))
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
        got = open(td + "/o").read().split() if os.path.exists(td + "/o") else []
        return [float(x) for x in got] if len(got) == 2 else said[-300:]


if __name__ == "__main__":
    print("# command: python3 evidence/vdpwait.py " + " ".join(sys.argv[1:]))
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        for m, g in zip(sys.argv[1:], ex.map(run, sys.argv[1:])):
            print(f"{m}: " + (f"{g[0]:.2f} T-states a turn at port $2F, {g[1]:.2f} at $98: {g[1] - g[0]:+.2f}" if isinstance(g, list) else f"🔴 {g}"))
