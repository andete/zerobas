#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: registers and slot state at the INIT of a cartridge made here; nothing of a reference ROM is read.
"""What a cartridge's INIT finds: the stack pointer, the interrupt mode, and how long ago the last interrupts were served.
All 13 references: SP = $F08E, IM 1, interrupts off. The next frame interrupt comes 0.4 to 20 ms later, depending on the machine.
Ours: the same SP and mode, and always a whole frame until the next interrupt (cbios/src/main.asm, search_roms_init)."""
import os,sys,subprocess,shutil,tempfile
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..")
sys.path[:0]=[os.path.join(R,"probes/lib"),os.path.join(R,"tools")]
import probe_tmp, omsx_preflight as op
from concurrent.futures import ThreadPoolExecutor
def one(m):
    td=tempfile.mkdtemp(prefix="inst_"); b=bytearray(b"\xff"*16384); b[:16]=bytes([0x41,0x42,0x10,0x50]+[0]*12); b[0x1010]=0xC9; open(td+"/c.rom","wb").write(b)
    open(td+"/s.tcl","w").write('''set save_settings_on_exit false
set renderer none
set sound_driver null
set throttle off
set ::i {}
debug set_bp 0x0038 {[debug read ioports 0xA8]%%4==0} { lappend ::i [machine_info time]; set ::i [lrange $::i end-3 end] }
debug set_bp 0x5010 {([debug read ioports 0xA8]&12)==4} { set t [machine_info time]; set d {}; foreach x $::i { append d [format " %%.2f" [expr {1000*($t-$x)}]] }
 puts stderr [format "@@ t=%%.3f sp=%%04X iff=%%s im=%%s S0=%%02X R1=%%02X ms since interrupts:%%s" $t [reg sp] [reg iff] [reg im] [debug read {VDP status regs} 0] [vdpreg 1] $d]; exit }
after time 22 { exit }
'''.replace("%%","%"))
    r=subprocess.run(op.guarded([op.find_omsx(),"-machine",m,"-cart",td+"/c.rom","-script",td+"/s.tcl"]),capture_output=True,text=True,timeout=100); shutil.rmtree(td)
    return f"{m:26}"+("\n".join(l[3:] for l in r.stderr.splitlines() if "@@" in l) or "?? "+r.stderr[-160:])
REFS="Philips_VG_8020 National_CF-3300 Canon_V-20_JP Sony_HB-10 Philips_NMS_8250 Philips_VG_8230 Sony_HB-F700P Sony_HB-F900 Panasonic_FS-A1 Panasonic_FS-A1WX Panasonic_FS-A1WSX Panasonic_FS-A1GT Panasonic_FS-A1ST"
OURS="zerobas_MSX1_EU zerobas_MSX2_EU zerobas_MSX2P_JP zerobas_MSXTR_JP zerobas_MSX1_EU_DISK zerobas_MSX2_EU_DISK"
if __name__=="__main__":
    print("# command: python3 evidence/cartstart_probe.py")
    with ThreadPoolExecutor(5) as ex:
        for l in ex.map(one,sys.argv[1:] or (REFS+" "+OURS).split()): print(l)
