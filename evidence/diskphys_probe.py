#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause
"""Three facts of the disk ROM's calls: what CALL FORMAT leaves on a disk that held files, DSKIO with its buffer in every page and
across page boundaries, and LSTOUT without a printer.

CLEAN-ROOM: typed commands and the disk image after them; our own MSX-DOS program (evidence/diskbuf.asm) and our own BASIC program,
which call published functions with our own data.

usage: python3 evidence/diskphys_probe.py MACHINE...              prints the rows
       python3 evidence/diskphys_probe.py --check MACHINE...      also fails when a machine's rows are not WANT (all six originals)
"""
import collections
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402,F401

DOS = os.path.join(HERE, "..", "build", "zerobas-dos-720k.dsk")
CHOICE = {"National_CF-3300": "4"}          # 2 sides, 80 tracks in each machine's own menu
LSTOUT = """10 CLEAR 200,&HBFFF:DEFINT A-Z:FOR I=0 TO 7:READ A$:POKE &HC000+I,VAL("&H"+A$):NEXT:DEFUSR=&HC000
20 DATA 0E,05,1E,41,CD,7D,F3,C9
30 PRINT "BEFORE":U=USR(0):PRINT "AFTER"
"""
ADDRESSES = "10 20 3E 3F 40 50 50 7C 7E 7F 80 A0".split()
WANT = {
    "format": ["737280 bytes; FAT 1 starts F9FFFF; the rest of it 0; root: 0; data area: one value; files: none, 713 KB free"],
    "DSKIO": [f"{a} 00000 0200 s 00000 0200 s" for a in ADDRESSES] + ["END"],
    "LSTOUT": ["no printer: waits; a printer again: b'A', it returns"],
}


def fmt(machine):
    img = msxrun.disk({"A.TXT": "hello", "DATA.BIN": b"\x5A" * 300000})
    s = msxrun.session(machine, ["CALL FORMAT", "a", CHOICE.get(machine, "4" if machine.startswith("zerobas") else "2"), "", "", "FILES", "PRINT DSKF(1)"],
                       disks={"a": img}, limit=400, silent=60)
    b, scr = s.disks["a"], " ".join(x.strip() for x in s.screens[-1])
    data = collections.Counter(b[14 * 512:])
    free = scr.split("DSKF(1)")[-1].split()[0]
    row = (f"{len(b)} bytes; FAT 1 starts {b[512:515].hex().upper()}; the rest of it {'0' if not any(b[515:4 * 512]) else 'NOT 0'}; root: "
           f"{'0' if not any(b[7 * 512:14 * 512]) else 'NOT 0'}; data area: {'one value' if len(data) == 1 else 'MORE VALUES'}; files: "
           f"{'none' if 'File not found' in scr else 'SOME'}, {free} KB free")
    return [row], f"the data area's value ${data.most_common(1)[0][0]:02X}"


def dskio(machine):
    com = os.path.join(tempfile.mkdtemp(), "d.com")
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", os.path.join(HERE, "diskbuf.asm"), com], check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    with open(com, "rb") as f:
        s = msxrun.session(machine, ["", "", "D"], disks={"a": msxrun.disk({"D.COM": f.read()}, base=DOS)}, limit=120, silent=25)
    return s.printer.decode("latin-1").split("\r\n")[:-1] or ["NOTHING"], ""


def lstout(machine):
    # the printer goes out before RUN; 30 s later the screen's rows are looked at and it comes back
    look = "set ::seen [expr {[string match *AFTER* [get_screen]] ? {returned} : {waits}}]{;} plug printerport logger"
    s = msxrun.session(machine, ["!unplug printerport", "!after time 30 {" + look.replace("{;}", ";") + "}", 'RUN"T.BAS', "!mr_note $::seen"],
                       disks={"a": msxrun.disk({"T.BAS": LSTOUT})}, limit=90, silent=40)
    end = "it returns" if any(x.strip() == "AFTER" for x in s.screens[-1]) else "it does not return"
    return [f"no printer: {''.join(s.notes)}; a printer again: {s.printer!r}, {end}"], ""


KINDS = {"format": fmt, "DSKIO": dskio, "LSTOUT": lstout}


def main(argv):
    machines = [a for a in argv if not a.startswith("--")]
    jobs = [(m, k) for m in machines for k in KINDS]
    with ThreadPoolExecutor(9) as ex:
        got = list(ex.map(lambda j: KINDS[j[1]](j[0]), jobs))
    bad = 0
    for (m, k), (rows, note) in zip(jobs, got):
        same = rows == WANT[k]
        bad += not same
        print(f"{m}: {k}: {'as WANT' if same else 'DIFFERENT'}{'; ' + note if note else ''}")
        if not same:
            print(*("   " + r[:300] for r in rows[:14]), sep="\n")
    return 1 if bad and "--check" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
