#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box -- Microsoft's MSXDOS.SYS / COMMAND.COM run as they are, with programs of our own;
# only writes to the FDC's command register (with the track / sector registers and a cell of our own program read at
# that moment) are logged. No ROM or RAM code of a reference is read.
# command: python3 -u evidence/dirkeepdos_eject_probe.py > evidence/AE_dirkeepdos_eject.out
"""D-DIRKEEPDOS: under MSX-DOS, a FOPEN n interrupts after another, the disk ejected between them.

As evidence/dirkeepdos_probe.py: a program of our own (assembled here with pasmo) FOPENs COMMAND.COM (in the root's
first sector), waits n interrupts (JIFFY), FOPENs it again, returns; MARK ($BF00) is 1 / 2 around the two calls.
En: n interrupts between the two FOPENs; when MARK goes from 1 to 0 the disk is ejected (openMSX `diska eject`),
and put back before the next program is typed. EK45: as E45 with KEEP.TXT, in the root's third sector (the
walk starts at the first, which is not the sector held); its screen's last rows printed. A after the second FOPEN is stored at $BF01 and logged. Logged: every write to the FDC's command
register (with the track / sector registers). No ROM byte is read.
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
        ld (0BF01h),a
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
WAITS = (20, 30, 40, 50)
PROGS = [(f"E{w}", 0x0F, "COMMAND COM", "COMMAND COM") for w in WAITS] + [("EK45", 0x0F, "KEEP    TXT", "KEEP    TXT")]
MACHINES = (("CF-3300", "National_CF-3300", 0x7FB8), ("VG-8020+HBD-F1", "Philips_VG_8020_HBDF1", 0x7FF8),
            ("zerobas", os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK"), 0x7FB8))


def assemble(fn, name, name1, rd, wait=5):
    d = probe_tmp.tmp(f"dk_{fn:02X}_{name1[:4].strip()}_{int(rd)}_{wait}")
    os.makedirs(d, exist_ok=True)
    src, out, sym = (os.path.join(d, x) for x in ("p.asm", "p.bin", "p.sym"))
    open(src, "w").write(SRC.format(fn=f"0{fn:02X}h", name=name, name1=name1, rdblk=RDBLK if rd else "", wait=wait))
    subprocess.run(["pasmo", "--bin", src, out, sym], check=True, capture_output=True)
    return open(out, "rb").read(), 0xBF00


BINS = {tag: assemble(fn, name, n1, tag == "DKR1", int(tag.lstrip("EKW")) if tag[0] in "WE" else 5) for tag, fn, name, n1 in PROGS}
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
        f"debug set_watchpoint write_mem 0x{base:04X} {{}} {{ __fdc }}",
        "proc __ra {} { puts $::__cf [format {%s A %02X} [lindex $::cur 0] $::wp_last_value]; flush $::__cf }",
        "debug set_watchpoint write_mem 0xBF01 {} { __ra }",
        "set ::__was 0",
        "proc __mk {} { if {[string index [lindex $::cur 0] 0] eq {E} && $::__was == 1 && $::wp_last_value == 0} { diska eject }; "
        "set ::__was $::wp_last_value }",
        f"debug set_watchpoint write_mem 0x{MARK:04X} {{}} {{ __mk }}", ""])
    b = b.replace(DS.TYPE_LINE, '  if {[string index $tag 0] eq "E"} { diska {%s} }\n' % CUR["dsk"] + DS.TYPE_LINE)
    return b.replace("\nnext\n", "\n" + wp + "next\n")


DS.tcl = tcl


def main():
    if not os.path.isfile(DS.DOS):
        print("INSTRUMENT FAULT: no MSX-DOS 1 system disk")
        return 2
    for side, m, base in MACHINES:
        CUR["dsk"] = probe_tmp.tmp(f"dossession_{m}.dsk")
        CUR["base"], CUR["log"] = base, probe_tmp.tmp(f"dirkeepdos_{m}.log")
        if os.path.exists(CUR["log"]):
            os.unlink(CUR["log"])
        lines, _ = DS.run(m)
        last = lines[-1] if lines else ""
        rows = [x.split() for x in open(CUR["log"]).read().splitlines()] if os.path.exists(CUR["log"]) else []
        print(f"== {side} ({len(lines)} steps snapped)")
        for ln in lines:
            tag, w, csr, h = ln.split(" ", 3)
            if tag == "EK45":
                w = int(w[2:])
                bb = bytes.fromhex(h.strip())
                rs = [bb[i:i + w].decode("latin1").rstrip() for i in range(0, len(bb), w)]
                print("   EK45 screen: " + " | ".join(r for r in rs if r.strip())[-160:])
        for t, _, _, _ in PROGS:
            print(f"   {t} call 1: " + (" ".join(f"{x[2]}:{x[3]}" for x in rows if x[0] == t and x[1] == "1") or "none"))
            print(f"   {t} call 2 FDC: " + (" ".join(f"{x[2]}:{x[3]}" for x in rows if x[0] == t and x[1] == "2") or "none"))
            print(f"   {t} call 2 A: " + " ".join(x[2] for x in rows if x[0] == t and x[1] == "A"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
