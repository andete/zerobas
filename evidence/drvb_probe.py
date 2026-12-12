"""D-DOSDRVBX (2026-12-02), ZEROBAS ONLY (records our own PC): at A>, DIR MSX*.* / DIR B:MSX*.* / DIR A:MSX*.*, and at
each entry to the disk ROM's SFIRST ($4FB8) DE, the first 4 bytes of the FCB copy, DK_FCB_DRV and port $A8."""
import os, subprocess, sys, tempfile
sys.path[:0] = ["/Users/joost/projects/zerobas/probes/disk", "/Users/joost/projects/zerobas/probes/lib"]
import disk_probe_dossession as D, omsx_preflight
D.SESSION = [("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4), ("d1", "DIR MSX*.*", 2), ("d2", "DIR B:MSX*.*", 2), ("d3", "DIR A:MSX*.*", 2)]
td = tempfile.mkdtemp(prefix="drvb_"); dsk = os.path.join(td, "d.dsk")
subprocess.run(["cp", os.path.expanduser("~/Documents/msx/msx/disks/test.dsk"), dsk], check=True)
out = os.path.join(td, "o.txt"); log = os.path.join(td, "bp.txt")
tcl = D.tcl(out).replace("set throttle off", "set throttle off\nset ::bpf [open {%s} w]\n"
  "debug set_bp 0x4FB8 {[pc_in_slot 3 1] || 1} {puts $::bpf \"[format %%.2f [machine_info time]] SFIRST DE=[format %%04X [reg DE]] fcb=[binary encode hex [debug read_block memory [reg DE] 4]] dkdrv=[format %%02X [peek 0xEF9B]] A8=[format %%02X [debug read ioports 0xA8]]\"; flush $::bpf}" % log, 1)
sf = os.path.join(td, "s.tcl"); open(sf, "w").write(tcl)
subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", "C-BIOS_MSX1_EU_REPACK_DISK", "-diska", dsk, "-command", "set renderer none; set sound_driver null", "-script", sf]), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
print(open(log).read())
r = D.render(open(out).read().splitlines())
for t in ("d1", "d2", "d3"):
    print(t, " / ".join(x.strip() for x in r.get(t, ("", []))[1][-4:]))
