#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2basic.py -- Disk BASIC 2 as the user sees it: typed lines, on kernel 2.20 (recorded) and on ours.

    python3 probes/dos2/dos2basic.py --record [NAME ...]                    write evidence/dos2k_basic_220.out
    python3 probes/dos2/dos2basic.py --rom build/dos2.rom [NAME ...]        compare our ROM with it
    ... --show                                                              print, record and compare nothing

The sessions are in dos2basic.ses. The machine is the same for both, a Philips NMS 8250, so BASIC itself is too. Of every line: the text that
goes to the screen and to the printer until BASIC waits for a key again; at the end every file on the disk. CLEAN-ROOM: typed keys in; out come
the character in A at the published hook of CHPUT, the printer, and a disk of our own.

In a session a line that starts with @ is for the tool: @file NAME TEXT puts a file on the disk before the start (TEXT as in Python), @many N puts
the files F1 to FN there, @nodisk starts without one, @system puts zerobas-dos's MSXDOS2.SYS and COMMAND2.COM there (from its build/, $ZEROBAS_DOS or
the folder beside this repository; $DOS2SYSDIR: another folder with the two), and MSX-DOS starts; later on @eject, @insert, @protect and @free act on the disk, @other puts another disk in, @time shows how long the next line takes, @swap: from here on the tool changes the diskettes as the machine with its one drive asks.
"""
import argparse
import ast
import concurrent.futures
import difflib
import os
import re
import struct
import subprocess
import sys
import tempfile
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.join(ROOT, "probes", "disk")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
from disk_probe_bdos import fat12_add  # noqa: E402

BLANKS = False
RECORD = os.path.join(ROOT, "evidence", "dos2k_basic_220.out")
SYSTEM = os.environ.get("DOS2SYSDIR") or os.path.join(os.environ.get("ZEROBAS_DOS") or os.path.expanduser("~/projects/zerobas-dos"), "build")
TCL = r"""
set throttle off
set ::o [open {%(out)s} w]; fconfigure $::o -translation binary
set ::q {}; set ::busy 1; set ::said 0; set ::since 0; set ::buf ""; set ::n -1; set ::kbuf ""; set ::swap 0; set ::asked 0
set ::steps {%(steps)s}; set ::dos %(dos)s
catch { set printerlogfilename {%(prn)s}; plug printerport logger }
proc now {} { machine_info time }
proc ev {what} { set ::since [now]; set ::busy $what }
debug set_bp 0xFDA4 {} { append ::buf [format %%02x [reg A]]; ev 1 }
debug set_bp 0xFDC2 {} { ev 0 }
if {%(idle)s > 1} { debug set_bp 0xFF3E {} { set ::since [now] } }
proc empty {} { expr {[debug read memory 0xF3F8] == [debug read memory 0xF3FA] && [debug read memory 0xF3F9] == [debug read memory 0xF3FB]} }
%(key)sproc feed {} {
  if {$::kbuf ne "" && [empty]} {
    __key [string range $::kbuf 0 29]
    set ::kbuf [string range $::kbuf 30 end]; ev 1
  }
}
proc bye {why} { puts $::o "$::n $::buf"; puts $::o $why; close $::o; exit }
proc next {} {
  puts $::o "$::n $::buf"; set ::buf ""; set ::asked 0; flush $::o
  if {$::n >= 0} { puts $::o "T [expr {$::since - $::begin}]" }
  while 1 {
    incr ::n
    if {$::n >= [llength $::steps]} { set ::buf ""; after time 2 {bye END}; return 0 }
    set s [binary format H* [lindex $::steps $::n]]
    if {[string index $s 0] ne "@"} break
    eval [string range $s 1 end]
    if {$::kbuf ne ""} { set ::begin [now]; ev 1; return 1 }
  }
  set ::kbuf "$s\r"; set ::begin [now]; ev 1
  return 1
}
proc tick {} {
  feed
  set t [now]
  if {$t < 5} { after time 0.1 tick; return }
  if {$::swap && $::busy == 0 && $t - $::since > 0.35} {
    set all [regexp -all -inline {for drive [AB]:} [binary format H* $::buf]]
    if {[llength $all] > $::asked} { set ::asked [llength $all]; diska [lindex {%(disks)s} [string match *B: [lindex $all end]]]; ev 1; after time 0.5 {set ::kbuf " "; ev 1} }
  }
  if {(!($::dos && $::n < 0) && $::busy == 0 && $t - $::since > ($::n < 0 ? 1.5 : %(idle)s) || $::dos && $t - $::since > 4) && $::kbuf eq "" && [empty]} { if {![next]} return }
  if {$t - $::since > %(limit)s} { bye "STANDS STILL: PC [format %%04X [reg PC]] SP [format %%04X [reg SP]] slots [format %%02X [debug read ioports 0xA8]] [string map {\n /} [string trim [get_screen]]]" }
  after time 0.02 tick
}
tick
"""


def sessions():
    out, name = {}, None
    for x in open(os.path.join(HERE, "dos2basic.ses")).read().split("\n"):
        if x.startswith("== "):
            name = x[3:].strip()
            out[name] = []
        elif name and x and not x.startswith("#"):
            out[name].append(x)
    return out


def listing(data):
    """every file on a 720 KB disk, by our own reading of FAT12"""
    fat, out, seen = data[512:512 * 4], [], set()

    def entry(c):
        v = fat[c * 3 // 2] | fat[c * 3 // 2 + 1] << 8
        return v >> 4 if c & 1 else v & 0xFFF

    def body(c):
        b = b""
        while 2 <= c <= 714 and c not in seen:
            seen.add(c)
            b += data[512 * (14 + (c - 2) * 2):512 * (16 + (c - 2) * 2)]
            c = entry(c)
        return b

    def walk(raw, where):
        for i in range(0, len(raw), 32):
            e = raw[i:i + 32]
            if e[0] == 0:
                break
            if e[0] == 0xE5 or e[:1] == b".":
                continue
            c, size = struct.unpack_from("<HI", e, 26)
            b = body(c)
            text = b[:size]
            if e[:11] in (b"MSXDOS2 SYS", b"COMMAND2COM") and not where:
                continue
            out.append(f"      disk: {where}{e[:11].decode('latin-1')} attributes {e[11]:02X} size {size}, {len(b) // 1024} clusters, sum {zlib.crc32(text):08X}"
                       + (f" {text!r}" if size <= 60 and not e[11] & 0x10 else ""))
            if e[11] & 0x10:
                walk(b, where + e[:11].decode("latin-1").strip() + "\\")
    walk(data[512 * 7:512 * 14], "")
    lost = [c for c in range(2, 715) if entry(c) and c not in seen]
    return out + ([f"      DISK FAULT: {len(lost)} lost clusters"] if lost else []) + (["      DISK FAULT: the FATs differ"] if fat != data[512 * 4:512 * 7] else [])


def readable(raw):
    s = raw.decode("latin-1")
    s = re.sub("\x1b(Y..|[xy].|.)", "", s)
    s = re.sub("[\x0b\x0c]", "<cls>", s).replace("\r", "")
    s = "".join(c if c == "\n" or " " <= c <= "~" else f"<{ord(c):02X}>" for c in s)
    return [x.rstrip() + "<20>" * (BLANKS and len(x) - len(x.rstrip())) for x in s.split("\n")]


def run(lines, args, limit=70):
    td = tempfile.mkdtemp(prefix="dos2basic_")
    path = {k: os.path.join(td, k) for k in ("a.dsk", "b.dsk", "out", "prn", "t.tcl")}
    empty = open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read()
    img, other, steps, disk, dos = bytearray(empty), bytearray(empty), [], True, 0
    fat12_add(other, "OTHER", "TXT", b"the other disk\r\n\x1a")
    for x in lines:
        if x.startswith(("@file ", "@otherfile ")):
            _, name, text = x.split(" ", 2)
            base, _, ext = name.partition(".")
            v = eval(compile(ast.parse(text, mode="eval"), "session", "eval"), {"__builtins__": {"bytes": bytes, "range": range}})     # our own session file
            fat12_add(img if x.startswith("@file") else other, base, ext, v if isinstance(v, bytes) else v.encode("latin-1"))
        elif x.startswith("@many "):            # F1, F2, ...
            for i in range(int(x[6:])):
                fat12_add(img, f"F{i + 1}", "", b"%d" % i)
        elif x == "@system":
            dos = 1
            for f in ("MSXDOS2.SYS", "COMMAND2.COM"):
                fat12_add(img, *f.split("."), open(os.path.join(SYSTEM, f), "rb").read())
        elif x == "@nodisk":
            disk = False
        elif x[0] == "@":
            word = x[1:].split()
            steps.append("@" + {"eject": "diska eject", "insert": f"diska {{{path['a.dsk']}}}", "other": f"diska {{{path['b.dsk']}}}", "protect": f"diska eject; file attributes {{{path['a.dsk']}}} -permissions 0444; diska {{{path['a.dsk']}}}",
                                "free": f"diska eject; file attributes {{{path['a.dsk']}}} -permissions 0644; diska {{{path['a.dsk']}}}", "swap": "set ::swap 1", "wait": "", "time": "",
                                "key": f"set ::kbuf \"{' '.join(word[1:])}\""}[word[0]])
        else:
            steps.append(x)
    open(path["a.dsk"], "wb").write(img)
    open(path["b.dsk"], "wb").write(other)
    open(path["t.tcl"], "w").write(TCL % {"key": omsx_repl.key_proc(), "out": path["out"], "prn": path["prn"], "limit": limit, "idle": 1.5 if "zerobas" in " ".join(args) else 0.35, "disks": f"{{{path['a.dsk']}}} {{{path['b.dsk']}}}", "dos": dos, "steps": " ".join(x.encode("latin-1").hex() for x in steps)})
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), *args, *(["-diska", path["a.dsk"]] if disk else []), "-command", "set renderer none; set sound_driver null", "-script", path["t.tcl"]]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=400)
    got, timed = [], [i for i, x in enumerate([x for x in lines if not x.startswith(("@file", "@otherfile", "@nodisk", "@many", "@system"))]) if x == "@time"]
    n = None
    for x in open(path["out"], "rb").read().decode("latin-1").split("\n"):
        m = re.match(r"(-?\d+) ([0-9a-f]*)$", x)
        if m:
            n = int(m[1])
            text = readable(bytes.fromhex(m[2]))
            got += (["START"] if n < 0 else []) + ["  " + y for y in text if y]
        elif x.startswith("T "):
            if n - 1 in timed:
                got.append(f"  TIME {float(x[2:]):.1f}")
        elif x:
            got.append(x)
    for i, x in enumerate(got):             # the first key typed at MSX-DOS can get lost, so those sessions start with a REM
        if x in ("  A>REM", "  A>EM"):
            got[i:i + 1 + (got[i + 1:i + 2] == ["  *** Unrecognized command"])] = ["  A>REM"]
            break
    if os.path.exists(path["prn"]) and os.path.getsize(path["prn"]):
        got += ["PRINTER"] + ["  " + x for x in readable(open(path["prn"], "rb").read()) if x]
    got += listing(open(path["a.dsk"], "rb").read())
    if any(x.startswith("@other") for x in lines):
        got += ["      the other disk:"] + listing(open(path["b.dsk"], "rb").read())
    return got


def as_ms(got, typed):
    out, skip = [], False
    for x in (y.replace("<cls>", "") for y in got):
        if re.search(r"  C-BIOS [\d.]+ +cbios\.github\.io$", x) or "C-BIOS BASIC version" in x:
            skip = True
            if "BASIC version" in x:
                out += ["  " + ("<07>" if x.startswith("  <07>") else "") + "MSX BASIC version 2.1", "  Copyright 1986 by Microsoft"]
        if x.startswith("  Disk BASIC version"):
            skip = False
        if skip:
            continue
        if x.startswith("  A>") and len(x) > 4:
            out.append("  A>")
            x = "  " + x[4:]
        for i, y in enumerate(typed[:3]):
            for z in (y, y[1:]):            # the first key can get lost
                if x.startswith("  " + z.rstrip()):
                    del typed[:i + 1]
                    out.append("  " + z.rstrip())
                    x = "  " + x[len(z.rstrip()) + 2:]
                    break
            else:
                continue
            break
        if x.strip():
            out.append(x)
    return out


def no_day(line):
    """The day of the run, as a directory shows it, is not part of the answer."""
    return line.replace(time.strftime("%m-%d-%y"), "MM-DD-YY")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--rom")
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--blanks", action="store_true", help="with --show: a line's last blanks as <20>")
    ap.add_argument("--machine", default="Philips_NMS_8250")
    ap.add_argument("--ext", help="a disk interface to put behind the kernel's ROM: one with one drive, which the sessions are for")
    a = ap.parse_args()
    global BLANKS
    BLANKS = a.blanks
    every = sessions()
    names = a.names or list(every)
    if not os.path.exists(os.path.join(SYSTEM, "COMMAND2.COM")):
        away = [n for n in names if "@system" in every[n]]
        names = [n for n in names if n not in away]
        if away:
            print("skipped, for they need zerobas-dos beside this repository: " + " ".join(away))
    args = ["-machine", a.machine] + (["-cart", a.rom, "-romtype", "MSXDOS2"] if a.rom else ["-ext", "msxdos2"]) + (["-ext", a.ext] if a.ext else [])
    with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("DOS2_JOBS", 3))) as ex:
        got = dict(zip(names, ex.map(lambda n: [no_day(x) for x in run(every[n], args)], names)))
    old = {x.split("\n")[0]: x.rstrip("\n").split("\n")[1:] for x in open(RECORD).read().split("\n== ")[1:]} if os.path.exists(RECORD) else {}
    if a.machine.startswith("zerobas"):     # its own banner, and no new line in what CHPUT gets when a line has been typed
        old = {n: [x.replace("<cls>", "").rstrip() for x in v if x.strip()] for n, v in old.items()}
        got = {n: as_ms(got[n], [x for x in every[n] if not x.startswith("@")]) for n in names}
    if a.show:
        for n in names:
            print(f"== {n}\n" + "\n".join(got[n]))
        return 0
    if a.record:
        if a.rom:
            sys.exit("2.20 is what is recorded")
        old.update(got)
        open(RECORD, "w").write("# command: python3 probes/dos2/dos2basic.py --record; kernel 2.20, -machine Philips_NMS_8250 -ext msxdos2\n" + "".join(f"== {n}\n" + "\n".join(old[n]) + "\n" for n in every if n in old))
        print(" ".join(f"{n}:{len(got[n])}" for n in names))
        return 0
    bad = 0
    for n in names:
        d = [x for x in difflib.unified_diff(old.get(n, ["nothing recorded"]), got[n], "2.20", "now", lineterm="", n=1) if not x.startswith("@@")]
        bad += bool(d)
        print(f"{n}: " + ("the same as 2.20" if not d else "\n".join(d)))
    print(f"-- {len(names) - bad} of {len(names)} the same")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
