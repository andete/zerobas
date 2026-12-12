"""ZEROBAS ONLY (records PCs): writes to a RAM range after T0, with the writer's PC and A8 -- frayeng2's crash path."""
import os, shutil, subprocess, sys, tempfile
sys.path.insert(0, "/Users/joost/projects/zerobas/probes/lib")
import omsx_preflight  # noqa
img, lo, hi, t0, t1 = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3], 16), float(sys.argv[4]), float(sys.argv[5])
td = tempfile.mkdtemp(prefix="fwr_"); dsk = os.path.join(td, "d" + os.path.splitext(img)[1]); shutil.copy(img, dsk)
out = os.path.join(td, "o.txt")
L = ["set throttle off", f"set __f [open {{{out}}} w]",
     "proc lg {s} { global __f; puts $__f \"[format %.4f [machine_info time]] $s pc=[format %04X [reg PC]] A8=[format %02X [debug read ioports 0xA8]]\" }",
     f"after time {t0} {{ debug set_watchpoint write_mem {{0x{lo:04X} 0x{hi:04X}}} {{}} {{lg \"W[format %04X $::wp_last_address]=[format %02X $::wp_last_value]\"}} }}",
     f"after time {t1} {{ close $__f; exit }}"]
tcl = os.path.join(td, "t.tcl"); open(tcl, "w").write("\n".join(L))
subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", "C-BIOS_MSX1_EU_REPACK_DISK", "-diska", dsk, "-command",
               "set renderer none; set sound_driver null", "-script", tcl]),
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
print(open(out).read())
