#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of KILL, NAME, COPY, FILES and LFILES (docs/keywords; docs/spec-method.md §3a). Each case is a machine at its first prompt with a disk of its own that
holds the same eleven small files. What is kept: what the screen shows after each command, what the printer got, and the disk's directory afterwards in its order, with the date and
the contents of each file that is new or changed.

    python3 probes/basic/spec/kdir.py [WORD ...]     both machines, into scratch/KDR_run1.out, and where they differ

Clean room: typed BASIC and our own files; the text screen, the printer and our own disk out.
"""
import sys
from concurrent.futures import ThreadPoolExecutor

import kfil
import kgfx
import kopn
import kprg
import msxrun

RUN = "KDR_run1.out"
MACHINES = kfil.MACHINES
FILES = {"A.TXT": b"one", "B.TXT": b"two!", "AB.TXT": b"three", "C.BIN": b"\1\2\x1a\3", "N": b"none", "LONGNAME.EXT": b"long", "E.TXT": b"", "BIG.BIN": bytes(range(65, 91)) * 60, "RO.DAT": b"ro", "HID.DAT": b"hid", "SYS.DAT": b"sys"}
ATTRIBUTES = {"RO.DAT": 1, "HID.DAT": 2, "SYS.DAT": 4}
ROOT_AT, DAY = 7 * 512, 0x0A21                              # the first directory sector; 1 January 1985
WRITE = 'OPEN"W"FOROUTPUTAS1:?#1,"x"'
READ = 'OPEN"A.TXT"FORINPUTAS1'

BAD = ['""', '"Q:A.TXT"', '"XY:A.TXT"', '"A.B.C"', '".TXT"', '"A/B"', "5", "A", "1/0", '"CRT:"', '"LPT:"', '"GRP:"']


CASES = {
    "KILL": [("one", x) for x in (['KILL"A.TXT"'], ['KILL"A:A.TXT"'], ['KILL"a.txt"'], ['KILL"N"'], ['KILL"N."'], ['KILL"LONGNAME.EXT"'], ['KILL"LONGNAMEEXT"'], ['KILL"E.TXT"'], ['KILL"A.TXT":PRINT 1'], ['A$="A":KILLA$+".TXT"'], ['KILL("A.TXT")'], ['KILL" A.TXT"'], ['KILL"@:A.TXT"'],
                                  ['KILL"A.TXT"', 'KILL"A.TXT"'], ["10 KILL\"A.TXT\"", "20 PRINT 1", "RUN"], ['KILL"RO.DAT"'], ['KILL"HID.DAT"'], ['KILL"SYS.DAT"'], ['PRINT DSKF(0):KILL"BIG.BIN":PRINT DSKF(0)'], ['PRINT DSKF(0):KILL"E.TXT":PRINT DSKF(0)'])]
    + [("many", x) for x in (['KILL"*.TXT"'], ['KILL"?.TXT"'], ['KILL"A*.*"'], ['KILL"*.*"'], ['KILL"*"'], ['KILL"*.DAT"'], ['KILL"??????.TXT"'], ['KILL"A:"'], ['KILL"*.NO"'], ['KILL"*A.TXT"'])]
    + [("open", x) for x in ([READ, 'KILL"A.TXT"', "LINEINPUT#1,A$:PRINTA$"], [READ, 'KILL"a.txt"'], [READ, 'KILL"*.TXT"'], ['OPEN"E.TXT"FORAPPENDAS1', 'KILL"*.TXT"'], [READ, 'KILL"B.TXT"', "LINEINPUT#1,A$:PRINTA$"], [READ + ':CLOSE:KILL"A.TXT"'], [WRITE, 'KILL"W"', "CLOSE"], ['OPEN"A.TXT"AS1', 'KILL"A.TXT"'], [READ, 'KILL"A:A.TXT"'])]
    + [("name", [f"KILL{x}"]) for x in BAD + ['"NO"', '" "']]
    + [("form", [x]) for x in ("KILL", "KILL,", 'KILL"A.TXT",', 'KILL"A.TXT","B.TXT"', 'KILL"A.TXT"X', 'KILL"A.TXT";', 'KILL#1', 'KILL"A.TXT" 5')]
    + [("order", [x]) for x in ('KILL""X', 'KILL"Q:A"X', 'KILL"NO"X', 'KILL"*.NO"X')],
    "NAME": [("one", x) for x in (['NAME"A.TXT"AS"X.TXT"'], ['NAME"A.TXT"AS"X"'], ['NAME"a.txt"AS"x.y"'], ['NAME"A:A.TXT"AS"X"'], ['NAME"A.TXT"AS"A:X"'], ['NAME"A.TXT"AS"X":PRINT 1'], ['A$="N":B$="M":NAMEA$ASB$'], ['NAME"N"A S"M"'], ['NAME("N")AS("M")'], ['NAME"E.TXT"AS"E.E"'],
                                  ['NAME"HID.DAT"AS"X"'], ['NAME"RO.DAT"AS"X"'], ['NAME"SYS.DAT"AS"X"'], ['NAME"A.TXT"AS"X"', 'OPEN"X"FORINPUTAS1:PRINT LOF(1)'], ['NAME"N"AS"X"', 'NAME"X"AS"N"'])]
    + [("taken", [x]) for x in ('NAME"A.TXT"AS"B.TXT"', 'NAME"A.TXT"AS"A.TXT"', 'NAME"A.TXT"AS"a.txt"', 'NAME"A.TXT"AS"HID.DAT"')]
    + [("many", [x]) for x in ('NAME"*.TXT"AS"*.DOC"', 'NAME"A*.TXT"AS"X*.TXT"', 'NAME"A.TXT"AS"?B.C"', 'NAME"A.TXT"AS"*.NEW"', 'NAME"*.BIN"AS"Z"', 'NAME"*.NO"AS"*.X"', 'NAME"?.TXT"AS"C?.TXT"')]
    + [("open", x) for x in ([READ, 'NAME"A.TXT"AS"X"', "LINEINPUT#1,A$:PRINTA$"], [READ, 'NAME"a.txt"AS"X"'], [READ, 'NAME"B.TXT"AS"X"'], [READ, 'NAME"A.TXT"'], [READ, 'NAME"A.TXT"AS5'], [READ + ':CLOSE:NAME"A.TXT"AS"X"'], [READ, 'NAME"B.TXT"AS"A.TXT"'])]
    + [("name", [f'NAME{x}AS"X"']) for x in BAD + ['"NO"']] + [("name", [f'NAME"A.TXT"AS{x}']) for x in BAD + ['"B:X"']]
    + [("form", [x]) for x in ("NAME", 'NAME"A.TXT"', 'NAME"A.TXT"AS', 'NAME"A.TXT","X"', 'NAME"A.TXT"TO"X"', 'NAME"A.TXT"AS"X"Y', 'NAME"A.TXT"AS"X",', 'NAME,', 'NAME#1AS"X"', 'NAME"A.TXT"A"X"', 'NAME"A.TXT"AS"X"5')]
    + [("order", [x]) for x in ('NAME"NO"', 'NAME"NO"AS5', 'NAME"NO"AS""', 'NAME"NO"X', 'NAME""', 'NAME"NO"AS"X"Y', 'NAME"A.TXT"AS"B.TXT"Y', 'NAME"A.TXT"AS""Y')],
    "COPY": [("one", x) for x in (['COPY"A.TXT"TO"X.TXT"'], ['COPY"a.txt"TO"x"'], ['COPY"BIG.BIN"TO"X"'], ['COPY"E.TXT"TO"X"'], ['COPY"C.BIN"TO"X"'], ['COPY"A.TXT"TO"X":PRINT 1'], ['A$="N":B$="M":COPYA$TOB$'], ['COPY"A:A.TXT"TO"A:X"'], ['COPY "N" T O "M"'], ['COPY("N")TO("M")'],
                                  ['COPY"HID.DAT"TO"X"'], ['COPY"SYS.DAT"TO"X"'], ['COPY"RO.DAT"TO"X"'], ['KILL"B.TXT":COPY"A.TXT"TO"X"'], ['COPY"A.TXT"TO"X"', 'OPEN"X"FORINPUTAS1:PRINT LOF(1)'])]
    + [("over", x) for x in (['COPY"A.TXT"TO"B.TXT"'], ['COPY"A.TXT"TO"BIG.BIN"'], ['COPY"BIG.BIN"TO"A.TXT"'], ['COPY"A.TXT"TO"RO.DAT"'], ['COPY"A.TXT"TO"HID.DAT"'], ['COPY"E.TXT"TO"B.TXT"'])]
    + [("itself", [x]) for x in ('COPY"A.TXT"TO"A.TXT"', 'COPY"a.txt"TO"A.TXT"', 'COPY"A.TXT"TO"A:"', 'COPY"*.TXT"TO"*.TXT"', 'COPY"A.TXT"')]
    + [("small", [x]) for x in ('COPY"A.TXT"TO"a.txt"', 'COPY"a.txt"TO"a.txt"', 'COPY"E.TXT"TO"e.txt"', 'COPY"*.TXT"TO"a.txt"')]
    + [("many", x) for x in (['COPY"*.TXT"TO"*.DOC"'], ['COPY"*.BIN"TO"Z"'], ['COPY"?.TXT"TO"C?.TXT"'], ['COPY"A.TXT"TO"X?.*"'], ['COPY"A.TXT"TO"?B.C"'], ['COPY"*.TXT"TO"Z.TXT"'], ['COPY"N"TO"*.X"'], ['COPY"*.DAT"TO"*.X"'], ['COPY"A.TXT"TO"*"'], ['COPY"LONGNAME.EXT"TO"X???Y*.?"'], ['KILL"A.TXT":COPY"?.TXT"TO"Z.TXT"'],
                                    ['COPY"*.NO"TO"X"'])]
    + [("open", x) for x in ([READ, 'COPY"A.TXT"TO"X"', "LINEINPUT#1,A$:PRINTA$"], [READ, 'COPY"a.txt"TO"X"'], [READ, 'COPY"B.TXT"TO"X"', "LINEINPUT#1,A$:PRINTA$"], [READ, 'COPY"B.TXT"TO"A.TXT"'], [READ, 'COPY"A.TXT"'], [WRITE, 'COPY"W"TO"X"', "CLOSE"], [READ, 'COPY"*.TXT"TO"*.X"'], ['OPEN"AB.TXT"FORINPUTAS1', 'COPY"*.TXT"TO"*.X"'])]
    + [("name", [f'COPY{x}TO"X"']) for x in BAD + ['"NO"']] + [("name", [f'COPY"A.TXT"TO{x}']) for x in BAD]
    + [("form", [x]) for x in ("COPY", 'COPY"A.TXT"TO', 'COPY"A.TXT","X"', 'COPY"A.TXT"AS"X"', 'COPY"A.TXT"TO"X"Y', 'COPY"A.TXT"TO"X",', "COPY,", 'COPY#1TO"X"', 'COPY"A.TXT"TO"X"5', 'COPY"A.TXT"X')]
    + [("order", [x]) for x in ('COPY"NO"', 'COPY"NO"TO5', 'COPY"NO"TO""', 'COPY"NO"X', 'COPY""', 'COPY"NO"TO"X"Y', 'COPY"A.TXT"TO""Y', 'COPY"A.TXT"TO"A.TXT"Y')],
}
LISTS = [("list", x) for x in ([""], ['"*.*"'], ['"*.TXT"'], ['"?.TXT"'], ['"A*.TXT"'], ['"A.TXT"'], ['"a.txt"'], ['"N"'], ['"N."'], ['"*"'], ['"A:"'], ['"A:*.TXT"'], ['"@:"'], ['" "'], ['"*A.TXT"'], ['"A?.*"'], ['"LONGNAMEEXT"'], ['"*.DAT"'], ['"HID.DAT"'], ['"????????.BIN"'], ['("N")'], ['"A."+"TXT"'])]
TAIL = [("name", x) for x in [[y] for y in BAD if ":" not in y or "Q" in y or "X" in y] + [['"CRT:"'], ['"NO"'], ['"*.NO"']]] + [("form", [x]) for x in (",", '"N",', '"N","A.TXT"', '"N"X', "#1", '"N";', '"N"5')] + [("order", [x]) for x in ('""X', '"Q:N"X', '"NO"X')]
CASES["FILES"] = [(law, [f"FILES{x[0]}"]) for law, x in LISTS + TAIL] + [("place", x) for x in (["FILES:PRINT 1"], ['PRINT "x";:FILES"N"'], ['PRINT "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxx";:FILES"?.TXT"'], ['FILES"N":PRINTPOS(0)'], ["WIDTH 20:FILES"], ["WIDTH 26:FILES"], ["WIDTH 12:FILES\"*.BIN\""], ['FILES"*.TXT":FILES"N"'],
                                                                                                 [WRITE, "FILES", "CLOSE:FILES"], ['KILL"*.*":FILES'], ["10 FILES\"N\"", "20 PRINT 1", "RUN"])]
CASES["LFILES"] = [(law, [f"LFILES{x[0]}"]) for law, x in LISTS + TAIL] + [("place", x) for x in (["LFILES:PRINT 1"], ['LPRINT "x";:LFILES"N"'], ['LFILES"N":PRINTLPOS(0)'], ['LFILES"N":LPRINT 1'], ['KILL"*.*":LFILES'], ["10 LFILES\"N\"", "20 PRINT 1", "RUN"])]
OUTPUTS = ["shown", "paper", "files"]


def short(name):
    stem, _, ext = name.partition(".")
    return stem.ljust(8) + ext.ljust(3)


def image():
    """the disk: file n has the time n o'clock on DAY"""
    out = bytearray(msxrun.disk(FILES))
    for i, name in enumerate(FILES):
        at = ROOT_AT + 32 * i
        assert out[at:at + 11].decode() == short(name)
        out[at + 11] = ATTRIBUTES.get(name, 0)
        out[at + 22:at + 26] = (i << 11).to_bytes(2, "little") + DAY.to_bytes(2, "little")
    return bytes(out)


def entries(disk):
    """the directory in its order: just the name for a file that is as it was, else name, attributes, hour, date, length and contents"""
    known = {short(k): v for k, v in FILES.items()}
    files, out = kopn.directory(disk), []
    for at in range(ROOT_AT, 14 * 512, 32):
        name = disk[at:at + 11].decode("latin-1")
        if name[0] in "\0\xe5":
            out.append("-" if name[0] != "\0" else "")
            continue
        name, data = next(files)
        time, day = (int.from_bytes(disk[at + i:at + i + 2], "little") for i in (22, 24))
        hour = time >> 11 if day == DAY else -1
        same = known.get(name) == data and day == DAY and list(known).index(name) == hour and disk[at + 11] == ATTRIBUTES.get(name.strip()[:8].strip() + "." + name[8:].strip(), 0)
        out.append(name.rstrip() if same else f"{kopn.line(name, data)}\t{disk[at + 11]}\t{hour if hour >= 0 else 'new'}")
    while out and not out[-1]:
        out.pop()
    return out


def measure(job):
    who, word, lines = job
    keys = kprg.typed(lines)
    s = msxrun.session(dict(MACHINES)[who], keys, disks={"a": image()}, silent=15, limit=300)
    return {"shown": kprg.rows(keys, s), "paper": s.printer.decode("latin-1"), "files": entries(s.disks["a"])}


def everything(whos):
    jobs = [(w, k, ls) for w in whos for k, cs in CASES.items() for _, ls in cs]
    out = {}
    with ThreadPoolExecutor(8) as ex:
        for (w, k, _), got in zip(jobs, ex.map(measure, jobs)):
            out.setdefault((w, k), []).append(got)
    return out


def live_copy(run_file, td):
    return kgfx.live_copy(run_file, td, everything, __file__)


def load():
    return kprg.load(RUN, CASES)


def shown(x):
    return kprg.shown({**x, "files": []}) + "  [" + ", ".join(y.replace("\t", " ") for y in x["files"]) + "]"


if __name__ == "__main__":
    raise SystemExit(kprg.main(sys.argv[1:], RUN, CASES, everything, __file__, shown))
