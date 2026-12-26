#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Does the disk ROM's $4022 ("start BASIC") come back when a running BASIC program calls it, and what is changed then?

CLEAN-ROOM: our own machine code in RAM; registers, work-area cells and the text screen; no ROM byte is read.

    python3 -u evidence/basent_return_probe.py [MACHINE ...]

The program pokes a routine at $C000 and calls it with USR. The routine sets HL and calls $4022 through CALSLT in the disk ROM's slot
($F348), then stores A, F, HL, BC, DE, SP and a mark at $C100. Two ways in: plain, and with H.STKE pointed at a routine that counts
at $C120 and stores the stack pointer it saw. A third way takes memory the way MemMan does: the reserved top at $F349 is lowered by
$531 and the memory below the old one filled with $A5 first; "kept" counts how many of those bytes are still $A5. HIMEM is lowered to $BFFF by CLEAR first. After five seconds: the mark, the registers,
HIMEM, H.STKE's count, and the text screen.
"""
import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "lib")]
import omsx_preflight       # noqa: E402
import probe_tmp            # noqa: E402

CODE0 = bytes.fromhex("ed7310c1" "fd2a47f3" "dd212240" "cd1c00"      # ld ($C110),sp / ld iy,($F347) / ld ix,$4022 / call CALSLT
                     "ed7304c1" "3100c4" "f5" "c5" "d5" "e5"        # ld ($C104),sp / ld sp,$C400 / push af,bc,de,hl
                     "3e5a" "3200c1" "ed7b10c1" "fb" "c9")          # the mark $5A at $C100 / the entry's stack back / ei / ret
STKE = bytes.fromhex("e5" "2120c1" "34" "e1" "ed7322c1" "c9")       # push hl / ld hl,$C120 / inc (hl) / pop hl / ld ($C122),sp / ret


TAKE = bytes.fromhex("2a49f3" "2b" "013105" "36a5" "2b" "0b" "78" "b1" "20f8" "23" "2249f3")
#     ld hl,($F349) / dec hl / ld bc,$531 / fill: ld (hl),$A5 / dec hl / dec bc / ld a,b / or c / jr nz,fill / inc hl / ld ($F349),hl


def prog(way):
    hook, CODE = way == 1, (TAKE if way == 2 else b"") + CODE0
    p = ["10 CLEAR 200,&HBFFF:DEFINT A-Z:FOR I=0 TO 255:POKE &HC100+I,0:NEXT"]
    p.append("20 FOR I=0 TO %d:READ A$:POKE &HC000+I,VAL(\"&H\"+A$):NEXT" % (len(CODE) - 1))
    p.append("30 FOR I=0 TO %d:READ A$:POKE &HC080+I,VAL(\"&H\"+A$):NEXT" % (len(STKE) - 1))
    if hook:
        p.append("40 POKE &HFEDB,&H80:POKE &HFEDC,&HC0:POKE &HFEDA,&HC3")
    p.append("50 DEFUSR=&HC000:X=USR(0):PRINT \"BACK\":END")
    d = ["%02X" % b for b in CODE + STKE]
    p += ["%d DATA %s" % (100 + i, ",".join(d[i:i + 20])) for i in range(0, len(d), 20)]
    return p


def run(job):
    m, way = job
    t = probe_tmp.tmp(f"basentret_{m}_{way}")
    import shutil
    shutil.copy(os.path.join(REPO, "disk", "empty720.dsk"), t + ".dsk")
    if os.path.exists(t + ".out"):
        os.remove(t + ".out")
    keys = "".join(x + "\r" for x in prog(way)) + "RUN\r"
    for a in '\\"$[]':
        keys = keys.replace(a, "\\" + a)
    keys = keys.replace("\r", "\\r")
    open(t + ".tcl", "w").write(
        "set save_settings_on_exit false\nset renderer none\nset throttle off\n"
        f'after time 14 {{ type "\\r" }}\nafter time 20 {{ type "SCREEN 0:WIDTH 40\\r{keys}" }}\n'
        "proc hx {a n} { binary scan [debug read_block memory $a $n] H* h; return $h }\n"
        f"after time 110 {{ set f [open {{{t}.out}} w]\n"
        "set k 0; set top [expr {[debug read memory 0xF349]+256*[debug read memory 0xF34A]}]\n"
        "for {set i 0} {$i < 0x531} {incr i} { if {[debug read memory [expr {$top+$i}]] == 0xA5} {incr k} }\n"
        'puts $f "mark [hx 0xC100 1] sp-in [hx 0xC110 2] sp-out [hx 0xC104 2] hl de bc af [hx 0xC3F8 8] himem [hx 0xFC4A 2] '
        'stke-count [hx 0xC120 1] stke-sp [hx 0xC122 2] txttab [hx 0xF676 2] hook [hx 0xFEDA 3] f349 [hx 0xF349 2] kept $k"\n'
        'binary scan [debug read_block VRAM 0 960] a* s; puts $f [string map [list \\x00 " " \\xff " "] $s]; close $f; exit }\n')
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", m, "-diska", t + ".dsk", "-script", t + ".tcl"]),
                   timeout=110, capture_output=True)
    if not os.path.exists(t + ".out"):
        return f"{m} way {way}: no answer"
    head, _, scr = open(t + ".out", encoding="latin-1").read().partition("\n")
    rows = [scr[i:i + 40].strip() for i in range(0, 960, 40)]
    return f"{m} way {way}\n  {head}\n  screen: " + " | ".join(r for r in rows if r)[-330:]


if __name__ == "__main__":
    ms = sys.argv[1:] or ["National_CF-3300", "Sony_HB-F700P", "Philips_NMS_8250", "zerobas_MSX1_EU_DISK"]
    with ThreadPoolExecutor(5) as pool:
        for text in pool.map(run, [(m, h) for m in ms for h in (0, 1, 2)]):
            print(text, flush=True)
