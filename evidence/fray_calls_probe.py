"""D-DISKRUN frayeng2 (2026-12-02), ZEROBAS MACHINES ONLY -- it records PCs. Every BDOS ($F37D / $0005) and DSKIO ($4010) entry while frayeng2 boots on a zerobas build: registers in, and A / F /
HL at the return address (a one-shot breakpoint on the caller's RAM return address). zerobas only."""
import os, shutil, subprocess, sys, tempfile
sys.path.insert(0, "/Users/joost/projects/zerobas/probes/lib")
import omsx_preflight  # noqa
img, mach, T = sys.argv[1], sys.argv[2], float(sys.argv[3])
td = tempfile.mkdtemp(prefix="frayc_")
dsk = os.path.join(td, "d" + os.path.splitext(img)[1]); shutil.copy(img, dsk)
out = os.path.join(td, "o.txt")
L = ["set throttle off", f"set __f [open {{{out}}} w]",
     "proc rr {} { return [format {A=%02X F=%02X BC=%04X DE=%04X HL=%04X} [expr {[reg AF]>>8}] [expr {[reg AF]&255}] [reg BC] [reg DE] [reg HL]] }",
     "proc ent {tag} { global __f; set sp [reg SP]; set ra [expr {[peek $sp] + 256*[peek [expr {$sp+1}]]}];"
     " puts $__f \"[format %.3f [machine_info time]] $tag IN [rr] ret=[format %04X $ra]\";"
     " if {$ra >= 0x8000} { set ::bp_$ra [debug set_bp $ra {} \"retn $ra\"] } }",
     "proc retn {ra} { global __f; puts $__f \"[format %.3f [machine_info time]]   OUT [rr]\"; debug remove_bp [set ::bp_$ra] }",
     "debug set_bp 0xF37D {} {ent F37D}", "debug set_bp 0x0005 {[debug read ioports 0xA8] & 3 == 3} {ent 0005}",
     "debug set_bp 0x4010 {} {ent DSKIO}", "debug set_watchpoint write_mem 0x5F60 {} {puts $__f \"[format %.3f [machine_info time]] W5F60 [format %02X $::wp_last_value] pc=[format %04X [reg PC]]\"}",
     "debug set_watchpoint read_mem {0xEFEE 0xEFEF} {} {puts $__f \"[format %.3f [machine_info time]] R[format %04X $::wp_last_address] pc=[format %04X [reg PC]] val=[format %02X [peek $::wp_last_address]]\"}",
     "debug set_watchpoint write_mem {0xEFEE 0xEFEF} {} {puts $__f \"[format %.3f [machine_info time]] W[format %04X $::wp_last_address] pc=[format %04X [reg PC]] val=[format %02X $::wp_last_value]\"}",
     "proc pcs {} { global __f; puts $__f \"[format %.4f [machine_info time]] PC [format %04X [reg PC]] SP=[format %04X [reg SP]] A8=[format %02X [debug read ioports 0xA8]]\"; if {[machine_info time] < 15.25} { after time 0.002 pcs } }",
     "after time 15.0425 pcs",
     f"after time {T} {{ close $__f; exit }}"]
tcl = os.path.join(td, "t.tcl"); open(tcl, "w").write("\n".join(L))
subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", mach, "-diska", dsk, "-command",
               "set renderer none; set sound_driver null", "-script", tcl]),
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
print(open(out).read())
