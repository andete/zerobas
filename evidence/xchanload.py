#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNCHAN, the LOAD-only piece (2026-12-04, for D-FOREIGNBASIC's AUTOEXEC): which channel hooks a LOAD of a
disk file enters on MS-BASIC, in what order, with what registers -- on the reference (the VG-8020 + NMS 1200) and on
the VG-8020 + ours (which stops at "Internal error" past H.GETP).

A breakpoint on each hook CELL of the MSX2 TH table from H.GETP ($FE4E) to H.GEND ($FEC6), plus H.ERRP ($FEFD) --
cells are RAM, executed, never read as code -- logs AF / BC / DE / HL / IX / IY / SP, PTRFIL ($F864) and, when they
point at RAM >= $8000, 8 bytes at HL and at PTRFIL (a file block). With --exits, also the cell's own RET (cell + 4,
RAM too): a handler that returns normally comes back through it, so that line ("<NAME") is its exit state. No stack word is printed (one may be a reference PC);
no address below $8000 is read. Capped at 160 entries per run.
Each cell is a breakpoint (`debug set_bp`), checked natively; a `set_condition` on the PC is Tcl at every
instruction and ran the same twelve lines in hours instead of seconds.
--slots: at a hook's entry the 8 stack words are kept in the Tcl process, never printed; at its exit the line
says only WHICH slot index equals HL / DE / BC ("HL<s2"), and which one equals the word its `ret` pops ("RET<s4"), or "-". A RAM register (>= $8000) that a RAM slot (>= $8000) plus 1..8 reaches prints as "HL<s1+3". A slot index is a position, not an address.
--byteof 41,0D: at each entry, which stack slot index holds one of these bytes, which the probe's own line wrote
(a match against a known value, like --slots: no slot value is printed).
--wordof C000,C00F: the same for whole words, over 16 slots (BSAVE / BLOAD's addresses, typed by the probe).
--ram F866:11,F6C2:2 also logs those work-area cells at each hook (RAM >= $8000 only).
A --line may hold several typed lines separated by " || " (a program line, then the statement under test).
Usage: python3 -u scratchpad/xchanload.py [--machine M ...] [--line 'LOAD"AUTO.BAS"'] ..."""
import argparse
import os
import shutil
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "disk"))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

NAMES = ["GETP", "SETF", "NOFO", "NULO", "NTFL", "MERG", "SAVE", "BINS", "BINL", "FILE", "DGET", "FILO", "INDS",
         "RSLF", "SAVD", "LOC", "LOF", "EOF", "FPOS", "BAKU", "PARD", "NODE", "POSD", "DEVN", "GEND"]
CELLS = {0xFE4E + 5 * i: n for i, n in enumerate(NAMES)}
CELLS[0xFEFD] = "ERRP"
CELLS[0xFECB] = "RUNC"

ap = argparse.ArgumentParser()
ap.add_argument("--machine", action="append", default=[])
ap.add_argument("--line", action="append", default=[])
ap.add_argument("--step", type=float, default=6.0)
ap.add_argument("--exits", action="store_true")
ap.add_argument("--stack", type=int, default=0, help="Joost 2026-12-09 ruling (stack content is fair play, never the code it points to): print the hook's first N entry stack words")
ap.add_argument("--nuloret", action="store_true", help="Joost 2026-12-09 ruling: at H.NULO entry only, print slot 1 (the word under the hook's return address) for the file statements BASIC opens with; nothing else from the stack")
ap.add_argument("--pardret", action="store_true", help="Joost 2026-12-09 ruling: at H.PARD entry only, print slot 3 (the name parse's return word) for BSAVE / BLOAD; nothing else from the stack")
ap.add_argument("--slots", action="store_true", help="at each exit, which entry stack slot (0..31) equals HL / DE / BC / the return word (the return word also as slot + -64..64, Joost 2026-12-09); slot VALUES are never printed")
ap.add_argument("--byteof", default="", help="at each entry, which stack slot index holds one of these known bytes (hex, ours) as its high or low byte: 'B41<s1h'")
ap.add_argument("--wordof", default="", help="at each entry, which stack slot index (0..15) equals one of these known words (hex, the probe's own typed values): 'WC00F<s5'")
ap.add_argument("--allhooks", action="store_true", help="also every hook cell from $FDE5 (H.INLI) up to $FE4E, unnamed ones as HKxxxx")
ap.add_argument("--uphooks", action="store_true", help="also the hook cells from $FECB up to $FF7A, the per-statement ones (GONE, CHRG, NEWS, PTRG, RETU, ISRE) left out")
ap.add_argument("--tcl", default="", help="extra Tcl for the prologue (an experiment: e.g. a register set at a hook's exit)")
ap.add_argument("--ram", default="", help="extra work-area cells at each hook: ADDR:LEN,... (hex, >= $8000)")
a = ap.parse_args()
if a.allhooks:
    for c in range(0xFDE5, 0xFE4E, 5):
        CELLS.setdefault(c, f"HK{c:04X}")
if os.environ.get("XCH_LOW"):
    for c in range(0xFDA4, 0xFDE5, 5):
        CELLS.setdefault(c, f"HK{c:04X}")
if a.uphooks:
    for c in range(0xFECB, 0xFF7F, 5):
        if c not in tuple(int(x, 16) for x in os.environ.get("XCH_SKIP", "FF43,FF48,FF3E,FF57,FF4D,FF2A,FEE4,FEDF,FF0C,FF20,FF25,FF2F,FF11,FF07,FEF8").split(",")):
            CELLS.setdefault(c, f"HK{c:04X}")
EXTRA = [(int(x.split(":")[0], 16), int(x.split(":")[1])) for x in a.ram.split(",") if x]
assert all(ad >= 0x8000 and ad + ln <= 0x10000 for ad, ln in EXTRA), "--ram: work-area RAM only"
EXTRA_TCL = "".join(f" {ad:04X}=[ramn 0x{ad:04X} {ln}]" for ad, ln in EXTRA)
machines = a.machine or ["REF_VG_8020_NMS_1200", "ZB_FOREIGN_VG_8020"]
lines = a.line or ['LOAD"AUTO.BAS"']

for m in machines:
    for ln in lines:
        tag = f"{m}_{abs(hash(ln)) % 10000}"
        img = bytearray(open(os.path.join(REPO, "disk", "test720.dsk"), "rb").read())
        fat12_add(img, "AUTO", "BAS", b'10 PRINT "AUTO";FRE(0)\r\n20 PRINT "TWO"\r\n\x1a')
        fat12_add(img, "TOK", "BAS", bytes([0xFF, 0x09, 0x80, 0x0A, 0x00, 0x91, 0x20, 0x12, 0x00, 0x00, 0x00]))  # `10 PRINT 1`, tokenised
        dsk = probe_tmp.tmp(f"xchanload_{tag}.dsk")
        open(dsk, "wb").write(img)
        out = probe_tmp.tmp(f"xchanload_{tag}.log")
        if os.path.exists(out):
            os.remove(out)
        conds = "".join(f"debug set_bp 0x{c:04X} {{$::armed}} {{ hk {n} }}; "
                        for c, n in CELLS.items())
        if a.exits:
            conds += "".join(f"debug set_bp 0x{c + 4:04X} {{$::armed}} {{ hk <{n} }}; "
                             for c, n in CELLS.items())
        pro = (f"set ::armed 0; set ::n 0; set ::sl {1 if a.slots else 0}; set ::bo {{{" ".join(str(int(x,16)) for x in a.byteof.split(",") if x)}}}; set ::wo {{{" ".join(str(int(x,16)) for x in a.wordof.split(",") if x)}}}; set ::pr {1 if a.pardret else 0}; set ::nr {1 if a.nuloret else 0}; set ::sk {a.stack}; set ::sx {{}}; set ::hf [open {{{out}}} w]; "
               "proc rw {a} { return [expr {[debug read memory $a] + 256 * [debug read memory [expr {$a + 1}]]}] }; "
               "proc ram8 {a} { if {$a < 0x8000 || $a > 0xFFF7} { return - }; set s {}; "
               "for {set i 0} {$i < 8} {incr i} { append s [format %02X [debug read memory [expr {$a + $i}]]] }; "
               "return $s }; "
               "proc ramn {a n} { set s {}; for {set i 0} {$i < $n} {incr i} { "
               "append s [format %02X [debug read memory [expr {$a + $i}]]] }; return $s }; "
               "proc hk {n} { if {$::sl} { if {[string index $n 0] eq {<}} { set k [string range $n 1 end]; "
               "set m {}; foreach r {HL DE BC} { set v [reg $r]; set f -; if {[info exists ::st($k)]} { "
               "set i 0; foreach w $::st($k) { if {$w == $v} { set f s$i; break }; incr i }; "
               "if {$f eq {-} && $v >= 0x8000} { set i 0; foreach w $::st($k) { set d [expr {$v - $w}]; "
               "if {$w >= 0x8000 && $d > 0 && $d <= 8} { set f s$i+$d; break }; incr i } } }; append m \" $r<$f\" }; "
               "set v [rw [reg SP]]; set f -; if {[info exists ::st($k)]} { set i 0; foreach w $::st($k) { "
               "if {$w == $v} { set f s$i; break }; incr i }; "
               "if {$f eq {-}} { set i 0; foreach w $::st($k) { set d [expr {$v - $w}]; "
               "if {$d != 0 && $d >= -64 && $d <= 64} { set f [format s%d%+d $i $d]; break }; incr i } } }; append m \" RET<$f\"; "
               "if {[info exists ::st($k)]} { set i 0; set c {}; foreach w $::st($k) { if {[rw [expr {[reg SP] + 2 * $i}]] != $w} { append c s$i, }; incr i }; append m \" CHG<$c\" }; "
               "set ::sx $m } else { set w {}; for {set i 0} {$i < 32} {incr i} { lappend w [rw [expr {[reg SP] + 2 * $i}]] }; "
               "set ::st($n) $w; set ::sx {} } } else { set ::sx {} }; "
               "foreach b $::wo { for {set i 0} {$i < 16} {incr i} { if {[rw [expr {[reg SP] + 2 * $i}]] == $b} { append ::sx [format { W%04X<s%d} $b $i] } } }; "
               "foreach b $::bo { for {set i 0} {$i < 8} {incr i} { set w [rw [expr {[reg SP] + 2 * $i}]]; "
               "if {($w >> 8) == $b} { append ::sx [format { B%02X<s%dh} $b $i] }; if {($w & 255) == $b} { append ::sx [format { B%02X<s%dl} $b $i] } } }; "
               "if {$::pr && $n eq {PARD}} { append ::sx [format { S3=%04X} [rw [expr {[reg SP] + 6}]]] }; "
               "if {$::sk} { append ::sx { STK=}; for {set i 0} {$i < $::sk} {incr i} { append ::sx [format {%04X } [rw [expr {[reg SP] + 2*$i}]]] } }; "
               "if {$::nr && $n eq {NULO}} { append ::sx [format { S1=%04X} [rw [expr {[reg SP] + 2}]]] }; "
               "if {$::n >= " + os.environ.get("XCH_CAP", "160") + "} { return }; incr ::n; set hl [reg HL]; set pf [rw 0xF864]; "
               "puts $::hf \"$n AF=[format %04X [reg AF]] BC=[format %04X [reg BC]] DE=[format %04X [reg DE]] "
               "HL=[format %04X $hl] IX=[format %04X [reg IX]] IY=[format %04X [reg IY]] SP=[format %04X [reg SP]] "
               "PTRFIL=[format %04X $pf] (HL)=[ram8 $hl] (PTRFIL)=[ram8 $pf]$::sx" + EXTRA_TCL.replace('"','\\"') + "\"; flush $::hf }; "
               + conds + a.tcl + "; after time 16 { set ::armed 1 }")
        scr = omsx_repl.run_cases(m, [("direct", ln.split(" || ") + ["LIST"])], batch=False, reset=("", "SCREEN 0:WIDTH 40", "CLS"),
                                  boot=14.0, step=a.step, diska=dsk, prologue=(pro,))[0] or ""
        rows = [r.rstrip() for r in open(out)] if os.path.exists(out) else []
        print(f"== {m}  {ln}: {len(rows)} hook entries")
        for r in rows:
            print("  " + r)
        print("  -- screen --")
        sl = [scr[i:i + 40].rstrip() for i in range(0, len(scr), 40)] if "\n" not in scr else scr.splitlines()
        for r in sl:
            if r.strip():
                print("  | " + r)
