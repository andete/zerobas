#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: typed BASIC on machines emulated in openMSX, read from the text screen; no ROM byte is read.
"""How BSAVE and BLOAD read their arguments: 32 forms, with variables named S, E, R, O, RX and SX.

    python3 evidence/binform_probe.py [MACHINE[+EXT]...] > evidence/binform_probe.out

Each form: the error (0 = none), SAVENT ($FCBF, high/low byte; 11/11 = left alone), whether the loaded program ran, and where
the bytes went (1 = RAM at the offset, 2 = video memory at the offset).
S = $CA00, E = $CA0F, R = $CA05 (a small program that counts at $C1F8 and returns), O = $1020. No form loads over the program: S + S is $9400.
"""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("probes/lib", "tools", "probes/dos2")]
from dos2calls import fat12_add, omsx_preflight, omsx_repl  # noqa: E402

DEFAULT = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX"]
FORMS = [
    'BSAVE"K",S,E,R',
    'BSAVE"K1",S,E',
    'BSAVE"K2",ST,EN',
    'BSAVE"K3",S,E,S',
    'BSAVE"K4",S,E,S,1',
    'BSAVE"K5",S,E,R,S',
    'BSAVE"K6",S,E,RX',
    'BSAVE"K7",S,E,SX',
    'BSAVE"K8",S,E,',
    'BSAVE"K9",S,,E',
    'BSAVE"KA",S',
    'BSAVE"KB"',
    'BLOAD"K",R',
    'BLOAD"K",S',
    'BLOAD"K",S,R',
    'BLOAD"K",R,S',
    'BLOAD"K",O',
    'BLOAD"K",O,R',
    'BLOAD"K",R,O',
    'BLOAD"K",S,O',
    'BLOAD"K",S,O,R',
    'BLOAD"K",S,R,O',
    'BLOAD"K",R,S,O',
    'BLOAD"K",RX',
    'BLOAD"K",SX',
    'BLOAD"K",R,R',
    'BLOAD"K",S,S',
    'BLOAD"K",',
    'BLOAD"K",R,',
    'BSAVE"KC",0,O,S',
    'BSAVE"KD",-13824,-13809',
    'BSAVE"KE",E,S,S',
]
PROG = [
    '5 SCREEN0:WIDTH37:CLEAR200,&HC000:DEFINTA-Z:POKE&HC1F0,0:DIMA(40),B(40),C(40),D(40),F(40)',
    '10 S=&HCA00:E=&HCA0F:R=&HCA05:ST=S:EN=E:RX=&HCA06:SX=&H20:O=&H1020',
    '20 FORI=0TO15:READA$:POKES+I,VAL("&H"+A$):NEXT:ONERRORGOTO900',
    '25 DATA 0,0,0,0,0,21,F8,C1,34,C9,0,0,0,0,0,0',
    '30 POKE&HF87D,17:POKE&HF87E,17:POKE&HFCBF,17:POKE&HFCC0,17:POKE&HC1F8,0:POKE&HDA25,0:VPOKE&H1A25,0',
] + [f"{100 + 10 * n} N={n}:{f}:GOSUB800" for n, f in enumerate(FORMS)] + [
    '790 GOTO950',
    '800 B(N)=PEEK(&HFCBF):F(N)=PEEK(&HFCC0):C(N)=PEEK(&HC1F8):D(N)=-(PEEK(&HDA25)<>0)-2*(VPEEK(&H1A25)<>0)',
    '805 POKE&HFCBF,17:POKE&HFCC0,17:POKE&HC1F8,0:POKE&HDA25,0:VPOKE&H1A25,0:RETURN',
    '900 A(N)=ERR:RESUMENEXT',
    '950 SCREEN0:WIDTH37:KEYOFF:FORN=0TO31:PRINTA(N);HEX$(F(N));"/";HEX$(B(N));C(N);D(N),:NEXT:POKE&HC1F0,1:END',
]
TCL = r"""
set ::dated 0
proc fin {} { after time 1 { catch {puts $::o [get_screen]}; close $::o; exit } }
proc look {} {
    if {[catch {get_screen} s]} { set s "" }
    if {[string first "Ok" $s] >= 0} {
        debug set_watchpoint write_mem 0xC1F0 {$::wp_last_value == 1} fin
        __key "CLS:KEYOFF:RUN\"T.BAS\"\r"
        after time 200 fin
        return
    }
    if {!$::dated && [string first "date" $s] >= 0} { set ::dated 1; __key "\r" }
    after time 1 look
}
after time 3 look
"""


def run(spec):
    with tempfile.TemporaryDirectory(prefix="binform_") as d:
        img = bytearray(open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read())
        fat12_add(img, "T", "BAS", ("\r\n".join(PROG) + "\r\n\x1a").encode())
        open(d + "/a.dsk", "wb").write(img)
        open(d + "/t.tcl", "w").write("set save_settings_on_exit false\nset renderer none\nset sound_driver null\nset throttle off\n"
                                      f"set ::o [open {{{d}/o}} w]\n" + omsx_repl.key_proc() + TCL)
        machine, *exts = spec.split("+")
        cmd = [omsx_preflight.find_omsx(), "-machine", machine]
        for e in exts:
            cmd += ["-ext", e]
        subprocess.run(omsx_preflight.guarded(cmd + ["-diska", d + "/a.dsk", "-script", d + "/t.tcl"]), capture_output=True, timeout=100)
        try:
            text = " ".join(open(d + "/o", errors="replace").read().split())
        except OSError:
            text = ""
    return re.findall(r"(\d+) ([0-9A-F]+/[0-9A-F]+) (\d+) (\d+)", text)


def main():
    specs = sys.argv[1:] or DEFAULT
    with ThreadPoolExecutor(5) as pool:
        got = list(pool.map(run, specs))
    print("# command: python3 evidence/binform_probe.py " + " ".join(sys.argv[1:]))
    print("# Machines emulated in openMSX: " + ", ".join(specs))
    print("%-26s %s" % ("form", "error, SAVENT, ran, loaded; = the same as the first machine"))
    bad = 0
    for i, form in enumerate(FORMS):
        cell = [" ".join(g[i]) if len(g) == len(FORMS) else "NOT MEASURED" for g in got]
        bad += len(set(cell)) > 1 or "NOT" in cell[0]
        print("%-26s %-14s" % (form, cell[0]), *("=" if c == cell[0] else f"[{c}]" for c in cell[1:]))
    print("all machines agree" if not bad else f"{bad} form(s) differ")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
