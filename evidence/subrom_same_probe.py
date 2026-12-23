#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The main-ROM calls that go through the sub-ROM: what they do, on MSX2 and MSX2+ machines and on ours.

CLEAN-ROOM: black box. Our own code in RAM calls the published entries from a state we set (all of VRAM, the text and
graphics cursor, colours, key labels). Compared are the registers, the interrupt state, all of VRAM, the VDP registers'
copies, R#7 and the work area $F39A-$FD98. No ROM byte is read.

usage: subrom_same_probe.py [--calls A,B] [--turbor] [--all]     (--all: a line for every case that is not as the references)
"""
import concurrent.futures as cf, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib", "probes", "evidence")]
import probe_tmp, omsx_preflight  # noqa: E401,F401
from subrom_use_probe import CALLS, REFS, load, call
OURS = ["zerobas_CBIOS_MSX2_EU", "zerobas_CBIOS_MSX2+_JP"]
TURBOR = "Panasonic_FS-A1GT", "zerobas_CBIOS_MSXTR_JP_DISK"      # --turbor: these two instead
MOVED = "CLS DSPFNK RIGHTC LEFTC UPC TUPC DOWNC TDOWNC MAPXY GRPPRT READC SETC NSETCX SCANR SCANL".split()
POINTS = [(10, 10), (0, 0), (255, 191), (7, 8), (248, 7)]
SKIP = {0xFC9E, 0xFC9F, 0xF3F6, 0xFCA2, 0xFCA3, 0xF3E7, 0xF7F6}     # JIFFY, SCNCNT, INTCNT, STATFL
AFTER = {"NSETCX": dict(hl=5), "SCANR": dict(b=1, c=0, de=10), "GRPPRT": dict(a=65)}


def cases(names):
    """(name, mode, LINL40, CNSDFG, cursor row, point, variant); the variants: entered with DI, ACPAGE 1"""
    for n in names:
        cursor = CALLS[n][2] or n == "GRPPRT"
        for m in range(9):
            if cursor:
                for p in POINTS: yield n, m, 40, 0, 5, p, ''
            else:
                for w in ((40, 80) if m == 0 else (40,)):
                    for k in (0, 255):
                        for row in (5, 24):
                            for v in ('', 'di', 'page'): yield n, m, w, k, row, (10, 10), v


def stub(c):
    n, m, w, k, row, (x, y), v = c
    entry, regs, _ = CALLS[n]
    pre = b"\xf3\x31\x00\xd0\x3a\xc1\xfc\x26\x40" + call(0x24) + bytes([0x3E, w, 0x32, 0xAE, 0xF3, 0x3E, m]) + call(0x5F)
    if CALLS[n][2]:
        pre += load(dict(bc=x, de=y)) + call(0x10E) + call(0x111)
    pre += load(dict(a=5)) + call(0x11A) + b"\xfb\x76\xf3"
    regs = dict(AFTER.get(n, regs))
    for q, v in (("bc", 0x1234), ("de", 0x2345), ("hl", 0x3456)):
        if q not in regs and not (q == "bc" and "b" in regs): regs[q] = v
    if n == "MAPXY": regs.update(bc=x, de=y)
    regs.setdefault("a", 0)
    return pre, load(regs) + (b"\0" if v == "di" else b"\xfb") + call(entry)


def run(job):
    machine, cs = job
    rows = []
    for c in cs:
        pre, body = stub(c)
        rows.append("{%d %d %d %d %d %d %s}" % (c[3], c[4], c[5][0], c[5][1], c[6] == "page", len(pre), (pre + b"\0" + body + b"\0\xf3\x18\xfe").hex()))
    td = tempfile.mkdtemp(); out = os.path.join(td, "o")
    tcl = f'''set renderer none; set sound_driver null; set throttle off; set power on
set T {{{" ".join(rows)}}}
set o [open {{{out}}} w]; set i -1; set bpa {{}}
set pat {{}}; for {{set k 0}} {{$k<256}} {{incr k}} {{ append pat [format %c [expr {{($k*7+3)&255}}]] }}; set vr [string repeat $pat 512]
set font {{}}; for {{set k 0}} {{$k<2048}} {{incr k}} {{ append font [format %c [expr {{($k*37+($k>>3)*11+1)&255}}]] }}
set keys {{}}; for {{set k 0}} {{$k<10}} {{incr k}} {{ append keys [format %-7s KEY$k]\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00\\x00 }}
proc wa {{}} {{ debug read_block memory 0xF39A 0x9FF }}
proc p16 {{a v}} {{ poke $a [expr {{$v&255}}]; poke [expr {{$a+1}}] [expr {{$v>>8}}] }}
proc start {{k row x y pg}} {{
  debug write_block VRAM 0 $::vr; debug write_block memory 0xF87F $::keys
  poke 0xF3DE $k; poke 0xF3DC $row; poke 0xF3DD 3; poke 0xF3E9 15; poke 0xF3EA 4; poke 0xF3EB 9; poke 0xFAF6 $pg; poke 0xF3B1 24; poke 0xFCB2 9
  debug write_block memory 0xC800 $::font; lassign [get_selected_slot 3] ps ss; poke 0xF91F [expr {{$ss eq "X" ? $ps : (128|($ss<<2)|$ps)}}]; p16 0xF920 0xC800
  p16 0xFCB7 $x; p16 0xFCB9 $y; poke 0xFBEB 255; poke 0xF3F6 200; reg ix 0x4567; reg iy 0x5678
  debug write {{VDP regs}} 7 0x53; set ::w0 [wa]; set ::t0 [machine_info time]
}}
proc done {{}} {{
  set w1 [wa]; set d {{}}
  for {{set k 0}} {{$k<0x9FF}} {{incr k}} {{ if {{[string index $::w0 $k] ne [string index $w1 $k]}} {{ scan [string index $w1 $k] %c v; append d [format %04X=%02X, [expr {{0xF39A+$k}}] $v] }} }}
  puts -nonewline $::o "$::i [format {{%04X %04X %04X %04X %04X %04X %d}} [reg af] [reg bc] [reg de] [reg hl] [reg ix] [reg iy] [expr {{[reg iff]&1}}]] [debug read {{VDP regs}} 7]"; set ::rest "($d) [expr {{round(([machine_info time]-$::t0)*3579545)}}]"
  after time 0.03 finish
}}
proc finish {{}} {{ puts $::o " [sha1 [debug read_block VRAM 0 131072]] $::rest"; next }}
proc sha1 {{b}} {{ zlib crc32 $b }}
proc next {{}} {{
  foreach b $::bpa {{debug remove_bp $b}}; set ::bpa {{}}; incr ::i
  if {{$::i>=[llength $::T]}} {{ close $::o; exit }}
  lassign [lindex $::T $::i] k row x y pg lp hex
  debug write_block memory 0xC000 [binary format H* $hex]; set n [expr {{[string length $hex]/2}}]
  lappend ::bpa [debug set_bp [expr {{0xC000+$lp}}] {{}} [list start $k $row $x $y $pg]]
  lappend ::bpa [debug set_bp [expr {{0xC000+$n-4}}] {{}} done]
  reg pc 0xC000; set j $::i; after time 3 [list late $j]
}}
proc late {{j}} {{ if {{$j==$::i}} {{ puts $::o "$::i hang"; next }} }}
after time 14 next
'''
    f = os.path.join(td, "s.tcl"); open(f, "w").write(tcl)
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-script", f]), capture_output=True, text=True, timeout=280)
    res = {}
    for l in open(out).read().split("\n"):
        p = l.split(" ")
        if len(p) == 12:
            wk = ",".join(x for x in p[10].strip("()").split(",") if x and int(x[:4], 16) not in SKIP)
            res[cs[int(p[0])]] = dict(AF=p[1], BC=p[2], DE=p[3], HL=p[4], IX=p[5], IY=p[6], IFF=p[7], R7=p[8], VRAM=p[9], work=wk, cycles=p[11])
        elif len(p) == 2: res[cs[int(p[0])]] = dict(AF="hang")
    if len(res) != len(cs): print("#", machine, "incomplete:", len(res), "of", len(cs), r.stderr[-300:])
    return machine, res


def main():
    global REFS, OURS
    names = MOVED
    if "--turbor" in sys.argv: REFS, OURS = [TURBOR[0]], [TURBOR[1]]
    if "--calls" in sys.argv: names = sys.argv[sys.argv.index("--calls") + 1].split(",")
    cs = list(cases(names)); half = [cs[0::2], cs[1::2]]
    R = {}
    with cf.ThreadPoolExecutor(6) as p:
        for m, r in p.map(run, [(m, h) for m in REFS + OURS for h in half]): R.setdefault(m, {}).update(r)
    print("# command: python3 evidence/subrom_same_probe.py", " ".join(sys.argv[1:]))
    F = ["AF", "BC", "DE", "HL", "IX", "IY", "IFF", "R7", "VRAM", "work"]
    print("# cases where a field is not what any of the references gives; `refs` = where the references differ from each other")
    print(f"{'call':8}{'machine':26}{'cases':>6} " + "".join(f"{f:>6}" for f in F))
    bad = []
    for n in names:
        mine = [c for c in cs if c[0] == n]
        print(f"{n:8}{'refs':26}{len(mine):6} " + "".join(f"{sum(len({R[m].get(c, {}).get(f) for m in REFS}) > 1 for c in mine):6}" for f in F))
        for o in OURS:
            cnt = []
            for f in F:
                b = [c for c in mine if R[o].get(c, {}).get(f) not in {R[m].get(c, {}).get(f) for m in REFS}]
                cnt.append(len(b)); bad += [(o, c, f) for c in b]
            print(f"{'':8}{o:26}{len(mine):6} " + "".join(f"{x:6}" for x in cnt))
    if "--all" in sys.argv:
        print()
        for o, c, f in bad: print(o[13:], *c, f, "ours", R[o].get(c, {}).get(f), "refs", *sorted({str(R[m].get(c, {}).get(f)) for m in REFS}))


if __name__ == "__main__": main()
