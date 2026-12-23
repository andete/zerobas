#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""When the text modes load the font: all 16 KB of VRAM after a mode call whose tables overlap.

CLEAN-ROOM: black box. The font is our own, in RAM (CGPNT points at it); our own code calls the published entries. Read are the
VRAM and work-area cells. No ROM byte is read, and no reference font reaches the VRAM.

usage: fontorder_probe.py
"""
import collections, concurrent.futures as cf, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib")]
import probe_tmp, omsx_preflight  # noqa: E401,F401
GROUPS = [(["Philips_VG_8020", "National_CF-3300"], ["zerobas_MSX1_EU"]),
          (["Philips_NMS_8250"], ["zerobas_CBIOS_MSX2_EU"]), (["Panasonic_FS-A1WX", "Panasonic_FS-A1GT"], ["zerobas_CBIOS_MSX2+_JP", "zerobas_CBIOS_MSXTR_JP_DISK"])]
# the pattern table's address, and the tables that overlap it: name, colour, sprite attributes, sprite patterns
TAB = {"apart": (0x0800, 0x0000, 0x2000, 0x1B00, 0x3800), "name": (0x0800, 0x0C00, 0x2000, 0x1B00, 0x3800),
       "colour": (0x0800, 0x0000, 0x0A00, 0x1B00, 0x3800), "sprattr": (0x0800, 0x0000, 0x2000, 0x0900, 0x3800),
       "sprpat": (0x0800, 0x0000, 0x2000, 0x1B00, 0x0800)}
CALLS = [("INITXT", 0x6C, 0, 0), ("INIT32", 0x6F, 0, 1), ("CHGMOD", 0x5F, 0, 0), ("CHGMOD", 0x5F, 1, 1), ("CHGMDP", 0x1B5, 0, 0), ("CHGMDP", 0x1B5, 1, 1)]
CASES = [(n, a, m, k, t) for n, _, a, m in CALLS for k in (0, 1) for t in TAB]
ADDR = {n: e for n, e, _, _ in CALLS}


def run(m):
    td = tempfile.mkdtemp(); rows = []
    for n, a, mode, key, t in CASES:
        cgp, nam, col, atr, pat = TAB[t]
        w = b"".join(v.to_bytes(2, "little") for v in (nam, col, cgp, atr, pat)).hex()
        e = ADDR[n]     # CHGMDP is in the sub-ROM: through EXTROM; an MSX1 has none
        call = bytes([0xCD, e, 0, 0, 0, 0, 0]) if e < 256 else bytes([0xDD, 0x21, e & 255, e >> 8, 0xCD, 0x5F, 0x01])
        c = b"\xf3\x31\x00\xd0\x00\x3e" + bytes([a]) + call + b"\xf3\x00\x18\xfe"
        rows.append("{%s %d %s}" % (w, key, c.hex()))
    t = f'''set renderer none; set sound_driver null; set throttle off; set power on
set T {{{" ".join(rows)}}}; set i -1; set bpa {{}}
proc start {{w key}} {{ debug write_block memory 0xF3B3 [binary format H* $w]; debug write_block memory 0xF3BD [binary format H* $w]
  # the same colours, widths and key texts on every machine
  foreach {{a v}} {{0xF3E9 15 0xF3EA 4 0xF3EB 7 0xF3AE 39 0xF3AF 29}} {{ poke $a $v }}
  debug write_block memory 0xF87F [string repeat "key text\0\0\0\0\0\0\0\0" 10]
  poke 0xF3DE $key; poke 0xF920 0; poke 0xF921 0x90; debug write_block VRAM 0 [string repeat [binary format c 0x5A] 16384] }}
proc done {{}} {{ set f [open "{td}/v$::i" w]; fconfigure $f -translation binary; puts -nonewline $f [debug read_block VRAM 0 16384]; close $f; after time 0.01 next }}
proc next {{}} {{
  foreach b $::bpa {{debug remove_bp $b}}; set ::bpa {{}}; incr ::i
  if {{$::i>=[llength $::T]}} {{ exit }}
  lassign [lindex $::T $::i] w key hex; debug write_block memory 0xC000 [binary format H* $hex]
  set s {{}}; for {{set k 0}} {{$k<2048}} {{incr k}} {{ lappend s [expr {{0x80 | ($k*7 & 0x7F)}}] }}; debug write_block memory 0x9000 [binary format c* $s]
  poke 0xF91F [expr {{([debug read ioports 0xA8]>>4)&3 | (([peek [expr {{0xFCC1+(([debug read ioports 0xA8]>>4)&3)}}]]&0x80) ? 0x80|(((255-[debug read memory 0xFFFF])>>2)&0x0C) : 0)}}]
  lappend ::bpa [debug set_bp 0xC004 {{}} [list start $w $key]] [debug set_bp 0xC00F {{}} done]
  reg pc 0xC000; set j $::i; after time 4 [list late $j]
}}
proc late {{j}} {{ if {{$j==$::i}} {{ next }} }}
after time 16 next
'''
    f = os.path.join(td, "s.tcl"); open(f, "w").write(t)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", f]), capture_output=True, timeout=110)
    return m, [open(f"{td}/v{i}", "rb").read() if os.path.exists(f"{td}/v{i}") else None for i in range(len(CASES))]


FONT = bytes(0x80 | (k * 7 & 0x7F) for k in range(2048))


def main():
    ms = [m for r, o in GROUPS for m in r + o]
    with cf.ThreadPoolExecutor(4) as p: R = dict(p.map(run, ms))
    print("# command: python3 evidence/fontorder_probe.py")
    print("# bytes of the font that are whole after the call (2048 = loaded last, or nothing overlaps); vs = bytes of VRAM that differ from the reference")
    for i, (n, a, mode, key, t) in enumerate(CASES):
        out = []
        for refs, ours in GROUPS[n == "CHGMDP":]:
            for m in refs + ours:
                v = R[m][i]
                if v is None: out.append(f"{m}: hang"); continue
                w = sum(x == y for x, y in zip(v[0x800:0x1000], FONT)); r = R[refs[0]][i]
                out.append(f"{m.replace('zerobas_', 'zb_')}: {w}" + ("" if m == refs[0] or r is None else f" vs {sum(x != y for x, y in zip(v, r))}"))
        print(f"{n} {a} key={key} {t:8}" + " | ".join(out))


if __name__ == "__main__": main()
