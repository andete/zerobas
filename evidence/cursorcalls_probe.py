#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""READC, SETC, NSETCX, SCANR and SCANL of both ROMs in SCREEN 0-8, with positions and masks a program seldom uses.

CLEAN-ROOM: black box. Our own code calls published BIOS and sub-ROM entries; read are registers, work-area cells and VRAM after the
return. No ROM byte is read.

usage: cursorcalls_probe.py [-v] [CALL [MODE]]     -v: every case that differs
"""
import concurrent.futures as cf, os, random, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib")]
import probe_tmp, omsx_preflight, openmsx_paths  # noqa: E401,F401
REFS = ["Philips_NMS_8250", "Panasonic_FS-A1WX"]
OURS = {"Philips_NMS_8250": "zerobas_CBIOS_MSX2_EU", "Panasonic_FS-A1WX": "zerobas_CBIOS_MSX2+_JP"}
CALLS = {"READC": (0x11D, 0), "SETC": (0x120, 0), "NSETCX": (0x123, 0), "SCANR": (0x12C, 0), "SCANL": (0x12F, 0),
         "sub READC": (0x95, 1), "sub SETC": (0x9D, 1), "sub SCANR": (0xC1, 1), "sub SCANL": (0xC5, 1)}
PER = 14


def cases():
    r = random.Random(1223); out = []
    for mode in range(9):
        for call in CALLS:
            for k in range(PER):
                if mode < 5:
                    cloc = r.choice([r.randrange(0x1800), r.randrange(0x4000), r.randrange(0x10000), r.randrange(0x10000) & 0x1FF8 | 0xF8])
                    mask = r.choice([1 << r.randrange(8), 0xF0, 0x0F, r.randrange(256)])
                else:
                    cloc = r.choice([r.randrange(256), r.randrange(512), 0, 255]); mask = r.choice([r.randrange(212), r.randrange(256)])
                fg = r.choice([r.randrange(16), r.randrange(4), r.randrange(256)]); brd = r.randrange(4 if mode == 6 else 16)
                out.append((mode, call, cloc, mask, fg, brd, r.choice([0, 0, 3, 8]), r.choice([1, 7, 40, 300, 0]), r.choice([1, 5, 300]), r.choice([0, 1]), r.choice([0, 0, 1])))
    return out


def vram():
    r = random.Random(5); b = bytearray()
    while len(b) < 0x20000: b += bytes([r.choice([0x11, 0x12, 0x21, 0xF4, 0x00, 0xFF, 0x05, 0x33, r.randrange(256)])]) * r.choice([1, 1, 2, 5, 20])
    return bytes(b[:0x20000])


TCL = '''set renderer none; set sound_driver null; set throttle off
fconfigure stdout -translation lf
set f [open {TD/v} rb]; set V [read $f]; close $f; set o [open {OUT} w]; set i -1; set scr -1; set bps {}
set C {CASES}
proc w16 {a v} { poke $a [expr {$v&255}]; poke [expr {$a+1}] [expr {$v>>8}] }
proc r16 {a} { expr {[peek $a]|[peek [expr {$a+1}]]<<8} }
proc arm {a cmd} { lappend ::bps [debug set_bp $a {} $cmd] }
proc clr {} { foreach b $::bps { catch {debug remove_bp $b} }; set ::bps {} }
proc code {h} { debug write_block memory 0xC000 [binary format H* $h] }
proc next {} { clr; incr ::i; if {$::i>=[llength $::C]} { close $::o; exit }
  set c [lindex $::C $::i]
  if {[lindex $c 0]!=$::scr} { set ::scr [lindex $c 0]; code f33100d03e[format %02x $::scr]cd5f00fb18fe; reg pc 0xC000; after time 0.8 go } else go }
proc go {} { lassign [lindex $::C $::i] m entry sub cloc mask fg brd log hl de b page
  debug write_block {physical VRAM} 0 $::V
  w16 0xF92A $cloc; poke 0xF92C $mask; poke 0xF3F2 $fg; poke 0xFCB2 $brd; poke 0xFB02 $log; poke 0xFAF6 $page
  w16 0xF942 0x1111; poke 0xF944 0x11; w16 0xF867 3
  set e [format %02x%02x [expr {$entry&255}] [expr {$entry>>8}]]
  code [expr {$sub ? "dd21${e}cd5f0118fe" : "cd${e}18fe"}]
  set ::ret [expr {$sub ? 0xC007 : 0xC003}]; set ::now $::i
  reg af 0x5A00; reg bc [expr {$b*256+0x77}]; reg de $de; reg hl $hl; reg ix 0x1234; reg sp 0xD000; reg pc 0xC000
  arm $::ret back; after time 1.5 [list late $::i] }
proc back {} { clr; set ::R [format {%04X %04X %04X %04X %04X %02X %04X %02X %04X} [reg af] [reg bc] [reg de] [reg hl] [r16 0xF92A] [peek 0xF92C] [r16 0xF942] [peek 0xF944] [r16 0xF867]]; after time 0.02 done }
proc late {n} { if {$n==$::i && [llength $::bps]} { puts $::o "$n HANG"; next } }
proc done {} { set v [debug read_block {physical VRAM} 0 0x20000]; set l {}; set n 0
  if {![string equal $v $::V]} { for {set a 0} {$a<0x20000} {incr a 256} { if {![string equal [string range $v $a $a+255] [string range $::V $a $a+255]]} {
    binary scan [string range $v $a $a+255] cu* x; binary scan [string range $::V $a $a+255] cu* y; set k $a
    foreach p $x q $y { if {$p!=$q} { incr n; if {$n<=40} { lappend l [format %05X=%02X $k $p] } }; incr k } } } }
  puts $::o "$::i $::R $n [join $l ,]"; next }
after time 14 next
after time 1500 {close $o; exit}
'''


def run(j):
    m, part, C = j
    td = tempfile.mkdtemp(); out = os.path.join(td, "o"); os.makedirs(td + "/h"); open(td + "/v", "wb").write(vram())
    env = dict(os.environ, OPENMSX_HOME=td + "/h"); env.setdefault("OPENMSX_USER_DATA", openmsx_paths.find_user_share())
    L = " ".join("{" + " ".join(map(str, (c[0], *CALLS[c[1]], *c[2:]))) + "}" for c in C)
    f = os.path.join(td, "s.tcl"); open(f, "w").write(TCL.replace("TD", td).replace("OUT", out).replace("CASES", L))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", f]), capture_output=True, timeout=110, env=env)
    R = {}
    for l in open(out).read().splitlines() if os.path.exists(out) else []:
        p = l.split(); R[int(p[0])] = p[1:]
    return (m, part), [R.get(i, ["NONE"]) for i in range(len(C))]


def verdict(call, a, b):
    if a == b: return "same"
    if len(a) < 5 or len(b) < 5: return "RESULT"
    base = call.split()[-1]
    res = lambda p: (p[4:9], p[9:], p[0][:2] if base == "READC" else "", p[3] if base in ("SCANR", "SCANL") else "", p[2] if base == "SCANR" else "")
    return "regs" if res(a) == res(b) else "RESULT"


def main():
    v = "-v" in sys.argv; sel = [a for a in sys.argv[1:] if a != "-v"]
    C = [c for c in cases() if (not sel or c[1] == sel[0]) and (len(sel) < 2 or c[0] == int(sel[1]))]
    N = 2; parts = [C[k * len(C) // N:(k + 1) * len(C) // N] for k in range(N)]
    with cf.ThreadPoolExecutor(8) as p: R = dict(p.map(run, [(m, k, parts[k]) for k in range(N) for m in REFS + [OURS[r] for r in REFS]]))
    g = {m: sum((R[(m, k)] for k in range(N)), []) for m in REFS + [OURS[r] for r in REFS]}
    print("# command: python3 evidence/cursorcalls_probe.py" + "".join(" " + a for a in sys.argv[1:]) + f"\n# {len(C)} cases a machine: how many end otherwise on ours (VRAM, cells, documented registers) + how many only leave other registers")
    print("# machines: " + ", ".join(f"{r} ({OURS[r]})" for r in REFS)); tot = 0
    for call in CALLS:
        row = []
        for mode in range(9):
            t = []
            for r in REFS:
                q = [verdict(call, g[r][i], g[OURS[r]][i]) for i, c in enumerate(C) if c[0] == mode and c[1] == call]
                t.append(f"{q.count('RESULT')}+{q.count('regs')}"); tot += q.count("RESULT")
            row.append("/".join(t))
        print(f"{call:10} " + " ".join(f"{m}:{x:9}" for m, x in enumerate(row)))
    odd = [i for i, c in enumerate(C) if c[0] in (2, 4) and not c[1].startswith("sub") and bin(c[3]).count("1") != 1]
    n = sum(verdict(C[i][1], g[r][i], g[OURS[r]][i]) == "RESULT" for i in odd for r in REFS)
    print(f"of these, {n} in the main ROM's SCREEN 2 and 4 with a CMASK that is not one bit, which MAPXYC never makes")
    alike = sum(verdict(c[1], g[REFS[0]][i], g[REFS[1]][i]) == "RESULT" for i, c in enumerate(C))
    print(f"{tot} results differ; the two references differ in {alike}")
    if v:
        for i, c in enumerate(C):
            for r in REFS:
                if verdict(c[1], g[r][i], g[OURS[r]][i]) == "RESULT": print(f"{c} {r}\n   ref  {' '.join(g[r][i])[:230]}\n   ours {' '.join(g[OURS[r]][i])[:230]}")


if __name__ == "__main__": main()
