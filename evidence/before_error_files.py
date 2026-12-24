# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: black-box measurement only: both machines run the same BASIC program; the screen's text is read.
"""What a file, PRINT, PRINT USING or INPUT statement has done before its error: each row is SETUP ## STATEMENT ## WHAT TO
PRINT AFTERWARDS, run in a program on both machines. Compared: the screen (the error and its line, then `<`, the value,
`>`). DISK=1 answers the date question of a machine with a drive first;
DISK=a disk image puts a copy of it in the drive for each run.
  python3 evidence/before_error_files.py [DISK=1 in the environment] REFERENCE OURS [ROWS-FILE]
"""
import sys,os,shutil,subprocess
from concurrent.futures import ThreadPoolExecutor
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(H,"..","probes","lib"))
import omsx_preflight, probe_tmp, tempfile
t=tempfile.mkdtemp(prefix="zb_files_"); D=os.environ.get("DISK"); IMG=D if D and os.path.isfile(D) else None
rows=[l.rstrip("\n").split(" ## ") for l in open(sys.argv[3] if len(sys.argv)>3 else H+"/before_error_files.rows") if l.strip() and l[0]!="#"]; ms=sys.argv[1:3]
# row: setup ## statement ## what to print afterwards
def run(a):
    i,m=a; s,st,pr=rows[i]
    L=["SCREEN0:WIDTH39:KEYOFF",'10 ONERRORGOTO90',f"15 {s}",f"20 {st}",'22 ?"<";',f"25 {pr}",'30 ?">":END','90 ?ERR;ERL;:RESUMENEXT',"CLS:RUN"]
    o='set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; set power on\nafter realtime 80 exit\nproc cap {} { set s ""; for {set c 0} {$c<480} {incr c} { set v [vpeek $c]; append s [expr {$v>32&&$v<127?[format %c $v]:" "}] }; puts stderr "@@[regsub -all { +} $s { }]"; exit }\n'+('set ::t 22; after time 17 {type "\\r"}' if D else 'set ::t 9')+'\n'
    for l in L:
        e=l.replace("\\","\\\\").replace('"','\\"').replace("$","\\$").replace("[","\\[").replace("{","\\{").replace("}","\\}")
        o+="after time $::t [list type \"%s\"]; after time [expr {$::t+%g}] [list type \"\\r\"]; incr ::t %d\n"%(e,len(l)/14+1,int(len(l)/14)+3)
    f=f"{t}/y{i}{m}.tcl"; open(f,"w").write(o+"after time [expr {$::t+5}] cap\n")
    dsk=[]
    if IMG: shutil.copy(IMG,f+".dsk"); dsk=["-diska",f+".dsk"]
    r=subprocess.run(omsx_preflight.guarded(["openmsx","-machine",m,*dsk,"-script",f]),capture_output=True,text=True).stderr
    return (i,m),next((l[2:].strip() for l in r.split("\n") if l.startswith("@@")),"none")
with ThreadPoolExecutor(5) as p: R=dict(p.map(run,[(i,m) for i in range(len(rows)) for m in ms]))
d=0
for i,r in enumerate(rows):
    v=[R[i,m] for m in ms]; c=[x.removesuffix("ZB").removesuffix("Ok").strip() for x in v]; same=len(set(c))==1; d+=not same
    print("==" if same else "<<",r[0],"|",r[1],"|",r[2],"=>"," || ".join(c if not same else c[:1]))
print(d,"differ of",len(rows))
