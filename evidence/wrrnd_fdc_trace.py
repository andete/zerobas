#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""When does a random write reach the disk? Runs WRRNDX.COM (probes/disk/wrrndx.asm) from AUTOEXEC.BAT on one
machine and logs every FDC command with the program's phase byte ($0290), the track / sector / side last written
to the FDC, and the time. At the program's `done` it dumps each call's A and the FCB snapshots; after the run it
reads RR.DAT and its directory entry back from the image.

Black box: the FDC's registers are the controller's own I/O (the CF-3300 maps them at $7FB8..$7FBC); the phase
byte and the snapshots are the probe's own RAM; the image is read on the host. No ROM byte is read.

Usage: python3 evidence/wrrnd_fdc_trace.py --dos-disk <an MSX-DOS 1 disk> --machine MACHINE
"""
import argparse
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "probes", "disk"))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
from disk_probe_bdos import fat12_add  # noqa: E402
import omsx_preflight  # noqa: E402

CMDS = {0x0: "RESTORE", 0x1: "SEEK", 0x8: "READ", 0x9: "READ-M", 0xA: "WRITE", 0xB: "WRITE-M", 0xC: "READADDR",
        0xD: "INTR", 0xE: "READTRK", 0xF: "WRITETRK"}


def read_file(img: bytes, name: bytes):
    bps, spc, res, nfat, nroot = struct.unpack_from("<HBHBH", img, 11)
    spf = struct.unpack_from("<H", img, 22)[0]
    root = (res + nfat * spf) * bps
    data = root + nroot * 32
    fat = img[res * bps:(res + spf) * bps]
    for i in range(nroot):
        e = img[root + 32 * i:root + 32 * i + 32]
        if e[:11] == name:
            size = struct.unpack_from("<I", e, 28)[0]
            cl = struct.unpack_from("<H", e, 26)[0]
            chain, out = [], b""
            while 2 <= cl < 0xFF8:
                chain.append(cl)
                off = data + (cl - 2) * spc * bps
                out += img[off:off + spc * bps]
                v = struct.unpack_from("<H", fat, cl * 3 // 2)[0]
                cl = (v >> 4) if cl & 1 else (v & 0xFFF)
            return e, chain, out[:max(size, len(out))], size
    return None, [], b"", 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dos-disk", required=True)
    ap.add_argument("--machine", required=True)
    ap.add_argument("--settle", type=float, default=60)
    a = ap.parse_args()
    td = tempfile.mkdtemp(prefix="wrrnd_")
    com = os.path.join(td, "w.com")
    subprocess.run(["pasmo", "--bin", os.path.join(ROOT, "probes", "disk", "wrrndx.asm"), com], check=True,
                   stdout=subprocess.DEVNULL)
    img = bytearray(open(a.dos_disk, "rb").read())
    fat12_add(img, "WRRNDX", "COM", open(com, "rb").read())
    fat12_add(img, "AUTOEXEC", "BAT", b"WRRNDX\r\n")
    dsk = os.path.join(td, "d.dsk")
    open(dsk, "wb").write(img)
    out = os.path.join(td, "o.txt")
    tcl = r'''
set ::fh [open {@OUT@} w]
set ::trk 0
set ::sec 0
set ::ctl 0
proc ph {} { if {[peek 0x0102] == 0x5D} { return [peek 0x0290] } { return "-" } }
debug set_watchpoint write_mem 0x7FB9 {} { set ::trk $::wp_last_value }
debug set_watchpoint write_mem 0x7FBA {} { set ::sec $::wp_last_value }
debug set_watchpoint write_mem 0x7FBC {} { set ::ctl $::wp_last_value }
debug set_watchpoint write_mem 0x7FB8 {} {
  set v $::wp_last_value
  if {[ph] ne "-"} { puts $::fh [format "%.4f phase=%s cmd=%02X trk=%d sec=%d ctl=%02X" [machine_info time] [ph] $v $::trk $::sec $::ctl] }
}
debug set_bp 0x0280 {[peek 0x0102] == 0x5D} {
  set s ""
  for {set i 0x0290} {$i < 0x0290 + 16 + 144} {incr i} { append s [format "%02X" [peek $i]] }
  puts $::fh "DONE $s"
  close $::fh
  after time 3 { exit }
}
after time @SETTLE@ { catch { close $::fh }; exit }
'''.replace("@OUT@", out).replace("@SETTLE@", str(a.settle))
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", a.machine, "-diska", dsk, "-command",
                   "set renderer none; set sound_driver null; set throttle off", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
    lines = open(out).read().splitlines() if os.path.exists(out) else []
    for l in lines:
        if l.startswith("DONE "):
            b = bytes.fromhex(l[5:])
            print(f"phase {b[0]} fin {b[1]:02X}")
            print("call A:", " ".join(f"{x:02X}" for x in b[2:16]))
            names = ["FOPEN", "WRRND 1", "WRRND 5", "WRRND 9", "RDRND 0", "FCLOSE"]
            for k, n in enumerate(names):
                sn = b[16 + 24 * k:16 + 24 * k + 24]
                print(f"FCB after {n:8}: +12..15 {sn[0:4].hex(' ')} | +16..19 {sn[4:8].hex(' ')} | "
                      f"+32..35 {sn[20:24].hex(' ')}")
        else:
            p = l.split()
            cmd = int(p[2][4:], 16)
            print(f"{l}  {CMDS.get(cmd >> 4, '?')}")
    final = open(dsk, "rb").read()
    e, chain, data, size = read_file(final, b"RR      DAT")
    if e:
        print(f"RR.DAT: size {size}, clusters {chain}, entry +22..31 {e[22:32].hex(' ')}")
        for r in range(12):
            rec = data[128 * r:128 * r + 128]
            if rec:
                print(f"  record {r:2}: {rec[:1]!r} x {rec.count(rec[:1])}")
    shutil.rmtree(td, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
