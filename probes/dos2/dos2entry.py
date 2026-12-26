#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2entry.py -- where ASCII's MSXDOS2.SYS enters the kernel, and with which registers, on kernels 2.20, 2.30 and 2.31.

    DOS2DISK=... [DOS2SYS=...] python3 probes/dos2/dos2entry.py [220 230 231 | ours]
DOS2DISK: a system disk image; DOS2SYS: another image, or a folder, to take MSXDOS2.SYS and COMMAND2.COM from. Only a temporary copy is attached.

MSXDOS2.SYS runs at the top of page 3, below HIMEM. A breakpoint stands on each address of ENTRIES and on nothing else; the registers are noted when the
return address on the stack lies in MSXDOS2.SYS ("resident"), or in page 0 while the program segment is there ("start": its first part, or COMMAND2.COM).
A write to page 0's mapper port (FCh) by MSXDOS2.SYS itself is counted, since System 2.00, 2.4 says that it pages the kernel in.
CLEAN-ROOM (Joost, 2026-12-26: "Yes, measure it", the address and the registers of each entry): nothing is stepped or watched inside the kernel, no byte of
MSXDOS2.SYS or of the kernel is read. The one memory word read is the return address on the stack, to tell who called.
"""
import concurrent.futures
import hashlib
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.join(ROOT, "probes", "disk"), HERE]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
from disk_probe_bdos import fat12_add  # noqa: E402
from dos2calls import KERNELS  # noqa: E402

# $F36B and $F37A: found as the addresses MSXDOS2.SYS calls; $F1FA: seen only at a program's end and a disk error; the rest is published (the mapper jump table, $F37D, EXTBIO)
ENTRIES = [0xF1FA, 0xF36B, 0xF37A, 0xF37D, 0xFFCA] + [0xF200 + 3 * i for i in range(16)]
KERNELS = dict(KERNELS, ours=["-machine", "Philips_NMS_8250", "-cart", os.path.join(ROOT, "build", "dos2.rom"), "-romtype", "MSXDOS2"])
MASK = {"ours": 7, "220": 7, "230": 15, "231": 31}         # the mapper's number of segments - 1
BATCH = ["VER", "MD D1", "COPY T.TXT D1", "CD D1", "DIR", "REN T.TXT U.TXT", "TYPE U.TXT", "ATTRIB +R U.TXT", "ATTRIB -R U.TXT", "DEL U.TXT", "CD \\",
         "RD D1", "SET ZB=1", "PATH", "VOL", "VERIFY", "BUFFERS", "ASSIGN", "RAMDISK", "D2FNS", "VER"]
TCL = r"""
set throttle off
set ::order {}
proc w16 {a} { expr {[debug read memory $a] + 256 * [debug read memory [expr {$a + 1}]]} }
proc issys {a} { expr {$a >= 0xD600 && $a < [w16 0xFC4A]} }
proc caller {} { w16 [reg sp] }
proc regs {} { set r {}; foreach n {af bc de hl ix iy sp af2 bc2 de2 hl2} { append r [format " %%s=%%04X" [string toupper $n] [reg $n]] }
  foreach p {0xFC 0xFD 0xFE 0xFF} { append r [format " %%02X" [debug read "ioports" $p]] }
  append r [format " A8=%%02X ret=%%04X" [debug read ioports 0xA8] [caller]]; return $r }
proc note {kind a} { set k "$kind [format %%04X $a] C=[format %%02X [reg c]]"
  if {![info exists ::cnt($k)]} { set ::cnt($k) 0; set ::first($k) [regs]; lappend ::order $k }
  incr ::cnt($k) }
proc paged {} { if {[issys [reg pc]]} { incr ::paged } }
set ::paged 0
proc entry {a} {
  set c [caller]
  if {[issys $c]} { note resident $a
  } elseif {$c >= 0x100 && $c < 0x4000 && ([debug read ioports 0xFC] & %(mask)d) == 3} { note start $a } }
debug set_watchpoint write_io 0xFC {} paged
foreach a {%(entries)s} { debug set_bp $a {} "entry $a" }
after time 60 {diska eject}
after time 61 {__key "DIR\r"}
after time 66 {__key "A"}
after time 72 { set f [open {%(out)s} w]
  foreach k $::order { puts $f "$k x$::cnt($k)$::first($k)" }
  puts $f "PAGED page 0 by MSXDOS2.SYS itself: x$::paged"
  puts $f "SCREEN [string map {\n /} [get_screen]]"; close $f; exit }
"""


def geometry(b):
    bps, spc, res, nfat, root = struct.unpack_from("<HBHBH", b, 11)
    spf = struct.unpack_from("<H", b, 22)[0]
    fat = res * bps
    rootoff = fat + nfat * spf * bps
    return bps * spc, fat, nfat, spf * bps, rootoff, root, rootoff + root * 32


def taken(img, name):
    """a file of an image, as bytes for the temporary disk: hashed, never shown"""
    clus, fat, _, _, rootoff, root, data = geometry(img)
    want = "".join(x.ljust(n) for x, n in zip(name.split("."), (8, 3))).encode()
    for i in range(root):
        e = img[rootoff + 32 * i:rootoff + 32 * i + 32]
        if e[:11] == want:
            c, size, body = struct.unpack_from("<H", e, 26)[0], struct.unpack_from("<I", e, 28)[0], b""
            while 2 <= c < 0xFF8 and len(body) < size:
                body += img[data + (c - 2) * clus:data + (c - 1) * clus]
                w = struct.unpack_from("<H", img, fat + c * 3 // 2)[0]
                c = w >> 4 if c & 1 else w & 0xFFF
            return body[:size]
    raise SystemExit(f"{name} is not on the image")


def disk(com):
    base = open(os.environ["DOS2DISK"], "rb").read()
    sysfrom = os.environ.get("DOS2SYS") or os.environ["DOS2DISK"]
    src = None if os.path.isdir(sysfrom) else open(sysfrom, "rb").read()
    b = bytearray(base)
    _, fat, nfat, fatlen, rootoff, root, data = geometry(b)
    for f in range(nfat):
        b[fat + f * fatlen + 3:fat + (f + 1) * fatlen] = bytes(fatlen - 3)
    b[rootoff:data] = bytes(data - rootoff)
    said = []
    for n in ("MSXDOS2.SYS", "COMMAND2.COM"):
        body = taken(src, n) if src else open(os.path.join(sysfrom, n), "rb").read()
        said.append(f"{n} {hashlib.sha1(body).hexdigest()[:8]} {len(body)} bytes")
        fat12_add(b, *n.split("."), body)
    fat12_add(b, "D2FNS", "COM", com)
    fat12_add(b, "T", "TXT", b"hello\r\n")
    fat12_add(b, "AUTOEXEC", "BAT", "".join(x + "\r\n" for x in BATCH).encode())
    return bytes(b), said


def run(k, img, td):
    dsk, out, tcl = (os.path.join(td, f"{k}.{x}") for x in ("dsk", "out", "tcl"))
    open(dsk, "wb").write(img)
    open(tcl, "w").write(omsx_repl.key_proc() + TCL % {"out": out, "entries": " ".join(str(a) for a in ENTRIES), "mask": MASK[k]})
    p = subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), *KERNELS[k], "-diska", dsk, "-command", "set renderer none; set sound_driver null",
                                               "-script", tcl]), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=170)
    return open(out).read().splitlines() if os.path.exists(out) else ["NO OUTPUT " + p.stderr.decode(errors="replace")[-400:]]


def main():
    ks = sys.argv[1:] or [k for k in KERNELS if k != "ours"]
    td = tempfile.mkdtemp(prefix="dos2entry_")
    com = os.path.join(td, "c")
    p = subprocess.run([os.environ.get("PASMO", "pasmo"), os.path.join(HERE, "dos2fns.asm"), com], capture_output=True, text=True)
    if p.returncode:
        raise SystemExit("pasmo: " + p.stdout + p.stderr)
    img, said = disk(open(com, "rb").read())
    print("\n".join(said))
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        for k, lines in zip(ks, ex.map(lambda k: run(k, img, td), ks)):
            print(f"\n===== kernel {k[0]}.{k[1:]}")
            for x in lines:
                print(x, file=sys.stderr if x.startswith("SCREEN") else sys.stdout)


if __name__ == "__main__":
    main()
