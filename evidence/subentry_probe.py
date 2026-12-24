#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How BASIC enters the published statement entries of the sub-ROM on MSX2 and up, and how it comes back.

CLEAN-ROOM: black box. Lines are typed at the prompt, OUT 46,1 before the statement. Read are the registers, the stack's
words, DAC, VALTYP and the program text in RAM, at three kinds of place: the published sub-ROM entries (docs/msx2/index.md), the return
addresses found on the stack there, and the hook H.ERRO in RAM. Each run has its own copy of the machine's saved clock
memory. No ROM byte is read and no instruction of a ROM is followed.

usage: subentry_probe.py [MACHINE ...]
"""
import concurrent.futures as cf, os, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib", "probes", "evidence")]
import probe_tmp, omsx_preflight  # noqa: E401,F401
from basic_where_probe import SUBS
MACHINES = ["Philips_NMS_8250", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
TESTS = """COLOR 15,4,7|COLOR 15|COLOR ,5|COLOR=NEW|COLOR 99|COLOR "A"|COLOR|SCREEN 0|SCREEN 1,2|SCREEN ,,0|SCREEN 99|SCREEN|WIDTH 37|WIDTH 99|WIDTH
VDP(7)=244|VDP(99)=1|A=VDP(1)|A=1+VDP(99)|BASE(2)=2048|A=BASE(2)|A=BASE(99)|VPOKE 0,1|VPOKE 0,999|A=VPEEK(0)|A=VPEEK(-1)
CLS|BEEP|KEY ON|SET ADJUST(0,0)|SET ADJUST(99,0)|GET DATE A$|GET TIME A""".replace("\n", "|").split("|")


def run(machine):
    td = tempfile.mkdtemp(); out = os.path.join(td, "o")
    lines = " ".join(("SCREEN 0:OUT 46,1:" + s + ":OUT 46,0").encode().hex() for s in TESTS)
    tcl = f'''set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; after realtime 100 exit
set L {{{lines}}}; set o [open {{{out}}} w]; set i -1; set on 0; set buf {{}}; set n 0; set rb {{}}
proc h2 {{a k}} {{ set r ""; for {{set j 0}} {{$j<$k}} {{incr j}} {{append r [format %02X [peek [expr {{($a+$j)&65535}}]]]}}; return $r }}
proc st {{k}} {{ set r {{}}; for {{set j 0}} {{$j<$k}} {{incr j}} {{lappend r [format %04X [peek16 [expr {{([reg sp]+2*$j)&65535}}]]]}}; join $r " " }}
proc sub {{}} {{ set s [get_selected_slot 0]; set e [peek 0xFAF8]; set p [lindex $s 0]; if {{[lindex $s 1] ne "X"}} {{set p [expr {{128|([lindex $s 1]<<2)|$p}}]}}; expr {{$e && $p==$e}} }}
proc rg {{}} {{ set t ""; if {{[reg hl]>=0x8000}} {{set t [h2 [reg hl] 6]}}
  format "AF %04X BC %04X DE %04X HL %04X (%s) IX %04X IY %04X SP %04X VALTYP %02X DAC %s" [reg af] [reg bc] [reg de] [reg hl] $t [reg ix] [reg iy] [reg sp] [peek 0xF663] [h2 0xF7F6 8] }}
proc hit {{}} {{ if {{!$::on || ![sub] || $::n>=2}} return; incr ::n; set sp [reg sp]
  puts $::o "$::i|enter [format %04X [reg pc]]|[rg]|[st 18]"
  if {{$::n>1}} return
  for {{set j 0}} {{$j<10}} {{incr j}} {{ set a [peek16 [expr {{$sp+2*$j}}]]; if {{$a<0x8000 && [lsearch $::rb $a]<0}} {{ lappend ::rb $a
    lappend ::ids [debug set_bp $a "\\$::on && \\[reg sp\\]>$sp" back] }} }} }}
proc back {{}} {{ if {{[incr ::bk]>5}} return; puts $::o "$::i|back  [format %04X [reg pc]] [expr {{[sub]?"sub":"main"}}]|[rg]|" }}
proc err {{}} {{ if {{$::on}} {{ puts $::o "$::i|H.ERRO [expr {{[sub]?"sub":"main"}}]|[rg]|[st 3]" }} }}
proc clr {{}} {{ foreach b $::ids {{catch {{debug remove_bp $b}}}}; set ::ids {{}}; set ::rb {{}} }}
set ids {{}}; set bk 0
proc feed {{}} {{
  if {{[llength $::buf] && [peek16 0xF3F8]==[peek16 0xF3FA]}} {{
    set p [peek16 0xF3F8]
    foreach c [lrange $::buf 0 29] {{ poke $p $c; incr p; if {{$p>=0xFC18}} {{set p 0xFBF0}} }}
    set ::buf [lrange $::buf 30 end]; poke 0xF3F8 [expr {{$p&255}}]; poke 0xF3F9 [expr {{$p>>8}}]
  }}
  after time 0.03 feed
}}
proc next {{}} {{ set ::on 0; clr; incr ::i; if {{$::i>=[llength $::L]}} {{ close $::o; exit }}
  foreach {{a b}} [split [lindex $::L $::i]0D {{}}] {{ lappend ::buf [expr 0x$a$b] }}; after time 4 next }}
proc mark {{}} {{ clr; if {{$::wp_last_value==1}} {{ set ::n 0; set ::bk 0; set ::on 1 }} else {{ set ::on 0 }} }}
debug set_watchpoint write_io 46 {{}} mark
foreach a {{{" ".join(map(str, SUBS))}}} {{ debug set_bp $a {{$::on}} hit }}
debug set_bp 0xFFB1 {{$::on}} err
after time 30 {{ puts $o "sub [format %02X [peek 0xFAF8]] main [peek 0xFCC1]"; feed; next }}
'''
    f = os.path.join(td, "s.tcl"); open(f, "w").write(tcl)
    home = td + "/home"; os.mkdir(home); user = os.path.expanduser("~/.openMSX")
    os.symlink(os.environ.get("OPENMSX_USER_DATA") or user + "/share", home + "/share")
    if os.path.isdir(f"{user}/persistent/{machine}"): shutil.copytree(f"{user}/persistent/{machine}", f"{home}/persistent/{machine}")
    env = {k: v for k, v in os.environ.items() if k != "OPENMSX_USER_DATA"}
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-script", f]), env=dict(env, OPENMSX_HOME=home), capture_output=True, text=True, timeout=150)
    return (open(out).read().split("\n") if os.path.exists(out) else ["no output"]) + ([r.stderr[-300:]] if r.returncode else [])


def main():
    ms = sys.argv[1:] or MACHINES
    print("# command: python3 evidence/subentry_probe.py" + "".join(" " + m for m in sys.argv[1:]))
    print("# per statement and machine: where, the registers (text at HL), VALTYP and DAC, the words on the stack")
    with cf.ThreadPoolExecutor(3) as p: R = list(p.map(run, ms))
    for m, r in zip(ms, R): print("#", m, r[0])
    for i, s in enumerate(TESTS):
        print("\n" + s)
        for m, r in zip(ms, R):
            for l in r[1:]:
                q = l.split("|")
                if q[0] == str(i): print(f"   {m[-9:]:9} " + " | ".join(q[1:]))


if __name__ == "__main__": main()
