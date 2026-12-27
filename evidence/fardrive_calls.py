# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: black box: registers and the slot at the published driver entries ($4010-$401F, $4029), published work-area cells, the
# text screen. No code is read.
"""Two disk interfaces under Disk BASIC: the calls into each driver, and DRVTBL, DRVINT, DEVICE and the parameter blocks.

    python3 evidence/fardrive_calls.py OUT START MACHINE EXTENSION... -- LINE...

OUT is the log, START the second at which the first line is typed; STEP= the seconds between two lines. The two disks have DISK1.TXT and
DISK2.TXT. evidence/fardrive_calls.out has the runs with their commands.
"""
import os,subprocess,sys,tempfile
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(R); sys.path[:0]=["probes/lib","tools","probes/dos2"]
from dos2calls import fat12_add, omsx_preflight as op, omsx_repl
import probe_tmp
out,start=sys.argv[1],float(sys.argv[2]); k=sys.argv.index("--"); m=sys.argv[3]; ex=sys.argv[4:k]; lines=sys.argv[k+1:]
step=float(os.environ.get("STEP","5"))
d=tempfile.mkdtemp(prefix="drv2_"); dsk=[]
for n in range(3):
    img=bytearray(open("disk/empty720.dsk","rb").read())
    fat12_add(img,"DISK%d"%(n+1),"TXT",b"hello from %d\r\n\x1a"%(n+1)); fat12_add(img,"P%d"%(n+1),"BAS",b"10 PRINT %d\r\n\x1a"%(n+1))
    p=d+"/d%d.dsk"%n; open(p,"wb").write(img); dsk.append(p)
T="set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off\nset ::o [open {%s} w]; fconfigure $::o -buffering line; set ::cnt 0\n"%(d+"/o")
T+=omsx_repl.key_proc()+r"""
proc say {s} { if {[incr ::cnt] < 400} { puts $::o $s } }
proc h {a n} { binary scan [debug read_block memory $a $n] H* x; return $x }
proc p1 {} { if {[catch {get_selected_slot 1} s]} { return ? }; return [string map {{ X} {} { } -} $s] }
proc drv {n} { set s [p1]; if {$s eq "0" || $s eq "0-0"} return
 set l "$n in $s:"; foreach r {af bc de hl ix iy sp} { append l " [string toupper $r]=[format %04X [reg $r]]" }
 say "$l iff=[reg iff] pages [string map {{ } -} [get_selected_slot 0]]/[string map {{ } -} [get_selected_slot 2]] LEDFDC" }
foreach {a n} {0x4010 DSKIO 0x4013 DSKCHG 0x4016 GETDPB 0x4019 CHOICE 0x401C DSKFMT 0x401F MTOFF 0x4029 MTALL} { debug set_bp $a {} "drv $n" }
proc cells {} { say "DRVTBL [h 0xFB21 8] DRVINT [h 0xFB29 12] HIMEM [h 0xFC4B 1][h 0xFC4A 1] DEVICE [h 0xFD99 1] F347 [h 0xF347 1] DPBLIST [h 0xF355 16]"
 for {set i 0} {$i<8} {incr i} { set p [expr {0xF355+2*$i}]; set q [expr {[debug read memory $p]+256*[debug read memory [expr {$p+1}]]}]; if {$q>=0x8000 && $i<[debug read memory 0xF347]} { say "DPB $i at [format %04X $q]: [h $q 21]" } } }
"""
for i,p in enumerate(dsk[:len([l for l in "ab"])]):
    T+="after time 0.2 { if {[catch {disk%s {%s}} e]} { say $e } }\n"%("ab"[i],p)
T+="after time %s { say {== prompt}; cells }\n"%(start-1)
T+=os.environ.get("PRE","")+"\n"
t=start
for l in lines:
    T+='after time %s { say "   F2E1 [h 0xF2E1 1] F33F [h 0xF33F 1] F247 [h 0xF247 1] F246 [h 0xF246 1] F1C1 [h 0xF1C1 8]"; say {== %s}; __key "%s\\r" }\n'%(t,l,l.replace('"','\\"').replace('$','\\$')); t+=step
T+="after time %s { cells; if {[catch {get_screen} s]} { set s $s }; puts $::o $s; close $::o; exit }\n"%t
open(d+"/t","w").write(T)
a=[op.find_omsx(),"-machine",m]
for e in ex: a+= ["-cart",e] if e.endswith(".rom") else ["-ext",e]
try: r=subprocess.run(op.guarded(a+["-script",d+"/t"]),capture_output=True,timeout=float(os.environ.get("LIM","55")))
except subprocess.TimeoutExpired as e: r=e; r.stderr=(e.stderr or b"")+(e.stdout or b"")
s=open(d+"/o",encoding="latin1").read() if os.path.exists(d+"/o") else r.stderr.decode()[-600:]
# equal lines in a row counted
L=[] if not r.stderr else ["stderr "+r.stderr.decode(errors="replace")[-300:]]
for x in s.replace(" LEDFDC","").split("\n"):
    x=x.rstrip()
    if x: L.append(x)
open(out,"w").write("\n".join(L)+"\n"); print(out,len(L))
