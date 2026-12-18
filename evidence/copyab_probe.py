#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box -- keys in, the work-area cell $F33F (the current logical drive) watched; no ROM code read.
"""D-DSKIBCOPY: how many drive swaps Disk BASIC's `COPY "A:BIG" TO "B:B2"` makes on a one-drive machine, by size.

Each case boots a fresh copy of disk/test720.dsk, writes BIG on A: from BASIC (K records of 254 bytes), then copies
it to B: while spaces are typed slowly, so each swap prompt gets a key after its buffer flush. Every write to $F33F
(0 = A:, 1 = B:, the CF-3300's own cell and ours) is logged with its emulated time; a swap is a change of value
(counted from the COPY's start, from A:).
After the copy, FILES"B:" and FILES"A:" (with their own prompts answered) show the sizes.

    python3 -u evidence/copyab_probe.py [K ...]          (default 1 8 32 64)
"""
import os, shutil, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
from omsx_session import OmsxRun  # noqa: E402

MACHINES = (("CF", "National_CF-3300"), ("ZB", "C-BIOS_MSX1_EU_REPACK_DISK"))
ARM = r"""
set ::drv {}
debug set_watchpoint write_mem 0xF33F {} {lappend ::drv [format "%.1f:%02X" [machine_info time] $::wp_last_value]}
"""
BODY = r"""
set prev "00"
set swaps 0
set copy {}
foreach e $::drv {
  lassign [split $e :] t v
  if {$t < COPYAT} continue
  lappend copy $e
  if {$v ne $prev} { incr swaps }
  set prev $v
}
emit "DRV $copy"
emit "SWAPS $swaps"
set scrmod [debug read memory 0xFCAF]
set base [expr {([debug read "VDP regs" 2] & 0x7F) << 10}]
set cols [expr {$scrmod == 1 ? 32 : 40}]
for {set row 0} {$row < 24} {incr row} {
  set t ""
  for {set c 0} {$c < $cols} {incr c} {
    set b [debug read "VRAM" [expr {$base + $row*$cols + $c}]]
    if {$b >= 32 && $b < 127} { append t [format %c $b] } else { append t "." }
  }
  emit "ROW [string trimright $t]"
}
exit
"""


def tcl(keys):
    """Keys for the Tcl `type "..."` the runner builds: quotes and dollars escaped."""
    return keys.replace('"', '\\"').replace("$", "\\$")


def run(machine, k):
    tmpd = tempfile.mkdtemp(prefix="copyab_")
    dsk = os.path.join(tmpd, "a.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    make = f'CLEAR 1000:OPEN"A:BIG" FOR OUTPUT AS 1:FOR I=1 TO {k}:PRINT#1,STRING$(254,65);:NEXT:CLOSE\\r'
    copy = 'CLOSE:COPY "A:BIG" TO "B:B2"\\r' + " " * 600
    at = max(60.0, 20.0 + 1.2 * k)      # after BASIC has written BIG (the CF-3300: about 1 s a record)
    raw = OmsxRun(machine=machine, diska=dsk).run_job_raw(
        BODY.replace("COPYAT", f"{at:.1f}"), settle=at + 110.0, timeout=900.0, arm=ARM, keys="\\r" + tcl(make), keys_at=15.0, keys2=tcl(copy), keys2_at=at)
    sizes = dir_sizes(dsk)
    shutil.rmtree(tmpd, ignore_errors=True)
    drv = next((l for l in raw if l.startswith("DRV")), "DRV ?")
    sw = next((l for l in raw if l.startswith("SWAPS")), "SWAPS ?")
    rows = [l[4:] for l in raw if l.startswith("ROW") and l[4:].strip()]
    return sw, drv, rows, sizes


def dir_sizes(dsk):
    """BIG's and B2's sizes from the image's root directory (one drive: A: and B: are the same image)."""
    img = open(dsk, "rb").read()
    rsv, nfat, spf = img[14] | img[15] << 8, img[16], img[22] | img[23] << 8
    nroot = img[17] | img[18] << 8
    root = (rsv + nfat * spf) * 512
    out = {}
    for i in range(nroot):
        e = img[root + 32 * i: root + 32 * i + 32]
        if e[0] in (0, 0xE5):
            continue
        name = e[0:8].decode("latin-1").strip()
        if name in ("BIG", "B2"):
            out[name] = int.from_bytes(e[28:32], "little")
    return out


def main():
    ks = [int(x) for x in sys.argv[1:]] or [1, 8, 32, 64]
    for k in ks:
        for side, m in MACHINES:
            sw, drv, rows, sizes = run(m, k)
            print(f"{side} K={k:3d} ({254 * k:6d} B)  {sw}  files {sizes}   {drv}", flush=True)
            if os.environ.get("SCREEN"):
                for r in rows:
                    print(f"   |{r}", flush=True)


if __name__ == "__main__":
    main()
