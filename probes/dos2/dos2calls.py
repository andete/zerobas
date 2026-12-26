#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2calls.py -- the MSX-DOS 2 function calls at $F37D, from Disk BASIC 2, on the reference kernels: the acceptance bar of our kernel.

    python3 probes/dos2/dos2calls.py                 run 2.20, 2.30 and 2.31 and compare with the recorded answers
    python3 probes/dos2/dos2calls.py --record        write evidence/dos2k_calls_<kernel>.out
    python3 probes/dos2/dos2calls.py --machine NAME [--ext EXT] [--against 220]     another machine against a recorded kernel

    python3 probes/dos2/dos2calls.py --devices [--record]          the rows that need no drive, on zerobas_MSX2_EU: 2.20 (recorded) or our kernel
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.join(ROOT, "probes", "disk")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
from disk_probe_bdos import fat12_add  # noqa: E402

KERNELS = {"220": ["-machine", "Philips_NMS_8250", "-ext", "msxdos2"], "230": ["-machine", "Panasonic_FS-A1ST"],
           "231": ["-machine", "Panasonic_FS-A1GT"]}
BUF, F1, F2 = "buf", "fib1", "fib2"
TEXT = b"The quick brown fox!"
# what the Function Specification gives back beside A; a call that fails promises A alone, except for the byte counts of 48h and 49h on a handle that exists
RESULT = {0x0C: "L H B", 0x18: "HL", 0x19: "L", 0x1B: "BC DE HL IX IY", 0x2A: "HL D E", 0x31: "DE", 0x43: "B", 0x44: "B", 0x47: "B", 0x48: "HL", 0x49: "HL",
          0x4A: "DE HL", 0x4B: "DE", 0x4C: "B", 0x50: "L", 0x51: "DE HL", 0x55: "L", 0x56: "DE HL", 0x57: "DE", 0x58: "B", 0x5B: "DE HL B C",
          0x5C: "DE HL B", 0x5D: "D E", 0x5E: "HL", 0x60: "B", 0x65: "B", 0x66: "B", 0x68: "B", 0x69: "B", 0x6A: "D", 0x6B: "DE", 0x6D: "HL",
          0x6E: "B", 0x6F: "BC DE", 0x70: "B"}
NO_ERROR_IN_A = (0x0C, 0x18, 0x19, 0x1B, 0x2A, 0x57, 0x58)
NO_A = (0x18, 0x1A, 0x2E, 0x57, 0x58)       # A is not among the results
ASCIIZ = (0x59, 0x5E, 0x66, 0x6B, 0x6D)     # the buffer holds a string: what lies behind its zero is not part of the answer


def S(s):
    return ("str", s.encode("latin-1") + b"\0")


def rows():
    """(label, function, registers and options). Options: b= a saved handle, save= where to keep the new one, keep= leave the buffer,
    show= the buffers to print, eject= take the disk out before this row"""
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


TCL_DEVICES = r"""
set throttle off
set ::o [open {%(out)s} w]
proc hex {a n} { binary scan [debug read_block memory $a $n] H* h; return $h }
proc row {} { puts $::o "[hex %(rec)d %(reslen)d] [hex %(fib1)d 26] [hex %(fib2)d 26] [hex %(buf)d 256]" }
proc cells {} { set s "CELLS HIMEM=[hex 0xFC4A 2]"; foreach {a n} {0xF1C9 0 0xF323 2 0xF325 2 0xF341 4 0xF348 1 0xF37D 1 0xFB20 1 0xFB21 8 0xFFCA 1} { if {$n} { append s [format " %%04X=%%s" $a [hex $a $n]] } }; puts $::o $s }
proc bye {why} { catch { puts $::o "SCREEN [string map {\n /} [get_screen]]" }; puts $::o $why; close $::o; exit }
set ::n 0; array set ::keys {%(keys)s}
debug set_bp %(rowdone)d {} {row; incr ::n; if {[info exists ::keys($::n)]} {__key [subst -nocommands -novariables $::keys($::n)]}}
debug set_bp %(alldone)d {} {after time 1 {bye END}}
catch { set printerlogfilename {%(prn)s}; plug printerport logger }
after time 15 {cells}
after time 16 {__key "\r"}
after time 18 {__key "CLEAR 200,&HBFFF\r"}
after time 20 { set f [open {%(prog)s} rb]; debug write_block memory 0xC000 [read $f]; close $f; __key "CLS:DEFUSR=&HC000:A=USR(0)\r" }
after time 60 {bye TIMEOUT}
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


def build(table=None):
    td = tempfile.mkdtemp(prefix="dos2calls_")
    out, sym = os.path.join(td, "b"), os.path.join(td, "s")
    p = subprocess.run([os.environ.get("PASMO", "pasmo"), os.path.join(HERE, "dos2calls.asm"), out, sym], capture_output=True, text=True)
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
        return at[v[1]]
    data = b""
    for _, fn, k in table:
        data += struct.pack("<BBBBHHHBB", fn, k.get("A", 0), k.get("B", 0), 0, val(k.get("DE", 0)), val(k.get("HL", 0)), val(k.get("IX", 0x1111)),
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


def run(args, devices=False):
    """-> the answers as lines"""
    prog, syms, table = build(device_rows() if devices else None)
    td = tempfile.mkdtemp(prefix="dos2calls_")
    img = bytearray(open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read())
    fat12_add(img, "DOS2CALL", "BIN", prog)
    dsk, out, tcl = (os.path.join(td, x) for x in ("d.dsk", "o", "t.tcl"))
    open(dsk, "wb").write(img)
    reslen = syms["recend"] - syms["rec"]
    prn, loose = os.path.join(td, "prn"), os.path.join(td, "prog")
    open(loose, "wb").write(prog[7:])
    eject = next((i for i, x in enumerate(table) if x[2].get("eject")), -1)
    open(tcl, "w").write(omsx_repl.key_proc() + (TCL_DEVICES if devices else TCL) % dict(syms, out=out, dsk=dsk, reslen=reslen, eject=eject, keys=" ".join("%d {%s}" % (i, x[2]["keys"]) for i, x in enumerate(table) if "keys" in x[2]), prn=prn, prog=loose))
    p = subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), *args, "-command", "set renderer none; set sound_driver null", "-script", tcl]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=150)
    raw = open(out).read().splitlines() if os.path.exists(out) else []
    lines = [x for x in raw if x.startswith("CELLS")]
    tail = [x.rstrip() for x in raw if x.startswith("SCREEN")] + ([f"PRINTER {open(prn, 'rb').read()!r}"] if devices and os.path.exists(prn) else [])
    raw = [x for x in raw if not x.startswith(("CELLS", "SCREEN"))]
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
        if fn in (0x55, 0x56) and k.get("A"):
            names = []
        s = f"{fn:02X} {label}:" + ("" if fn in NO_A else f" A={af >> 8:02X}") + "".join(f" {n}={'the clock' if devices and fn == 0x56 else format(regs[n], f'0{2 * len(n)}X')}" for n in names)
        rest = [f"{n}={v:04X}" for n, v in pairs.items() if n not in names]
        kept = (bc2, de2, hl2) == (0xB1B1, 0xD1D1, 0x1A1A)
        lines.append(f"{s}  | AF={af:04X} {' '.join(rest)} alternates {'kept' if kept else 'lost'}")
        for name in (k.get("show"),):
            if name:
                lines.append("      " + shown(name, {BUF: buf, F1: f1, F2: f2}[name], fn))
        if res[21]:
            lines.append(f"      DISKVECT x{res[21]}: A={res[22]:02X} A'={res[23]:02X} B={res[25]:02X} C={res[24]:02X} DE={struct.unpack_from('<H', res, 26)[0]:04X} SP={struct.unpack_from('<H', res, 28)[0]:04X}")
        if res[18]:
            lines.append(f"      BREAKVECT x{res[18]}: A={res[19]:02X} B={res[20]:02X}")
    if not raw or raw[-1] != "END":
        last = raw[-1][:600] if raw and len(raw[-1].split(" ")) != 4 or raw and raw[-1].startswith("TIMEOUT") else ""
        lines.append(f"NOT FINISHED after {len([x for x in raw if len(x.split(' ')) == 4])} of {len(table)} rows {last} {p.stderr.decode(errors='replace')[-300:]}")
    return lines[:-1] + tail + lines[-1:] if lines and lines[-1].startswith("NOT FINISHED") else lines + tail


def path(k):
    return os.path.join(ROOT, "evidence", f"dos2k_calls_{k}.out")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--machine"); ap.add_argument("--ext"); ap.add_argument("--against", default="220")
    ap.add_argument("--devices", action="store_true"); ap.add_argument("--rom")
    a = ap.parse_args()
    if a.devices:
        out = os.path.join(ROOT, "evidence", "dos2k_devices_220.out")
        lines = run(["-machine", a.machine or "zerobas_MSX2_EU"] + (["-cart", a.rom, "-romtype", "MSXDOS2"] if a.rom else ["-ext", "msxdos2"]), devices=True)
        if a.record and not a.rom and not a.machine:
            open(out, "w").write("# command: python3 probes/dos2/dos2calls.py --devices --record; kernel 2.20, -machine zerobas_MSX2_EU -ext msxdos2\n" + "\n".join(lines) + "\n")
            print(f"{len(lines)} lines written; {lines[-1][:300]}")
            return 0
        want = open(out).read().splitlines()[1:]
        if a.rom:       # those three cells hold addresses of each kernel's own
            want, lines = ([re.sub(r" (F323|F325|FFCA" + ("|F341" if a.machine else "") + r")=\w+", "", x.split("  | ")[0]) for x in v] for v in (want, lines))
        if a.machine:   # its screen may have another width
            want, lines = ([re.sub(r"(screen size: .*DE=..)..", r"\1", x) for x in v if not x.startswith("SCREEN")] for v in (want, lines))
        d = [x for x in difflib.unified_diff(want, lines, "2.20", "now", lineterm="", n=0) if not x.startswith("@@")]
        same = sum(x == y for x, y in zip(want, lines))
        print("the same as 2.20" if not d else "\n".join(d) + f"\n{same} of {len(want)} lines the same")
        return 1 if d else 0
    if a.machine:
        jobs = {a.against: ["-machine", a.machine] + (["-ext", a.ext] if a.ext else [])}
    else:
        jobs = KERNELS
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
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
                want, lines = ([x.split("  | ")[0] for x in v] for v in (want, lines))
            d = [x for x in difflib.unified_diff(want, lines, "recorded", "now", lineterm="", n=0) if not x.startswith("@@")]
            bad += bool(d)
            print(f"{k}: " + ("the same as recorded" if not d else "\n".join(d)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
