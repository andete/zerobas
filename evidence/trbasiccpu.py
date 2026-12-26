#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""trbasiccpu.py -- on which processor does a turbo R start BASIC? The S1990's register 6 ($60 Z80, $40 R800, $00 R800 in DRAM mode) at the
published hooks during start-up, and each time it changes.

    python3 evidence/trbasiccpu.py MACHINE DISK|-

CLEAN-ROOM: breakpoints on RAM hooks and one register of the hardware; no ROM byte is read and no PC recorded.
"""
import sys,os,subprocess,tempfile,shutil
sys.path[:0]=[os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"probes","lib")]
import omsx_preflight, probe_tmp
m,d=sys.argv[1:3]; td=tempfile.mkdtemp(prefix="trb_"); o=td+"/o"
H={"RUNC":0xFECB,"STKE":0xFEDA,"CLEA":0xFED0,"INIP":0xFDC7,"PHYD":0xFFA7,"READ":0xFF07,"MAIN":0xFF0C,"LOPD":0xFED5,"NEWS":0xFF3E,"CRUN":0xFF20,"FILE":0xFE7B,"GETP":0xFE4E,"SETF":0xFE53,"NOFO":0xFE58,"NULO":0xFE5D,"INDS":0xFE8A}
s="set throttle off\nset ::o [open {%s} w]; fconfigure $::o -buffering line\nproc r6 {} {format %%02X [debug read {S1990 regs} 6]}\narray set ::n {}\n"%o
s+="proc hk {h} { if {![info exists ::n($h)]} {set ::n($h) 0}; if {[incr ::n($h)]<=3} {puts $::o [format \"%.2f %s R6=%s\" [machine_info time] $h [r6]]} }\n"
for h,a in H.items(): s+="debug set_bp 0x%X {} {hk %s}\n"%(a,h)
s+="set ::l XX\nproc pl {} { set v [r6]; if {$v ne $::l} {puts $::o [format \"%.2f reg6 := %s\" [machine_info time] $v]; set ::l $v}; after time 0.02 pl }\npl\n"
s+="after time 16 {type \"\\r\"}\nafter time 26 {puts $::o \"END [r6] CB1=[format %02X [peek 0xFCB1]]\"; close $::o; exit}\n"
open(td+"/s.tcl","w").write(s)
c=[omsx_preflight.find_omsx(),"-machine",m]
if d!="-": shutil.copy(d,td+"/d.dsk"); c+=["-diska",td+"/d.dsk"]
subprocess.run(omsx_preflight.guarded(c+["-command","set renderer none; set sound_driver null","-script",td+"/s.tcl"]),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
print("==",m,os.path.basename(d)); print(open(o).read())
