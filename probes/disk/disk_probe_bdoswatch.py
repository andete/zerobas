#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The BDOS calls COMMAND.COM makes for typed commands, on the CF-3300 and on zerobas.

Runs disk_probe_dossession.py's machinery (the reference DOS disk with HELLO.TXT added, the date prompt answered,
MODE 40) with a short session of its own, and logs every call at $0005 from the first watched step on: C, DE, HL
and SP, and for an FCB function the 37 bytes at DE (the caller's own FCB, in its RAM). Then the disk's files whose
name holds WATCH_FILE. Registers and the program's RAM only; no kernel byte is read.

Clean-room: registers at the $0005 entry (the PC is fair play), the calling program's own FCB.
usage: disk_probe_bdoswatch.py 'COMMAND|LINE|^Z' [WATCH_FILE]   (lines separated by |; ^Z is typed through the key
buffer, which `type` cannot do)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
LINES = sys.argv[1].split("|") if len(sys.argv) > 1 else ["COPY CON TYPED.TXT", "TYPED LINE ONE", "^Z"]
WATCH = sys.argv[2] if len(sys.argv) > 2 else "TYPED"
sys.argv = sys.argv[:1]
import disk_probe_dossession as ds  # noqa: E402

ds.SESSION = [("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4)] + \
             [(f"w{i}", line, 6) for i, line in enumerate(LINES)]
FCB_FUNCS = set(range(0x0F, 0x29)) - {0x19, 0x1A}
_orig = ds.tcl
LOGS = {}


def tcl(out):
    log = out + ".bdos"
    LOGS[out] = log
    if os.path.exists(log):
        os.unlink(log)
    fcb = " ".join(str(c) for c in sorted(FCB_FUNCS))
    watch = ("set ::cw 0\n"
             "proc cwlog {} { if {!$::cw} return; set c [reg C]; set de [reg DE]; set x {};"
             f" if {{$c in {{{fcb}}}}} {{ binary scan [debug read_block memory $de 37] H* x }};"
             f" set f [open {{{log}}} a];"
             " puts $f \"C=[format %02X $c] DE=[format %04X $de] HL=[format %04X [reg HL]] $x\"; close $f }\n"
             "debug set_bp 0x0005 {} cwlog\n")
    t = _orig(out).replace("proc next {} {", watch + "proc next {} {\n  if {[lindex [lindex $::steps 0] 0] eq \"w0\"} "
                           "{ set ::cw 1 }")
    t = t.replace('if {$tag ne \"boot\"} { type \"$typed\\r\" }',
                  'if {$typed eq \"^Z\"} { type_via_keybuf \"\\x1a\\r\" } elseif {$tag ne \"boot\"} { type \"$typed\\r\" }')
    # a line typed into a running program is not followed by the A> prompt: wait for the screen to settle only
    return t.replace("basic basicmem}", "basic basicmem " + " ".join(f"w{i}" for i in range(len(LINES) - 1)) + "}")


ds.tcl = tcl


def main():
    for tag, machine in ds.MACHINES:
        lines, listing = ds.run(machine)
        print(f"===== {tag} {machine}")
        for out, log in LOGS.items():
            if machine in out:
                print(open(log).read().rstrip() if os.path.exists(log) else "(no calls logged)")
        print("files:", [x for x in listing if WATCH in x] or "none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
