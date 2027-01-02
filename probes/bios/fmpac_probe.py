# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What a game sees of an FM-PAC, and of our FM music cartridge.

    python3 probes/bios/fmpac_probe.py [EXTENSION ...]     default: fmpac and zerobas-music
    python3 probes/bios/fmpac_probe.py check               zerobas-music against the FM-PAC's answers in evidence/fmpac_probe.out,
                                                       on our own machine: it needs no ROM but ours

A program in RAM calls the machine's RDSLT, WRSLT and CALSLT on the cartridge in slot 1 (of a VG-8020, unless said otherwise):
  start    the registers $7FF6 (1: the chip answers on ports $7C and $7D) and $7FF7 (the bank) after the start-up
  iniopl   both after INIOPL ($4113), which must return
  sram     $4D at $5FFE and $69 at $5FFF turn the SRAM on: what it writes at $4000, $4800, $5000 and $5FFD, read back
  off      0 at $5FFE turns it off: does $4000 still hold what was written?
  again    on again: is it still there?
  banks    1, 2 and 3 at $7FF7: does the register read back?
  port     does a key-on through ports $7C and $7D reach the chip (register $20 in openMSX's YM2413 view)?
CLEAN-ROOM: reads only the cartridge's registers, its SRAM and our own bytes. With the SRAM off only "same as written or not" is kept.
"""
import os, subprocess, sys, tempfile
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [R + "/probes/lib", R + "/tools"]
import probe_tmp, omsx_preflight  # noqa: E401,E402,F401

TCL = r'''set save_settings_on_exit false; set renderer none; set throttle off; after realtime 60 exit
set code {}; proc e {args} { foreach b $args { lappend ::code $b } }
proc rd {a to} { e 0x3E 1 0x21 [expr {$a&255}] [expr {$a>>8}] 0xCD 0x0C 0 0x32 [expr {$to&255}] [expr {$to>>8}] }
proc wr {a v} { e 0x3E 1 0x21 [expr {$a&255}] [expr {$a>>8}] 0x1E $v 0xCD 0x14 0 }
proc same {a v to} { rd $a $to; e 0xFE $v 0x3E 0 0x20 1 0x3C 0x32 [expr {$to&255}] [expr {$to>>8}] }
e 0xF3 0x31 0 0xF0
rd 0x7FF6 0xD000; rd 0x7FF7 0xD001
e 0x21 0 0xC8 0xFD 0x21 0 1 0xDD 0x21 0x13 0x41 0xCD 0x1C 0
rd 0x7FF6 0xD002; rd 0x7FF7 0xD003
e 0x3E 0x20 0xD3 0x7C 0xE3 0xE3 0x3E 0x15 0xD3 0x7D
wr 0x5FFE 0x4D; wr 0x5FFF 0x69
wr 0x4000 0xA5; wr 0x4800 0x5A; wr 0x5000 0xC3; wr 0x5FFD 0x3C
rd 0x4000 0xD004; rd 0x4800 0xD005; rd 0x5000 0xD006; rd 0x5FFD 0xD007
wr 0x5FFE 0; same 0x4000 0xA5 0xD008
wr 0x5FFE 0x4D; rd 0x4000 0xD009
wr 0x5FFE 0; foreach b {1 2 3} { wr 0x7FF7 $b; rd 0x7FF7 [expr {0xD00A+$b}] }; wr 0x7FF7 0
e 0x3E 1 0x32 0x0A 0xD0 0x18 0xFE
proc go {} { debug write_block memory 0xC000 [binary format c* $::code]; reg pc 0xC000; after time 2 rep }
proc rep {} { set f [open $::env(OUT) w]; puts -nonewline $f [binary encode hex [debug read_block memory 0xD000 14]]
 foreach d [debug list] { if {[string match -nocase {*OPLL*} $d] || [string match -nocase {*2413*} $d] || [string match {*regs} $d] && ![string match {VDP*} $d] && ![string match {PSG*} $d] && ![string match {CPU*} $d]} { catch {puts -nonewline $f " $d:[format %02X [debug read $d 0x20]]"} } }
 close $f; exit }
after time 20 go
'''

def run(ext, machine="Philips_VG_8020"):
    t = tempfile.mkdtemp(); home = t + "/home"; os.mkdir(home)
    os.symlink(os.environ.get("OPENMSX_USER_DATA") or os.path.expanduser("~/.openMSX/share"), home + "/share")
    open(t + "/s.tcl", "w").write(TCL)
    env = {k: v for k, v in os.environ.items() if k != "OPENMSX_USER_DATA"}
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-ext", ext, "-script", t + "/s.tcl"]),
                       env=dict(env, OPENMSX_HOME=home, ZEROBAS_STATE="keep", OUT=t + "/o"), capture_output=True, text=True, timeout=120)
    if not os.path.exists(t + "/o"):
        return "NO READING " + r.stderr[-300:]
    o = open(t + "/o").read().split(" ", 1); b = bytes.fromhex(o[0])
    if b[10] != 1:
        return "the program did not end: " + o[0]
    pers = [f"{f.split(chr(46))[-1]}:{os.path.getsize(os.path.join(d, f))}" for d, _, fs in os.walk(home + "/persistent") for f in fs]
    return (f"start 7FF6={b[0]:02X} 7FF7={b[1]:02X} | iniopl 7FF6={b[2]:02X} 7FF7={b[3]:02X} | sram {b[4:8].hex(' ')} (wrote a5 5a c3 3c)"
            f" | off: {'still there' if b[8] else 'gone'} | again {b[9]:02x} | banks {b[11:14].hex(' ')} | chip {o[1].split(':')[-1] if len(o) > 1 else '-'} | saved {pers}")

if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        ref = next(ln.split(None, 1)[1].strip() for ln in open(R + "/evidence/fmpac_probe.out") if ln.startswith("fmpac "))
        our = run("zerobas-music", "zerobas_MSX1_EU"); same = ref.split(" | saved")[0] == our.split(" | saved")[0]
        print(("PASS" if same else "FAIL") + f" zerobas-music: {our}" + ("" if same else f"\n     fmpac:         {ref}")); sys.exit(not same)
    print("# command: python3 probes/bios/fmpac_probe.py " + " ".join(sys.argv[1:]))
    for x in sys.argv[1:] or ["fmpac", "zerobas-music"]:
        print(f"{x:20} {run(x)}")
