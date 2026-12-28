#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""basrun -- run one BASIC program on several machines and show where their answers differ.

    python3 probes/lib/basrun.py PROGRAM.BAS [MACHINE[+EXTENSION...] | refs | ours | all ...] [--file NAME ...] [--limit SECONDS]
    python3 probes/lib/basrun.py - refs ours < PROGRAM.BAS

The program is on a disk as text, and the disk's AUTOEXEC.BAS starts it, so nothing is typed: lines may be as long as BASIC allows (255
characters) and the program's text is not mixed into its output. A machine without a drive gets it
on tape, and RUN"CAS:" is typed. The screen is SCREEN 0, WIDTH 40, KEY OFF on every machine when it starts.
The answer is the text on the screen when BASIC is back at `Ok`, and everything the program sent to the printer: print what may be longer than a
screen with LPRINT. Machines with the same answer are shown together; the exit code is 0 when all agree, 1 when they differ or one failed.
--file puts another file on the disk (not on a tape); a program may write to the disk as well, every machine has its own copy.

From Python: run(program, machines, files={}, limit=120) gives {machine: Answer(screen, printer, error)}.

CLEAN-ROOM: a program of our own goes in, the screen and the printer's text come out; no breakpoint and no register is used. A program for an
original machine must not read its ROM: a PEEK is refused there unless its address is written as a number of &H8000 or higher.
"""
import argparse
import collections
import concurrent.futures
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(ROOT, "probes", "disk")]
import cas_encode  # noqa: E402
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

REFS = ["Philips_VG_8020+Sony_HBD-F1", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]
TAPE = ["Philips_VG_8020", "zerobas_MSX1_EU", "zerobas_MSX2_EU"]
GROUPS = {"refs": REFS, "ours": OURS, "all": REFS + OURS, "tape": TAPE}
Answer = collections.namedtuple("Answer", "screen printer error")
MARK = "=END="
START = '1 SCREEN0:WIDTH40:KEYOFF:CLS:RUN"PROGRAM.BAS"'
TAPE_START = 'SCREEN0:WIDTH40:KEYOFF:CLS:RUN"CAS:"'
TCL = r"""
set save_settings_on_exit false
set renderer none
set throttle off
catch { set printerlogfilename {%(dir)s/printer}; plug printerport logger }
%(key)s
set ::dated 0; set ::last ""; set ::since 0; set ::asked 0
set ::typed {%(typed)s}
proc finish {how} {
  set f [open {%(dir)s/screen} w]; fconfigure $f -encoding utf-8
  puts $f $how; puts $f $::last; close $f; exit
}
proc look {} {
  set t [machine_info time]
  if {[catch {get_screen} s]} { set s "" }
  if {$s ne $::last} { set ::last $s; set ::since $t }
  if {!$::dated && [regexp -nocase {enter date|日付} $s]} { set ::dated 1; __key "\r" }
  if {$::typed ne "" && [regexp -nocase {bytes free *\n *Ok *\n} $s]} { __key "$::typed\r"; set ::typed "" }
  # only BASIC's prompt answers this line; a program that printed `Ok` goes on
  if {!$::asked && $t - $::since > 1 && [regexp {(^|\n) *Ok *$} [string trimright $s]] && ![regexp -nocase {bytes free|enter date} $s]} {
    set ::asked 1; __key "?\"%(mark)s\"\r"
  }
  if {[regexp {\n *%(mark)s *\n} $s]} { finish done }
  if {$t > %(limit)s} { finish limit }
  after time 0.25 look
}
after time 1 look
"""


def text(lines):
    return ("\r\n".join(lines) + "\r\n\x1a").encode("latin-1")


def has_drive(machine):
    """by its name: ours say DISK, of the originals only the Philips VG-8020 has no drive of its own"""
    name, *extensions = machine.split("+")
    return bool(extensions) or (name.endswith("_DISK") if name.startswith("zerobas_") else name != "Philips_VG_8020")


def one(machine, program, files, limit):
    name, *extensions = machine.split("+")
    drive = has_drive(machine)
    with tempfile.TemporaryDirectory(prefix="basrun_") as d:
        if drive:
            with open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb") as f:
                medium = bytearray(f.read())
            fat12_add(medium, "AUTOEXEC", "BAS", text([START]))
            fat12_add(medium, "PROGRAM", "BAS", text(program))
            for k, v in files.items():
                stem, _, ext = k.upper().partition(".")
                fat12_add(medium, stem, ext, v)
        else:
            medium = cas_encode.build_cas_ascii("PROGRA", "\r\n".join(program) + "\r\n")
            limit += len(medium) / 80       # the tape's own time
        with open(d + "/medium", "wb") as f:
            f.write(medium)
        with open(d + "/t.tcl", "w", encoding="utf-8") as f:
            f.write(TCL % {"dir": d, "key": omsx_repl.key_proc(), "limit": limit, "mark": MARK, "typed": "" if drive else TAPE_START})
        cmd = [omsx_preflight.find_omsx(), "-machine", name]
        for e in extensions:
            cmd += ["-ext", e]
        os.rename(d + "/medium", d + ("/a.dsk" if drive else "/a.cas"))
        cmd += ["-diska", d + "/a.dsk"] if drive else ["-cassetteplayer", d + "/a.cas"]
        cmd += ["-script", d + "/t.tcl"]
        try:
            r = subprocess.run(omsx_preflight.guarded(cmd), capture_output=True, timeout=max(60, limit))
        except subprocess.TimeoutExpired:
            return Answer([], [], "openMSX did not finish")
        try:
            with open(d + "/screen", encoding="utf-8", errors="replace") as f:
                how, *screen = f.read().split("\n")
        except FileNotFoundError:
            return Answer([], [], "openMSX: " + r.stderr.decode(errors="replace").strip()[-300:])
        printer = []
        if os.path.exists(d + "/printer"):
            with open(d + "/printer", "rb") as f:
                printer = f.read().decode("latin-1").replace("\r", "").rstrip("\n").split("\n")
    screen = [x.rstrip() for x in screen]
    printer = printer if any(printer) else []
    error = f"no Ok after {limit:g} s"
    if how == "done":
        end = max(i for i, x in enumerate(screen) if x.strip() == f'?"{MARK}"')
        error = "the screen is full, its top may be gone: use LPRINT" if end >= 20 else ""
        screen = screen[:end - 1]       # without the Ok
        if not drive and screen and screen[0].startswith("Found:"):
            del screen[0]
    while screen and not screen[-1]:
        screen.pop()
    return Answer(screen, printer, error)


def peeks_rom(line):
    """a PEEK whose address is not plainly in RAM"""
    for x in re.finditer(r"PEEK *\( *([^)]*)", line.upper()):
        n = re.fullmatch(r"&H([0-9A-F]{1,4}) *(\+ *[A-Z][A-Z0-9]?%? *)?", x[1])
        if not n or int(n[1], 16) < 0x8000:
            return True
    return False


def run(program, machines, files=None, limit=120):
    lines = program.replace("\r", "").split("\n") if isinstance(program, str) else list(program)
    lines = [x for x in lines if x.strip()]
    if files and not all(map(has_drive, machines)):
        raise ValueError("a file needs a drive on every machine")
    for x in lines:
        if not re.match(r"\d", x):
            raise ValueError("a line without a number: " + x)
        if len(x) > 254:
            raise ValueError("a line of more than 254 characters: " + x[:40])
        if peeks_rom(x) and any(not m.startswith("zerobas_") for m in machines):
            raise ValueError("a PEEK that may read an original machine's ROM: " + x)
    with concurrent.futures.ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        return dict(zip(machines, pool.map(lambda m: one(m, lines, files or {}, limit), machines)))


def show(answers):
    groups = {}
    for m, a in answers.items():
        groups.setdefault((tuple(a.screen), tuple(a.printer), a.error), []).append(m)
    for (screen, printer, error), machines in groups.items():
        print("==", " ".join(machines))
        for title, lines in (("", screen), ("printer:", printer)):
            if lines:
                print("\n".join(([title] if title else []) + ["  " + x for x in lines]))
        if error:
            print("  !!", error)
    same = len(groups) == 1 and not next(iter(groups))[2]
    print("SAME on all" if same else f"{len(groups)} DIFFERENT answers" if len(groups) > 1 else "FAILED")
    return 0 if same else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("program")
    ap.add_argument("machines", nargs="*", default=["all"])
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--limit", type=float, default=120, help="seconds of the machine's time")
    a = ap.parse_args()
    if a.program == "-":
        program = sys.stdin.read()
    else:
        with open(a.program, encoding="latin-1") as f:
            program = f.read()
    files = {}
    for p in a.file:
        with open(p, "rb") as f:
            files[os.path.basename(p)] = f.read()
    machines = [m for x in a.machines or ["all"] for m in GROUPS.get(x, [x])]
    return show(run(program, machines, files, a.limit))


if __name__ == "__main__":
    sys.exit(main())
