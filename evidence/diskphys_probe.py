#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause
"""Facts of the disk ROM's calls: what CALL FORMAT leaves on a disk that held files, DSKIO with its buffer in every page and
across page boundaries, LSTOUT without a printer, the key CONST holds after CTRL+STOP, and the calls RDABS, WRABS and ALLOC from BASIC when the disk
cannot do it.

CLEAN-ROOM: typed commands and the disk image after them; our own MSX-DOS program (evidence/diskbuf.asm) and our own BASIC program,
which call published functions with our own data.

usage: python3 evidence/diskphys_probe.py MACHINE...              prints the rows
       python3 evidence/diskphys_probe.py --check MACHINE...      also fails when a machine's rows are not WANT (all six originals)
"""
import collections
import gzip
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402,F401

from dskierr_probe import dmk  # noqa: E402

DOS = os.path.join(HERE, "..", "build", "zerobas-dos-720k.dsk")
CHOICE = {"National_CF-3300": "4"}          # 2 sides, 80 tracks in each machine's own menu
LSTOUT = """10 CLEAR 200,&HBFFF:DEFINT A-Z:FOR I=0 TO 7:READ A$:POKE &HC000+I,VAL("&H"+A$):NEXT:DEFUSR=&HC000
20 DATA 0E,05,1E,41,CD,7D,F3,C9
30 PRINT "BEFORE":U=USR(0):PRINT "AFTER"
"""
SECTOR = """1 CLEAR 400,&HBFFF:DEFINT A-Z:FOR I=0 TO 20:READ A$:POKE &HC000+I,VAL("&H"+A$):NEXT:DEFUSR=&HC000:ON ERROR GOTO 9
2 DATA 3A,F0,C0,4F,ED,5B,F2,C0,2A,F4,C0,CD,7D,F3,32,F6,C0,22,F8,C0,C9
3 H=0:F=26:D=&HC400:GOSUB 5:F=%d:D=%d:H=%d:PRINT"READY":A$=INPUT$(1):GOSUB 5:LPRINT"answer";A:LPRINT"END":END
5 POKE &HC0F0,F:POKE &HC0F2,PEEK(VARPTR(D)):POKE &HC0F3,PEEK(VARPTR(D)+1):POKE &HC0F4,PEEK(VARPTR(H)):POKE &HC0F5,PEEK(VARPTR(H)+1):U=USR(0):A=PEEK(&HC0F6):RETURN
9 LPRINT "ERR";ERR:LPRINT"END":END
"""
HOLD = """10 CLEAR 200,&HBFFF:DEFINT A-Z:FOR I=0 TO 14:READ A$:POKE &HC000+I,VAL("&H"+A$):NEXT:DEFUSR=&HC000
20 DATA 3A,F0,C0,4F,3A,F1,C0,5F,CD,7D,F3,32,F2,C0,C9
"""
KEEP = """30 POKE &HFBF0,81:POKE &HF3FA,&HF0:POKE &HF3FB,&HFB:POKE &HF3F8,&HF1:POKE &HF3F9,&HFB:POKE &HC0F0,11:U=USR(0):LPRINT"CONST";PEEK(&HC0F2)
40 GOTO 40
"""
ASK = """30 POKE &HC0F0,11:U=USR(0):LPRINT"CONST";PEEK(&HC0F2):IF PEEK(&HC0F2) THEN POKE &HC0F0,8:U=USR(0):LPRINT"key";PEEK(&HC0F2)
"""
READ, WRITE, ALLOC = 47, 48, 27
CALLS = {READ: "read", WRITE: "write", ALLOC: "ALLOC, drive"}
# the disk, the call, its first sector, H = the count and L = drive A; then the answer or BASIC's error. A read past the end: 69 on four originals, 70
# on the CF-3300 and the NMS 8250. Every case has its own start.
SECTORS = [("good", READ, 700, "answer 0"), ("good", WRITE, 700, "answer 0"), ("good", READ, 1440, "ERR 69 or 70"), ("good", READ, 2000, "ERR 69 or 70"),
           ("good", WRITE, 1440, "ERR 69"), ("protected", WRITE, 700, "ERR 68"), ("sector 700 bad", READ, 700, "ERR 69"), ("sector 700 bad", WRITE, 701, "answer 0"),
           ("no disk", READ, 700, "ERR 70"), ("no disk", WRITE, 700, "ERR 70"),
           ("good", ALLOC, 1, "answer 2"), ("no disk", ALLOC, 1, "ERR 70")]
ADDRESSES = "10 20 3E 3F 40 50 50 7C 7E 7F 80 A0".split()
WANT = {
    "hold": ["CONST 255 CONST 255 key 81"],
    "format": ["737280 bytes; FAT 1 starts F9FFFF; the rest of it 0; root: 0; data area: one value; files: none, 713 KB free"],
    "DSKIO": [f"{a} 00000 0200 s 00000 0200 s" for a in ADDRESSES] + ["END"],
    "LSTOUT": ["no printer: waits; a printer again: b'A', it returns"],
    "sectors": [f"{d}: {CALLS[c]} {n}: {w}" for d, c, n, w in SECTORS],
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


def sector(machine, case):
    state, call, first, _ = case
    img, before = msxrun.disk({"T.BAS": SECTOR % (call, first, 256)}), []
    if state in ("protected", "sector 700 bad"):                        # openMSX takes a packed image as write-protected
        path = os.path.join(tempfile.mkdtemp(), "p.dsk.gz" if state == "protected" else "b.dmk")
        with open(path, "wb") as f:
            f.write(gzip.compress(img) if state == "protected" else dmk(img, {700}))
        img = path
    if state == "no disk":
        before = ["!after time 12 {catch {diska eject}}"]
    s = msxrun.session(machine, before + ['RUN"T.BAS'], disks={"a": img}, limit=130, silent=45, before="after time 34 { type_via_keybuf x }\n")
    got = " ".join(s.printer.decode("latin-1").split()).replace(" END", "") or "NOTHING"
    if first >= 1440 and call == READ and got in ("ERR 69", "ERR 70"):
        got = "ERR 69 or 70"
    return f"{state}: {CALLS[call]} {first}: {got}"


def sectors(machine):
    with ThreadPoolExecutor(5) as ex:
        return list(ex.map(lambda c: sector(machine, c), SECTORS)), ""


def hold(machine):
    """CONST takes a waiting key into the BDOS's hold; the program is stopped with CTRL+STOP, and a second one asks for the key"""
    stop = "!after time 9 {keymatrixdown 6 2; keymatrixdown 7 16; after time 0.4 {keymatrixup 7 16; keymatrixup 6 2}}"
    s = msxrun.session(machine, [stop, 'RUN"A.BAS', 'RUN"B.BAS'], disks={"a": msxrun.disk({"A.BAS": HOLD + KEEP, "B.BAS": HOLD + ASK})}, limit=130, silent=9)
    return [" ".join(s.printer.decode("latin-1").split())], ""


KINDS = {"hold": hold, "format": fmt, "DSKIO": dskio, "LSTOUT": lstout, "sectors": sectors}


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
