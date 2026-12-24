# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: black-box measurement only: both machines run the same BASIC program; the screen and published cells are read.
"""Random PAINT pictures on the VG-8020 and on zerobas: lines, boxes, circles and dots in up to three colours, one PAINT
with a random seed, colour and border. Compares what is seen and the bytes behind it.
  python3 evidence/paint_random.py CASES
"""
import sys,os,random,subprocess
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","probes","lib"))
import omsx_preflight, probe_tmp, tempfile
t=tempfile.mkdtemp(prefix="zb_paint_"); N=int(sys.argv[1]); ref,ours="Philips_VG_8020","zerobas_MSX1_EU"
def case(i):
    r=random.Random(i); mode=3 if i%8==7 else 2; cols=[r.choice([1,3,4,5,8,9,15]) for _ in range(3)]; s=[]
    for _ in range(r.randint(2,4)):
        k=r.choice("LBBCCP"); c=r.choice(cols); a,b=r.randint(0,250),r.randint(0,185)
        if k=="L": s.append(f"LINE({a},{b})-({r.randint(0,255)},{r.randint(0,191)}),{c}")
        elif k=="B": s.append(f"LINE({r.randint(0,120)},{r.randint(0,90)})-({r.randint(130,255)},{r.randint(100,191)}),{c},B")
        elif k=="C": s.append(f"CIRCLE({a},{b}),{r.randint(8,90)},{c}")
        else: s.append(f"PSET({a},{b}),{c}")
    c=r.choice(cols); b=r.choice(cols+[c,c]); bg=r.choice([1,4,4,c])
    return mode,bg,":".join(s),f"PAINT({r.randint(0,255)},{r.randint(0,191)}),{c}"+("" if r.random()<.3 else f",{b}")
def run(a):
    i,m=a; f=f"{t}/shot_{i}_{m}.bin"
    mode,bg,s,p=case(i)
    L=["SCREEN0:WIDTH39:KEYOFF",f"10 COLOR15,{bg}:SCREEN{mode}:POKE&HE001,0",f"20 {s}",f"30 {p}","40 POKE&HE001,9:GOTO40","RUN"]
    o='set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; set power on\nafter realtime 55 exit\nset ::t 9\n'
    for l in L:
        o+="after time $::t [list type \"%s\"]; after time [expr {$::t+%g}] [list type \"\\r\"]; incr ::t %d\n"%(l,len(l)/14+1,int(len(l)/14)+3)
    # done, or 150 s of the machine's time later
    o+=f'proc chk n {{ if {{[peek 0xE001]==9 || $n>150}} {{ set h [open {{{f}}} w]; fconfigure $h -translation binary; puts -nonewline $h [debug read_block VRAM 0 0x4000]; puts -nonewline $h [binary format c [peek 0xE001]]; close $h; exit }}; after time 1 "chk [expr {{$n+1}}]" }}\nafter time [expr {{$::t+1}}] {{chk 0}}\n'
    x=f"{t}/p{i}{m}.tcl"; open(x,"w").write(o); subprocess.run(omsx_preflight.guarded(["openmsx","-machine",m,"-script",x]),capture_output=True)
    return a,(open(f,"rb").read() if os.path.exists(f) else b"")
def pic(v,mode,bg):
    if mode==3: return v[0:0x600]
    o=bytearray()
    for a in range(0x1800):
        p,c=v[a],v[0x2000+a]; f,b=(c>>4) or bg,(c&15) or bg
        o+=bytes(f if p>>(7-k)&1 else b for k in range(8))
    return bytes(o)
with ThreadPoolExecutor(8) as p: R=dict(p.map(run,[(i,m) for i in range(N) for m in (ref,ours)]))
d=e=0
for i in range(N):
    a,b=R[i,ref],R[i,ours]; mode,bg,s,q=case(i)
    if len(a)<0x4001 or len(b)<0x4001 or a[-1]!=9 or b[-1]!=9: print(i,"UNFINISHED",len(a),len(b),a[-1:],b[-1:],mode,bg,s,q); d+=1; continue
    x,y=pic(a,mode,bg),pic(b,mode,bg); n=sum(j!=k for j,k in zip(x,y)); w=sum(j!=k for j,k in zip(a[:0x600 if mode==3 else 0x3800],b))
    d+=n>0; e+=w>0
    if n or w: print(i,f"pixels {n} bytes {w}",mode,bg,s,q)
print(N,"cases:",d,"look different,",e,"have other bytes")
