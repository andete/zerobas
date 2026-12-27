#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Why a program ended, as MSX-DOS 1 prints it on an MSX-DOS 2 kernel: our own MSXDOS.SYS (dos2break.asm) gets Ctrl-C and CTRL+STOP, makes one call or none
after each, and calls $535D for the words. The code at the break, the answer of function 65h and the screen are compared.

    dos2break.py --record                 kernel 2.20 -> evidence/dos2k_break_220.out
    dos2break.py --rom build/dos2.rom     our kernel, compared with that recording
"""
import os
import subprocess
import sys
import tempfile

import dos2entries as e
import probe_tmp  # noqa: F401  (this session's own temporary folder)

OUT = os.path.join(e.d.ROOT, "evidence", "dos2k_break_220.out")
CALLS = "none", "65h", "0Bh", "19h", "2Fh", "none", "65h", "none"         # as in dos2break.asm; the last three breaks are CTRL+STOP
TCL = r"""
set save_settings_on_exit false; set throttle off
set ::o [open {%(out)s} w]
%(key)s
debug set_bp 0x%(got)s {[debug read memory 0x100] == 0x31 && [string index [get_selected_slot 0] 0] ne "0"} {
  set s ""; foreach i {0 1 2} { append s [format " %%02X" [debug read memory [expr {0x%(code)s + $i}]]] }; puts $::o $s; debug write memory [expr {0x%(code)s + 2}] 0 }
foreach t {14 16 18 20 22} { after time $t { __key "\x03" } }
foreach t {24 26 28} { after time $t { keymatrixdown 6 2; keymatrixdown 7 16 }; after time [expr {$t + 0.3}] { keymatrixup 6 2; keymatrixup 7 16 } }
after time 31 { puts $::o [get_screen]; close $::o; exit }
"""


def run(args):
    with tempfile.TemporaryDirectory(prefix="dos2break_") as td:
        p = lambda n: os.path.join(td, n)  # noqa: E731
        subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", os.path.join(e.HERE, "dos2break.asm"), p("bin"), p("sym")], check=True, stderr=subprocess.DEVNULL)
        sym = {x.split()[0]: x.split()[2].rstrip("H") for x in open(p("sym"))}
        open(p("d.dsk"), "wb").write(e.disk(open(p("bin"), "rb").read()))
        open(p("t.tcl"), "w").write(TCL % dict(sym, out=p("o"), key=e.d.omsx_repl.key_proc()))
        r = subprocess.run(e.d.omsx_preflight.guarded([e.d.omsx_preflight.find_omsx(), *args, "-diska", p("d.dsk"), "-command", "set renderer none; set sound_driver null",
                                                       "-script", p("t.tcl")]), capture_output=True, timeout=100)
        lines = open(p("o"), encoding="latin1").read().splitlines() if os.path.exists(p("o")) else [r.stderr.decode()]
    codes = [x for x in lines if len(x) == 9]
    return [f"call {c}: A, B at the break:{x[:6]}" + (f", its answer:{x[6:]}" if c == "65h" else "") for c, x in zip(CALLS, codes)] + ["screen: " + x.strip() for x in lines[len(codes):] if x.strip()]


def main():
    a = sys.argv[1:]
    if a[:1] == ["--record"]:
        got = run([*e.NMS, "-ext", "msxdos2"])
        open(OUT, "w").write("# command: python3 probes/dos2/dos2break.py --record; kernel 2.20, -machine Philips_NMS_8250 -ext msxdos2\n" + "\n".join(got) + "\n")
        print("\n".join(got))
        return 0
    got, want = run([*e.NMS, "-cart", a[1], "-romtype", "MSXDOS2"]), open(OUT, encoding="latin1").read().splitlines()[1:]
    bad = [f"  2.20: {x}\n  ours: {y}" for x, y in zip(want, got) if x != y] + ([] if len(got) == len(want) else [f"  {len(got)} lines, not {len(want)}"])
    print("\n".join(bad) or "dos2break: the same as kernel 2.20")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
