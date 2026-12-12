#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-STKEDRV (2026-12-02): is the disk ready when a CARTRIDGE's H.STKE handler runs?

The cartridge is the XDSKIO1 spec rung (probes/bios/spec/xdskio1.asm): its INIT points H.STKE ($FEDA) at its own
body, which CALSLTs DSKIO ($4010) in the slot DRVINF names ($FB22) -- or skips the call when $FB22 is 0 -- and sets
DONE ($A000) = $A5. Read at 5, 15 and 30 s (work-area cells and VRAM only):
    DRVINF   $FB21-$FB22 (drive count, disk-ROM slot)
    HSTKE    $FEDA-$FEDE (the rung's CALLF until its body runs, then $C9 in the first byte)
    CAP      $A000-$A003 (DONE, the first record's A, F, B: F = $42 / B = 0 is a DSKIO that ran; F = 0, B = 1 is the
             registers as entered -- the call skipped)
Hosts:
    nb-ours    CBIOS2_CUR_MSX1_EU_NOBASIC_DISK (the C-BIOS port's host, this tree's disk ROM in 3-1)
    nb-stock   the same machine with the CF-3300's OWN disk ROM in 3-1 instead (a temporary machine file, removed
               after; the ROM by the sha1 openMSX's National_CF-3300.xml names -- configuration, no ROM byte read)
    cf-ours    National_CF-3300_ZEROBASDISK (the CF-3300's BIOS + MS-BASIC, our disk ROM)
    cf-stock   National_CF-3300
Drive A: a fresh copy of disk/empty720.dsk; a CR typed at 20 s (a date prompt).
    python3 -u scratchpad/stkedrv_probe.py [HOST ...]
"""
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_preflight  # noqa: E402

MDIR = os.path.expanduser("~/.openMSX/share/machines")
NB = "CBIOS2_CUR_MSX1_EU_NOBASIC_DISK"
TMP = "ZBTMP_STKEDRV_NB_STOCKDISK"
HOSTS = {"nb-ours": NB, "nb-stock": TMP, "cf-ours": "National_CF-3300_ZEROBASDISK", "cf-stock": "National_CF-3300"}
OURS_ROM = "<filename>" + os.path.join(REPO, "build", "disk.rom") + "</filename>"
STOCK_ROM = "<filename>cf-3300_disk.rom</filename><sha1>f1525de4e0b60a6687156c2a96f8a8b2044b6c56</sha1>"

RD = ('proc rd {{tag}} {{ set f [open {{{out}}} a]; binary scan [debug read_block memory 0xFB21 2] H* d; '
      'binary scan [debug read_block memory 0xFEDA 5] H* h; binary scan [debug read_block memory 0xA000 4] H* c; '
      'if {{[debug read memory 0xFCAF] == 0}} {{set b [expr {{[debug read memory 0xF3B3] + 256*[debug read memory 0xF3B4]}}]; set w 40}} '
      'else {{set b [expr {{[debug read memory 0xF3BD] + 256*[debug read memory 0xF3BE]}}]; set w 32}}; '
      'binary scan [debug read_block VRAM $b [expr {{$w*24}}]] H* v; puts $f "$tag $d $h $c $w $v"; close $f }}')


def main():
    hosts = sys.argv[1:] or list(HOSTS)
    td = tempfile.mkdtemp(prefix="stkedrv_")
    rom = os.path.join(td, "r.rom")
    subprocess.run(["pasmo", "--bin", os.path.join(REPO, "probes", "bios", "spec", "xdskio1.asm"), rom],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    b = open(rom, "rb").read()
    open(rom, "wb").write(b + b"\xff" * (0x4000 - len(b)))
    tmpm = os.path.join(MDIR, TMP + ".xml")
    if "nb-stock" in hosts:
        if os.path.exists(tmpm):
            sys.exit(f"stkedrv_probe: {tmpm} exists -- not ours, refusing to overwrite")
        s = open(os.path.join(MDIR, NB + ".xml")).read()
        if s.count(OURS_ROM) != 1:
            sys.exit(f"stkedrv_probe: {NB}.xml has no single {OURS_ROM}")
        open(tmpm, "w").write(s.replace(OURS_ROM, STOCK_ROM))
    try:
        for h in hosts:
            dsk = os.path.join(td, h + ".dsk")
            shutil.copyfile(os.path.join(REPO, "disk", "empty720.dsk"), dsk)
            out = os.path.join(td, h + ".txt")
            sf = os.path.join(td, h + ".tcl")
            open(sf, "w").write("\n".join([
                "set throttle off", RD.format(out=out), "after time 5 {rd t5}", "after time 15 {rd t15}",
                'after time 20 {type "\\r"}', "after time 30 {rd t30; exit}"]) + "\n")
            subprocess.run(omsx_preflight.guarded([shutil.which("openmsx") or "openmsx", "-machine", HOSTS[h],
                                                   "-cart", rom, "-diska", dsk, "-command",
                                                   "set renderer none; set sound_driver null", "-script", sf]),
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
            print(f"== {h} ({HOSTS[h]})")
            if not os.path.exists(out):
                print("   NO READING")
                continue
            for ln in open(out).read().splitlines():
                tag, d, hk, c, w, v = ln.split()
                w = int(w)
                t = "".join(chr(x) if 32 <= x < 127 else " " for x in bytes.fromhex(v))
                rows = [r.strip() for r in (t[i:i + w] for i in range(0, len(t), w)) if r.strip()]
                cap = bytes.fromhex(c)
                state = ("RAN" if cap[0] == 0xA5 and cap[3] == 0 else "SKIPPED" if cap[0] == 0xA5 else "not yet")
                print(f"   {tag:4s} DRVINF={d} HSTKE={hk} CAP={c} (body {state})  screen: {' / '.join(rows[-2:])[-80:]}")
    finally:
        if os.path.exists(tmpm):
            os.remove(tmpm)


if __name__ == "__main__":
    main()
