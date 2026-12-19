#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box -- Microsoft's MSXDOS.SYS / COMMAND.COM run as they are, with programs of our own;
# only writes to the FDC's command register (with the track / sector registers and a cell of our own program read at
# that moment) are logged. No ROM or RAM code of a reference is read.
# command: python3 -u evidence/dirkeepdos_probe.py > evidence/AE_dirkeepdos.out
"""D-DIRKEEPDOS: under MSX-DOS, which BDOS calls read the root directory again 5 interrupts after a FOPEN?

Programs of our own (assembled here with pasmo from SRC below), each: FOPEN of a file, wait 5 interrupts
(JIFFY), then one call -- DKO FOPEN KEEP.TXT, DKS SFIRST KEEP.TXT, DKM FMAKE NEW1.TXT, DKD FDEL DEL1.TXT (each after a
FOPEN of KEEP.TXT, which is in the root's third sector here), DKO1 / DKS1 FOPEN / SFIRST of COMMAND.COM after a FOPEN
of it (in the root's first sector), DKR1 as DKO1 with an RDBLK of 1 byte of COMMAND.COM (record size 1) after the
first FOPEN, marked 3 (a data read between the two lookups, as COMMAND.COM's load of a program); then Wn: DKO1 with
n interrupts between the two FOPENs (n in WAITS) -- and return. The program writes 1 into the MARK byte ($BF00, TPA RAM) around the first call and 2 around the second; every FDC
command is logged with that byte. The DOS session harness (disk_probe_dossession: the reference MSX-DOS 1 disk,
keys typed at A>) runs them in a row. Printed per machine and program: the FDC commands of call 1 and call 2 as
command:track/sector (82 / 80 a side-0 read, 8A a side-1 read; logical 1-3 the FAT = 0/2-0/4, logical 7-9 the root =
0/8, 0/9, side 1 0/1).
"""
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
sys.argv = sys.argv[:1]
import disk_probe_dossession as DS  # noqa: E402
import probe_tmp  # noqa: E402

SRC = """JIFFY equ 0FC9Eh
MARK equ 0BF00h
        org 0100h
        ld a,1
        ld (MARK),a
        ld de,FCB1
        ld c,0Fh
        call 5
{rdblk}        xor a
        ld (MARK),a
        ld a,(JIFFY)
        add a,{wait}
        ld b,a
wt:     ld a,(JIFFY)
        cp b
        jr nz,wt
        ld a,2
        ld (MARK),a
        ld de,FCB2
        ld c,{fn}
        call 5
        xor a
        ld (MARK),a
        ret
FCB1:   db 0,"{name1}"
        ds 25,0
FCB2:   db 0,"{name}"
        ds 25,0
"""
RDBLK = """        ld a,3
        ld (MARK),a
        ld hl,1
        ld (FCB1+14),hl
        ld de,FCB1
        ld c,27h
        call 5
"""
PROGS = [("DKO", 0x0F, "KEEP    TXT", "KEEP    TXT"), ("DKS", 0x11, "KEEP    TXT", "KEEP    TXT"),
         ("DKM", 0x16, "NEW1    TXT", "KEEP    TXT"), ("DKD", 0x13, "DEL1    TXT", "KEEP    TXT"),
         ("DKO1", 0x0F, "COMMAND COM", "COMMAND COM"), ("DKS1", 0x11, "COMMAND COM", "COMMAND COM"), ("DKR1", 0x0F, "COMMAND COM", "COMMAND COM")]
WAITS = (10, 15, 20, 30, 45, 59, 62)
PROGS += [(f"W{w}", 0x0F, "COMMAND COM", "COMMAND COM") for w in WAITS]
MACHINES = (("CF-3300", "National_CF-3300", 0x7FB8), ("VG-8020+HBD-F1", "Philips_VG_8020_HBDF1", 0x7FF8),
            ("zerobas", os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK"), 0x7FB8))


def assemble(fn, name, name1, rd, wait=5):
    d = probe_tmp.tmp(f"dk_{fn:02X}_{name1[:4].strip()}_{int(rd)}_{wait}")
    os.makedirs(d, exist_ok=True)
    src, out, sym = (os.path.join(d, x) for x in ("p.asm", "p.bin", "p.sym"))
    open(src, "w").write(SRC.format(fn=f"0{fn:02X}h", name=name, name1=name1, rdblk=RDBLK if rd else "", wait=wait))
    subprocess.run(["pasmo", "--bin", src, out, sym], check=True, capture_output=True)
    return open(out, "rb").read(), 0xBF00


BINS = {tag: assemble(fn, name, n1, tag == "DKR1", int(tag[1:]) if tag[0] == "W" else 5) for tag, fn, name, n1 in PROGS}
MARK = {m for _, m in BINS.values()}
assert len(MARK) == 1
MARK = MARK.pop()
DS.SESSION = [("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4)] + [(t, t, 6) for t, _, _, _ in PROGS]
_add = DS.fat12_add


def fat12_add(img, name, ext, data):
    _add(img, name, ext, data)
    if name == "P1TEST":
        _add(img, "KEEP", "TXT", b"KEEP\r\n\x1a")
        _add(img, "DEL1", "TXT", b"DEL\r\n\x1a")
        for t, (b, _) in BINS.items():
            _add(img, t, "COM", b)


DS.fat12_add = fat12_add
CUR = {}
orig = DS.tcl


def tcl(out):
    b = orig(out)
    base = CUR["base"]
    wp = "\n".join([
        f"set ::__cf [open {{{CUR['log']}}} w]",
        "proc __fdc {} { if {![info exists ::cur]} return; set t [lindex $::cur 0]; "
        f"puts $::__cf [format {{%s %d %02X %d/%d}} $t [debug read memory 0x{MARK:04X}] $::wp_last_value "
        f"[debug read memory 0x{base + 1:04X}] [debug read memory 0x{base + 2:04X}]]; flush $::__cf }}",
        f"debug set_watchpoint write_mem 0x{base:04X} {{}} {{ __fdc }}", ""])
    return b.replace("\nnext\n", "\n" + wp + "next\n")


DS.tcl = tcl


def main():
    if not os.path.isfile(DS.DOS):
        print("INSTRUMENT FAULT: no MSX-DOS 1 system disk")
        return 2
    for side, m, base in MACHINES:
        CUR["base"], CUR["log"] = base, probe_tmp.tmp(f"dirkeepdos_{m}.log")
        if os.path.exists(CUR["log"]):
            os.unlink(CUR["log"])
        lines, _ = DS.run(m)
        rows = [x.split() for x in open(CUR["log"]).read().splitlines()] if os.path.exists(CUR["log"]) else []
        print(f"== {side} ({len(lines)} steps snapped)")
        for t, _, _, _ in PROGS:
            for k in ("1", "3", "2"):
                seq = [f"{x[2]}:{x[3]}" for x in rows if x[0] == t and x[1] == k]
                if k == "3" and t != "DKR1":
                    continue
                print(f"   {t} call {k}: " + (" ".join(seq) or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
