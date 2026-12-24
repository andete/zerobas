# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: our own cartridge calls PCMPLY ($0186) and PCMREC ($0189); only the emulated time around each call is read.
"""The time one sample takes in PCMPLY and PCMREC on a turbo R, R800 in DRAM mode, for each rate code, in RAM and in VRAM:
the call with 1280 samples minus the call with 256, divided by 1024. Nothing is plugged into the PCM's input.
  python3 evidence/pcmrec_rate.py [MACHINE ...]
"""
import sys,os,subprocess
from concurrent.futures import ThreadPoolExecutor
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(H,"..","probes","lib"))
import omsx_preflight, probe_tmp, tempfile
MS=sys.argv[1:] or ["Panasonic_FS-A1GT","zerobas_CBIOS_MSXTR_JP_DISK"]
ASM="""        org $4000
        db "AB"
        dw go,0,0,0,0,0,0
go:     ld a,2
        call $0180
        di                      ; openMSX gives page 0 DRAM mode's speed only once its slot is picked again
        in a,($A8)
        ld b,a
        xor 1
        out ($A8),a
        ld a,b
        out ($A8),a
        ei
        ld hl,$9000
        ld de,$9001
        ld bc,$0600
        ld (hl),$90
        ldir
        ld a,$90                ; VRAM $1000-$15FF too: a $00 would be a run of silence
        ld hl,$1000
        ld bc,$0600
        call $0056              ; FILVRM
        ld ix,cases
nxt:    push ix
        ld c,(ix+1)
        ld b,(ix+2)
        ld a,(ix+0)
        ld hl,$9000
        or a
        jp p,inram
        ld h,$10
inram:  ld de,0
        call pcm
        pop ix
        inc ix
        inc ix
        inc ix
        ld a,(ix+2)
        or a
        jr nz,nxt
        jp $4200
        ds $4100-$
        call CALL               ; $4100
        ret                     ; $4103
pcm:    equ $4100
        ds $4200-$
        jr $                    ; $4200
cases:  CASES
        db 0,0,0
        ds $8000-$
"""
def run(a):
    m,entry=a
    with tempfile.TemporaryDirectory(prefix="pcm_") as t:
        cs="\n".join(f"        db {v+r}\n        dw {n}" for v in (0,128) for r in range(4) for n in (256,1280))
        open(t+"/p.asm","w").write(ASM.replace("CASES",cs[8:]).replace("CALL",str(entry)))
        subprocess.run([os.environ.get("PASMO","pasmo"),t+"/p.asm",t+"/p.rom"],check=True,stdout=subprocess.DEVNULL)
        open(t+"/p.tcl","w").write(f"""set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; set power on
after realtime 60 exit
debug set_bp 0x4100 {{}} {{set ::s [machine_info time]}}
debug set_bp 0x4103 {{}} {{puts stderr "@@[expr {{[machine_info time]-$::s}}]"}}
debug set_bp 0x4200 {{}} exit
""")
        r=subprocess.run(omsx_preflight.guarded(["openmsx","-machine",m,"-cart",t+"/p.rom","-script",t+"/p.tcl"]),capture_output=True,text=True).stderr
    v=[float(l[2:]) for l in r.split("\n") if l.startswith("@@")]
    return m,entry,[round((v[i+1]-v[i])/1024*1e6,1) for i in range(0,16,2)] if len(v)==16 else (v,r[-200:])
print("machine, call: us a sample for rate codes 0-3 in RAM, then 0-3 in VRAM")
with ThreadPoolExecutor(4) as e:
    for m,c,v in e.map(run,[(m,c) for m in MS for c in (0x186,0x189)]): print(m,{0x186:"PCMPLY",0x189:"PCMREC"}[c],v)
