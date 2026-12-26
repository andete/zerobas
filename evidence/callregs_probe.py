#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""callregs_probe.py -- what a cartridge's CALL statement and the hook H.DIRD get from BASIC.

    python3 evidence/callregs_probe.py [MACHINE...]        the answers of the references
    python3 evidence/callregs_probe.py --check MACHINE...  those machines against the recorded answers

A cartridge of our own, 16 KB at $4000, has a STATEMENT routine that takes every name: it stores A, F, BC, DE - its own address, and the character at
HL in RAM, goes on to the `:` or the line's end and returns. Its start routine puts a handler in H.DIRD that counts its calls and keeps the byte
at HL+1. A program and typed lines then use the statement with different things behind the name.
CLEAN-ROOM: only what arrives in our own routine is read.
"""
import os, sys, tempfile, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402,F401
OUT = os.path.join(ROOT, "evidence", "callregs_probe.out")
REFS = ["Philips_VG_8020", "Philips_NMS_8250"]
LINES = ["_ZZ", "_ZZ:A=1", "_ZZ(1)", "_ZZ 5", "_ZZ,5", "_ZZ  :A=1", "_ZZ  (1)", "CALL ZZ", "CALL ZZ(1)", "_ZZ$", "PRINT 1:_ZZ:PRINT 2", "A=1"]
STORE = 0xD000


def rom():
    r = bytearray(b"\xff" * 0x4000)
    r[0:16] = bytes([0x41, 0x42, 0x10, 0x40, 0x40, 0x40, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
    # start: H.DIRD ($FF11) := JP $D100, and the handler there: push af / ld a,($D010) / inc a / ld ($D010),a / inc hl / ld a,(hl) / dec hl / ld ($D011),a / pop af / ret
    hook = [0xF5, 0x3A, 0x10, 0xD0, 0x3C, 0x32, 0x10, 0xD0, 0x23, 0x7E, 0x2B, 0x32, 0x11, 0xD0, 0xF1, 0xC9]
    init = [0x21, 0x30, 0x40, 0x11, 0x00, 0xD1, 0x01, len(hook), 0, 0xED, 0xB0, 0x3E, 0xC3, 0x32, 0x11, 0xFF, 0x21, 0x00, 0xD1, 0x22, 0x12, 0xFF, 0xC9]
    r[0x10:0x10 + len(init)] = bytes(init)
    r[0x30:0x30 + len(hook)] = bytes(hook)
    st = [0x22, 0x08, 0xD0, 0xED, 0x43, 0x0A, 0xD0, 0xED, 0x53, 0x02, 0xD0, 0xF5, 0xE1, 0x22, 0x00, 0xD0, 0x2A, 0x08, 0xD0, 0x7E, 0x32, 0x04, 0xD0,   # HL, DE, AF, (HL)
          0x7E, 0xB7, 0x28, 0x07, 0xFE, 0x3A, 0x28, 0x03, 0x23, 0x18, 0xF5, 0xB7, 0xC9]                                      # to : or 0; CF=0
    r[0x40:0x40 + len(st)] = bytes(st)
    return bytes(r)


def run(machine, slot="-cart"):
    td = tempfile.mkdtemp(prefix="callregs_")
    out, tcl, cart = (os.path.join(td, x) for x in ("o", "s.tcl", "c.rom"))
    open(cart, "wb").write(rom())
    with open(tcl, "w") as f:
        f.write("set throttle off\nset ::i -1\nset ::l {" + " ".join("{" + ln + "}" for ln in LINES) + "}\n"
                f"set ::f [open {{{out}}} w]\n" + """
proc __next {} {
  if {$::i >= 0} {
    set r {}; foreach a {0xD000 0xD001 0xD002 0xD003 0xD004 0xD010 0xD011 0xD00A 0xD00B} { lappend r [debug read memory $a] }
    puts $::f "$::i $r" }
  incr ::i
  if {$::i >= [llength $::l]} { close $::f; exit }
  for {set a 0xD000} {$a < 0xD012} {incr a} { debug write memory $a 0 }
  set t [lindex $::l $::i]
  # into the keyboard buffer: no typing speed
  set p 0xFBF0; foreach c [split "$t\\r" {}] { scan $c %c n; debug write memory $p $n; incr p }
  debug write memory 0xF3FA 0xF0; debug write memory 0xF3FB 0xFB
  debug write memory 0xF3F8 [expr {$p & 255}]; debug write memory 0xF3F9 [expr {$p >> 8}]
  after time 1.5 __next
}
after time 16 __next
""")
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, slot, cart, "-command",
                   "set renderer none; set sound_driver null", "-script", tcl]), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=100)
    rows = []
    for ln in open(out) if os.path.exists(out) else ():
        v = [int(x) for x in ln.split()]
        fl, a, de, ch, n, first = v[1], v[2], v[3] + 256 * v[4], v[5], v[6], v[7]
        got = f"A={a:02X} Z={fl >> 6 & 1} C={fl & 1} DE={'the routine' if de == 0x4040 else '%04X' % de} (HL)={ch:02X} BC={v[8] + 256 * v[9]:04X}" if de or a else "not called"
        rows.append(f"{LINES[v[0]]:22s} {got}; H.DIRD called {n}, the line begins with {first:02X}")
    return rows


def main():
    args = sys.argv[1:]
    if args[:1] == ["--check"]:
        want = [x.rstrip("\n") for x in open(OUT) if not x.startswith("#")]
        bad = 0
        for m in args[1:]:
            got = run(m)
            got += ["nothing"] * (len(want) - len(got))
            for w, g in zip(want, got):
                if w != g:
                    bad += 1
                    print(f"  DIFF {m}\n    reference {w}\n    ours      {g}")
            print(f"{m}: {len(want)} rows")
        print("RESULT:", "PASS" if not bad else f"FAIL, {bad} different")
        return bool(bad)
    all_ = {m: run(m) for m in args or REFS}
    second = run(next(iter(all_)), "-cartb")
    first = next(iter(all_))
    print("# command: python3 evidence/callregs_probe.py")
    for m, r in all_.items():
        print(f"# {m}: {len(r)} rows, {'the same' if r == all_[first] else 'NOT the same'} as {first}")
    print("\n".join(all_[first]))
    print("# the cartridge in slot 2, the third line:", second[2] if len(second) > 2 else second)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
