#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2calls.py -- the MSX-DOS 2 function calls at $F37D, from Disk BASIC 2, on the reference kernels: the acceptance bar of our kernel.

    python3 probes/dos2/dos2calls.py                 run 2.20, 2.30 and 2.31 and compare with the recorded answers
    python3 probes/dos2/dos2calls.py --record        write evidence/dos2k_calls_<kernel>.out
    python3 probes/dos2/dos2calls.py --machine NAME [--ext EXT] [--against 220]     another machine against a recorded kernel

    python3 probes/dos2/dos2calls.py --devices [--record]          the rows that need no drive, on zerobas_MSX2_EU: 2.20 (recorded) or our kernel
    python3 probes/dos2/dos2calls.py --console [--record]          the same for the character functions with typed keys, and every error text
    ... --rom build/dos2.rom [--machine NAME]        with our ROM as the cartridge in place of ASCII's

--devices puts the program into RAM itself, since that machine has no drive, and logs the printer. Otherwise:
The machine starts without a disk (with one in the drive a turbo R starts Disk BASIC 1.0); then our disk goes in and dos2calls.asm is
loaded from it. Each row is one call: before the bar what the Function Specification promises, behind it every
other register. A machine given with --machine is compared on the first part only. CLEAN-ROOM: calls of published entries, the registers and buffers they return, all read from our
own program's cells in page 3 while it stands still in its own code. A FIB's bytes 26-63 are "internal" by the specification and are
not read.
"""
import argparse
import concurrent.futures
import difflib
import os
import re
import struct
import subprocess
import sys
import tempfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.join(ROOT, "probes", "disk"), os.path.join(ROOT, "evidence")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import dskierr_probe  # noqa: E402
import probe_tmp  # noqa: E402,F401
from disk_probe_bdos import fat12_add  # noqa: E402

KERNELS = {"220": ["-machine", "Philips_NMS_8250", "-ext", "msxdos2"], "230": ["-machine", "Panasonic_FS-A1ST"],
           "231": ["-machine", "Panasonic_FS-A1GT"]}
BUF, F1, F2 = "buf", "fib1", "fib2"
TEXT = b"The quick brown fox!"
# what the Function Specification gives back beside A; a call that fails promises A alone, except for the byte counts of 48h and 49h on a handle that exists
RESULT = {0x01: "L", 0x03: "L", 0x06: "L", 0x07: "L", 0x08: "L", 0x0B: "L", 0x0C: "L H B", 0x18: "HL", 0x19: "L", 0x1B: "BC DE HL IX IY", 0x2A: "HL D E", 0x31: "DE", 0x43: "B", 0x44: "B", 0x47: "B", 0x48: "HL", 0x49: "HL",
          0x4A: "DE HL", 0x4B: "DE", 0x4C: "B", 0x50: "L", 0x51: "DE HL", 0x55: "L", 0x56: "DE HL", 0x57: "DE", 0x58: "B", 0x5B: "DE HL B C",
          0x5C: "DE HL B", 0x5D: "D E", 0x5E: "HL", 0x60: "B", 0x65: "B", 0x66: "B", 0x68: "B", 0x69: "B", 0x6A: "D", 0x6B: "DE", 0x6D: "HL",
          0x6E: "B", 0x6F: "BC DE", 0x70: "B"}
NO_ERROR_IN_A = (0x01, 0x03, 0x06, 0x07, 0x08, 0x0B, 0x0C, 0x18, 0x19, 0x1B, 0x2A, 0x57, 0x58)
NO_A = (0x02, 0x04, 0x05, 0x09, 0x0A, 0x18, 0x1A, 0x2E, 0x57, 0x58)       # A is not among the results
ASCIIZ = (0x59, 0x5E, 0x66, 0x6B, 0x6D)     # the buffer holds a string: what lies behind its zero is not part of the answer


def messages(err):
    """The end of what openMSX wrote, without its progress in looking for ROM files, which it prints or not."""
    return " ".join(x for x in err.decode(errors="replace").splitlines() if x.strip() and not x.startswith(("progress: ", "Indexing filepool")))[-300:]


def S(s):
    return ("str", s.encode("latin-1") + b"\0")


def rows():
    """(label, function, registers and options). Options: b= a saved handle, save= where to keep the new one, keep= leave the buffer,
    show= the buffers to print, quiet= leave the row out, eject= take the disk out before this row"""
    R = []

    def r(label, fn, **k):
        R.append((label, fn, k))
    # version and errors
    r("DOSVER", 0x6F); r("CPMVER", 0x0C)
    r("a function that does not exist", 0x3F); r("ERROR after it", 0x65)
    r("DEFAB, for $0005 only", 0x63, DE=0); r("DEFER, for $0005 only", 0x64, DE=0)
    for c in (0xFC, 0xD7, 0xDC, 0xC7, 0x9D, 0xDD, 0xF1, 0x2D, 0x01):
        r(f"EXPLAIN {c:02X}", 0x66, B=c, DE=BUF, show=BUF)
    # state
    r("SDATE 1990-01-02", 0x2B, HL=1990, DE=0x0102); r("GDATE", 0x2A)
    r("SDATE 1990-02-29", 0x2B, HL=1990, DE=0x021D); r("SDATE 2080-01-01", 0x2B, HL=2080, DE=0x0101)
    r("STIME 03:04:00", 0x2D, HL=0x0304, DE=0); r("STIME 24:00:00", 0x2D, HL=0x1800, DE=0)
    r("CURDRV", 0x19); r("LOGIN", 0x18); r("GETDTA", 0x57); r("GETVFY", 0x58)
    r("VERIFY on", 0x2E, DE=1); r("GETVFY", 0x58); r("VERIFY off", 0x2E, DE=0)
    r("BUFFER: how many", 0x69); r("ASSIGN: what is A:", 0x6A, B=1, DE=0xFF00); r("DSKCHK", 0x6E); r("REDIR", 0x70)
    r("RAMD: size", 0x68, B=0xFF); r("SETDTA", 0x1A, DE=BUF); r("GETDTA", 0x57)
    r("DPARM of A:", 0x31, HL=1, DE=BUF, show=BUF); r("ALLOC of A:", 0x1B, DE=1)
    # names
    for p in ("A:\\XYZ\\P.Q /F", "", "B:", "..\\X", "..", ".", "FOO*.B?", "\\", "\\DIR\\", "AB.CDE.F", "lower.txt", "NINELETTERS.LONG", "Z:X", "A:\\\\X", "a b"):
        r(f"PARSE {p!r}", 0x5B, DE=S(p))
        r(f"PFILE {p!r}", 0x5C, DE=S(p), HL=BUF, show=BUF)
    r("PARSE 'My Disk' as a volume name", 0x5B, B=0x10, DE=S("A:My Disk"))
    for b in (1, 2, 4, 8, 0x20, 0x40, 0x80):
        r(f"PARSE 'My Disk' with B={b:02X}", 0x5B, B=b, DE=S("A:My Disk"))
    for f, ch in ((0, "a"), (1, "a"), (0, " "), (8, " "), (0, ":"), (0, "*"), (0, "\x81")):
        r(f"CHKCHR {ord(ch):02X} flags {f}", 0x5D, DE=f * 256 + ord(ch))
    # environment
    r("FENV 1", 0x6D, DE=1, HL=BUF, B=64, show=BUF)
    r("SENV FOO=bar", 0x6C, HL=S("foo"), DE=S("bar Baz")); r("GENV FOO", 0x6B, HL=S("FOO"), DE=BUF, B=64, show=BUF)
    r("GENV fOo", 0x6B, HL=S("fOo"), DE=BUF, B=64, show=BUF); r("GENV FOO, 3 bytes", 0x6B, HL=S("FOO"), DE=BUF, B=3, show=BUF)
    r("GENV FOO, 8 bytes", 0x6B, HL=S("FOO"), DE=BUF, B=8, show=BUF)
    r("GENV NONE", 0x6B, HL=S("NONE"), DE=BUF, B=64, show=BUF); r("GENV with no name", 0x6B, HL=S(""), DE=BUF, B=64, show=BUF)
    r("SENV TWO=2", 0x6C, HL=S("TWO"), DE=S("2")); r("FENV 1", 0x6D, DE=1, HL=BUF, B=64, show=BUF); r("FENV 2", 0x6D, DE=2, HL=BUF, B=64, show=BUF)
    r("FENV 3", 0x6D, DE=3, HL=BUF, B=64, show=BUF); r("FENV 0", 0x6D, DE=0, HL=BUF, B=64, show=BUF); r("FENV 1, 2 bytes", 0x6D, DE=1, HL=BUF, B=2, show=BUF)
    r("SENV 'A B'", 0x6C, HL=S("A B"), DE=S("x")); r("SENV FOO=", 0x6C, HL=S("FOO"), DE=S("")); r("GENV FOO", 0x6B, HL=S("FOO"), DE=BUF, B=64, show=BUF)
    r("SENV TWO=", 0x6C, HL=S("TWO"), DE=S(""))
    # handles
    r("OPEN a missing file", 0x43, DE=S("NOPE.TXT")); r("OPEN of a bad path", 0x43, DE=S("A:\\\\X")); r("OPEN on drive G:", 0x43, DE=S("G:X"))
    r("CREATE ONE.TXT", 0x44, DE=S("one.txt"), save=1); r("WRITE 20", 0x49, b=1, DE=("str", TEXT), HL=20)
    r("SEEK to 4", 0x4A, b=1, A=0, DE=0, HL=4); r("READ 5", 0x48, b=1, DE=BUF, HL=5, show=BUF); r("READ 100", 0x48, b=1, DE=BUF, HL=100, show=BUF)
    r("READ at the end", 0x48, b=1, DE=BUF, HL=1, show=BUF); r("IOCTL status at the end", 0x4B, b=1, A=0)
    r("READ 0 at the end", 0x48, b=1, DE=BUF, HL=0, show=BUF)
    r("SEEK, where am I", 0x4A, b=1, A=1, DE=0, HL=0); r("SEEK 3 back", 0x4A, b=1, A=1, DE=0xFFFF, HL=0xFFFD); r("SEEK, the size", 0x4A, b=1, A=2, DE=0, HL=0)
    r("SEEK before the start", 0x4A, b=1, A=0, DE=0xFFFF, HL=0xFFFF); r("SEEK, method 3", 0x4A, b=1, A=3, DE=0, HL=0)
    r("SEEK to 0", 0x4A, b=1, A=0, DE=0, HL=0)
    r("IOCTL status", 0x4B, b=1, A=0); r("IOCTL binary mode, a file", 0x4B, b=1, A=1, DE=0); r("IOCTL input ready", 0x4B, b=1, A=2)
    r("IOCTL output ready", 0x4B, b=1, A=3); r("IOCTL screen size, a file", 0x4B, b=1, A=4); r("IOCTL 9", 0x4B, b=1, A=9)
    r("OPEN it again", 0x43, DE=S("ONE.TXT"), A=1, save=2); r("WRITE without the right", 0x49, b=2, DE=("str", TEXT), HL=1)
    r("CLOSE", 0x45, b=2); r("CLOSE again", 0x45, b=2)
    r("OPEN not for reading", 0x43, DE=S("ONE.TXT"), A=2, save=2); r("READ without the right", 0x48, b=2, DE=BUF, HL=1, show=BUF); r("CLOSE", 0x45, b=2)
    r("HTEST the same file", 0x4C, b=1, DE=S("A:\\ONE.TXT")); r("HTEST another file", 0x4C, b=1, DE=S("DOS2CALL.BIN")); r("HTEST a missing file", 0x4C, b=1, DE=S("NOPE"))
    r("DELETE an open file", 0x4D, DE=S("ONE.TXT")); r("DUP", 0x47, b=1, save=2); r("CLOSE the first", 0x45, b=1)
    r("READ 3 from the copy", 0x48, b=2, DE=BUF, HL=3, show=BUF); r("ENSURE", 0x46, b=2)
    r("SEEK to 600", 0x4A, b=2, A=0, DE=0, HL=600); r("WRITE 1 past the end", 0x49, b=2, DE=("str", TEXT), HL=1); r("SEEK, the size", 0x4A, b=2, A=2, DE=0, HL=0)
    r("CLOSE the copy", 0x45, b=2); r("READ a closed handle", 0x48, b=2, DE=BUF, HL=1); r("READ handle 64", 0x48, B=64, DE=BUF, HL=1)
    r("CREATE new, exists", 0x44, DE=S("ONE.TXT"), B=0x80); r("CREATE a volume name", 0x44, DE=S("VOL"), B=0x08); r("OPEN with mode bit 3", 0x43, DE=S("ONE.TXT"), A=8, save=3)
    for h in range(5):
        r(f"IOCTL status of handle {h}", 0x4B, B=h, A=0)
    r("IOCTL screen size", 0x4B, B=1, A=4)
    r("OPEN NUL", 0x43, DE=S("NUL"), save=2); r("IOCTL status of NUL", 0x4B, b=2, A=0); r("WRITE NUL", 0x49, b=2, DE=("str", TEXT), HL=9); r("READ NUL", 0x48, b=2, DE=BUF, HL=9, show=BUF)
    r("HTEST a device", 0x4C, b=2, DE=S("NUL")); r("CLOSE NUL", 0x45, b=2)
    # directories
    r("GETCD", 0x59, DE=BUF, show=BUF); r("CREATE directory SUB", 0x44, DE=S("SUB"), B=0x10); r("CREATE it again", 0x44, DE=S("SUB"), B=0x10); r("CREATE file SUB", 0x44, DE=S("SUB"))
    r("CREATE directory ONE.TXT", 0x44, DE=S("ONE.TXT"), B=0x10); r("OPEN a directory", 0x43, DE=S("SUB"))
    r("CHDIR SUB", 0x5A, DE=S("SUB")); r("GETCD", 0x59, DE=BUF, show=BUF); r("GETCD of drive G:", 0x59, B=7, DE=BUF, show=BUF)
    r("CREATE IN.TXT", 0x44, DE=S("IN.TXT"), save=2); r("CLOSE", 0x45, b=2); r("DELETE '.'", 0x4D, DE=S(".")); r("CHDIR ..", 0x5A, DE=S("..")); r("GETCD", 0x59, DE=BUF, show=BUF)
    r("CHDIR to nowhere", 0x5A, DE=S("NOPE")); r("CHDIR to a file", 0x5A, DE=S("ONE.TXT")); r("CHDIR .. from the root", 0x5A, DE=S("..")); r("OPEN through nowhere", 0x43, DE=S("NOPE\\X"))
    r("FFIRST *.*, files", 0x40, DE=S("*.*"), IX=F1, show=F1); r("WPATH", 0x5E, DE=BUF, show=BUF); r("FNEXT", 0x41, IX=F1, show=F1); r("FNEXT", 0x41, IX=F1, show=F1); r("FNEXT past the last", 0x41, IX=F1, show=F1)
    r("FFIRST, no name", 0x40, DE=S(""), IX=F1, show=F1); r("FFIRST a missing name", 0x40, DE=S("Q*"), IX=F1); r("FFIRST the volume name", 0x40, DE=S(""), B=8, IX=F1)
    r("FFIRST SUB as a file", 0x40, DE=S("SUB"), IX=F1); r("FFIRST SUB", 0x40, DE=S("SUB"), B=0x10, IX=F1, show=F1)
    r("FFIRST inside that FIB", 0x40, DE=F1, HL=S(""), B=0x10, IX=F2, show=F2); r("WPATH", 0x5E, DE=BUF, show=BUF)
    r("FNEXT", 0x41, IX=F2, show=F2); r("FNEXT", 0x41, IX=F2, show=F2); r("WPATH", 0x5E, DE=BUF, show=BUF); r("FNEXT", 0x41, IX=F2)
    r("FNEW TWO.TXT", 0x42, DE=S("TWO.TXT"), IX=F1, show=F1); r("RENAME to THREE.TXT", 0x4E, DE=S("TWO.TXT"), HL=S("THREE.TXT")); r("RENAME onto ONE.TXT", 0x4E, DE=S("THREE.TXT"), HL=S("ONE.TXT"))
    r("RENAME with a wildcard", 0x4E, DE=S("THREE.TXT"), HL=S("*.DOC")); r("MOVE into SUB", 0x4F, DE=S("THREE.DOC"), HL=S("\\SUB")); r("MOVE SUB into itself", 0x4F, DE=S("SUB"), HL=S("\\SUB"))
    r("MOVE to nowhere", 0x4F, DE=S("SUB\\THREE.DOC"), HL=S("\\NOPE")); r("DELETE SUB, not empty", 0x4D, DE=S("SUB"))
    r("ATTR", 0x50, DE=S("SUB\\THREE.DOC"), A=0); r("ATTR := read only", 0x50, DE=S("SUB\\THREE.DOC"), A=1, HL=1); r("DELETE a read-only file", 0x4D, DE=S("SUB\\THREE.DOC")); r("OPEN a read-only file", 0x43, DE=S("SUB\\THREE.DOC"), save=2)
    r("WRITE a read-only file", 0x49, b=2, DE=("str", TEXT), HL=1); r("CLOSE", 0x45, b=2)
    r("ATTR := directory", 0x50, DE=S("SUB\\THREE.DOC"), A=1, HL=0x10); r("ATTR := 0", 0x50, DE=S("SUB\\THREE.DOC"), A=1, HL=0)
    r("FTIME := 1", 0x51, DE=S("SUB\\THREE.DOC"), A=1, IX=0x1234, HL=0x1422); r("FTIME", 0x51, DE=S("SUB\\THREE.DOC"), A=0)
    r("DELETE", 0x4D, DE=S("SUB\\THREE.DOC")); r("DELETE", 0x4D, DE=S("SUB\\IN.TXT")); r("DELETE SUB", 0x4D, DE=S("SUB")); r("DELETE a missing file", 0x4D, DE=S("NOPE")); r("DELETE with a wildcard", 0x4D, DE=S("*.*")); r("DELETE NUL", 0x4D, DE=S("NUL"))
    # a handle's own file
    r("CREATE H.TXT", 0x44, DE=S("H.TXT"), save=1); r("HRENAME to I.TXT", 0x53, b=1, HL=S("I.TXT")); r("HATTR", 0x55, b=1, A=0); r("HFTIME := ", 0x56, b=1, A=1, IX=0x1234, HL=0x1422)
    r("HFTIME", 0x56, b=1, A=0); r("DUP", 0x47, b=1, save=2); r("HDELETE", 0x52, b=1); r("READ the copy", 0x48, b=2, DE=BUF, HL=1); r("CLOSE the copy", 0x45, b=2); r("CLOSE the first", 0x45, b=1)
    # processes, ends, a disk error
    r("FLUSH", 0x5F, B=0xFF); r("FORK", 0x60, save=4); r("JOIN", 0x61, b=4); r("JOIN 99", 0x61, B=99)
    r("TERM 45h", 0x62, B=0x45); r("TERM0", 0x00)
    r("FLUSH and forget, the drive empty", 0x5F, B=0xFF, DE=0xFF00, eject=True); r("FFIRST with the drive empty", 0x40, DE=S("*.*"), IX=F1); r("ERROR after it", 0x65)
    return R


def device_rows():
    """The first kernel's bar: version, errors, and the handle calls on CON, NUL, PRN and AUX."""
    R = []

    def r(label, fn, **k):
        R.append((label, fn, k))
    r("DOSVER", 0x6F); r("CPMVER", 0x0C); r("a function that does not exist", 0x3F); r("ERROR after it", 0x65); r("ERROR again", 0x65)
    r("function 71", 0x71); r("function FE", 0xFE); r("DEFAB, for $0005 only", 0x63); r("DEFER, for $0005 only", 0x64)
    for h in range(6):
        r(f"IOCTL status of handle {h}", 0x4B, B=h, A=0)
    r("IOCTL screen size", 0x4B, B=1, A=4); r("IOCTL screen size of PRN", 0x4B, B=4, A=4); r("IOCTL output ready, CON", 0x4B, B=1, A=3); r("IOCTL output ready, PRN", 0x4B, B=4, A=3)
    r("IOCTL input ready, CON", 0x4B, B=0, A=2); r("IOCTL input ready, PRN", 0x4B, B=4, A=2); r("IOCTL 5", 0x4B, B=1, A=5)
    r("IOCTL binary mode, CON", 0x4B, B=1, A=1, DE=0); r("IOCTL status after it", 0x4B, B=1, A=0); r("IOCTL status of handle 0", 0x4B, B=0, A=0)
    r("WRITE CON, binary", 0x49, B=1, DE=("str", b"bin\r\n"), HL=5); r("IOCTL ASCII mode, CON", 0x4B, B=1, A=1, DE=0x20); r("IOCTL status after it", 0x4B, B=1, A=0)
    r("WRITE CON", 0x49, B=1, DE=("str", TEXT), HL=20); r("WRITE CON, 0 bytes", 0x49, B=1, DE=("str", TEXT), HL=0); r("WRITE CON, a tab and a Ctrl-Z", 0x49, B=1, DE=("str", b"a\tb\x1ac"), HL=5)
    for n in ("NUL", "CON", "PRN", "AUX", "LST", "nul", "NUL.TXT", "A:NUL", "NUL:"):
        r(f"OPEN {n}", 0x43, DE=S(n), save=1); r("IOCTL status of it", 0x4B, b=1, A=0); r("CLOSE it", 0x45, b=1)
    r("OPEN NUL without reading", 0x43, DE=S("NUL"), A=2, save=1); r("READ it", 0x48, b=1, DE=BUF, HL=4, show=BUF); r("IOCTL status of it", 0x4B, b=1, A=0); r("CLOSE it", 0x45, b=1)
    r("OPEN NUL without writing", 0x43, DE=S("NUL"), A=1, save=1); r("WRITE it", 0x49, b=1, DE=("str", TEXT), HL=4); r("IOCTL status of it", 0x4B, b=1, A=0); r("CLOSE it", 0x45, b=1)
    r("CREATE NUL", 0x44, DE=S("NUL"), save=1); r("WRITE NUL", 0x49, b=1, DE=("str", TEXT), HL=9); r("READ NUL", 0x48, b=1, DE=BUF, HL=9, show=BUF); r("IOCTL status at its end", 0x4B, b=1, A=0)
    r("SEEK NUL", 0x4A, b=1, A=0, DE=1, HL=2); r("SEEK NUL, where am I", 0x4A, b=1, A=1, DE=0, HL=0); r("SEEK NUL, method 3", 0x4A, b=1, A=3, DE=0, HL=0); r("ENSURE NUL", 0x46, b=1)
    r("HTEST NUL", 0x4C, b=1, DE=S("NUL")); r("DUP NUL", 0x47, b=1, save=2); r("CLOSE the first", 0x45, b=1); r("CLOSE it again", 0x45, b=1)
    r("WRITE the copy", 0x49, b=2, DE=("str", TEXT), HL=3); r("CLOSE the copy", 0x45, b=2)
    for fn, n in ((0x45, "CLOSE"), (0x46, "ENSURE"), (0x47, "DUP"), (0x48, "READ"), (0x49, "WRITE"), (0x4A, "SEEK"), (0x4B, "IOCTL")):
        for h in (0x3F, 0x40, 0xFF):
            r(f"{n} handle {h:02X}", fn, B=h, DE=BUF, HL=1)
    r("WRITE PRN", 0x49, B=4, DE=("str", b"to the printer\r\n"), HL=16); r("WRITE PRN, 0 bytes", 0x49, B=4, DE=("str", TEXT), HL=0)
    r("DUP CON", 0x47, B=1, save=1); r("WRITE the copy", 0x49, b=1, DE=("str", b"copy"), HL=4); r("IOCTL binary mode, the copy", 0x4B, b=1, A=1, DE=0); r("IOCTL status of handle 1", 0x4B, B=1, A=0)
    r("CLOSE the copy", 0x45, b=1); r("IOCTL status of handle 1", 0x4B, B=1, A=0)
    r("CPMVER", 0x0C); r("ERROR after it", 0x65); r("CLOSE handle 3F", 0x45, B=0x3F); r("CPMVER", 0x0C); r("ERROR after both", 0x65)
    r("GETDTA", 0x57); r("SETDTA", 0x1A, DE=BUF); r("GETDTA", 0x57); r("GETVFY", 0x58); r("VERIFY on", 0x2E, DE=1); r("GETVFY", 0x58); r("VERIFY off", 0x2E, DE=0); r("LOGIN", 0x18); r("CURDRV", 0x19)
    for n in ("NOFILE", "A:NOFILE", "\\NUL", "CON.X", "CONX", "NU", "", "NUL ", "NUL,", "B:NUL", "Z:NUL", "NUL\\X", "X\\NUL", ".NUL", "NUL*", "N?L"):
        r(f"OPEN {n!r}", 0x43, DE=S(n), save=1); r("CLOSE it", 0x45, b=1)
    r("CREATE directory NUL", 0x44, DE=S("NUL"), B=0x10, save=1); r("CLOSE it", 0x45, b=1); r("CREATE new NUL", 0x44, DE=S("NUL"), B=0x80, save=1); r("CLOSE it", 0x45, b=1)
    r("READ PRN", 0x48, B=4, DE=BUF, HL=4, show=BUF); r("READ AUX", 0x48, B=3, DE=BUF, HL=4, show=BUF); r("READ PRN, 0 bytes", 0x48, B=4, DE=BUF, HL=0, show=BUF)
    r("OPEN NUL", 0x43, DE=S("NUL"), save=1); r("IOCTL binary mode", 0x4B, b=1, A=1, DE=0); r("READ NUL, binary", 0x48, b=1, DE=BUF, HL=4, show=BUF); r("IOCTL input ready, NUL", 0x4B, b=1, A=2)
    r("WRITE NUL with a Ctrl-Z, binary", 0x49, b=1, DE=("str", b"a\x1ab"), HL=3); r("IOCTL status", 0x4B, b=1, A=0); r("IOCTL, all bits", 0x4B, b=1, A=1, DE=0xFFFF); r("SEEK from the end", 0x4A, b=1, A=2, DE=0, HL=5)
    for fn, n in ((0x52, "HDELETE"), (0x53, "HRENAME"), (0x54, "HMOVE"), (0x55, "HATTR"), (0x56, "HFTIME")):
        r(f"{n} NUL", fn, b=1, A=0, HL=S("X")); r("IOCTL status of it", 0x4B, b=1, A=0)
        r("CLOSE it", 0x45, b=1); r("OPEN NUL", 0x43, DE=S("NUL"), save=1)
    r("HATTR NUL, set", 0x55, b=1, A=1, HL=1); r("HATTR NUL", 0x55, b=1, A=0); r("HFTIME NUL, set", 0x56, b=1, A=1, DE=0x1234, IX=0x5678); r("HDELETE handle 3E", 0x52, B=0x3E); r("HRENAME handle 3F", 0x53, B=0x3F, HL=S("X"))
    r("WRITE PRN, a tab and a Ctrl-Z", 0x49, B=4, DE=("str", b"a\tb\x1ac\r\n"), HL=7); r("WRITE NUL, a Ctrl-Z", 0x49, b=1, DE=("str", b"a\x1ab"), HL=3)
    r("HTEST NUL with CON", 0x4C, b=1, DE=S("CON")); r("HTEST NUL with a bad name", 0x4C, b=1, DE=S("NUL:")); r("HTEST handle 3E, not open", 0x4C, B=0x3E, DE=S("NUL")); r("CLOSE it", 0x45, b=1)
    r("READ CON, a line", 0x48, B=0, DE=BUF, HL=80, show=BUF, keys="ab\\r"); r("IOCTL status", 0x4B, B=0, A=0)
    r("READ CON, a letter taken back", 0x48, B=0, DE=BUF, HL=80, show=BUF, keys="abx\\bc\\r"); r("READ CON, an empty line", 0x48, B=0, DE=BUF, HL=80, show=BUF, keys="\\r")
    r("READ CON, 2 of a longer line", 0x48, B=0, DE=BUF, HL=2, show=BUF, keys="wxyz\\r"); r("IOCTL input ready", 0x4B, B=0, A=2); r("READ CON, 1 more", 0x48, B=0, DE=BUF, HL=1, show=BUF); r("READ CON, the rest", 0x48, B=0, DE=BUF, HL=80, show=BUF)
    r("READ CON, 0 bytes", 0x48, B=0, DE=BUF, HL=0, show=BUF)
    r("READ CON, a Ctrl-Z in the line", 0x48, B=0, DE=BUF, HL=80, show=BUF, keys="ab\\x1acd\\r"); r("IOCTL status", 0x4B, B=0, A=0); r("READ CON after it", 0x48, B=0, DE=BUF, HL=80, show=BUF, keys="ef\\r")
    r("READ CON, Ctrl-Z first", 0x48, B=0, DE=BUF, HL=80, show=BUF, keys="\\x1a\\r"); r("IOCTL status", 0x4B, B=0, A=0); r("READ CON after it", 0x48, B=0, DE=BUF, HL=80, show=BUF, keys="gh\\r")
    r("IOCTL binary mode, handle 0", 0x4B, B=0, A=1, DE=0); r("READ CON, binary, 3 keys", 0x48, B=0, DE=BUF, HL=3, show=BUF, keys="k\\rm"); r("IOCTL input ready, no key", 0x4B, B=0, A=2)
    r("WRITE CON, longer than a tick, Ctrl-Z typed", 0x49, B=1, DE=("str", b" \r" * 400), HL=800, keys="\\x1a"); r("IOCTL input ready", 0x4B, B=0, A=2);     # 2.20 looks at the keyboard once per timer tick after a "no"
    r("READ CON, binary, Ctrl-Z", 0x48, B=0, DE=BUF, HL=1, show=BUF); r("WRITE CON, longer than a tick, a key typed", 0x49, B=1, DE=("str", b" \r" * 400), HL=800, keys="r"); r("IOCTL input ready", 0x4B, B=0, A=2); r("IOCTL input ready again", 0x4B, B=0, A=2); r("READ CON, binary, that letter", 0x48, B=0, DE=BUF, HL=1, show=BUF)
    r("IOCTL input ready, no key", 0x4B, B=0, A=2); 
    r("IOCTL ASCII mode, handle 0", 0x4B, B=0, A=1, DE=0x20)
    r("OPEN NUL until none is left", 0x43, DE=S("NUL"), save=1)
    for i in range(58):
        r(f"OPEN NUL, number {i + 2}", 0x43, DE=S("NUL"))
    r("OPEN NUL, one too many", 0x43, DE=S("NUL")); r("DUP, one too many", 0x47, B=1)
    r("CLOSE handle 1", 0x45, B=1); r("WRITE handle 1", 0x49, B=1, DE=("str", TEXT), HL=1); r("OPEN CON in its place", 0x43, DE=S("CON")); r("WRITE handle 1", 0x49, B=1, DE=("str", b"back"), HL=4)
    return R


def console_rows():
    """The character functions with typed keys, and every error text"""
    R = []

    def r(label, fn, **k):
        R.append((label, fn, dict(k, wait=1)))    # after a "no" 2.20 looks at the keyboard again when the timer has ticked
    r("DOSVER", 0x6F); r("CONIN a", 0x01, keys="a"); r("CONIN, a tab", 0x01, keys="\\t"); r("CONIN, Ctrl-A", 0x01, keys="\\x01"); r("CONIN, Return", 0x01, keys="\\r"); r("CONIN, a cursor key", 0x01, keys="\\x1c")
    r("INNOE b", 0x08, keys="b"); r("INNOE, Return", 0x08, keys="\\r"); r("DIRIN c", 0x07, keys="c"); r("DIRIN, Ctrl-C", 0x07, keys="\\x03"); r("DIRIN, Ctrl-P", 0x07, keys="\\x10")
    r("DIRIO, no key", 0x06, DE=0xFF); r("DIRIO d", 0x06, DE=0xFF, keys="d"); r("DIRIO, Ctrl-C", 0x06, DE=0xFF, keys="\\x03"); r("DIRIO, x out", 0x06, DE=ord("x")); r("DIRIO, a tab out", 0x06, DE=9); r("DIRIO, y out", 0x06, DE=ord("y"))
    r("CONST, no key", 0x0B); r("CONST e", 0x0B, keys="e"); r("CONST again", 0x0B); r("DIRIO after it", 0x06, DE=0xFF); r("CONST after that", 0x0B)
    r("CONST, two keys", 0x0B, keys="fg"); r("INNOE", 0x08); r("INNOE Ctrl-C before a letter, and one behind it", 0x08, keys="A\\x03B"); r("CONST", 0x0B); r("DIRIO", 0x06, DE=0xFF); r("CONST, two keys", 0x0B, keys="fg"); r("INNOE", 0x08); r("DIRIN", 0x07); r("DIRIO", 0x06, DE=0xFF)
    r("CONOUT, a key typed", 0x02, DE=ord("|"), keys="h"); r("CONST", 0x0B); r("CONIN", 0x01)
    r("STROUT", 0x09, DE=("str", b"\r\nab\tc\x1bx4\td\x08\te\r\n$")); r("STROUT, 300 long", 0x09, DE=("str", b"0123456789" * 30 + b"\r\n$"))
    r("CONOUT, a tab", 0x02, DE=9); r("CONOUT z", 0x02, DE=ord("z")); r("CONOUT, a control character", 0x02, DE=0x1C); r("STROUT, a tab", 0x09, DE=("str", b"\tT\r\n$"))
    r("BUFIN hello", 0x0A, DE=BUF, show=BUF, keys="hello\\r"); r("BUFIN, a tab and a control character", 0x0A, DE=BUF, show=BUF, keys="a\\tb\\x01c\\r"); r("BUFIN, nothing", 0x0A, DE=BUF, show=BUF, keys="\\r"); r("BUFIN, the line before", 0x0A, DE=BUF, show=BUF, keys="\\x1e\\r")
    r("STROUT", 0x09, DE=("str", b"\r\n$"))
    r("AUXIN", 0x03); r("AUXOUT", 0x04, DE=ord("u")); r("LSTOUT", 0x05, DE=ord("p")); r("LSTOUT, a tab", 0x05, DE=9)
    r("INNOE, Ctrl-P first", 0x08, keys="\\x10i"); r("CONOUT q, on the printer too", 0x02, DE=ord("q")); r("CONOUT, a tab", 0x02, DE=9); r("DIRIO r", 0x06, DE=ord("r")); r("CONIN j", 0x01, keys="j"); r("BUFIN", 0x0A, DE=BUF, show=BUF, keys="kl\\r"); r("CONOUT, a line feed", 0x02, DE=10)
    r("INNOE, Ctrl-N first", 0x08, keys="\\x0em"); r("CONOUT s, not on the printer", 0x02, DE=ord("s"))
    r("CONOUT, Ctrl-S and a key", 0x02, DE=ord("t"), keys="\\x13n"); r("CONST", 0x0B); r("DIRIO", 0x06, DE=0xFF)
    r("INNOE, Ctrl-C", 0x08, keys="\\x03"); r("CONIN, Ctrl-C", 0x01, keys="\\x03"); r("CONST, Ctrl-C", 0x0B, keys="\\x03"); r("CONOUT, Ctrl-C", 0x02, DE=ord("v"), keys="\\x03"); r("STROUT, Ctrl-C", 0x09, DE=("str", b"w$"), keys="\\x03"); r("BUFIN, Ctrl-C", 0x0A, DE=BUF, show=BUF, keys="op\\x03"); r("CONST after it", 0x0B)
    r("STROUT", 0x09, DE=("str", b"\r\n$"))
    for c in [x for x in range(1, 32) if x not in (3, 0x0E, 0x10, 0x13)] + [0x7F, 0x80, 0xFF]:
        r(f"CONIN {c:02X}", 0x01, keys=f"\\x{c:02x}")
    r("REDIR", 0x70); r("REDIR := 3", 0x70, A=1, B=3); r("REDIR", 0x70); r("REDIR := 0", 0x70, A=1, B=0); r("REDIR := FF", 0x70, A=1, B=0xFF); r("REDIR := 0", 0x70, A=1, B=0)
    for c in range(256):
        r(f"EXPLAIN {c:02X}", 0x66, B=c, DE=BUF, show=BUF)
    return R


def sets():
    """The harder cases of files and directories, each set on a fresh disk: name -> rows"""
    out = {}

    def new(name):
        R = out[name] = []
        return lambda label, fn, **k: R.append((label, fn, k))
    big = ("str", bytes(65 + i % 26 for i in range(256)))
    r = new("names")
    for p in (".NUL", "A.", "*", "A*B.C*D", "a\\b\\", "A:B:C", ".X\\Y", "...", "..A", "A..B", "?", "NUL", "CON:", "\\\\", "A:\\", "x|y", "\xE1\x8E.\x84", "A B", "A.B\\", " A"):
        r(f"PARSE {p!r}", 0x5B, DE=S(p)); r(f"PFILE {p!r}", 0x5C, DE=S(p), HL=BUF, show=BUF)
    r("CREATE directory SUB", 0x44, DE=S("SUB"), B=0x10); r("CREATE ONE.TXT", 0x44, DE=S("ONE.TXT"), save=1); r("CLOSE", 0x45, b=1)
    for p in ("", "\\", "SUB\\", "*.*", "ON?.TXT", "S?B\\X", "ONE.TXT\\X", "SUB\\NUL", ".", "..", "SUB\\.", "SUB\\..", "SUB\\..\\ONE.TXT", "SUB\\.\\..\\ONE.TXT", "A:ONE.TXT", "A:\\SUB\\..\\one.txt", ".NUL", "ONE.TXT ", "ONE..TXT", "A:\\NUL"):
        r(f"OPEN {p!r}", 0x43, DE=S(p), save=1); r("CLOSE", 0x45, b=1)
        r(f"ATTR {p!r}", 0x50, DE=S(p), A=0); r(f"FTIME {p!r}", 0x51, DE=S(p), A=1, IX=0x1234, HL=0x1422)
        r(f"FFIRST {p!r}", 0x40, DE=S(p), B=0x10, IX=F1, show=F1)
    for p in ("", "\\", "*", "NUL", "SUB\\", "SUB\\.", "S*", "Z:", "A:"):
        r(f"CHDIR {p!r}", 0x5A, DE=S(p)); r("GETCD", 0x59, DE=BUF, show=BUF); r("CHDIR to the root", 0x5A, DE=S("\\"))
    for p in ("", "\\", "SUB\\", "Q?", "SUB\\.", "..", "A B", "CON"):
        r(f"CREATE {p!r}", 0x44, DE=S(p), save=1); r("CLOSE", 0x45, b=1); r(f"CREATE directory {p!r}", 0x44, DE=S(p), B=0x10, save=1); r(f"DELETE {p!r}", 0x4D, DE=S(p))
    for p in ("NUL", "\\X", "A:X", "", "X.", "?", "..", "ONE.TXT", "????A", "*.A?B", "X Y", "CON"):
        r(f"RENAME ONE.TXT to {p!r}", 0x4E, DE=S("ONE.TXT"), HL=S(p)); r("FFIRST *.*", 0x40, DE=S("*.*"), IX=F1, show=F1); r("RENAME it back", 0x4E, DE=F1, HL=S("ONE.TXT"))
    r("RENAME NUL", 0x4E, DE=S("NUL"), HL=S("X")); r("MOVE NUL", 0x4F, DE=S("NUL"), HL=S("\\SUB")); r("RENAME SUB\\.", 0x4E, DE=S("SUB\\."), HL=S("X")); r("MOVE SUB\\..", 0x4F, DE=S("SUB\\.."), HL=S("\\"))
    for p in ("A:\\SUB", "", "\\", "SUB\\", "ONE.TXT", "S*", "NUL", ".", "SUB\\."):
        r(f"MOVE ONE.TXT to {p!r}", 0x4F, DE=S("ONE.TXT"), HL=S(p)); r("MOVE it back", 0x4F, DE=S("SUB\\ONE.TXT"), HL=S("\\"))
    r = new("files")
    r("CREATE BIG", 0x44, DE=S("BIG"), save=1)
    for i in range(24):
        r(f"WRITE 256, number {i + 1}", 0x49, b=1, DE=big, HL=256)
    r("ALLOC while it is open", 0x1B, DE=1); r("WRITE 5000 at once", 0x49, b=1, DE=0xC000, HL=5000)
    for at, n in ((0, 3), (510, 5), (1023, 2), (2047, 200), (6143, 1), (11000, 200), (11143, 9)):
        r(f"SEEK {at}", 0x4A, b=1, A=0, HL=at)
        if at < 6144:
            r(f"READ {n}", 0x48, b=1, DE=BUF, HL=n, show=BUF)
        else:
            r(f"READ {n}", 0x48, b=1, DE=BUF, HL=n)
    r("IOCTL input ready at the end", 0x4B, b=1, A=2); r("SEEK 1", 0x4A, b=1, A=0, HL=1); r("IOCTL input ready after the start", 0x4B, b=1, A=2); r("WRITE 1 there", 0x49, b=1, DE=S("!"), HL=1)
    r("SEEK 0", 0x4A, b=1, A=0); r("READ 4", 0x48, b=1, DE=BUF, HL=4, show=BUF); r("SEEK, the size", 0x4A, b=1, A=2); r("WRITE 0 there", 0x49, b=1, DE=S("!"), HL=0)
    r("SEEK beyond the end", 0x4A, b=1, A=2, HL=100); r("READ there", 0x48, b=1, DE=BUF, HL=4); r("IOCTL status there", 0x4B, b=1, A=0); r("WRITE 0 there", 0x49, b=1, DE=S("!"), HL=0); r("SEEK, the size", 0x4A, b=1, A=2)
    r("FFIRST BIG while it is open", 0x40, DE=S("BIG"), IX=F1); r("CREATE over it", 0x44, DE=S("BIG"), save=2); r("ATTR of the open file", 0x50, DE=S("BIG"), A=0); r("ATTR := of the open file", 0x50, DE=S("BIG"), A=1, HL=1); r("FTIME := of the open file", 0x51, DE=S("BIG"), A=1)
    r("RENAME the open file", 0x4E, DE=S("BIG"), HL=S("X")); r("MOVE the open file", 0x4F, DE=S("BIG"), HL=S("\\")); r("FNEW over the open file", 0x42, DE=S("BIG"), IX=F1); r("CLOSE", 0x45, b=1)
    r("FFIRST BIG", 0x40, DE=S("BIG"), IX=F1); r("CREATE over it", 0x44, DE=S("BIG"), save=1); r("SEEK, the size", 0x4A, b=1, A=2); r("ALLOC", 0x1B, DE=1); r("CLOSE", 0x45, b=1)
    r("CREATE read only", 0x44, DE=S("RO"), B=1, save=1); r("WRITE it", 0x49, b=1, DE=big, HL=1); r("CLOSE", 0x45, b=1); r("CREATE over it", 0x44, DE=S("RO"), save=1); r("RENAME it", 0x4E, DE=S("RO"), HL=S("RO2")); r("DELETE it", 0x4D, DE=S("RO2"))
    r("CREATE system", 0x44, DE=S("SYS"), B=4, save=1); r("CLOSE", 0x45, b=1); r("CREATE over it", 0x44, DE=S("SYS"), save=1); r("DELETE it", 0x4D, DE=S("SYS"))
    r("CREATE hidden", 0x44, DE=S("HID"), B=2, save=1); r("CLOSE", 0x45, b=1); r("FFIRST H*", 0x40, DE=S("H*"), IX=F1); r("FFIRST H*, hidden", 0x40, DE=S("H*"), B=2, IX=F1, show=F1); r("OPEN it", 0x43, DE=S("HID"), save=1); r("CLOSE", 0x45, b=1)
    r("CREATE with every attribute", 0x44, DE=S("ALL"), B=0x67, save=1); r("CLOSE", 0x45, b=1); r("ATTR of it", 0x50, DE=S("ALL"), A=0); r("ATTR := 27h", 0x50, DE=S("ALL"), A=1, HL=0x27); r("ATTR := 40h", 0x50, DE=S("ALL"), A=1, HL=0x40); r("ATTR := 0", 0x50, DE=S("ALL"), A=1)
    # two handles on one file, and what a handle does to its file
    r("CREATE TWO", 0x44, DE=S("TWO"), save=1); r("OPEN it again", 0x43, DE=S("TWO"), save=2); r("WRITE 9 by the first", 0x49, b=1, DE=big, HL=9); r("READ by the second", 0x48, b=2, DE=BUF, HL=20, show=BUF)
    r("HRENAME, two handles", 0x53, b=1, HL=S("X")); r("HMOVE, two handles", 0x54, b=1, HL=S("\\")); r("HATTR, two handles", 0x55, b=1, A=1, HL=1); r("HATTR", 0x55, b=1, A=0); r("HFTIME, two handles", 0x56, b=1, A=1, HL=1); r("HDELETE, two handles", 0x52, b=1); r("CLOSE it", 0x45, b=1)
    r("CREATE directory D", 0x44, DE=S("D"), B=0x10); r("HMOVE into D", 0x54, b=2, HL=S("D")); r("HRENAME there", 0x53, b=2, HL=S("*.MVD")); r("WRITE 3 more", 0x49, b=2, DE=S("xyz"), HL=3); r("CLOSE it", 0x45, b=2); r("FFIRST D\\*.*", 0x40, DE=S("D\\*.*"), IX=F1, show=F1)
    r("OPEN by that block", 0x43, DE=F1, save=1); r("READ 20", 0x48, b=1, DE=BUF, HL=20, show=BUF); r("HTEST by that block", 0x4C, b=1, DE=F1); r("HATTR := 1", 0x55, b=1, A=1, HL=1); r("WRITE", 0x49, b=1, DE=big, HL=1); r("HDELETE a read-only file", 0x52, b=1); r("CLOSE it", 0x45, b=1); r("ATTR := 0 by that block", 0x50, DE=F1, A=1); r("DELETE by that block", 0x4D, DE=F1)
    r("SETDTA", 0x1A, DE=0xD400); r("RDABS, sector 1 and 2", 0x2F, DE=1, HL=0x0200); r("WRABS, to sector 1000", 0x30, DE=1000, HL=0x0200); r("RDABS on drive G:", 0x2F, DE=1, HL=0x0106)
    r("CREATE KEEP", 0x44, DE=S("KEEP"), save=1)
    for i in range(10):
        r(f"WRITE 256, number {i + 1}", 0x49, b=1, DE=big, HL=256)
    r("SEEK 1000", 0x4A, b=1, HL=1000); r("WRITE 100", 0x49, b=1, DE=big, HL=100); r("FFIRST while it is open", 0x40, DE=S("KEEP"), IX=F1); r("SEEK 5000", 0x4A, b=1, HL=5000); r("WRITE 9", 0x49, b=1, DE=big, HL=9); r("ENSURE", 0x46, b=1); r("FFIRST after it", 0x40, DE=S("KEEP"), IX=F1); r("CLOSE", 0x45, b=1)
    r("OPEN KEEP", 0x43, DE=S("KEEP"), save=1)
    for hi, lo in ((0, 0xFFF0), (0xFF, 0xFFF0), (0x1FF, 0xFFF0), (0x1FF, 0xFFFF), (0x200, 0), (0x3FF, 0xFFF0), (0x400, 0), (0x7FF, 0xFFF0), (0x1000, 0), (0x4000, 0), (0x7FFF, 0xFFF0), (0x8000, 0), (0xFFFF, 0x0000), (0xFFFF, 0xFFF6), (0xFFFF, 0xFFF7), (0xFFFF, 0xFFF8)):
        r(f"SEEK {hi:04X}{lo:04X}", 0x4A, b=1, DE=hi, HL=lo); r("READ 9", 0x48, b=1, DE=BUF, HL=9); r("WRITE 9", 0x49, b=1, DE=big, HL=9)
    r("CLOSE", 0x45, b=1)
    r("SELDSK B:", 0x0E, DE=1); r("CURDRV", 0x19); r("SELDSK G:", 0x0E, DE=6); r("CURDRV", 0x19); r("SELDSK A:", 0x0E); r("ALLOC of drive G:", 0x1B, DE=7); r("DPARM of drive G:", 0x31, HL=7, DE=BUF)
    r = new("dirs")
    for p in ("A", "A\\BB", "A\\BB\\CCC.DDD", "A\\BB\\CCC.DDD\\E", "OTHER"):
        r(f"CREATE directory {p}", 0x44, DE=S(p), B=0x10)
    r("CHDIR to the deepest", 0x5A, DE=S("A\\BB\\CCC.DDD\\E")); r("GETCD", 0x59, DE=BUF, show=BUF); r("CREATE F here", 0x44, DE=S("F"), save=1); r("CLOSE", 0x45, b=1)
    r("FFIRST ..\\..\\*", 0x40, DE=S("..\\..\\*"), B=0x10, IX=F1, show=F1); r("WPATH", 0x5E, DE=BUF, show=BUF)
    for i in range(3):
        r("FNEXT", 0x41, IX=F1, show=F1)
    r("FFIRST F by its full path", 0x40, DE=S("A:\\A\\BB\\CCC.DDD\\E\\F"), IX=F1, show=F1); r("WPATH", 0x5E, DE=BUF, show=BUF); r("FFIRST inside a file's block", 0x40, DE=F1, HL=S(""), IX=F2)
    r("RENAME the directory above", 0x4E, DE=S("\\A\\BB"), HL=S("B2")); r("GETCD", 0x59, DE=BUF, show=BUF); r("MOVE that directory", 0x4F, DE=S("\\A\\B2"), HL=S("\\OTHER")); r("GETCD", 0x59, DE=BUF, show=BUF)
    r("MOVE a directory below itself", 0x4F, DE=S("\\OTHER"), HL=S("\\OTHER\\B2")); r("DELETE F", 0x4D, DE=S("F")); r("DELETE the current directory", 0x4D, DE=S("\\OTHER\\B2\\CCC.DDD\\E")); r("GETCD", 0x59, DE=BUF, show=BUF); r("OPEN X in it", 0x43, DE=S("X")); r("GETCD", 0x59, DE=BUF, show=BUF)
    r("CHDIR A", 0x5A, DE=S("\\A"))
    for i in range(34):                     # more than a cluster of them
        r(f"FNEW N{i:02}", 0x42, DE=S(f"N{i:02}"), IX=F1)
    r("FFIRST N33", 0x40, DE=S("N33"), IX=F1, show=F1); r("DELETE N05", 0x4D, DE=S("N05")); r("DELETE N31", 0x4D, DE=S("N31")); r("FNEW Z", 0x42, DE=S("Z"), IX=F1); r("FFIRST N0?", 0x40, DE=S("N0?"), IX=F1, show=F1)
    for i in range(6):
        r("FNEXT", 0x41, IX=F1, show=F1)
    r("FFIRST Z", 0x40, DE=S("Z"), IX=F1, show=F1); r("FNEXT", 0x41, IX=F1)
    # a new entry from a template
    r("FFIRST N10", 0x40, DE=S("N10"), IX=F1, show=F1); r("FNEW ?X?.TMP", 0x42, DE=S("?X?.TMP"), IX=F1, show=F1); r("WPATH", 0x5E, DE=BUF, show=BUF); r("FNEW, no name", 0x42, DE=S("\\OTHER\\"), IX=F1, show=F1); r("FNEW N1?????, too long for the template", 0x42, DE=S("N1?????Q"), IX=F1)
    r("FNEW that exists, new", 0x42, DE=S("N12"), B=0x80, IX=F1, show=F1); r("FNEW over a directory", 0x42, DE=S("\\OTHER"), IX=F1, show=F1); r("FNEW a directory", 0x42, DE=S("\\OTHER\\ND"), B=0x12, IX=F1, show=F1); r("FNEW inside that block", 0x42, DE=F1, HL=S("IN.IT"), IX=F2, show=F2); r("WPATH", 0x5E, DE=BUF, show=BUF)
    r("FNEW the volume name", 0x42, DE=S("MYDISK"), B=8, IX=F1, show=F1); r("FFIRST the volume name", 0x40, DE=S(""), B=8, IX=F1, show=F1); r("FNEW another volume name", 0x42, DE=S("OTHERVOL"), B=8, IX=F1, show=F1); r("FFIRST the volume name", 0x40, DE=S("A:"), B=8, IX=F1, show=F1); r("FNEXT", 0x41, IX=F1)
    r("ATTR of the volume name", 0x50, DE=F1, A=0); r("RENAME the volume name", 0x4E, DE=F1, HL=S("THIRD")); r("OPEN the volume name", 0x43, DE=F1); r("DELETE the volume name", 0x4D, DE=F1); r("FFIRST the volume name", 0x40, DE=S("A:"), B=8, IX=F1)
    r("ATTR of a directory", 0x50, DE=S("\\A"), A=0); r("ATTR := hidden", 0x50, DE=S("\\A"), A=1, HL=0x12); r("ATTR := read only", 0x50, DE=S("\\A"), A=1, HL=0x13); r("FTIME of a directory", 0x51, DE=S("\\A"), A=1, IX=0x1111, HL=0x2222); r("FFIRST \\*.*, directories", 0x40, DE=S("\\*.*"), B=0x10, IX=F1, show=F1)
    r("FNEXT", 0x41, IX=F1, show=F1); r("FFIRST NUL", 0x40, DE=S("NUL"), IX=F1, show=F1); r("FNEXT", 0x41, IX=F1); r("OPEN by that block", 0x43, DE=F1, save=1); r("IOCTL status", 0x4B, b=1, A=0); r("CLOSE", 0x45, b=1); r("ATTR by that block", 0x50, DE=F1, A=0)
    r("CHDIR to the root", 0x5A, DE=S("\\"))
    for p in ("..\\X", ".\\X", "NOPE\\NUL", ".", "A\\..\\..\\X"):
        r(f"CREATE {p}", 0x44, DE=S(p), save=1); r("CLOSE", 0x45, b=1)
    r("CREATE M", 0x44, DE=S("M"), save=1); r("CLOSE", 0x45, b=1); r("MOVE to B:", 0x4F, DE=S("M"), HL=S("B:")); r("MOVE to B:\\A", 0x4F, DE=S("M"), HL=S("B:\\A")); r("MOVE to Z:\\", 0x4F, DE=S("M"), HL=S("Z:\\")); r("ATTR", 0x50, DE=S("\\A\\M")); r("CHDIR ..\\A", 0x5A, DE=S("..\\A")); r("MOVE to ..", 0x4F, DE=S("M"), HL=S(".."))
    r("FNEW NUL", 0x42, DE=S("NUL"), IX=F1, show=F1); r("FNEW a directory NUL", 0x42, DE=S("NUL"), B=0x10, IX=F1); r("FNEW .X", 0x42, DE=S(".X"), IX=F1)
    r("FNEW the volume name 'My Disk'", 0x42, DE=S("A:My Disk"), B=8, IX=F1, show=F1); r("FNEW the volume name, new", 0x42, DE=S("NEWVOL"), B=0x88, IX=F1, show=F1); r("FNEW the volume name 'A.B=C:?*'", 0x42, DE=S("A:A.B=C:?*"), B=8, IX=F1, show=F1); r("FNEW the volume name, 13 characters", 0x42, DE=S("ABCDEFGHIJKLM"), B=8, IX=F1, show=F1); r("FNEW the volume name, none", 0x42, DE=S("A:"), B=8, IX=F1, show=F1); r("WPATH", 0x5E, DE=BUF, show=BUF); r("FNEW the volume name in a path", 0x42, DE=S("A:\\SUB\\QQ"), B=8, IX=F1, show=F1)
    r("FNEW the volume name 'My/Disk'", 0x42, DE=S("My/Disk"), B=8, IX=F1, show=F1); r("FNEW the volume name 'Q W'", 0x42, DE=S("Q W"), B=8, IX=F1, show=F1); r("WPATH", 0x5E, DE=BUF, show=BUF)
    r("CREATE a read-only file", 0x44, DE=S("RO.X"), B=1, save=1); r("CREATE it again, open", 0x44, DE=S("RO.X"), save=2); r("CREATE it as new, open", 0x44, DE=S("RO.X"), B=0x80)
    r("DELETE it, open", 0x4D, DE=S("RO.X")); r("RENAME it, open", 0x4E, DE=S("RO.X"), HL=S("RO.Y")); r("FNEW it, open", 0x42, DE=S("RO.X"), IX=F1, show=F1); r("ATTR of it, open", 0x50, DE=S("RO.X"), A=1, HL=1)
    r("OPEN it for writing", 0x43, DE=S("RO.X"), A=2); r("CLOSE", 0x45, b=1); r("CREATE it again, closed", 0x44, DE=S("RO.X")); r("FNEW it, closed", 0x42, DE=S("RO.X"), IX=F1)
    r("OPEN it for reading", 0x43, DE=S("RO.X"), A=1, save=1); r("CREATE it, open for reading", 0x44, DE=S("RO.X")); r("CLOSE", 0x45, b=1); r("ATTR := none", 0x50, DE=S("RO.X"), A=1, HL=0); r("DELETE it", 0x4D, DE=S("RO.X"))
    for v in ("My/Disk", "B:My\\Disk", "A:B:C", "A.B C*", "A NAME OF 16 CHR", "", "A:", "A:/V", " A:X", "Q:X", "a?<b", "MY DISK ", "..", "\x81\x40x|"):
        r(f"PARSE {v!r}, B=08", 0x5B, B=8, DE=S(v))
    r("PARSE a volume name", 0x5B, B=0x10, DE=S("My/Disk")); r("PARSE a volume name with a \\", 0x5B, B=0x10, DE=S("B:My\\Disk")); r("PARSE a volume name with a dot", 0x5B, B=0x10, DE=S("A.B C*")); r("PARSE a volume name, none", 0x5B, B=0x10, DE=S("A:"))
    r = new("full")
    for i in range(112):
        r(f"FNEW F{i:03}", 0x42, DE=S(f"F{i:03}"), IX=F1)
    r("FNEW the volume name", 0x42, DE=S("VOL"), B=8, IX=F1); r("CREATE directory", 0x44, DE=S("DIR"), B=0x10); r("DELETE F050", 0x4D, DE=S("F050")); r("CREATE directory", 0x44, DE=S("DIR"), B=0x10); r("MOVE F001", 0x4F, DE=S("F001"), HL=S("DIR")); r("MOVE it back", 0x4F, DE=S("DIR\\F001"), HL=S("\\"))
    r("OPEN F000", 0x43, DE=S("F000"), save=1); r("SEEK 800000", 0x4A, b=1, DE=0xC, HL=0x3500); r("WRITE 1", 0x49, b=1, DE=big, HL=1); r("SEEK, the size", 0x4A, b=1, A=2); r("SEEK 720000", 0x4A, b=1, DE=0xA, HL=0xFC80); r("WRITE 1", 0x49, b=1, DE=big, HL=1); r("SEEK, the size", 0x4A, b=1, A=2); r("ALLOC", 0x1B, DE=1)
    r("OPEN F002", 0x43, DE=S("F002"), save=2); r("WRITE 8000", 0x49, b=2, DE=0xC000, HL=8000); r("WRITE 6000", 0x49, b=2, DE=0xC000, HL=6000); r("ALLOC", 0x1B, DE=1); r("WRITE 200", 0x49, b=2, DE=0xC000, HL=200); r("SEEK, the size", 0x4A, b=2, A=2); r("CREATE directory", 0x44, DE=S("DIR\\D2"), B=0x10)
    r("CLOSE", 0x45, b=2); r("DELETE F002", 0x4D, DE=S("F002")); r("ALLOC", 0x1B, DE=1); r("CREATE directory", 0x44, DE=S("DIR\\D2"), B=0x10); r("CLOSE", 0x45, b=1); r("ALLOC", 0x1B, DE=1)
    r("SEEK a far place", 0x43, DE=S("F003"), save=1); r("SEEK 7FFFFFFFh", 0x4A, b=1, DE=0x7FFF, HL=0xFFFF); r("WRITE 9", 0x49, b=1, DE=big, HL=9); r("SEEK FFFFFFF9h", 0x4A, b=1, DE=0xFFFF, HL=0xFFF9); r("WRITE 9", 0x49, b=1, DE=big, HL=9); r("READ 9", 0x48, b=1, DE=BUF, HL=9)
    r = new("volid")                        # the disk has a volume id
    r("DPARM", 0x31, HL=1, DE=BUF, show=BUF); r("CREATE X", 0x44, DE=S("X"), save=1); r("WRITE", 0x49, b=1, DE=big, HL=256); r("CLOSE", 0x45, b=1); r("DPARM", 0x31, HL=1, DE=BUF, show=BUF); r("DELETE X", 0x4D, DE=S("X")); r("DPARM", 0x31, HL=1, DE=BUF, show=BUF); r("FNEW Y", 0x42, DE=S("Y"), IX=F1); r("DPARM", 0x31, HL=1, DE=BUF, show=BUF)
    r("CREATE directory D", 0x44, DE=S("D"), B=0x10); r("DPARM", 0x31, HL=1, DE=BUF, show=BUF); r("DELETE D", 0x4D, DE=S("D")); r("FLUSH and forget", 0x5F, B=0xFF, DE=0xFF00); r("DPARM", 0x31, HL=1, DE=BUF, show=BUF)
    for n in ("P", "Q"):
        r(f"CREATE {n}", 0x44, DE=S(n), save=1); r("WRITE", 0x49, b=1, DE=0xC000, HL=2500); r("CLOSE", 0x45, b=1)
    r("DPARM", 0x31, HL=1, DE=BUF, show=BUF); r("DELETE Y, which is empty", 0x4D, DE=S("Y")); r("DPARM", 0x31, HL=1, DE=BUF, show=BUF); r("CREATE P, over it", 0x44, DE=S("P"), save=1); r("CLOSE", 0x45, b=1); r("DPARM", 0x31, HL=1, DE=BUF, show=BUF); r("DELETE Q", 0x4D, DE=S("Q")); r("DPARM", 0x31, HL=1, DE=BUF, show=BUF)
    r = new("undel")                        # what is left of a deleted file, and when it goes
    for n in ("P", "Q"):
        r(f"CREATE {n}", 0x44, DE=S(n), save=1); r("WRITE", 0x49, b=1, DE=0xC000, HL=2500); r("CLOSE", 0x45, b=1)
    r("CREATE directory D", 0x44, DE=S("D"), B=0x10); r("DELETE P", 0x4D, DE=S("P")); r("DELETE D", 0x4D, DE=S("D"))
    r("CREATE directory E", 0x44, DE=S("E"), B=0x10); r("DELETE E", 0x4D, DE=S("E")); r("CREATE Z", 0x44, DE=S("Z"), save=1); r("CLOSE", 0x45, b=1); r("ATTR := 0", 0x50, A=1, L=0, DE=S("Z")); r("DELETE Z", 0x4D, DE=S("Z"))
    r = new("undel2")
    for n in ("P", "Q"):
        r(f"CREATE {n}", 0x44, DE=S(n), save=1); r("WRITE", 0x49, b=1, DE=0xC000, HL=2500); r("CLOSE", 0x45, b=1)
    r("CREATE P, over it", 0x44, DE=S("P"), save=1); r("CLOSE", 0x45, b=1); r("DPARM", 0x31, HL=1, DE=BUF, show=BUF); r("DELETE NONE", 0x4D, DE=S("NONE")); r("DPARM", 0x31, HL=1, DE=BUF, show=BUF)
    r("DELETE P", 0x4D, DE=S("P")); r("DELETE Q", 0x4D, DE=S("Q")); r("CREATE R", 0x44, DE=S("R"), save=1); r("WRITE 1", 0x49, b=1, DE=0xC000, HL=1); r("CLOSE", 0x45, b=1); r("DPARM", 0x31, HL=1, DE=BUF, show=BUF)
    for name in ("swap", "swapid"):         # another disk goes in; both disks are looked at afterwards
        r = new(name)
        def wait():                         # longer than a drive's motor goes on turning: until then the driver itself says "not changed"
            for _ in range(5):
                r("a pause", 0x49, B=1, DE=("str", b"\r" * 1300), HL=1300)
        # The FLUSHes: 2.20 keeps some changes back, and without a volume id it then writes them on the wrong disk. Ours writes them at once.
        r("CREATE ONE", 0x44, DE=S("ONE"), save=1); r("WRITE", 0x49, b=1, DE=0xC000, HL=3000); r("CLOSE", 0x45, b=1); r("CREATE directory D", 0x44, DE=S("D"), B=0x10); r("FLUSH", 0x5F, B=0xFF); r("CHDIR D", 0x5A, DE=S("D")); wait()
        r("FFIRST *.*, the other disk", 0x40, DE=S("*.*"), IX=F1, show=F1, swap=1); r("GETCD", 0x59, DE=BUF, show=BUF); r("CREATE TWO", 0x44, DE=S("TWO"), save=1); r("WRITE", 0x49, b=1, DE=0xC000, HL=3000); r("CLOSE", 0x45, b=1); r("CREATE directory D there", 0x44, DE=S("D"), B=0x10); r("FLUSH", 0x5F, B=0xFF); wait()
        r("FFIRST *.*, the first disk", 0x40, DE=S("*.*"), IX=F1, show=F1, swap=1); r("GETCD", 0x59, DE=BUF, show=BUF); r("OPEN ONE", 0x43, DE=S("\\ONE"), save=1); r("READ 100", 0x48, b=1, DE=0xD800, HL=100); wait()
        r("READ 3000, the other disk", 0x48, b=1, DE=0xD000, HL=3000, swap=1); wait()
        r("CLOSE, the first disk", 0x45, b=1, swap=1) if name == "swap" else r("READ 100, the first disk", 0x48, b=1, DE=0xD000, HL=100, swap=1)
        r("CLOSE", 0x45, b=1)
        r("CHDIR D", 0x5A, DE=S("D")); wait(); r("GETCD, no swap", 0x59, DE=BUF, show=BUF); wait(); r("GETCD, the other disk, with a D", 0x59, DE=BUF, show=BUF, swap=1); wait(); r("GETCD, the first disk", 0x59, DE=BUF, show=BUF, swap=1); r("CHDIR to the root", 0x5A, DE=S("\\"))
        r("CREATE NEW", 0x44, DE=S("NEW"), save=1); r("FLUSH", 0x5F, B=0xFF); r("WRITE 700", 0x49, b=1, DE=0xC000, HL=700); wait()
        if name == "swapid":                # without a volume id 2.20 writes the one's data on the other
            r("FFIRST *.*, the other disk, NEW not written yet", 0x40, DE=S("*.*"), IX=F1, show=F1, swap=1); r("WRITE 9", 0x49, b=1, DE=0xC000, HL=9); r("CLOSE", 0x45, b=1); wait(); r("CLOSE, the first disk", 0x45, b=1, swap=1)
        else:
            r("CLOSE", 0x45, b=1)
    r = new("swapsame")                     # a copy of the disk goes in, with the same volume id and other files
    for i in range(3):
        r("OPEN ONLY1", 0x43, DE=S("ONLY1.TXT"), A=1); r("OPEN SECOND", 0x43, DE=S("SECOND.TXT"), A=1); wait()
        r("OPEN SECOND, swapped", 0x43, DE=S("SECOND.TXT"), A=1, swap=1); r("OPEN SECOND, again", 0x43, DE=S("SECOND.TXT"), A=1); wait()
        r("OPEN SECOND, later", 0x43, DE=S("SECOND.TXT"), A=1); wait(); r("FFIRST", 0x40, DE=S("S*.*"), IX=F1); r("FLUSH and forget", 0x5F, B=0xFF, DE=0xFF00)
    r = new("attrs")                        # what sets a file's archive bit
    r("CREATE F", 0x44, DE=S("F"), save=1); r("CLOSE", 0x45, b=1); r("CREATE directory D", 0x44, DE=S("D"), B=0x10)
    for what, fn, k in (("RENAME", 0x4E, dict(DE=S("F"), HL=S("G"))), ("RENAME back", 0x4E, dict(DE=S("G"), HL=S("F"))), ("MOVE", 0x4F, dict(DE=S("F"), HL=S("D"))), ("MOVE back", 0x4F, dict(DE=S("D\\F"), HL=S("\\")))):
        r("ATTR := 0", 0x50, A=1, HL=0, DE=k["DE"]); r(what, fn, **k); r("ATTR", 0x50, A=0, DE=S({"RENAME": "G", "MOVE": "D\\F"}.get(what, "F")))
    r("ATTR := 1", 0x50, A=1, HL=1, DE=S("F")); r("RENAME read only", 0x4E, DE=S("F"), HL=S("G")); r("ATTR", 0x50, A=0, DE=S("G")); r("RENAME back", 0x4E, DE=S("G"), HL=S("F")); r("ATTR := 0", 0x50, A=1, HL=0, DE=S("F"))
    r("FTIME := 1", 0x51, DE=S("F"), A=1, IX=1, HL=2); r("ATTR", 0x50, A=0, DE=S("F")); r("OPEN", 0x43, DE=S("F"), save=1); r("CLOSE", 0x45, b=1); r("ATTR", 0x50, A=0, DE=S("F"))
    r("OPEN", 0x43, DE=S("F"), save=1); r("HRENAME", 0x53, b=1, HL=S("G")); r("CLOSE", 0x45, b=1); r("ATTR", 0x50, A=0, DE=S("G")); r("ATTR := 0", 0x50, A=1, HL=0, DE=S("G"))
    r("OPEN", 0x43, DE=S("G"), save=1); r("HMOVE", 0x54, b=1, HL=S("D")); r("CLOSE", 0x45, b=1); r("ATTR", 0x50, A=0, DE=S("D\\G")); r("ATTR := 0", 0x50, A=1, HL=0, DE=S("D\\G"))
    r("OPEN", 0x43, DE=S("D\\G"), save=1); r("HFTIME", 0x56, b=1, A=1, DE=1, IX=2); r("CLOSE", 0x45, b=1); r("ATTR", 0x50, A=0, DE=S("D\\G")); r("RENAME the directory", 0x4E, DE=S("D"), HL=S("E")); r("ATTR", 0x50, A=0, DE=S("E"))
    r = new("ioerr")                        # what a disk error tells: a write-protected disk, then none. Both disks have A.TXT
    r("OPEN A.TXT", 0x43, DE=S("A.TXT"), save=1); r("READ 100", 0x48, b=1, DE=0xD000, HL=100); r("OPEN A.TXT, again", 0x43, DE=S("A.TXT"), save=2)
    r("WRITE 100, write protected", 0x49, b=1, DE=0xC000, HL=100, swap=1); r("ENSURE", 0x46, b=1); r("WRITE 2048", 0x49, b=1, DE=0xC000, HL=2048); r("CLOSE", 0x45, b=1)
    r("CREATE N.TXT", 0x44, DE=S("N.TXT"), save=1); r("FLUSH", 0x5F, B=0xFF); r("CREATE directory", 0x44, DE=S("DD"), B=0x10); r("DELETE A.TXT", 0x4D, DE=S("A.TXT")); r("ATTR := 1", 0x50, A=1, HL=1, DE=S("A.TXT")); r("SETDTA", 0x1A, DE=0xD000); r("WRABS", 0x30, DE=700, HL=0x0100); r("WRABS, 3", 0x30, DE=700, HL=0x0300)
    r("FLUSH and forget", 0x5F, B=0xFF, DE=0xFF00); r("OPEN A.TXT", 0x43, DE=S("A.TXT"), save=1); r("READ 10", 0x48, b=1, DE=0xD000, HL=10); r("FFIRST, no disk", 0x40, DE=S("*.*"), IX=F1, eject=1)
    r("READ 100 more", 0x48, b=1, DE=0xD000, HL=600); r("READ 2048", 0x48, b=1, DE=0xD000, HL=2048); r("RDABS", 0x2F, DE=50, HL=0x0100); r("RDABS, 4", 0x2F, DE=50, HL=0x0400); r("ALLOC", 0x1B, DE=1); r("WRABS", 0x30, DE=700, HL=0x0100)
    r = new("lazy")                         # which calls write at once, and which leave it in the buffers: on a write-protected disk
    def after(): r("FLUSH", 0x5F, B=0xFF); r("FLUSH and forget", 0x5F, B=0xFF, DE=0xFF00)
    r("FFIRST", 0x40, DE=S("*.*"), IX=F1, swap=1); r("DELETE", 0x4D, DE=S("A.TXT")); r("FFIRST", 0x40, DE=S("*.*"), IX=F1); r("GETCD", 0x59, B=1, DE=0xD000); after()
    r("FFIRST", 0x40, DE=S("*.*"), IX=F1); [r(f"ATTR {n}", 0x50, A=1, HL=1, DE=S(n + ".TXT")) for n in "ABCDEF"]; after(); r("RENAME", 0x4E, DE=S("B.TXT"), HL=S("Q.TXT")); after()
    r("ATTR", 0x50, A=1, HL=1, DE=S("C.TXT")); after(); r("FTIME", 0x51, DE=S("D.TXT"), A=1, IX=1, HL=2); after(); r("CREATE N", 0x44, DE=S("N.TXT"), save=1); after(); r("CLOSE", 0x45, b=1); after()
    r("OPEN", 0x43, DE=S("E.TXT"), save=1); r("HDELETE", 0x52, b=1); after(); r("OPEN", 0x43, DE=S("F.TXT"), save=1); r("HATTR", 0x55, b=1, A=1, L=1); after(); r("HRENAME", 0x53, b=1, HL=S("R.TXT")); after(); r("CLOSE", 0x45, b=1); after()
    for what, fn, k in (("CONST", 0x0B, {}), ("CURDRV", 0x19, {}), ("GDATE", 0x2A, {}), ("CONOUT", 0x02, dict(E=0x2E)), ("DIRIO", 0x06, dict(E=0xFF)), ("SELDSK", 0x0E, dict(E=0)), ("FFIRST", 0x40, dict(DE=S("*.*"), IX=F1)), ("DPARM", 0x31, dict(DE=0xD000, L=1)), ("GETCD", 0x59, dict(B=1, DE=0xD000)), ("FORK", 0x60, {}), ("JOIN", 0x61, dict(B=1)), ("DSKRST", 0x0D, {})):
        r("DELETE", 0x4D, DE=S("A.TXT")); r(what, fn, **k); after()
    out["lazyid"] = out["lazy"][:]          # the same with a volume id
    r = new("lazyfib")                      # the same for calls that name the file by a block: which of them write what waits
    r("FFIRST", 0x40, DE=S("*.*"), IX=F1, swap=1)
    for what, fn, k in (("FNEXT", 0x41, dict(IX=F2)), ("OPEN", 0x43, dict(DE=F1)), ("ATTR", 0x50, dict(DE=F1, A=0)), ("ATTR := 1", 0x50, dict(DE=F1, A=1, HL=1)), ("FTIME", 0x51, dict(DE=F1, A=0)), ("RENAME", 0x4E, dict(DE=F1, HL=S("Q.TXT"))),
                        ("DELETE", 0x4D, dict(DE=F1)), ("MOVE", 0x4F, dict(DE=F1, HL=S("\\"))), ("WPATH", 0x5E, dict(DE=BUF)), ("FNEW", 0x42, dict(DE=S("N.TXT"), IX=F2)), ("CHDIR", 0x5A, dict(DE=F1)), ("FFIRST in it", 0x40, dict(DE=F1, HL=S("*.*"), IX=F2)),
                        ("CHDIR Z:, no name", 0x5A, dict(DE=("str", b"Z:\xffB\0"))), ("ATTR, no name", 0x50, dict(A=0, DE=("str", b"A:\xffB\0"))), ("OPEN, no name after a path", 0x43, dict(DE=("str", b"NODIR\\\xffB\0")))):
        r("FFIRST B.TXT", 0x40, DE=S("B.TXT"), IX=F1); r("FFIRST", 0x40, DE=S("*.*"), IX=F2); r("DELETE A", 0x4D, DE=S("A.TXT")); r(what, fn, **k); r("FLUSH", 0x5F, B=0xFF); r("FLUSH and forget", 0x5F, B=0xFF, DE=0xFF00)
    r = new("order")                        # in which order the changes go to the disk: dos2drv.py notes the sectors
    r("DELETE A", 0x4D, DE=S("A.TXT")); after(); r("CREATE N", 0x44, DE=S("N.TXT"), save=1); r("WRITE 100", 0x49, b=1, DE=0xC000, HL=100); r("CLOSE", 0x45, b=1); after()
    r("CREATE DD", 0x44, DE=S("DD"), B=0x10); after(); r("CREATE DD\\X", 0x44, DE=S("DD\\X"), save=1); r("WRITE 100", 0x49, b=1, DE=0xC000, HL=100); r("ENSURE", 0x46, b=1); r("WRITE 100", 0x49, b=1, DE=0xC000, HL=100); r("CLOSE", 0x45, b=1); after()
    r("OPEN N", 0x43, DE=S("N.TXT"), save=1); r("WRITE 10", 0x49, b=1, DE=0xC000, HL=10); r("OPEN B", 0x43, DE=S("B.TXT"), save=2); r("WRITE 10", 0x49, b=2, DE=0xC000, HL=10); r("CLOSE B", 0x45, b=2); r("CLOSE N", 0x45, b=1); after()
    r("OPEN N", 0x43, DE=S("N.TXT"), save=1); r("WRITE 3000", 0x49, b=1, DE=0xC000, HL=3000); r("CLOSE N", 0x45, b=1); after(); r("RENAME N", 0x4E, DE=S("N.TXT"), HL=S("Q.TXT")); after(); r("MOVE Q", 0x4F, DE=S("Q.TXT"), HL=S("\\DD")); after()
    r("OPEN Q", 0x43, DE=S("DD\\Q.TXT"), save=1); r("SEEK 100", 0x4A, b=1, A=0, DE=0, HL=100); r("WRITE 2048", 0x49, b=1, DE=0xC000, HL=2048); r("SEEK 700", 0x4A, b=1, A=0, DE=0, HL=700); r("READ 1500", 0x48, b=1, DE=0xD000, HL=1500); r("CLOSE", 0x45, b=1); after()
    r("OPEN Q", 0x43, DE=S("DD\\Q.TXT"), save=1); r("WRITE 512", 0x49, b=1, DE=0xC000, HL=512); r("READ 512", 0x48, b=1, DE=0xD000, HL=512); r("WRITE 100", 0x49, b=1, DE=0xC000, HL=100); r("READ 1000", 0x48, b=1, DE=0xD000, HL=1000); r("CLOSE", 0x45, b=1); after()
    r("DELETE Q", 0x4D, DE=S("DD\\Q.TXT")); after(); r("DELETE X", 0x4D, DE=S("DD\\X")); r("DELETE DD", 0x4D, DE=S("DD")); after()
    r = new("aborts")                       # what is still to be done after an aborted write: A.TXT of 5000 bytes, write protected
    r("OPEN A", 0x43, DE=S("A.TXT"), save=1); r("WRITE 100", 0x49, b=1, DE=0xC000, HL=100, swap=1); r("ENSURE", 0x46, b=1); r("CLOSE", 0x45, b=1); after()
    r("OPEN A", 0x43, DE=S("A.TXT"), save=1); r("WRITE 100", 0x49, b=1, DE=0xC000, HL=100); r("ENSURE", 0x46, b=1); r("ENSURE again", 0x46, b=1); r("CLOSE", 0x45, b=1); after()
    r("OPEN A", 0x43, DE=S("A.TXT"), save=1); r("SEEK 100", 0x4A, b=1, A=0, DE=0, HL=100); r("WRITE 2048", 0x49, b=1, DE=0xC000, HL=2048); r("SEEK +0", 0x4A, b=1, A=1, DE=0, HL=0); r("CLOSE", 0x45, b=1); after()
    r("OPEN A", 0x43, DE=S("A.TXT"), save=1); r("WRITE 2048", 0x49, b=1, DE=0xC000, HL=2048); r("SEEK +0", 0x4A, b=1, A=1, DE=0, HL=0); r("CLOSE", 0x45, b=1); after()
    r = new("lost")                         # an abort has undone the entry of a file that is open: write protected
    r("OPEN A", 0x43, DE=S("A.TXT"), save=1); r("CLOSE", 0x45, b=1); r("CREATE N", 0x44, DE=S("N.TXT"), save=1, swap=1); r("WRITE 2048", 0x49, b=1, DE=0xC000, HL=2048); r("CLOSE", 0x45, b=1); after()
    r("CREATE N", 0x44, DE=S("N.TXT"), save=1); r("WRITE 100", 0x49, b=1, DE=0xC000, HL=100); r("FLUSH", 0x5F, B=0xFF); r("WRITE 100", 0x49, b=1, DE=0xC000, HL=100); r("ENSURE", 0x46, b=1); r("CLOSE", 0x45, b=1); after()
    r("CREATE N", 0x44, DE=S("N.TXT"), save=1); r("FLUSH", 0x5F, B=0xFF); r("READ 10", 0x48, b=1, DE=0xD000, HL=10); r("HRENAME", 0x53, b=1, HL=S("R.TXT")); r("HDELETE", 0x52, b=1); r("CLOSE", 0x45, b=1); after()
    r("OPEN A", 0x43, DE=S("A.TXT"), save=1); r("HRENAME", 0x53, b=1, HL=S("R.TXT")); r("FLUSH", 0x5F, B=0xFF); r("WRITE 2048", 0x49, b=1, DE=0xC000, HL=2048); r("ENSURE", 0x46, b=1); r("CLOSE", 0x45, b=1); after()
    r = new("abjoin")                       # a process with changed files ends, and the disk is write protected: which files are still open?
    for join in (dict(b=4), dict(B=0)):     # its parent's JOIN, and the one that ends every process
        r("CREATE B", 0x44, DE=S("B.TXT"), save=2); r("CLOSE", 0x45, b=2); after(); r("FORK", 0x60, save=4)
        r("OPEN A", 0x43, DE=S("A.TXT"), save=1); r("WRITE 100", 0x49, b=1, DE=0xC000, HL=100); r("OPEN B", 0x43, DE=S("B.TXT"), save=2); r("WRITE 5", 0x49, b=2, DE=0xC000, HL=5, swap=1); r("JOIN", 0x61, **join)
        r("CONST", 0x0B, swap=1)
        if "B" in join:
            r("JOIN 0 again", 0x61, B=0)    # without it 2.20 has no handles after an aborted JOIN 0; ours has
        wait(); r("DELETE B", 0x4D, DE=S("B.TXT")); r("DELETE A", 0x4D, DE=S("A.TXT")); r("CREATE A", 0x44, DE=S("A.TXT"), save=1); r("CLOSE", 0x45, b=1); after(); r("FORK", 0x60, save=4); r("JOIN 0", 0x61, B=0)
    r = new("hentry")                       # calls that change the entry of an open file, with and without something written before
    for write in (1, 0):
        r("OPEN A", 0x43, DE=S("A.TXT"), save=1)
        for what, fn, k in (("HFTIME", 0x56, dict(A=1, IX=0x1234, HL=0x2821)), ("HFTIME get", 0x56, dict(A=0)), ("HATTR", 0x55, dict(A=1, L=0x20)), ("HATTR get", 0x55, dict(A=0)), ("HRENAME", 0x53, dict(HL=S("RA"[write] + ".TXT"))), ("HRENAME back", 0x53, dict(HL=S("A.TXT")))):
            if write:
                r("WRITE 10", 0x49, b=1, DE=0xC000, HL=10)
            r(what, fn, b=1, **k); r("ENSURE", 0x46, b=1)
        r("HFTIME", 0x56, b=1, A=1, IX=0x1234, HL=0x2821); r("CLOSE", 0x45, b=1); r("FFIRST", 0x40, DE=S("A.TXT"), IX=F1, show=F1); after()
    for name in ("badfat1", "badfat2", "badfat12"):     # the first sector of the first FAT, of the second, of both cannot be read
        r = new(name)
        r("ALLOC", 0x1B, E=1, swap=1); r("OPEN A.TXT", 0x43, DE=S("A.TXT"), save=1); r("READ 2048", 0x48, b=1, DE=0xD000, HL=2048); r("CLOSE", 0x45, b=1)
        r("CREATE N.TXT", 0x44, DE=S("N.TXT"), save=1); r("WRITE 100", 0x49, b=1, DE=0xC000, HL=100); r("CLOSE", 0x45, b=1); r("ALLOC", 0x1B, E=1)
        r("DELETE A.TXT", 0x4D, DE=S("A.TXT")); r("FLUSH and forget", 0x5F, B=0xFF, DE=0xFF00); r("ALLOC", 0x1B, E=1)
    r = new("small")                        # small pieces of a file, one sector after the other; and a read that cannot end, on a file with too short a chain
    r("CREATE N", 0x44, DE=S("N.TXT"), save=1); r("WRITE 600", 0x49, b=1, DE=0xC000, HL=600); r("WRITE 300", 0x49, b=1, DE=0xC000, HL=300); r("WRITE 300", 0x49, b=1, DE=0xC000, HL=300); r("SEEK 0", 0x4A, b=1, A=0, DE=0, HL=0)
    r("READ 10", 0x48, b=1, DE=0xD000, HL=10); r("SEEK 1100", 0x4A, b=1, A=0, DE=0, HL=1100); r("READ 10", 0x48, b=1, DE=0xD000, HL=10); r("WRITE 10", 0x49, b=1, DE=0xC000, HL=10); r("SEEK 500", 0x4A, b=1, A=0, DE=0, HL=500); r("WRITE 100", 0x49, b=1, DE=0xC000, HL=100)
    r("SEEK 412", 0x4A, b=1, A=0, DE=0, HL=412); r("WRITE to the end", 0x49, b=1, DE=0xC000, HL=100); r("SEEK 412", 0x4A, b=1, A=0, DE=0, HL=412); r("WRITE again", 0x49, b=1, DE=0xC000, HL=100)
    r("SEEK 0", 0x4A, b=1, A=0, DE=0, HL=0); r("READ to the end", 0x48, b=1, DE=0xD000, HL=512 - 1); r("READ 1", 0x48, b=1, DE=0xD000, HL=1); r("SEEK 0", 0x4A, b=1, A=0, DE=0, HL=0); r("READ again", 0x48, b=1, DE=0xD000, HL=10)
    r("CLOSE", 0x45, b=1); after(); r("OPEN BAD", 0x43, DE=S("BAD.TXT"), save=1); r("READ 100", 0x48, b=1, DE=0xD000, HL=100); r("READ 3000", 0x48, b=1, DE=0xD000, HL=3000); r("SEEK +0", 0x4A, b=1, A=1, DE=0, HL=0)
    r("SEEK 600", 0x4A, b=1, A=0, DE=0, HL=600); r("READ 100", 0x48, b=1, DE=0xD000, HL=100); r("SEEK +0", 0x4A, b=1, A=1, DE=0, HL=0); r("CLOSE", 0x45, b=1); after()
    r = new("abssec")                       # reading and writing sectors: when the kernel looks at the disk, and what waits in a buffer
    r("SETDTA", 0x1A, DE=0xD000); r("RDABS 14", 0x2F, DE=14, HL=0x0100); r("RDABS 14", 0x2F, DE=14, HL=0x0100); wait(); r("RDABS 14, later", 0x2F, DE=14, HL=0x0100); r("FLUSH and forget", 0x5F, B=0xFF, DE=0xFF00); r("RDABS 14", 0x2F, DE=14, HL=0x0100)
    r("OPEN SECOND, swapped", 0x43, DE=S("SECOND.TXT"), A=1, swap=1); wait(); r("RDABS 7", 0x2F, DE=7, HL=0x0100, swap=1); r("OPEN SECOND", 0x43, DE=S("SECOND.TXT"), A=1)
    r("CREATE", 0x44, DE=S("N.TXT"), save=1); r("RDABS 7", 0x2F, DE=7, HL=0x0100); r("WRITE 10", 0x49, b=1, DE=0xC000, HL=10); r("RDABS 700", 0x2F, DE=700, HL=0x0100); r("WRABS 700", 0x30, DE=700, HL=0x0100)
    r("RDABS 1500", 0x2F, DE=1500, HL=0x0100); r("RDABS 1439", 0x2F, DE=1439, HL=0x0200); r("CLOSE", 0x45, b=1); after()
    r = new("fromfile")                     # what "console status" and the other character functions say while the input comes from a file
    r("CREATE", 0x44, DE=S("I.TXT"), save=1); r("WRITE 5", 0x49, b=1, DE=0xC000, HL=5); r("SEEK 0", 0x4A, b=1, A=0); r("CLOSE 0", 0x45, B=0); r("DUP", 0x47, b=1)
    for what, fn in (("CONST", 0x0B), ("DIRIO", 6), ("CONST", 0x0B), ("INNOE", 8), ("CONST", 0x0B), ("DIRIN", 7), ("INNOE", 8), ("DIRIO", 6), ("CONST at the end", 0x0B)):
        r(what, fn, E=0xFF)
    r("CLOSE 0", 0x45, B=0); r("OPEN CON", 0x43, DE=S("CON"), A=0); r("CONST", 0x0B)
    r = new("fibfail")                      # what a search that finds nothing leaves in an empty file info block
    for what, fn, k in (("FFIRST the volume name", 0x40, dict(DE=S("A:"), B=8)), ("FFIRST a missing name", 0x40, dict(DE=S("Q*"))), ("FFIRST a missing directory", 0x40, dict(DE=S("X\\Q"))), ("FFIRST a bad drive", 0x40, dict(DE=S("G:*.*"))),
                        ("FFIRST a bad name", 0x40, dict(DE=S("A|B"))), ("FNEW a bad name", 0x42, dict(DE=S("A|B"))), ("FNEW a missing directory", 0x42, dict(DE=S("X\\Q")))):
        r("SETDTA", 0x1A, DE=F1); r("RDABS an empty sector", 0x2F, DE=700, HL=0x0100); r(what, fn, IX=F1, show=F1, **k); r("FNEXT", 0x41, IX=F1, show=F1)
    r = new("forks")                        # 2.20 goes on to 67, where its memory ends
    for i in range(17):
        r(f"FORK {i + 1}", 0x60)
    r("JOIN 0", 0x61, B=0); r("FORK", 0x60)
    a, b = ("str", b"A" * 256), ("str", b"B" * 256)
    r = new("grown")                        # a directory that grows into the clusters of a deleted file, and one that is exactly full
    r("CREATE X", 0x44, DE=S("X"), save=1); r("WRITE", 0x49, b=1, DE=a, HL=256); r("WRITE", 0x49, b=1, DE=a, HL=256); r("WRITE", 0x49, b=1, DE=a, HL=256); r("CLOSE", 0x45, b=1); r("DELETE X", 0x4D, DE=S("X"))
    r("CREATE D", 0x44, DE=S("D"), B=0x10)
    for i in range(30):
        r(f"CREATE D\\F{i:02}", 0x44, DE=S(f"D\\F{i:02}"), save=1); r("CLOSE", 0x45, b=1)
    r("FFIRST F29", 0x40, DE=S("D\\F29"), IX=F1); r("FNEXT", 0x41, IX=F1); r("FFIRST in D", 0x40, DE=S("D\\*.*"), IX=F1)
    for i in range(32):
        r("FNEXT", 0x41, IX=F1, show=F1)
    r("CREATE one more", 0x44, DE=S("D\\G"), save=1); r("CLOSE", 0x45, b=1); r("FFIRST F29", 0x40, DE=S("D\\F29"), IX=F1); r("FNEXT", 0x41, IX=F1); r("FFIRST not F*", 0x40, DE=S("D\\?????"), IX=F1, show=F1); r("FNEXT", 0x41, IX=F1)
    r = new("deep")                         # a current directory and a path as long as they may be, and longer
    for i in range(9):
        r(f"CREATE directory, level {i + 1}", 0x44, DE=S("ABCDEFGH"), B=0x10); r("CHDIR", 0x5A, DE=S("ABCDEFGH")); r("GETCD", 0x59, DE=BUF, show=BUF)
    r("CREATE a short one", 0x44, DE=S("I"), B=0x10); r("CHDIR", 0x5A, DE=S("I")); r("GETCD", 0x59, DE=BUF, show=BUF); r("CREATE a file", 0x44, DE=S("FILE.TXT"), save=1); r("CLOSE", 0x45, b=1)
    r("CHDIR to the root", 0x5A, DE=S("\\"))
    deep = "\\ABCDEFGH" * 7
    for p in (deep, deep + "\\A", deep + "\\ABCDEFGH", deep + "\\FILE.TXT", deep[1:] + "\\A", "A:" + deep, "A:" + deep + "\\A", deep + "\\.\\A"):
        r(f"ATTR of a path of {len(p)}", 0x50, DE=S(p), A=0); r("CREATE directory there", 0x44, DE=S(p + "X"), B=0x10); r("CHDIR to it", 0x5A, DE=S(p)); r("GETCD", 0x59, DE=BUF, show=BUF); r("CHDIR to the root", 0x5A, DE=S("\\"))
    r("CHDIR to level 6", 0x5A, DE=S(deep[:54])); r("MOVE a directory down", 0x4F, DE=S("ABCDEFGH"), HL=S(deep[:9])); r("FFIRST", 0x40, DE=S("*.*"), B=0x10, IX=F1, show=F1)
    r = new("wpathfib")                     # the whole path string after searches in the directory of a file info block
    for p in ("D", "E", "D\\DD", "D\\DD\\D3"):
        r(f"CREATE directory {p}", 0x44, DE=S(p), B=0x10)
    for p in ("D\\F1", "D\\DD\\G1", "E\\H1"):
        r(f"CREATE {p}", 0x44, DE=S(p), save=1); r("CLOSE", 0x45, b=1)

    def inside(p, x=F1, y=F2):
        r(f"FFIRST {p!r} in the block", 0x40, DE=x, HL=S(p), B=0x10, IX=y, show=y); r("WPATH", 0x5E, DE=BUF, show=BUF)
    r("FFIRST D", 0x40, DE=S("D"), B=0x10, IX=F1); inside("F*"); inside("G*"); inside("DD"); inside("G*", F2, F1); inside("D3", F2, F1); inside("", F1, F2)
    r("FFIRST D", 0x40, DE=S("D"), B=0x10, IX=F1); r("OPEN E\\H1", 0x43, DE=S("E\\H1"), save=1); r("CLOSE", 0x45, b=1); inside("F*"); inside("DD"); r("GETCD", 0x59, DE=BUF, show=BUF); r("WPATH", 0x5E, DE=BUF, show=BUF); inside("DD"); inside("Q")
    r("FFIRST D*", 0x40, DE=S("D*"), B=0x10, IX=F1); r("WPATH", 0x5E, DE=BUF, show=BUF); inside("F*")
    r("FFIRST D", 0x40, DE=S("D"), B=0x10, IX=F1)
    for i in range(6):
        inside("*")
    r("GETCD", 0x59, DE=BUF, show=BUF); inside("Q")
    r = new("pathlen")                      # how long the whole path may be, per call, in a directory of 53 characters
    for i in range(6):
        r("CREATE directory", 0x44, DE=S("ABCDEFGH"), B=0x10); r("CHDIR", 0x5A, DE=S("ABCDEFGH"))
    for p in ("ABCDEFGH.", "ABCDEF.GH", "ABCDEFG.H", "ABCDEFG.HI", "ABCDEFGH.I", "ABCDEFGH.IJK"):
        r(f"CREATE {p}", 0x44, DE=S(p), save=1); r("CLOSE", 0x45, b=1); r("WPATH", 0x5E, DE=BUF, show=BUF); r(f"OPEN {p}", 0x43, DE=S(p), save=1); r("CLOSE", 0x45, b=1); r(f"ATTR {p}", 0x50, DE=S(p), A=0)
    for p in ("*", "A*", "*.A", "*.*", "", "ABCDEF.G?", "ABCDEFG.H?", "ABCDE*.H", "Q", "ABCDEFGH.IJ"):
        r(f"FFIRST {p!r}", 0x40, DE=S(p), IX=F1, show=F1); r("WPATH", 0x5E, DE=BUF, show=BUF); r("FNEXT", 0x41, IX=F1, show=F1); r("WPATH", 0x5E, DE=BUF, show=BUF)
    r("RENAME to a longer one", 0x4E, DE=S("ABCDEF.GH"), HL=S("ABCDEFGH.IJK")); r("FFIRST volume", 0x40, DE=S(""), B=8, IX=F1); r("FNEW", 0x42, DE=S("Q???????.???"), HL=S("ABCDEFGH.IJK"), IX=F1, show=F1); r("WPATH", 0x5E, DE=BUF, show=BUF)
    r("CREATE at the root, moved here", 0x44, DE=S("\\ABCDEFGH.IJK"), save=1); r("CLOSE", 0x45, b=1); r("MOVE it here", 0x4F, DE=S("\\ABCDEFGH.IJK"), HL=S("")); r("CHDIR ..", 0x5A, DE=S("..")); r("FFIRST from above", 0x40, DE=S("ABCDEFGH\\*.*"), IX=F1, show=F1); r("FFIRST *.*", 0x40, DE=S("*.*"), B=0x10, IX=F1, show=F1); r("RENAME the directory to a longer name", 0x4E, DE=S("ABCDEFGH"), HL=S("ABCDEFGH.IJK")); r("CHDIR to it", 0x5A, DE=S("ABCDEFGH.IJK")); r("GETCD", 0x59, DE=BUF, show=BUF); r("OPEN there", 0x43, DE=S("ABCDEF.GH"), save=1); r("CLOSE", 0x45, b=1)
    r = new("wpath")                        # the whole path string after a search that is not the last one, and of a directory that changed
    for p in ("D", "E", "D\\DD"):
        r(f"CREATE directory {p}", 0x44, DE=S(p), B=0x10)
    for p in ("D\\F1", "D\\F2", "D\\F3", "D\\DD\\G1", "D\\DD\\G2", "E\\H1"):
        r(f"CREATE {p}", 0x44, DE=S(p), save=1); r("CLOSE", 0x45, b=1); r("WPATH", 0x5E, DE=BUF, show=BUF)
    r("FFIRST D\\F*", 0x40, DE=S("D\\F*"), IX=F1); r("WPATH", 0x5E, DE=BUF, show=BUF); r("OPEN E\\H1", 0x43, DE=S("E\\H1"), save=1); r("CLOSE", 0x45, b=1); r("WPATH", 0x5E, DE=BUF, show=BUF); r("FNEXT in D", 0x41, IX=F1); r("WPATH", 0x5E, DE=BUF, show=BUF)
    r("FFIRST D, a directory", 0x40, DE=S("D"), B=0x10, IX=F1); r("CHDIR E", 0x5A, DE=S("E")); r("WPATH", 0x5E, DE=BUF, show=BUF); r("FFIRST in that block", 0x40, DE=F1, HL=S("F*"), IX=F2); r("WPATH", 0x5E, DE=BUF, show=BUF); r("FNEXT", 0x41, IX=F2); r("WPATH", 0x5E, DE=BUF, show=BUF); r("OPEN by it", 0x43, DE=F2, save=1); r("WPATH", 0x5E, DE=BUF, show=BUF); r("CLOSE", 0x45, b=1); r("WPATH", 0x5E, DE=BUF, show=BUF)
    r("OPEN what is not there", 0x43, DE=S("\\D\\NO")); r("WPATH", 0x5E, DE=BUF, show=BUF); r("OPEN through nowhere", 0x43, DE=S("\\NO\\X")); r("WPATH", 0x5E, DE=BUF, show=BUF); r("ATTR ..\\D\\.\\DD\\..\\F1", 0x50, DE=S("..\\D\\.\\DD\\..\\F1"), A=0); r("WPATH", 0x5E, DE=BUF, show=BUF); r("ATTR .", 0x50, DE=S("."), A=0); r("WPATH", 0x5E, DE=BUF, show=BUF); r("ATTR ..", 0x50, DE=S(".."), A=0); r("WPATH", 0x5E, DE=BUF, show=BUF); r("ATTR ..\\D\\DD\\..", 0x50, DE=S("..\\D\\DD\\.."), A=0); r("WPATH", 0x5E, DE=BUF, show=BUF)
    r("CHDIR \\D\\DD", 0x5A, DE=S("\\D\\DD")); r("FFIRST G*", 0x40, DE=S("G*"), IX=F1); r("RENAME D", 0x4E, DE=S("\\D"), HL=S("DNEW")); r("WPATH", 0x5E, DE=BUF, show=BUF); r("GETCD", 0x59, DE=BUF, show=BUF); r("FNEXT", 0x41, IX=F1); r("WPATH", 0x5E, DE=BUF, show=BUF); r("OPEN by it", 0x43, DE=F1, save=1); r("CLOSE", 0x45, b=1)
    r("CHDIR \\DNEW\\DD", 0x5A, DE=S("\\DNEW\\DD")); r("MOVE DD to the root", 0x4F, DE=S("\\DNEW\\DD"), HL=S("\\")); r("WPATH", 0x5E, DE=BUF, show=BUF); r("GETCD", 0x59, DE=BUF, show=BUF); r("CHDIR DD", 0x5A, DE=S("\\DD")); r("DELETE a file", 0x4D, DE=S("G1")); r("WPATH", 0x5E, DE=BUF, show=BUF); r("DELETE another", 0x4D, DE=S("G2")); r("DELETE the current directory", 0x4D, DE=S("\\DD")); r("GETCD", 0x59, DE=BUF, show=BUF); r("WPATH", 0x5E, DE=BUF, show=BUF)
    r("CHDIR E", 0x5A, DE=S("E")); r("RENAME E, the current directory", 0x4E, DE=S("\\E"), HL=S("ENEW")); r("GETCD", 0x59, DE=BUF, show=BUF)
    r = new("moves")                        # a MOVE or RENAME that fails leaves the current directory as it is
    for p in ("A", "B", "B\\A", "A\\C"):
        r(f"CREATE directory {p}", 0x44, DE=S(p), B=0x10)
    for p, q, fn in (("\\A", "\\B", 0x4F), ("\\A", "\\A\\C", 0x4F), ("\\A", "\\NOPE", 0x4F), ("\\A", "B", 0x4E), ("\\A", "A", 0x4E), ("\\A", "\\", 0x4F), ("\\A", "D", 0x4E), ("\\B", "\\D", 0x4F)):
        r("CHDIR", 0x5A, DE=S(p)); r(("MOVE " if fn == 0x4F else "RENAME ") + p + " to " + q, fn, DE=S(p), HL=S(q)); r("GETCD", 0x59, DE=BUF, show=BUF); r("CHDIR to the root", 0x5A, DE=S("\\"))
    r = new("lastcluster")                  # a "make directory" that finds no room, with one cluster free
    r("CREATE BIG", 0x44, DE=S("BIG"), save=1); r("CREATE S", 0x44, DE=S("S"), B=0x10)
    for i in range(30):
        r(f"CREATE S\\F{i:02}", 0x44, DE=S(f"S\\F{i:02}"), save=2); r("CLOSE", 0x45, b=2)
    r("SEEK", 0x4A, b=1, A=0, DE=0x000B, HL=0x0000)
    r("WRITE 1 there", 0x49, b=1, DE=a, HL=1); r("ALLOC", 0x1B, DE=1)
    for i in range(3):
        r("CREATE a file", 0x44, DE=S(f"G{i}"), save=2); r("WRITE 1", 0x49, b=2, DE=a, HL=1); r("CLOSE", 0x45, b=2)
    r("ALLOC", 0x1B, DE=1); r("CREATE directory in S, which is full", 0x44, DE=S("S\\N"), B=0x10); r("ALLOC", 0x1B, DE=1); r("CREATE directory in the root", 0x44, DE=S("N"), B=0x10); r("ALLOC", 0x1B, DE=1); r("CREATE another", 0x44, DE=S("O"), B=0x10); r("CREATE a file in S", 0x44, DE=S("S\\X")); r("ALLOC", 0x1B, DE=1)
    r = new("setenv")                       # an environment item that does not fit leaves the old one
    r("SENV Q", 0x6C, HL=S("Q"), DE=S("1")); long = S("V" * 250)
    for i in range(45):                     # full, how many it takes depends on the machine's memory
        r(f"SENV N{i}", 0x6C, HL=S(f"N{i}"), DE=long, quiet=1)
    for n in (120, 60, 30, 15, 7, 3, 1, 1):
        r("SENV", 0x6C, HL=S(f"M{n}"), DE=S("M" * n), quiet=1)
    for n in "RSTUVWX":
        r("SENV", 0x6C, HL=S(n), DE=S("1"), quiet=1)
    r("SENV Q, too long", 0x6C, HL=S("Q"), DE=long); r("GENV Q", 0x6B, HL=S("Q"), B=255, DE=BUF, show=BUF); r("SENV Z", 0x6C, HL=S("Z"), DE=S("1"))
    r("SENV N0, as long", 0x6C, HL=S("N0"), DE=S("W" * 250)); r("GENV N0", 0x6B, HL=S("N0"), B=255, DE=BUF, show=BUF); r("SENV N1, 100", 0x6C, HL=S("N1"), DE=S("W" * 100)); r("SENV N1, empty", 0x6C, HL=S("N1"), DE=S("")); r("GENV N1", 0x6B, HL=S("N1"), B=255, DE=BUF, show=BUF); r("SENV N2, 100", 0x6C, HL=S("N2"), DE=S("X" * 100)); r("GENV N2", 0x6B, HL=S("N2"), B=255, DE=BUF, show=BUF); r("SENV N3, 254", 0x6C, HL=S("N3"), DE=S("Y" * 254)); r("GENV N3", 0x6B, HL=S("N3"), B=255, DE=BUF, show=BUF)
    r("SENV N2, 250", 0x6C, HL=S("N2"), DE=S("Z" * 250)); r("GENV N2", 0x6B, HL=S("N2"), B=255, DE=BUF, show=BUF)
    r = new("abortmark")                    # after an aborted error in a directory: is the next one, in a file, still marked as the system's?
    r("CREATE A.TXT", 0x44, DE=S("A.TXT"), save=1); r("WRITE", 0x49, b=1, DE=0xC000, HL=9000); r("CLOSE", 0x45, b=1); r("CREATE directory", 0x44, DE=S("D"), B=0x10); r("OPEN A.TXT", 0x43, DE=S("A.TXT"), save=1); r("READ 10", 0x48, b=1, DE=0xD000, HL=10); r("FFIRST, no disk", 0x40, DE=S("D\\*.*"), IX=F1, eject=1)
    r("SEEK 4000", 0x4A, b=1, A=0, HL=4000); r("READ 10", 0x48, b=1, DE=0xD000, HL=10); r("FFIRST again", 0x40, DE=S("D\\*.*"), IX=F1); r("READ 2048", 0x48, b=1, DE=0xD000, HL=2048); r("SEEK 8000", 0x4A, b=1, A=0, HL=8000); r("READ 10", 0x48, b=1, DE=0xD000, HL=10)
    r = new("handles")                      # every handle in use, then another process, which 2.20 still gives handles and ours not
    r("CREATE A.TXT", 0x44, DE=S("A.TXT"), save=1); r("WRITE", 0x49, b=1, DE=a, HL=10); r("CLOSE", 0x45, b=1)
    for i in range(60):
        r("OPEN NUL", 0x43, DE=S("NUL"), A=0)
    r("FORK", 0x60, save=4); r("OPEN NUL", 0x43, DE=S("NUL"), quiet=1); r("OPEN A.TXT", 0x43, DE=S("A.TXT"), save=2, quiet=1); r("READ", 0x48, b=2, DE=BUF, HL=10, quiet=1); r("FFIRST", 0x40, DE=S("*.*"), IX=F1, show=F1); r("JOIN", 0x61, b=4); r("FFIRST", 0x40, DE=S("*.*"), IX=F1, show=F1); r("CLOSE 20", 0x45, B=20); r("OPEN A.TXT", 0x43, DE=S("A.TXT"), save=2); r("READ", 0x48, b=2, DE=BUF, HL=10, show=BUF)
    for v in out.values():
        v[:0] = [("SDATE 1990-01-02", 0x2B, dict(HL=1990, DE=0x0102)), ("STIME 03:04:00", 0x2D, dict(HL=0x0304))]
        v.append(("FLUSH", 0x5F, dict(B=0xFF)))
    for name, flags in (("chars", 0), ("volchars", 8)):
        r = new(name)
        for c in range(256):
            r(f"CHKCHR {c:02X} flags {flags}", 0x5D, DE=flags * 256 + c)
    return out


def image(data):
    """What is on the disk after a set, by our own reading of FAT12 (ECMA-107): every file, and every fault"""
    fat, faults, used, two = data[512:512 * 4], [], {}, data[512 * 4:512 * 7]
    if fat != two:
        faults.append("the FATs differ at " + " ".join(f"{c}:{fat[c * 3 // 2] | fat[c * 3 // 2 + 1] << 8:04X}/{two[c * 3 // 2] | two[c * 3 // 2 + 1] << 8:04X}" for c in range(715) if fat[c * 3 // 2:c * 3 // 2 + 2] != two[c * 3 // 2:c * 3 // 2 + 2]))

    def entry(c):
        v = fat[c * 3 // 2] | fat[c * 3 // 2 + 1] << 8
        return v >> 4 if c & 1 else v & 0xFFF

    def chain(c, who):
        out = []
        while 2 <= c <= 714 and c not in used:
            used[c] = who
            out.append(c)
            c = entry(c)
        if c < 0xFF8 and out or not out and c:
            faults.append(f"{who}: the chain ends in {c:03X}")
        return out

    def cluster(c):
        return data[512 * (14 + (c - 2) * 2):512 * (16 + (c - 2) * 2)]
    lines = []

    def walk(raw, where, own, parent):
        for i in range(0, len(raw), 32):
            e = raw[i:i + 32]
            if e[0] == 0:
                break
            if e[0] == 0xE5:
                lines.append(f"      disk: {where}(deleted) {e[:22].hex(' ')} time {e[24:].hex(' ')}")
                continue
            name = e[:8].decode("latin-1").rstrip() + ("." + e[8:11].decode("latin-1").rstrip() if e[8:11] != b"   " else "")
            c, size = struct.unpack_from("<HI", e, 26)
            if name in (".", "..") and own is not None:
                if c != (own if name == "." else parent) or i != (0 if name == "." else 32):
                    faults.append(f"{where}{name} points to {c}")
                continue
            ch = chain(c, where + name)
            body = b"".join(cluster(x) for x in ch)
            lines.append(f"      disk: {where}{name} attributes {e[11]:02X} date {e[24] | e[25] << 8:04X} size {size}, clusters {ch[0] if ch else 0}+{len(ch)}" + (f" written {zlib.crc32(body[:2560] + body[5000:5009] + body[65520:65529]):08X}" if name == "KEEP" else ""))
            if e[11] & 0x10:
                walk(body, where + name + "\\", c, own or 0)
            elif not e[11] & 8 and len(ch) != (size + 1023) // 1024:
                faults.append(f"{where}{name}: {len(ch)} clusters for {size} bytes")
    walk(data[512 * 7:512 * 14], "", None, None)
    lost = [c for c in range(2, 715) if entry(c) and c not in used]
    if lost:
        faults.append(f"{len(lost)} lost clusters, from {lost[0]}")
    return lines + [f"      disk: sector 1000 {data[512000:512009].hex(' ')}", f"      disk: volume id area {data[0x26:0x2B].hex(' ')}"] + ["      DISK FAULT: " + x for x in faults or ["none"]]


TCL_DEVICES = r"""
set throttle off
set ::o [open {%(out)s} w]
proc hex {a n} { binary scan [debug read_block memory $a $n] H* h; return $h }
proc row {} { puts $::o "[hex %(rec)d %(reslen)d] [hex %(fib1)d 26] [hex %(fib2)d 26] [hex %(buf)d 256]" }
proc cells {} { set s "CELLS HIMEM=[hex 0xFC4A 2]"; foreach {a n} {0xF1C9 0 0xF323 2 0xF325 2 0xF341 4 0xF348 1 0xF37D 1 0xFB20 1 0xFB21 8 0xFFCA 1} { if {$n} { append s [format " %%04X=%%s" $a [hex $a $n]] } }; puts $::o $s }
proc bye {why} { catch { puts $::o "CHPUT $::ch" }; catch { puts $::o "SCREEN [string map {\n /} [get_screen]]" }; puts $::o $why; close $::o; exit }
set ::n 0; array set ::keys {%(keys)s}
debug set_bp %(rowdone)d {} {row; incr ::n; if {[info exists ::keys($::n)]} {__key [subst -nocommands -novariables $::keys($::n)]}}
debug set_bp %(alldone)d {} {after time 1 {bye END}}
catch { set printerlogfilename {%(prn)s}; plug printerport logger }
if {%(chput)d} { set ::ch ""; debug set_bp 0x00A2 {[pc_in_slot 0 X X] && $::n > 0} { append ::ch [format %%02x [reg A]] } }
after time 15 {cells}
after time 16 {__key "\r"}
after time 18 {__key "CLEAR 200,&HBFFF\r"}
after time 20 { set f [open {%(prog)s} rb]; debug write_block memory 0xC000 [read $f]; close $f; __key "CLS:DEFUSR=&HC000:A=USR(0)\r" }
after time 60 {bye TIMEOUT}
"""
TCL_ROM = r"""
set throttle off
set ::o [open {%(out)s} w]; set ::n 0; set ::d2 0; set ::t [open {%(out)s.t} w]
proc hex {a n} { binary scan [debug read_block memory $a $n] H* h; return $h }
proc row {} {
  puts $::o "[hex %(rec)d %(reslen)d] [hex %(fib1)d 26] [hex %(fib2)d 26] [hex %(buf)d 256]"
  puts $::t [machine_info time]; flush $::t
  if {[info exists ::look($::n)]} { set s MEM; foreach {a n} $::look($::n) { append s " [hex $a $n]" }; puts $::o $s }
  incr ::n; pokes
  if {$::n > %(rowcount)d} { bye "RUNAWAY" }
  if {$::n == %(eject)d} { diska eject }
  if {[lsearch {%(swap)s} $::n] >= 0} { set ::d2 [expr {!$::d2}]; diska [lindex {{%(dsk)s} {%(dsk2)s}} $::d2] }
}
proc bye {why} { puts $::o $why; close $::o; exit }
array set ::look {%(look)s}; array set ::poke {%(poke)s}
proc pokes {} { if {[info exists ::poke($::n)]} { foreach {a h} $::poke($::n) { debug write_block memory $a [binary format H* $h] } } }
debug set_bp %(rowdone)d {} {row}
debug set_bp %(alldone)d {} {bye END}
after time 16 {diska {%(dsk)s}}
after time 17 {__key "\r"}
after time 19 {__key "CLEAR 200,&HBFFF\r"}
after time 21 { pokes; set f [open {%(prog)s} rb]; debug write_block memory 0xC000 [read $f]; close $f; __key "CLS:DEFUSR=&HC000:A=USR(0)\r" }
after time 200 {bye "TIMEOUT: [string map {\n /} [string trim [get_screen]]]"}
"""
TCL = r"""
set throttle off
set ::o [open {%(out)s} w]; set ::n 0
proc hex {a n} { binary scan [debug read_block memory $a $n] H* h; return $h }
proc row {} {
  puts $::o "[hex %(rec)d %(reslen)d] [hex %(fib1)d 26] [hex %(fib2)d 26] [hex %(buf)d 256]"
  incr ::n
  if {$::n == %(eject)d} { diska eject }
}
proc bye {why} { puts $::o $why; close $::o; exit }
debug set_bp %(rowdone)d {} {row}
debug set_bp %(alldone)d {} {bye END}
after time 16 {diska {%(dsk)s}}
after time 17 {__key "\r"}
after time 19 {__key "CLEAR 200,&HBFFF\r"}
after time 21 {__key "BLOAD\"A:DOS2CALL.BIN\",R\r"}
after time 100 {bye "TIMEOUT: [string map {\n /} [string trim [get_screen]]]"}
"""


VIA = 0        # 3: call $F37A


def build(table=None, waits=0):
    td = tempfile.mkdtemp(prefix="dos2calls_")
    out, sym = os.path.join(td, "b"), os.path.join(td, "s")
    p = subprocess.run([os.environ.get("PASMO", "pasmo"), "-E", f"WAITS={waits}", "-E", f"VIA={VIA}", os.path.join(HERE, "dos2calls.asm"), out, sym], capture_output=True, text=True)
    if p.returncode:
        raise SystemExit("pasmo: " + p.stdout + p.stderr)
    syms = {x.split()[0]: int(x.split()[2].rstrip("H"), 16) for x in open(sym) if len(x.split()) > 2}
    table = table or rows()
    strings, at = b"", {}
    base = syms["rows"] + 12 * len(table) + 1

    def val(v):
        nonlocal strings
        if isinstance(v, int):
            return v
        if isinstance(v, str):
            return syms[v]
        if v[1] not in at:
            at[v[1]] = base + len(strings)
            strings += v[1]
        return at[v[1]] + (v[2] if len(v) > 2 else 0)
    data = b""
    for _, fn, k in table:
        data += struct.pack("<BBBBHHHBB", fn, k.get("A", 0), k.get("B", 0), 2 * k.get("wait", 0), val(k.get("DE", 0)), val(k.get("HL", 0)), val(k.get("IX", 0x1111)),
                            k.get("b", 0), k.get("save", 0))
    body = open(out, "rb").read() + data + b"\xFF" + strings
    end = 0xC000 + len(body) - 1
    if end >= 0xDC00:
        raise SystemExit(f"dos2calls: the program ends at {end:04X}, too near Disk BASIC's own area")
    return b"\xFE" + struct.pack("<HHH", 0xC000, end, 0xC000) + body, syms, table


def shown(name, data, fn):
    if name == BUF:
        if fn in ASCIIZ and 0 in data:
            return f"buffer = {data[:data.index(0)].decode('latin-1')!r} + zero"
        n = len(data.rstrip(b"\xEE"))
        d = data[:n]
        z = d.find(b"\0")
        if z >= 0 and not any(d[z + 1:]) and all(32 <= c < 127 for c in d[:z]):
            return f"buffer = {d[:z].decode()!r} + {n - z} zero"
        if d and all(32 <= c < 127 for c in d):
            return f"buffer = {d.decode()!r}"
        return "buffer = " + (d.hex(" ") if d else "untouched")
    size, clus = struct.unpack_from("<I", data, 21)[0], struct.unpack_from("<H", data, 19)[0]
    date = struct.unpack_from("<H", data, 17)[0]
    return (f"{name} = {data[0]:02X} {data[1:14].split(bytes(1))[0].decode('latin-1')!r} attributes {data[14]:02X} date {1980 + (date >> 9)}-{date >> 5 & 15:02}-{date & 31:02}"
            f" cluster {clus} size {size} drive {data[25]}")


TIMES = None        # with --time: per set the emulated seconds from its first row to its last, and the slowest rows


def memory(table):
    """for the Tcl part: what goes into memory before a row, and what is read after it. Of a file control block never its internal bytes, 18h-1Fh"""
    look = " ".join(f"{i} {{{k['fcb']} 24 {k['fcb'] + 32} 5" + (f" {0x9400} {k['data'] + 16}" if k.get("data") else "") + "}" for i, (_, _, k) in enumerate(table) if "fcb" in k)
    return {"look": look, "poke": " ".join(f"{i} {{" + " ".join(f"{a} {v.hex()}" for a, v in k["poke"]) + "}" for i, (_, _, k) in enumerate(table) if k.get("poke"))}


def run(args, devices=False, rom=False, which=None, table=None, extra="", rows_=None, blocks=None, logs=None):
    """LOGS: gets the lines that EXTRA writes. -> the answers as lines; with TABLE, rows of the caller's own and EXTRA Tcl, the lines and each row's time. BLOCKS: rows of dos2fcb.py, on the disk of set WHICH"""
    own = table
    prog, syms, table = build(blocks if blocks else table if table else rows_ if rows_ else device_rows() if devices else sets()[which] if which else None, waits=int(bool(rows_)))
    td = tempfile.mkdtemp(prefix="dos2calls_")
    img = bytearray(open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read())
    fat12_add(img, "DOS2CALL", "BIN", prog)
    if which == "swapsame":
        fat12_add(img, "ONLY1", "TXT", b"one")
    dsk, out, tcl = (os.path.join(td, x) for x in ("d.dsk", "o", "t.tcl"))
    if which in ("volid", "undel", "undel2", "swapid", "swapsame", "lazyid"):
        img[0x20:0x2B] = b"VOL_ID\0\x12\x34\x56\x78"
    open(dsk, "wb").write(img)
    dsk2 = os.path.join(td, "d2.dsk")       # the other disk, for the sets that swap them
    img = bytearray(open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read())
    fat12_add(img, "SECOND", "TXT", b"another disk " * 100)
    if which == "swapsame":
        img[0x20:0x2B] = b"VOL_ID\0\x12\x34\x56\x78"
    if which == "swapid":
        img[0x20:0x2B] = b"VOL_ID\0\x55\x55\x55\x55"
    if which in ("lazy", "lazyid", "lazyfib", "order", "small", "hentry"):
        img = bytearray(open(dsk, "rb").read())
        for n in "ABCDEF":
            fat12_add(img, n, "TXT", bytes(range(100)))
        if which == "small":                # its size says 1424 KB sectors further than the disk goes: its first cluster is the last one, and the size 5000
            fat12_add(img, "BAD", "TXT", bytes(range(250)) * 20)
            at = img.index(b"BAD     TXT") + 26
            first = int.from_bytes(img[at:at + 2], "little")
            for i in range(first, first + 4):           # cluster I goes on in I + 1; the second one points behind the disk's end
                nxt = i + 1 if i != first else 0x7F0
                for fat in (512, 512 * 4):
                    o = fat + i * 3 // 2
                    v = img[o] | img[o + 1] << 8
                    v = (v & 0xF000 | nxt) if not i & 1 else (v & 0x000F | nxt << 4)
                    img[o], img[o + 1] = v & 255, v >> 8
        open(dsk, "wb").write(img)
    bad = {"badfat1": {1}, "badfat2": {4}, "badfat12": {1, 4}}.get(which)
    if bad:                                  # the same disk twice, the second one with sectors that cannot be read
        img = bytearray(open(dsk, "rb").read())
        fat12_add(img, "A", "TXT", bytes(range(200)) * 25)
        open(dsk, "wb").write(img)
        img, dsk2 = dskierr_probe.dmk(img, bad), dsk2[:-3] + "dmk"
    if which in ("ioerr", "aborts", "lost", "abjoin"):         # the same disk twice, the second one write protected
        img = bytearray(open(dsk, "rb").read())
        fat12_add(img, "A", "TXT", bytes(range(200)) * 25)
        open(dsk, "wb").write(img)
    open(dsk2, "wb").write(img)
    os.chmod(dsk2, 0o444 if which in ("ioerr", "aborts", "lost", "abjoin", "lazy", "lazyid", "lazyfib") else 0o644)
    reslen = syms["recend"] - syms["rec"]
    prn, loose = os.path.join(td, "prn"), os.path.join(td, "prog")
    open(loose, "wb").write(prog[7:])
    eject = next((i for i, x in enumerate(table) if x[2].get("eject")), -1)
    open(tcl, "w").write(omsx_repl.key_proc() + (TCL_DEVICES if devices else TCL_ROM + extra if rom else TCL) % dict(syms, out=out, dsk=dsk, rowcount=len(table), reslen=reslen, eject=eject, chput=bool(rows_), dsk2=dsk2, swap=" ".join(str(i) for i, x in enumerate(table) if x[2].get("swap")), keys=" ".join("%d {%s}" % (i, x[2]["keys"]) for i, x in enumerate(table) if "keys" in x[2]), prn=prn, prog=loose, **memory(table)))
    p = subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), *args, "-command", "set renderer none", "-script", tcl]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=150)
    raw = open(out).read().splitlines() if os.path.exists(out) else []
    lines = [x for x in raw if x.startswith("CELLS")]
    tail = [x.rstrip() for x in raw if x.startswith("SCREEN")] + ([f"PRINTER {open(prn, 'rb').read()!r}"] if (devices or blocks) and os.path.exists(prn) else [])
    tail += [f"CHPUT {bytes.fromhex(x[6:])!r}" for x in raw if x.startswith("CHPUT")]
    mem = [x.split()[1:] for x in raw if x.startswith("MEM")]
    if logs is not None:                    # lines of the caller's own Tcl, one per row
        logs += [x for x in raw if x.startswith("LOG")]
    raw = [x for x in raw if not x.startswith(("CELLS", "SCREEN", "CHPUT", "MEM", "LOG"))]
    for (label, fn, k), x in zip(table, raw):
        f = x.split(" ")
        if len(f) != 4:
            break
        res, f1, f2, buf = (bytes.fromhex(v) for v in f)
        af, bc, de, hl, ix, iy, bc2, de2, hl2 = struct.unpack_from("<9H", res)
        pairs = {"BC": bc, "DE": de, "HL": hl, "IX": ix, "IY": iy}
        regs = dict(pairs, B=bc >> 8, C=bc & 255, D=de >> 8, E=de & 255, H=hl >> 8, L=hl & 255)
        good = fn in NO_ERROR_IN_A or not af >> 8 or (fn in (0x48, 0x49) and af >> 8 not in (0xC2, 0xC3))     # no such handle: no count
        names = RESULT.get(fn, "").split() if good else []
        if fn in (0x55, 0x56) and k.get("A") or fn == 0x1B and af >> 8 == 0x9D:       # an abort gives no values
            names = []
        if k.get("quiet"):
            continue
        s = f"{fn:02X} {label}:" + ("" if fn in NO_A else f" A={af >> 8:02X}") + "".join(f" {n}={'the clock' if devices and fn == 0x56 or fn == 0x51 and 'NUL' in label else format(regs[n], f'0{2 * len(n)}X')}" for n in names)
        rest = [f"{n}={v:04X}" for n, v in pairs.items() if n not in names]
        kept = (bc2, de2, hl2) == (0xB1B1, 0xD1D1, 0x1A1A)
        lines.append(f"{s}  | AF={af:04X} {' '.join(rest)} alternates {'kept' if kept else 'lost'}")
        for name in (k.get("show"),):
            if name:
                lines.append("      " + shown(name, {BUF: buf, F1: f1, F2: f2}[name], fn))
        if "fcb" in k and mem:
            m = [bytes.fromhex(v) for v in mem.pop(0)]
            lines.append(f"      block = {m[0][:1].hex()} {m[0][1:12].decode('latin-1')!r} {m[0][12:16].hex(' ')}, {m[0][16:20].hex(' ')}, {m[0][20:].hex(' ')}; {m[1].hex(' ')}")
            if len(m) > 2:
                d = m[2]
                while d[-1:] == b"\xEE":
                    d = d[:-1]
                lines.append("      data = " + (d.hex(" ") if len(d) <= 40 else f"{len(d)} bytes {d[:8].hex(' ')} ... {d[-8:].hex(' ')}, sum {zlib.crc32(d):08X}") if d else "      data untouched")
        if res[21]:
            lines.append(f"      DISKVECT x{res[21]}: A={res[22]:02X} A'={res[23]:02X} B={res[25]:02X} C={res[24]:02X} DE={struct.unpack_from('<H', res, 26)[0]:04X} SP={struct.unpack_from('<H', res, 28)[0]:04X}")
        if res[18]:
            lines.append(f"      BREAKVECT x{res[18]}: A={res[19]:02X} B={res[20]:02X}")
    if TIMES is not None and os.path.exists(out + ".t"):
        t = [float(x) for x in open(out + ".t")]
        TIMES[which or "rows"] = t[-1] - t[0], sorted(((y - x, table[i + 1][0]) for i, (x, y) in enumerate(zip(t, t[1:]))), reverse=True)[:8]
    if own:
        return raw[-1:] if raw[-1:] == ["END"] else ["NOT FINISHED " + raw[-1][:300] if raw else "NOT FINISHED"], [float(x) for x in open(out + ".t")]
    if not raw or raw[-1] != "END":
        last = raw[-1][:600] if raw and len(raw[-1].split(" ")) != 4 or raw and raw[-1].startswith("TIMEOUT") else ""
        lines.append(f"NOT FINISHED after {len([x for x in raw if len(x.split(' ')) == 4])} of {len(table)} rows {last} {messages(p.stderr)}")
    if (which or blocks) and not (which or "").endswith("chars"):
        tail += image(open(dsk, "rb").read())
        if (which or "").startswith("swap"):
            tail += ["      the other disk:"] + image(open(dsk2, "rb").read())
    return lines[:-1] + tail + lines[-1:] if lines and lines[-1].startswith("NOT FINISHED") else lines + tail


def path(k):
    return os.path.join(ROOT, "evidence", f"dos2k_calls_{k}.out")


def published(lines):
    """What the specification promises: of a call that failed not its buffer, of a disk error not the stack"""
    out, bad = [], False
    for x in lines:
        if x[:1] != " ":
            bad = " A=" in x and " A=00" not in x and not x.startswith("48")
            x = re.sub(r"^(1B .* A=FF|4[89] .* A=9D|0[138B] .* A=9[BE]) .*", r"\1", x + " ")
        if not (bad and x.startswith("      buffer")):
            out.append(re.sub(r" SP=\w+| IX=\w+ IY=\w+", "", x.split("  | ")[0]))
    return out


def files(a):
    where = os.path.join(ROOT, "evidence", "dos2k_files_220.out")
    names = a.sets or list(sets())
    args = ["-machine", a.machine or "Philips_NMS_8250"] + (["-cart", a.rom, "-romtype", "MSXDOS2"] if a.rom else ["-ext", "msxdos2"])
    with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("DOS2_JOBS", 3))) as ex:
        got = dict(zip(names, ex.map(lambda n: run(args, rom=True, which=n), names)))
    if a.record and not a.rom and not a.machine and a.sets:       # the others stay as they are
        old = {x.split("\n")[0]: x.rstrip("\n").split("\n")[1:] for x in open(where).read().split("\n== ")[1:]}
        names, got = list(sets()), {**old, **got}
    if a.record and not a.rom and not a.machine:
        open(where, "w").write("# command: python3 probes/dos2/dos2calls.py --sets --record; kernel 2.20, -machine Philips_NMS_8250 -ext msxdos2\n" + "".join(f"== {n}\n" + "\n".join(v) + "\n" for n, v in got.items()))
        print(" ".join(f"{n}: {len(v)}" for n, v in got.items()))
        return 0
    for n in names if TIMES else ():
        print(f"{n}: {TIMES[n][0]:.1f} s; " + ", ".join(f"{t:.1f} {x}" for t, x in TIMES[n][1]))
    want = {x.split("\n")[0]: x.rstrip("\n").split("\n")[1:] for x in open(where).read().split("\n== ")[1:]}
    bad = 0
    for n in names:
        w = published(want[n])
        if n == "abssec" and a.machine:     # sectors behind the disk's end: the HB-F700P's disk ROM calls them not found, also under 2.20 (dos2k_past_end.out)
            w = [re.sub(r"A'=FC B=08 C=02 (DE=05(DC|A0))", r"A'=F9 B=08 C=08 \1", x) for x in w]
            w = [x.replace("B=FC", "B=F9") for x in w]
        d = [x for x in difflib.unified_diff(w, published(got[n]), "2.20", "now", lineterm="", n=0) if not x.startswith("@@")]
        bad += bool(d)
        print(f"{n}: " + (f"the same as 2.20, {len(want[n])} lines" if not d else "\n".join(d)))
    return 1 if bad else 0


def f37a(a):
    global VIA
    VIA = 3
    where = os.path.join(ROOT, "evidence", "dos2k_f37a_220.out")
    names = a.f37a or ["base", "files", "dirs", "forks"]
    args = ["-machine", "Philips_NMS_8250"] + (["-cart", a.rom, "-romtype", "MSXDOS2"] if a.rom else ["-ext", "msxdos2"])

    def one(n):
        if n != "base":
            return run(args, rom=True, which=n)
        t = rows()              # up to the end of a program: that one goes to MSXDOS2.SYS's own routine, with its stack
        return run(args, rom=True, rows_=t[:next(i for i, x in enumerate(t) if x[1] == 0x62)])
    with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("DOS2_JOBS", 3))) as ex:
        got = dict(zip(names, ex.map(one, names)))
    if a.record and not a.rom:
        open(where, "w").write("# command: python3 probes/dos2/dos2calls.py --f37a --record; kernel 2.20, -machine Philips_NMS_8250 -ext msxdos2\n" + "".join(f"== {n}\n" + "\n".join(v) + "\n" for n, v in got.items()))
        print(" ".join(f"{n}: {len(v)}" for n, v in got.items()))
        return 0
    want = {x.split("\n")[0].removeprefix("== "): x.rstrip("\n").split("\n")[1:] for x in ("\n" + open(where).read().split("\n", 1)[1]).split("\n== ")[1:]}
    bad = 0

    def plain(v):               # C is a value of its own for four calls
        return published([re.sub(r"^((?:2A|2B|2D|1B) [^|]*)\|.*BC=..(..).*", r"\1C=\2 |", re.sub(r"^(1B [^|]*?)BC=..(..)", r"\1 C=\2", x)) for x in v if not re.match("1B .*A=[^0]", x)])
    for n in names:
        d = [x for x in difflib.unified_diff(plain(want[n]), plain(got[n]), "2.20", "now", lineterm="", n=0) if not x.startswith("@@")]
        bad += bool(d)
        print(f"{n}: " + (f"the same as 2.20, {len(want[n])} lines" if not d else "\n".join(d)))
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--machine"); ap.add_argument("--ext"); ap.add_argument("--against", default="220")
    ap.add_argument("--devices", action="store_true"); ap.add_argument("--console", action="store_true", help="the character functions and the error texts"); ap.add_argument("--rom")
    ap.add_argument("--sets", nargs="*", metavar="NAME", help="the harder cases of files and directories, on 2.20 (--record) or with --rom on ours")
    ap.add_argument("--time", action="store_true", help="with --sets: the emulated time each took, and its slowest rows")
    ap.add_argument("--f37a", nargs="*", metavar="SET", help="the calls at $F37A, as MSXDOS2.SYS makes them: the base rows, or --sets' (evidence/dos2k_f37a_220.out)")
    a = ap.parse_args()
    if a.f37a is not None:
        return f37a(a)
    if a.time:
        global TIMES
        TIMES = {}
    if a.sets is not None:
        return files(a)
    if a.devices or a.console:
        what = "--console" if a.console else "--devices"
        out = os.path.join(ROOT, "evidence", f"dos2k_{what[2:]}_220.out")
        lines = run(["-machine", a.machine or "zerobas_MSX2_EU"] + (["-cart", a.rom, "-romtype", "MSXDOS2"] if a.rom else ["-ext", "msxdos2"]), devices=True, rows_=console_rows() if a.console else None)
        if a.record and not a.rom and not a.machine:
            open(out, "w").write(f"# command: python3 probes/dos2/dos2calls.py {what} --record; kernel 2.20, -machine zerobas_MSX2_EU -ext msxdos2\n" + "\n".join(lines) + "\n")
            print(f"{len(lines)} lines written; {lines[-1][:300]}")
            return 0
        want = open(out).read().splitlines()[1:]
        if a.rom:       # those three cells hold addresses of each kernel's own
            want, lines = ([re.sub(r" (F323|F325|FFCA" + ("|F341" if a.machine else "") + r")=\w+", "", x.split("  | ")[0]) for x in v] for v in (want, lines))
        if a.console and a.rom:
            want, lines = published(want), published(lines)
            for v in (want, lines):
                for i in range(1, len(v)):
                    if v[i - 1].startswith("0A") and v[i].startswith("      buffer = ee"):      # 2.20 gives its whole line buffer back
                        x = bytes.fromhex(v[i].split("= ")[1])
                        v[i] = "      buffer = " + x[:3 + x[1]].hex(" ")
                    if v[i - 1].startswith("66 EXPLAIN 00"):    # no error, no text: 2.20 leaves 64 bytes of something there
                        v[i] = "      buffer"
        if a.machine:   # its screen may have another width
            want, lines = ([re.sub(r"(screen size: .*DE=..)..", r"\1", x) for x in v if not x.startswith("SCREEN")] for v in (want, lines))
        d = [x for x in difflib.unified_diff(want, lines, "2.20", "now", lineterm="", n=0) if not x.startswith("@@")]
        same = sum(x == y for x, y in zip(want, lines))
        print("the same as 2.20" if not d else "\n".join(d) + f"\n{same} of {len(want)} lines the same")
        return 1 if d else 0
    if a.rom:
        want = published(open(path(a.against)).read().splitlines()[1:])
        lines = published(run(["-machine", a.machine or "Philips_NMS_8250", "-cart", a.rom, "-romtype", "MSXDOS2"], rom=True))
        d = [x for x in difflib.unified_diff(want, lines, "2.20", "now", lineterm="", n=0) if not x.startswith("@@")]
        print("the same as 2.20" if not d else "\n".join(d))
        return 1 if d else 0
    if a.machine:
        jobs = {a.against: ["-machine", a.machine] + (["-ext", a.ext] if a.ext else [])}
    else:
        jobs = KERNELS
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("DOS2_JOBS", 3))) as ex:
        for k, lines in zip(jobs, ex.map(run, jobs.values())):
            if lines and lines[-1].startswith("NOT FINISHED"):
                bad += 1
                print(f"{k}: {lines[-1]}")
            text = [f"# command: python3 probes/dos2/dos2calls.py --record; kernel {k[0]}.{k[1:]}, {' '.join(KERNELS[k])}"] + lines
            if a.record and not a.machine:
                open(path(k), "w").write("\n".join(text) + "\n")
                print(f"{k}: {len(lines)} lines written")
                continue
            want = open(path(k)).read().splitlines()[1:]
            if a.machine:                       # another kernel: only what the specification promises
                want, lines = ([re.sub(r"^(57 GETDTA: ).*", r"\1", x) for x in published(v)] for v in (want, lines)) if a.machine.startswith("zerobas_") else ([x.split("  | ")[0] for x in v] for v in (want, lines))
            d = [x for x in difflib.unified_diff(want, lines, "recorded", "now", lineterm="", n=0) if not x.startswith("@@")]
            bad += bool(d)
            print(f"{k}: " + ("the same as recorded" if not d else "\n".join(d)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
