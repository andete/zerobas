#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The sub-ROM's SCANR and SCANL in SCREEN 10: results and time in Z80 cycles, FS-A1WX | ours.

CLEAN-ROOM: black box. Our own code calls the published sub-ROM entries; read are registers, a work-area cell, the row in VRAM and the
time. No ROM byte is read.

usage: sc10scan_probe.py     (1,248 cases; prints page 0's long runs and every wrong result; BC's high byte is not compared)
"""
import sys,os,subprocess,tempfile
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0]=[os.path.join(ROOT,d) for d in ("tools","probes/lib")]
import probe_tmp,omsx_preflight,openmsx_paths
from concurrent.futures import ThreadPoolExecutor
def run(m):
    td=tempfile.mkdtemp(); out=td+"/o"; os.makedirs(td+"/h"); env=dict(os.environ,OPENMSX_HOME=td+"/h"); env.setdefault("OPENMSX_USER_DATA",openmsx_paths.find_user_share())
    cs=[(e,x,run_,brd,page) for e in (0xC1,0xC5) for x in range(0,256,5) for run_ in (1,2,3,37,100,256) for brd in (1,) for page in (0,1)]
    t='''set renderer none; set sound_driver null; set throttle off; set o [open OUT w]; set i -1; set C {CASES}
proc code h { debug write_block memory 0xC000 [binary format H* $h] }
after time 14 { code f33100d03e08cd5f0006180e19cd4700fb18fe; reg pc 0xC000; after time 1 next }
proc next {} { incr ::i; if {$::i>=[llength $::C]} { close $::o; exit }; lassign [lindex $::C $::i] e x run brd page
 set row {}; for {set k 0} {$k<256} {incr k} { lappend row [expr {(abs($k-$x)==$run) ? 0x18 : 0x2B}] }
 set ::b0 [expr {$page*65536+0x3200}]; debug write_block VRAM $::b0 [binary format c* $row]
 poke 0xF92A $x; poke 0xF92B 0; poke 0xF92C 0x32; poke 0xF3F2 5; poke 0xFCB2 $brd; poke 0xFAF6 $page; poke 0xFB02 0
 code dd21[format %02x $e]00cd5f0118fe; reg de 300; reg bc 0x100; reg sp 0xD000; reg pc 0xC000; set ::t [machine_info time]
 set ::bp [debug set_bp 0xC007 {} back] }
proc back {} { debug remove_bp $::bp; set ::d [expr {round(([machine_info time]-$::t)*3579545)}]; set ::R "[format {%04X %04X %04X} [reg bc] [reg de] [reg hl]] [peek 0xF92A]"; after time 0.02 fin }
proc fin {} { binary scan [debug read_block VRAM $::b0 256] cu* v; set n 0; set s 0; foreach p $v { set s [expr {($s*31+$p)%65521}] }; puts $::o "$::R $s $::d"; next }
after time 60 exit'''.replace("OUT",out).replace("CASES"," ".join("{%d %d %d %d %d}"%c for c in cs))
    open(td+"/s","w").write(t); r=subprocess.run(omsx_preflight.guarded(["openmsx","-machine",m,"-script",td+"/s"]),capture_output=True,text=True,timeout=60,env=env)
    return cs,[l.split() for l in open(out).read().splitlines()] or r.stderr[-300:]
with ThreadPoolExecutor(2) as p: (cs,a),(_,b)=p.map(run,["Panasonic_FS-A1WX","zerobas_CBIOS_MSX2+_JP"])
bad=0; slow=(0,)
print("# command: python3 evidence/sc10scan_probe.py")
for c,x,y in zip(cs,a,b):
    d=(x[0][2:],x[1:-1])!=(y[0][2:],y[1:-1]); bad+=d; slow=max(slow,(int(y[-1])/int(x[-1]),c))
    if d or c[4]==0 and c[2]==256 and c[1]%25==0: print("%s x=%d run=%d page %d:"%("SCANR" if c[0]==0xC1 else "SCANL",*c[1:3],c[4]),x[-1],"|",y[-1],"WRONG %s %s"%(x,y) if d else "")
print(f"{len(a)} cases, {bad} wrong; at most {slow[0]:.1f} times the FS-A1WX's time")
