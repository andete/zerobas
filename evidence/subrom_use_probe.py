#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which main-ROM BIOS calls go through the sub-ROM on MSX2 and MSX2+ machines, per screen mode.

CLEAN-ROOM: black box. Our own code in RAM calls the published entries. Read are the slot that is selected in page 0
after each write to the slot registers ($A8, $FFFF), and whether a published sub-ROM entry is reached. No ROM byte is
read and no instruction of a ROM is followed.

usage: subrom_use_probe.py [MACHINE ...]
"""
import concurrent.futures as cf, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib", "probes")]
import probe_tmp, omsx_preflight  # noqa: E401,F401
REFS = ["Philips_NMS_8250", "Panasonic_FS-A1", "Sony_HB-F1XD", "Panasonic_FS-A1WX"]
# name: entry, registers, 1 = after SCALXY + MAPXY + SETATR for the point (10,10)
CALLS = {
    "DISSCR": (0x41, {}, 0), "ENASCR": (0x44, {}, 0), "WRTVDP": (0x47, dict(b=0xF1, c=7), 0), "RDVRM": (0x4A, dict(hl=0x100), 0),
    "WRTVRM": (0x4D, dict(hl=0x100, a=1), 0), "SETRD": (0x50, dict(hl=0x100), 0), "SETWRT": (0x53, dict(hl=0x100), 0),
    "FILVRM": (0x56, dict(hl=0x100, bc=16, a=1), 0), "LDIRMV": (0x59, dict(hl=0x100, de=0xC800, bc=16), 0),
    "LDIRVM": (0x5C, dict(hl=0xC800, de=0x100, bc=16), 0), "CHGMOD": (0x5F, None, 0), "CHGCLR": (0x62, None, 0),
    "CLRSPR": (0x69, {}, 0), "INITXT": (0x6C, {}, 0), "INIT32": (0x6F, {}, 0), "INIGRP": (0x72, {}, 0), "INIMLT": (0x75, {}, 0),
    "SETTXT": (0x78, {}, 0), "SETT32": (0x7B, {}, 0), "SETGRP": (0x7E, {}, 0), "SETMLT": (0x81, {}, 0), "CALPAT": (0x84, dict(a=1), 0),
    "CALATR": (0x87, dict(a=1), 0), "GSPSIZ": (0x8A, {}, 0), "GRPPRT": (0x8D, dict(a=65), 0), "CHPUT": (0xA2, dict(a=65), 0),
    "BEEP": (0xC0, {}, 0), "CLS": (0xC3, dict(a=0), 0), "ERAFNK": (0xCC, {}, 0), "DSPFNK": (0xCF, {}, 0), "TOTEXT": (0xD2, {}, 0),
    "RIGHTC": (0xFC, {}, 1), "LEFTC": (0xFF, {}, 1), "UPC": (0x102, {}, 1), "TUPC": (0x105, {}, 1), "DOWNC": (0x108, {}, 1),
    "TDOWNC": (0x10B, {}, 1), "SCALXY": (0x10E, dict(bc=10, de=10), 1), "MAPXY": (0x111, dict(bc=10, de=10), 1),
    "FETCHC": (0x114, {}, 1), "STOREC": (0x117, dict(a=0x80, hl=0x100), 1), "SETATR": (0x11A, dict(a=5), 1), "READC": (0x11D, {}, 1),
    "SETC": (0x120, {}, 1), "NSETCX": (0x123, dict(hl=5), 1), "GTASPC": (0x126, {}, 1), "PNTINI": (0x129, dict(a=5), 1),
    "SCANR": (0x12C, dict(b=0, c=0, de=10), 1), "SCANL": (0x12F, {}, 1), "RDVDP": (0x13E, {}, 0), "BIGFIL": (0x16B, dict(hl=0x100, bc=16, a=1), 0),
    "NSETRD": (0x16E, dict(hl=0x100), 0), "NSTWRT": (0x171, dict(hl=0x100), 0), "NRDVRM": (0x174, dict(hl=0x100), 0),
    "NWRVRM": (0x177, dict(hl=0x100, a=1), 0),
}
MODES = range(9)


def load(r):
    r = dict(r); o = b""
    for p, op in (("bc", 1), ("de", 0x11), ("hl", 0x21)):
        if p in r: o += bytes([op, r[p] & 255, r[p] >> 8])
    for q, op in (("b", 6), ("c", 0x0E)):
        if q in r: o += bytes([op, r[q]])
    return o + (bytes([0x3E, r["a"], 0xB7]) if "a" in r else b"")      # OR A: CLS wants the Z flag


def call(a): return bytes([0xCD, a & 255, a >> 8])


def stub(mode, name):
    entry, regs, cursor = CALLS[name]
    pre = b"\xf3\x31\x00\xd0\x3a\xc1\xfc\x26\x40" + call(0x24) + bytes([0x3E, mode]) + call(0x5F)
    if cursor:
        pre += load(dict(bc=10, de=10)) + call(0x10E) + call(0x111) + load(dict(a=5)) + call(0x11A)
    body = load(dict(a=mode) if regs is None else regs) + call(entry)
    return pre + b"\xfb\x76\xf3", body          # EI, HALT, DI: the frame's interrupt is over before the call starts


def run(machine):
    tests = [(n, m) for n in CALLS for m in MODES]
    rows = []
    for n, m in tests:
        pre, body = stub(m, n)
        rows.append("{%s %d %d %s}" % (n, m, len(pre), (pre + b"\0" + body + b"\0\xf3\x18\xfe").hex()))
    td = tempfile.mkdtemp(); out = os.path.join(td, "o")
    subs = " ".join(str(a) for a in range(0x69, 0x259, 4))
    tcl = f'''set renderer none; set sound_driver null; set throttle off; set power on
set T {{{" ".join(rows)}}}
set o [open {{{out}}} w]; set i -1; set on 0; set n 0; set hits {{}}; set bpa {{}}; set was 0
proc p0 {{}} {{ set s [get_selected_slot 0]; set b [lindex $s 1]; if {{$b eq "X"}} {{return [lindex $s 0]}}; expr {{128|($b<<2)|[lindex $s 0]}} }}
proc look {{}} {{ if {{!$::on}} return; set s [expr {{[p0]==[peek 0xFAF8]}}]; if {{$s && !$::was}} {{incr ::n}}; set ::was $s }}
proc ev {{}} {{ if {{$::on}} {{after time 0.0000005 look}} }}
proc hit {{}} {{ if {{$::on && [p0]==[peek 0xFAF8]}} {{ set h [format %03X [reg pc]]; if {{[lsearch $::hits $h]<0 && [llength $::hits]<4}} {{lappend ::hits $h}} }} }}
proc next {{}} {{
  foreach b $::bpa {{debug remove_bp $b}}; set ::bpa {{}}; set ::on 0; incr ::i
  if {{$::i>=[llength $::T]}} {{ close $::o; exit }}
  lassign [lindex $::T $::i] nm md lp hex; set k 0
  foreach {{a b}} [split $hex {{}}] {{ poke [expr {{0xC000+$k}}] [expr 0x$a$b]; incr k }}
  lappend ::bpa [debug set_bp [expr {{0xC000+$lp}}] {{}} {{ set ::on 1; set ::n 0; set ::was 0; set ::hits {{}}; set ::t0 [machine_info time] }}]
  lappend ::bpa [debug set_bp [expr {{0xC000+$k-4}}] {{}} [list done $nm $md]]
  reg pc 0xC000; set j $::i; after time 2 [list late $j $nm $md]
}}
proc done {{nm md}} {{ puts $::o "$nm $md $::n [join $::hits ,] [expr {{round(([machine_info time]-$::t0)*3579545)}}]"; set ::on 0; after time 0.00001 next }}
proc late {{j nm md}} {{ if {{$j==$::i}} {{ puts $::o "$nm $md hang - 0"; next }} }}
debug set_watchpoint write_io 0xA8 {{}} ev; debug set_watchpoint write_mem 0xFFFF {{}} ev
foreach a {{{subs}}} {{ debug set_bp $a {{$::on}} hit }}
after time 14 {{ puts $o "sub [format %02X [peek 0xFAF8]]"; next }}
'''
    f = os.path.join(td, "s.tcl"); open(f, "w").write(tcl)
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-script", f]), capture_output=True, text=True, timeout=280)
    res = {}
    for l in open(out).read().split("\n")[1:]:
        p = l.split(" ")
        if len(p) == 5: res[p[0], int(p[1])] = (p[2], p[3], int(p[4]))
    if len(res) != len(tests): print(machine, "incomplete", len(res), r.stderr[-300:])
    return res


def main():
    machines = sys.argv[1:] or REFS + ["zerobas_CBIOS_MSX2_EU", "zerobas_CBIOS_MSX2+_JP"]
    print("# command: python3 evidence/subrom_use_probe.py", " ".join(sys.argv[1:]))
    with cf.ThreadPoolExecutor(3) as p: R = list(p.map(run, machines))
    for k, m in enumerate(machines): print(f"# {k + 1} = {m}")
    print("# per mode: S = the sub-ROM is selected during the call, . = never, h = no return within 2 s\n")
    print(f"{'call':8}" + "".join(f"{k + 1:<11}" for k in range(len(machines))) + "sub-ROM entries reached (machine: entries)")
    for n in CALLS:
        cols, ent = [], {}
        for k, r in enumerate(R):
            q = [r.get((n, m), ("?", "", 0)) for m in MODES]
            cols.append("".join("h" if x[0] == "hang" else "?" if x[0] == "?" else "." if x[0] == "0" else "S" for x in q))
            e = sorted({x[1] for x in q if x[1] not in ("", "-")})
            if e: ent.setdefault(" ".join(e), []).append(str(k + 1))
        print(f"{n:8}" + "".join(f"{c:<11}" for c in cols) + "; ".join(f"{''.join(v)}: {e}" for e, v in ent.items()))
    print("\ncycles in SCREEN 1, 2, 5, 8")
    for n in CALLS:
        print(f"{n:8}" + "  ".join("/".join(str(r.get((n, m), (0, 0, 0))[2]) for m in (1, 2, 5, 8)) for r in R))


if __name__ == "__main__": main()
