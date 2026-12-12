"""ZEROBAS ONLY (records PCs): frayeng2's reads of JIFFY ($FC9E-$FC9F), the VDP status port ($99) and the PSG / PPI
ports between two times. python3 -u frayrace.py IMAGE T0 T1"""
import os, shutil, subprocess, sys, tempfile
sys.path.insert(0, "/Users/joost/projects/zerobas/probes/lib")
import omsx_preflight  # noqa
img, t0, t1 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
td = tempfile.mkdtemp(prefix="frace_"); dsk = os.path.join(td, "d" + os.path.splitext(img)[1]); shutil.copy(img, dsk)
out = os.path.join(td, "o.txt")
L = ["set throttle off", f"set __f [open {{{out}}} w]",
     "proc lg {s} { global __f; puts $__f \"[format %.5f [machine_info time]] $s pc=[format %04X [reg PC]]\" }",
     f"after time {t0} {{"
     " debug set_watchpoint read_mem {0xFC9E 0xFC9F} {} {lg \"R[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_mem 0xF076 {} {lg \"RD[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_mem 0xF082 {} {lg \"RD[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_mem 0xF1D1 {} {lg \"RD[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_mem 0xFDFB {} {lg \"RD[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_mem 0xFE00 {} {lg \"RD[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_mem 0xFE0A {} {lg \"RD[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_mem 0xFE5F {} {lg \"RD[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_mem 0xFE60 {} {lg \"RD[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_mem 0xFE64 {} {lg \"RD[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_mem 0xFE7D {} {lg \"RD[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_mem 0xFE82 {} {lg \"RD[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_mem 0xFE87 {} {lg \"RD[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_mem 0xFFAE {} {lg \"RD[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_mem 0xFFAF {} {lg \"RD[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_mem 0xEFEE {} {lg \"RD[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_mem 0x5F60 {} {lg \"RD[format %04X $::wp_last_address]=[format %02X [peek $::wp_last_address]]\"};"
     " debug set_watchpoint read_io 0x99 {} {lg \"IN99 st=[format %02X [debug read {VDP status regs} 0]]\"};"
     " debug set_watchpoint read_io {0xA0 0xAF} {} {lg \"IN[format %02X $::wp_last_address]\"} }",
     f"after time {t1} {{ close $__f; exit }}"]
tcl = os.path.join(td, "t.tcl"); open(tcl, "w").write("\n".join(L))
subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", "C-BIOS_MSX1_EU_REPACK_DISK", "-diska", dsk, "-command",
               "set renderer none; set sound_driver null", "-script", tcl]),
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
print(open(out).read())
