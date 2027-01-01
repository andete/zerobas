#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause
"""Facts of the disk ROM's calls: what CALL FORMAT leaves on a disk that held files, what the FORMAT dialogue ($4025) says and answers after an error, the sector DSKI$ reads for a number
the disk does not have, DSKIO with its buffer in every page and
across page boundaries, LSTOUT without a printer, the key CONST holds after CTRL+STOP, the calls RDABS, WRABS and ALLOC from BASIC when the disk
cannot do it, and MSX-DOS's drive B: on a machine with one drive.

CLEAN-ROOM: typed commands and the disk image after them; our own MSX-DOS programs (evidence/diskbuf.asm, evidence/fmterr.asm) and our own BASIC program,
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
# line 25: a second RETURN at the date question can wait in the hold already
KEEP = """25 POKE &HC0F0,11:U=USR(0):IF PEEK(&HC0F2) THEN POKE &HC0F0,8:U=USR(0):GOTO 25
30 POKE &HFBF0,81:POKE &HF3FA,&HF0:POKE &HF3FB,&HFB:POKE &HF3F8,&HF1:POKE &HF3F9,&HFB:POKE &HC0F0,11:U=USR(0):LPRINT"CONST";PEEK(&HC0F2)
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
# the disk, the menu's digit (0: 720 KB), the work area's size; then what the dialogue says. Each machine has its own words for a disk's error.
FORMATS = [("good", 0, 0x3000, "Format complete"), ("good", 7, 0x3000, "Bad parameter"), ("protected", 0, 0x3000, "the disk's error"), ("no disk", 0, 0x3000, "the disk's error")]
ERRORS = ("Write protected", "Not ready", "Disk error", "Disk write protected", "Disk offline", "Disk I/O error")
# DSKI$'s sector number -> the sector it reads on a 720 KB disk: the track is number / 18 as 16 bits, modulo 128
WRAPS = {-1: 1023, -32768: 512, 32767: 511, 2880: 576, 5000: 392}
ADDRESSES = "10 20 3E 3F 40 50 50 7C 7E 7F 80 A0".split()
WANT = {
    "hold": ["CONST 255 CONST 255 key 81"],
    "format": ["737280 bytes; FAT 1 starts F9FFFF; the rest of it 0; root: 0; data area: one value; files: none, 713 KB free"],
    "format errors": [f"{d}, choice {c or '720 KB'}: {w}; carry 0, A 00, other memory kept" for d, c, _, w in FORMATS],
    "DSKIO": [f"{a} 00000 0200 s 00000 0200 s" for a in ADDRESSES] + ["END"],
    "DSKI$": [f"DSKI$(0,{n}): sector {w}" for n, w in WRAPS.items()],
    "LSTOUT": ["no printer: waits; a printer again: b'A', it returns"],
    "drive B:": ["A>TYPE B:ONE.TXT", "Insert diskette for drive B:", "and strike a key when ready", "second disk", "A>TYPE B:ONE.TXT", "second disk",
                 "A>TYPE A:ONE.TXT", "Insert diskette for drive A:", "and strike a key when ready", "first disk", "A>TYPE A:ONE.TXT", "first disk"],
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


def program(name):
    com = os.path.join(tempfile.mkdtemp(), "d.com")
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", os.path.join(HERE, name), com], check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    with open(com, "rb") as f:
        return f.read()


def fmterror(machine, case):
    state, choice, size, _ = case
    img, where = msxrun.disk({"A.TXT": "hello"}), tempfile.mkdtemp()
    path = os.path.join(where, "t.dsk.gz" if state == "protected" else "t.dsk")
    with open(path, "wb") as f:
        f.write(gzip.compress(img) if state == "protected" else img)
    digit = choice or CHOICE.get(machine, "4" if machine.startswith("zerobas") else "2")
    swap = "diska eject" if state == "no disk" else "diska {" + path + "}"
    com = program("fmterr.asm")
    com = com[:5] + size.to_bytes(2, "little") + com[7:]
    # one timed line, as the format itself is silent for minutes; the screen is kept before the DOS prompt can clear it
    keys = [(4, swap), (6, 'type_via_keybuf "x\\r"'), (10, "type_via_keybuf a"), (14, f"type_via_keybuf {digit}"), (18, "type_via_keybuf y")]
    s = msxrun.session(machine, ["", "", "!" + "; ".join("after time %d {%s}" % k for k in keys), "D"],
                       disks={"a": msxrun.disk({"D.COM": com}, base=DOS)}, limit=420, silent=170)
    said = [x.strip() for x in s.screens[-1]]
    after = said[max([i for i, x in enumerate(said) if x.endswith("ey when ready") and "DOS disk" not in said[i - 1] and i < len(said) - 1][:1] or [0]) + 1:]
    text = next((x for x in after if x), "NOTHING")
    got = s.printer.decode("latin-1").split() + ["-"] * 3
    return (f"{state}, choice {choice or '720 KB'}: {'the disk' + chr(39) + 's error' if text in ERRORS else text}; carry {got[0]}, A {got[1]}, "
            f"other memory {got[2]}")


def fmterrors(machine):
    with ThreadPoolExecutor(4) as ex:
        return list(ex.map(lambda c: fmterror(machine, c), FORMATS)), ""


def dskio(machine):
    s = msxrun.session(machine, ["", "", "D"], disks={"a": msxrun.disk({"D.COM": program("diskbuf.asm")}, base=DOS)}, limit=120, silent=25)
    return s.printer.decode("latin-1").split("\r\n")[:-1] or ["NOTHING"], ""


def wrap(machine, n):
    img = bytearray(msxrun.disk({"A.TXT": "hello"}))
    for i in range(40, 1440):
        img[i * 512:i * 512 + 512] = (b"%04d" % i) * 128
    s = msxrun.session(machine, [f"A$=DSKI$(0,{n}):DSKO$ 0,701"], disks={"a": bytes(img)}, limit=60, silent=6)
    got = s.disks["a"][701 * 512:701 * 512 + 4].decode("latin-1")
    return f"DSKI$(0,{n}): " + ("no answer" if got == "0701" else f"sector {int(got)}" if got.isdigit() else "OTHER")


def wraps(machine):
    with ThreadPoolExecutor(5) as ex:
        return list(ex.map(lambda n: wrap(machine, n), WRAPS)), ""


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


def driveb(machine):
    """TYPE of a file on B: and on A:, each twice, the other disk put in at each question; a machine with two drives has nothing to ask"""
    work = tempfile.mkdtemp()
    for name in ("first", "second"):
        with open(f"{work}/{name}.dsk", "wb") as f:
            f.write(msxrun.disk({"ONE.TXT": f"{name} disk\r\n"}, base=DOS))
    lines = ["", "", "!mr_note [llength [info commands diskb]]"]
    for drive, name in (("B", "second"), ("A", "first")):
        lines += [f"TYPE {drive}:ONE.TXT", f"!diska {{{work}/{name}.dsk}}", " ", f"TYPE {drive}:ONE.TXT"]
    s = msxrun.session(machine, lines, disks={"a": f"{work}/first.dsk"}, limit=200, silent=8)
    if "".join(s.notes).strip() != "0":
        return WANT["drive B:"], "two drives, not asked"
    text = [x.strip() for x in s.screens[-1] if x.strip() not in ("", "A>")]
    return text[next((i for i, x in enumerate(text) if "TYPE" in x), 0):], ""


KINDS = {"drive B:": driveb, "hold": hold, "format": fmt, "format errors": fmterrors, "DSKIO": dskio, "DSKI$": wraps, "LSTOUT": lstout, "sectors": sectors}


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
