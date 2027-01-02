#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""diskstmtspeed_probe.py -- how long Disk BASIC's statements take, on a real machine's ROMs and on ours.

    python3 probes/disk/diskstmtspeed_probe.py [MACHINE...]
    python3 probes/disk/diskstmtspeed_probe.py --check         zerobas against the recorded times, diskstmtspeed_probe.out

Statements are typed or run from a program, on a scratch copy of disk/test720.dsk. A POKE to $A000 marks each step and the time of the emulated
machine at that write is kept; for a typed statement the end is the next call of the hook H.CHGE ($FDC2), where the prompt waits for a key. The
disk turns five times a second, which is ten frames, and typed keys arrive on a frame: a typed statement would always meet the disk at the same
place. So a FOR/NEXT loop of eight different lengths goes before each: the mean, the least and the most of eight.
CLEAN-ROOM: no ROM byte is read; one RAM address is watched and one published hook's address reached.
"""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight as op  # noqa: E402
import omsx_repl  # noqa: E402
sys.path.insert(0, os.path.join(HERE, "..", "disk"))
from disk_probe_bdos import fat12_add  # noqa: E402

P=["5 DEFINT Z","6 MAXFILES=2:B$=STRING$(60,65)",
"30 POKE &HA000,2:OPEN\"D.TXT\"FOR OUTPUT AS#1:FOR I=1 TO 60:PRINT#1,B$:NEXT:CLOSE#1",
"40 POKE &HA000,3:OPEN\"D.TXT\"FOR INPUT AS#1:FOR I=1 TO 60:INPUT#1,A$:NEXT:CLOSE#1","50 POKE &HA000,4:FOR I=1 TO 6:OPEN\"D.TXT\"FOR INPUT AS#1:CLOSE#1:NEXT",
"60 POKE &HA000,5:FOR I=1 TO 6:OPEN\"E.TXT\"FOR OUTPUT AS#1:CLOSE#1:NEXT","70 POKE &HA000,6:FOR I=1 TO 200:CLOSE:NEXT","80 POKE &HA000,7:OPEN\"R.DAT\"AS#1:FIELD#1,20 AS F$:FOR I=1 TO 20:LSET F$=B$:PUT#1,I:NEXT:CLOSE",
"90 POKE &HA000,8:BSAVE\"M.BIN\",&HC000,&HD000","100 POKE &HA000,9:BLOAD\"M.BIN\"","110 POKE &HA000,10:FOR I=1 TO 4:A=DSKF(0):NEXT","120 POKE &HA000,11:KILL\"M.BIN\"","130 POKE &HA000,12:NAME\"D.TXT\"AS\"G.TXT\"","140 POKE &HA000,13:END"]+[f"{k} REM PADDING OF THE PROGRAM SO THAT IT HAS SOME LENGTH {k}" for k in range(200,230)]
Q=["POKE &HA000,20:SAVE\"T1.BAS\"","POKE &HA000,21:SAVE\"T2.BAS\",A","POKE &HA000,22:LOAD\"T1.BAS\"","POKE &HA000,23:LOAD\"T2.BAS\"","RUN"]
LONG=["POKE &HA000,24:LOAD\"P14.BAS\"","POKE &HA000,25:LOAD\"P20.BAS\""]
N={20:"SAVE tokens",21:"SAVE ,A",22:"LOAD tokens",23:"LOAD ,A",24:"LOAD 14 KB",25:"LOAD 20 KB",2:"PRINT# 60 lines",3:"INPUT# 60 lines",4:"6x OPEN+CLOSE in",5:"6x OPEN+CLOSE out",6:"200x CLOSE",7:"20 records PUT",8:"BSAVE 4K",9:"BLOAD 4K",10:"4x DSKF",11:"KILL",12:"NAME"}
def program(size):
    """a tokenised program of about `size` bytes, all REM lines"""
    o,at,k=bytearray(b"\xff"),0x8001,10
    while len(o)<size-60:
        text=b"\x8f "+b"X"*44+b"\0"; at+=4+len(text); o+=bytes([at&255,at>>8,k&255,k>>8])+text; k+=1
    return bytes(o+b"\0\0")
def disk_of(name):
    """a scratch copy of the test disk, the two long programs added"""
    path=omsx_repl.private_image(os.path.join(HERE, "..", "..", "disk", "test720.dsk"),name); img=bytearray(open(path,"rb").read())
    fat12_add(img,"P14","BAS",program(14336)); fat12_add(img,"P20","BAS",program(20480)); open(path,"wb").write(img); return path
def run(mk):
    m,k=mk
    d=tempfile.mkdtemp(prefix="dsk_"); o=d+"/o"; img=disk_of("sp_"+m+str(k))
    s=["set renderer none; set throttle off; set save_settings_on_exit false",f"set f [open {{{o}}} w]; fconfigure $f -buffering line",omsx_repl.key_proc(),"proc mk {} { puts $::f \"$::wp_last_value [machine_info time]\"; set ::arm 1 }","set ::arm 0; debug set_bp 0xFDC2 {$::arm} { puts $::f \"99 [machine_info time]\"; set ::arm 0 }"]
    t=9.0 if m.startswith("zerobas") else 20.0
    s.append('after time %g {__key "\\r"}'%(t-3))
    for x in P+["8 FOR J=1 TO %d:NEXT"%(k*13+1)]:
        x+="\r"
        for a in range(0,len(x),30): s.append("after time %g {__key [subst -nocommands -novariables {%s}]}"%(t,x[a:a+30].replace("\r","\\r"))); t+=.45
    w=t-.6; t+=0
    for x in Q[:2]+LONG+Q[2:]:      # (after the two SAVEs of the typed program, before it comes back and runs)
        x=(x if x=="RUN" else "FORI=1TO%d:NEXT:"%(k*13+1)+x)+"\r"
        for a in range(0,len(x),30): s.append("after time %g {__key [subst -nocommands -novariables {%s}]}"%(t,x[a:a+30].replace("\r","\\r"))); t+=.45
        t+=12
    s+=["after time %g {debug set_watchpoint write_mem 0xA000 {} mk}"%w,"after time %g {puts $f [get_screen]; exit}"%(t+60)]
    open(d+"/t.tcl","w").write("\n".join(s))
    subprocess.run(op.guarded([op.find_omsx(),"-machine",m,"-diska",img,"-script",d+"/t.tcl"]),capture_output=True,timeout=200)
    x=open(o).read(); return [(int(v),float(y)) for v,y in re.findall(r"^(\d+) (\d+\.\d+)$",x,re.M)],x[-400:]
ALL=["National_CF-3300","zerobas_MSX1_EU_DISK","Philips_NMS_8250","zerobas_MSX2_EU_DISK"]
CHECK=sys.argv[1:]==["--check"]
ms=[m for m in ALL if m.startswith("zerobas")] if CHECK else sys.argv[1:] or ALL; K=8
if not CHECK:
    print("# command: python3 probes/disk/diskstmtspeed_probe.py "+" ".join(sys.argv[1:]))
    print("# seconds, mean (least-most): "+", ".join(ms))
with ThreadPoolExecutor(6) as ex: got=dict(zip([(m,k) for m in ms for k in range(K)],ex.map(run,[(m,k) for m in ms for k in range(K)])))
def mean(m,k):
    v=[next((b-a for (q,a),(w,b) in zip(got[m,j][0],got[m,j][0][1:]) if q==k),None) for j in range(K)]; return [x for x in v if x is not None]
if CHECK:       # slower is more than one turn of the disk, 0.2 seconds, and 6 %: what a program did before decides for all eight whether a turn is missed
    bad=0; rec={l[:20].strip():re.findall(r"([\d.]+) \(",l[20:]) for l in open(os.path.join(HERE, "..", "..", "evidence", "diskstmtspeed_probe.out")) if l[0]!="#"}
    for m in ms:
        for k,n in N.items():
            v=mean(m,k); want=float(rec[n][ALL.index(m)]); ok=len(v)==K and sum(v)/K<=want*1.06+.2; bad+=not ok
            if not ok: print(f"SLOWER  {m}: {n} {sum(v)/max(len(v),1):.2f} s, recorded {want:.2f}")
    print(f"{len(ms)*len(N)-bad} of {len(ms)*len(N)} times as recorded, or faster"); sys.exit(1 if bad else 0)
for k,n in N.items():
    c=[]
    for m in ms:
        v=mean(m,k)
        c.append("%6.2f (%5.2f-%5.2f)"%(sum(v)/len(v),min(v),max(v)) if v else "none")
    print(f"{n:20s}"," ".join(c))
