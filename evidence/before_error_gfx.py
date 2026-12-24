# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: black-box measurement only: both machines run the same BASIC program; the screen and published cells are read.
"""What a graphics statement has done before its error: each row is MODE ## SETUP ## STATEMENT, run in a program on both
machines. Compared: ERR, whether the program went on, GXPOS and GYPOS, ATRBYT, the colours, the pixels set, checksums of
the pattern and colour tables, sprite 0's entry, the sprite patterns.
  python3 evidence/before_error_gfx.py REFERENCE OURS     (the rows: evidence/before_error_gfx.rows)
"""
import sys,os,subprocess,zlib
from concurrent.futures import ThreadPoolExecutor
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(H,"..","probes","lib"))
import omsx_preflight, probe_tmp, tempfile
t=tempfile.mkdtemp(prefix="zb_gfx_"); rows=[l.rstrip("\n").split(" ## ") for l in open(H+"/before_error_gfx.rows") if l.strip() and l[0]!="#"]; ms=sys.argv[1:]
# mode ## setup ## statement -> ERR, drawn-VRAM crc and pixel count, graphics cursor, ATRBYT, colours, sprite cells
def run(a):
    i,m=a; mode,s,st=rows[i]
    L=["SCREEN0:WIDTH39:KEYOFF",f"10 ONERRORGOTO90:POKE&HE000,0:SCREEN{mode}:X=0",f"15 {s}",f"20 {st}","30 POKE&HE001,9:GOTO30","90 POKE&HE000,ERR:RESUMENEXT","POKE&HE001,0:RUN"]
    o='''set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; set power on
after realtime 50 exit
proc cap {} { set b [debug read_block VRAM 0 0x4000]; binary scan $b H* h; puts stderr "@@[peek 0xE000] [peek 0xE001] [peek16 0xFCB7] [peek16 0xFCB9] [peek 0xF3F2] [peek 0xF3E9] [peek 0xF3EA] $h"; exit }
set ::t 9
'''
    for l in L:
        e=l.replace("\\","\\\\").replace('"','\\"').replace("$","\\$").replace("[","\\[")
        o+="after time $::t [list type \"%s\"]; after time [expr {$::t+%g}] [list type \"\\r\"]; incr ::t %d\n"%(e,len(l)/14+1,int(len(l)/14)+3)
    f=f"{t}/g{i}{m}.tcl"; open(f,"w").write((o+"after time [expr {$::t+WAIT}] cap\n").replace("WAIT",os.environ.get("WAIT","7")))
    r=subprocess.run(omsx_preflight.guarded(["openmsx","-machine",m,"-script",f]),capture_output=True,text=True).stderr
    l=next((l[2:].split() for l in r.split("\n") if l.startswith("@@")),None)
    if not l: return (i,m),("none",)
    v=bytes.fromhex(l[7]); n=int(mode[0])
    pat=v[0:0x1800] if n==2 else v[0:0x600] if n==3 else v[0:0x3C0]
    col=v[0x2000:0x3800] if n==2 else b""
    spr=v[0x1B00:0x1B80]
    # sprite patterns too
    return (i,m),(int(l[0]),int(l[1]),f"xy={l[2]},{l[3]}",f"atr={l[4]}",f"fg={l[5]},{l[6]}",f"px={sum(bin(b).count('1') for b in pat)}",f"pat={zlib.crc32(pat):08x}",f"col={zlib.crc32(col):08x}",f"s0={spr[:4].hex()}",f"sp={zlib.crc32(v[0x3800:]):08x}")
with ThreadPoolExecutor(8) as p: R=dict(p.map(run,[(i,m) for i in range(len(rows)) for m in ms]))
d=0
for i,r in enumerate(rows):
    v=[R[i,m] for m in ms]; same=v[0]==v[1]; d+=not same
    if same: print("==",*r,"=>",*v[0][:6])
    else: print("<<",*r,"=>"," ".join(f"{a}|{b}" if a!=b else str(a) for a,b in zip(*v)))
print(d,"differ of",len(rows))
