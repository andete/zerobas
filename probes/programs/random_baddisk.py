#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: BASIC programs of our own go in, what they print comes out (probes/lib/msxrun.py); nothing of a ROM is read.
"""Random BASIC programs on a disk that fails: each error has to be the original's.

    python3 probes/programs/random_baddisk.py --check [PAIR...]            ours against the recorded answers
    python3 probes/programs/random_baddisk.py --hunt FIRST-LAST [PAIR...]  new programs, original and ours side by side
    python3 probes/programs/random_baddisk.py --record FIRST-LAST [PAIR...]  run the originals and write random_basic/typed/baddisk.json (the other pairs stay, and
                                                                           the seeds on the other side of 10000)

A program is some ten disk statements. The disk is write-protected, full, not there, or has an unreadable sector: in a file, the directory, the FAT
or a free cluster. After each statement the error is printed, of a string its length and whether it is text of ours. SAVE as text ends the program when it succeeds. The seeds below 0 are SAVE as
text on such disks. A pair is a generation's original and our machine: 1, 2, 2p, and with MSX-DOS 2 220 (version 2.20) and 231 (2.31).
2b and 220b have two drives: the names get a drive, the failing disk is in B: for an odd seed and in A: for an even one, and the other drive holds a good disk with
files of other lengths. At the end the names and lengths on both disks are compared, and the clusters in use.
From seed 10001 on, the bad sector can't be written either.
The pairs with an s have one drive that is A: and B:. At each question for the other disk that one goes in; which disks were asked for is compared too."""
import json
import os
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "lib"), os.path.join(HERE, "..", "..", "evidence")]
import dskierr_probe  # noqa: E402
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402

ANSWERS = os.path.join(HERE, "random_basic", "typed", "baddisk.json")
PAIRS = {"1": ("National_CF-3300", "zerobas_MSX1_JP_DISK"), "2": ("Philips_NMS_8250", "zerobas_MSX2_EU_DISK"),
         "2p": ("Panasonic_FS-A1WSX", "zerobas_MSX2P_JP_DISK"), "220": ("Philips_NMS_8250+msxdos2", "zerobas_MSX2_EU+zerobas-dos2+zerobas-disk"),
         "231": ("Panasonic_FS-A1GT", "zerobas_MSXTR_JP_DISK"),
         "2b": ("Philips_NMS_8255", "zerobas_MSX2_EU+zerobas-disk-2drives"),
         "220b": ("Philips_NMS_8255+msxdos2", "zerobas_MSX2_EU+zerobas-dos2+zerobas-disk-2drives")}
PAIRS |= {p + "s": tuple(m + " swap" for m in PAIRS[p]) for p in ("1", "2p", "220")}
PAIRS["2s"] = "Philips_NMS_8250 swap", "zerobas_MSX2_EU+zerobas-disk swap"
TWO = {m for p in PAIRS if p[-1] in "bs" for m in PAIRS[p]}
# at `Insert diskette for drive X:` that disk goes in, and a second later a key is pressed; sw_a and sw_b: what the drive then gets.
# While it waits, the cursor (CSRX, $F3DD) stands behind the text.
# a question is answered once: the screen must have changed since the last answer
SWAP = """proc sw_l {} { set s [get_screen]; if {!$::sw_d && $s ne $::sw_s && [peek 0xF3DD] > 2 &&
 [regexp {drive ([AB]):[^!-~]*and strike a key when ready[^!-~]*$} $s x d]} { set ::sw_d 1; set ::sw_s $s;
 mr_note $d; if {$d eq "A"} { eval $::sw_a } else { eval $::sw_b }; after time 1 { __key " " }; after time 1.3 { set ::sw_d 0 } };
 after time 0.2 sw_l }; set ::sw_d 0; set ::sw_s ""; sw_l""".replace("\n", "")
TEXT = "0123456789ABCDE\r\n"
DEAD = 10000        # a seed above it: the bad sector cannot be written either
FILES = {"PROG.BAS": "", "SMALL.TXT": TEXT * 20, "BIG.TXT": TEXT * 260, "P.ASC": "10 REM\r\n20 A=1\r\n",
         "D.BIN": b"\xFE\x00\xC0\xFF\xC1\x00\xC0" + b"\x55" * 512, "ONE.TXT": TEXT, "MID.TXT": TEXT * 70}
GOOD = {**FILES, "SMALL.TXT": TEXT * 25, "BIG.TXT": TEXT * 150, "MID.TXT": TEXT * 90, "ONE.TXT": TEXT * 2}
# SAVE as text: how long the program is, and the free clusters or a protected disk
SAVES = {-1: (2, "prot"), -2: (60, "prot"), -3: (2, 708), -4: (60, 707), -5: (60, 708), -6: (6, 712)}


def stmt(r):
    n = r.choice((1, 1, 1, 2))
    f = r.choice(("SMALL.TXT", "BIG.TXT", "MID.TXT", "ONE.TXT", "NEW.TXT", "NEW2.TXT"))
    c = r.random()

    def opened(mode, more=""):
        return f'OPEN "{f}" {mode} AS #{n}{more}'
    if c < .20:
        return r.choice((opened("FOR INPUT"), opened("FOR INPUT"), opened("FOR OUTPUT"), opened("FOR APPEND"), opened("", "LEN=17")))
    if c < .30:
        return f"PRINT#{n}," + r.choice(('"Q"', "STRING$(200,65)", "STRING$(200,65);STRING$(200,66);STRING$(200,67)"))
    if c < .38:
        return f"A$=INPUT$({r.choice((1, 17, 170, 255))},#{n}):GOSUB 700"
    if c < .44:
        return f"LINE INPUT#{n},A$:GOSUB 700"
    if c < .48:
        return f"INPUT#{n},A$:GOSUB 700"
    if c < .58:
        return "CLOSE" + r.choice(("", f"#{n}"))
    if c < .67:
        return f"LPRINT {'LOF' if c < .62 else 'EOF' if c < .65 else 'LOC'}({n});"
    if c < .72:
        return f"FIELD#{n},17 AS B$:GET#{n},{r.choice((1, 2, 30, 60))}:A$=B$:GOSUB 700"
    if c < .75:
        return f'FIELD#{n},17 AS B$:LSET B$="ZZZZ":PUT#{n},{r.choice((1, 2, 5))}'
    if c < .79:
        return f'KILL "{f}"'
    if c < .82:
        return f'NAME "{f}" AS "{r.choice(("NEW.TXT", "NEW3.TXT"))}"'
    if c < .86:
        return f'COPY "{f}" TO "{r.choice(("NEW.TXT", "NEW3.TXT", "NEW4.TXT"))}"'
    if c < .88:
        return "LPRINT DSKF(0);"
    if c < .91:
        return 'FILES "%s"' % r.choice(("*.*", "SMALL.TXT", "NEW.TXT"))
    if c < .94:
        return 'BSAVE "%s",&HC000,&H%s' % (r.choice(("E.BIN", "D.BIN")), r.choice(("C0FF", "C8FF")))
    if c < .97:
        return 'POKE &HC010,0:BLOAD "D.BIN":LPRINT PEEK(&HC010);'
    return r.choice(('SAVE "S.BAS"', 'SAVE "S.ASC",A'))


def drives(line, r):
    """The statement with a drive before each file name."""
    line = re.sub(r'"([A-Z0-9*]+\.[A-Z*]+)"', lambda m: '"%s%s"' % (r.choice(("", "A:", "B:", "B:")), m[1]), line)
    return line.replace("DSKF(0)", "DSKF(%d)" % r.randrange(3))


def gen(seed, two=False):
    """The program's lines, what is wrong with the disk, and the random numbers for the rest."""
    dead, seed = seed > DEAD, seed - DEAD if seed > DEAD else seed
    if seed < 0:
        long, disk = SAVES[seed]
        return ["10 ON ERROR GOTO 90", '20 LPRINT "go":SAVE "S.ASC",A:LPRINT "after"', "30 IF R=0 THEN R=1:GOTO 20", '40 ON ERROR GOTO 0:END',
                "90 LPRINT ERR;ERL:RESUME NEXT"] + [f"{1000 + i} REM {'x' * 50}" for i in range(long)], disk, None
    r, d = random.Random(seed * 7919 + 5), random.Random(seed)
    lines = ["1 CLEAR 1500,&HBFFF:MAXFILES=2:ON ERROR GOTO 900", '2 T$="0123456789ABCDE"', "5 FOR I=&HC000 TO &HC9FF STEP 16:POKE I,85:NEXT"]
    for i in range(r.randrange(8, 17)):
        s = drives(stmt(r), d) if two else stmt(r)
        lines.append(f"{100 + 10 * i} K={i + 1}:{s}:GOSUB 800")
        if s.startswith("OPEN"):        # an OPEN that cannot read the file: it is open, but what a read gives is what the memory held
            n = s.split("#")[1][0]
            lines.append(f'{101 + 10 * i} IF F=69{" OR F=70" * dead} THEN LPRINT LOF({n});:GOSUB 800:PRINT#{n},"A":GOSUB 800:CLOSE#{n}:GOSUB 800')
    lines += ['600 CLOSE:K=99:GOSUB 800:END',
              '705 W=1:FOR I=1 TO LEN(A$):IF INSTR(T$+CHR$(13)+CHR$(10)+"QABCZ ",MID$(A$,I,1))=0 THEN W=0', '710 NEXT:LPRINT "(";LEN(A$);W;")";:RETURN',
              '800 LPRINT K;"e";E:F=E:E=0:RETURN', "900 E=ERR:RESUME NEXT"]
    lines.insert(-4, "700 REM")
    return lines, r.choice(("prot", "bad", "bad", "bad", "none", "full", "fullbad")), r


def unwritable(image, n):
    """The image as DMK, with a wrong checksum in the header of sector n: it can be neither read nor written."""
    disk = bytearray(dskierr_probe.dmk(image, set()))
    track = 16 + n // 9 * (dskierr_probe.TRACK + 128)
    mark = int.from_bytes(disk[track + 2 * (n % 9):track + 2 * (n % 9) + 2], "little") & 0x3FFF
    disk[track + mark + 5] ^= 0xFF
    return bytes(disk)


def make(seed, machine):
    """The program's lines, what is wrong, the disk's image, and the file that goes into the drive (None: no disk)."""
    lines, kind, r = gen(seed, machine in TWO)
    files = dict(FILES) if seed >= 0 else {}
    files["PROG.BAS"] = "\r\n".join(lines) + "\r\n\x1a"
    if seed < 0 and kind != "prot":
        files["FILL"] = b"F" * (1024 * (kind - (len(files["PROG.BAS"]) + 1023) // 1024 + 1))
        kind = "full"
    elif kind.startswith("full"):
        files["FILL"] = b"F" * (1024 * r.choice((697, 698, 699)))
    image = bytearray(msxrun.disk(files))
    image[0x20:0x2B] = b"VOL_ID\0\x12\x34\x56\x78"      # a turbo R starts MSX-DOS 2 with it
    image = bytes(image)
    base = probe_tmp.tmp(f"baddisk{seed}{machine.replace('+', '-').replace(' ', '-')}")
    at, place = 14, {}
    for name, data in files.items():
        size = max(1, (len(data) + 1023) // 1024)
        place[name] = at
        at += 2 * size
    if kind in ("bad", "fullbad"):
        what = r.choice(("data", "data", "data", "dir", "fat", "free"))
        if what == "data":
            name = r.choice(("SMALL.TXT", "BIG.TXT", "MID.TXT", "D.BIN", "BIG.TXT"))
            bad = place[name] + r.randrange((len(files[name]) + 511) // 512)
        else:
            bad = r.choice((7, 8, 9)) if what == "dir" else r.choice((1, 2, 4)) if what == "fat" else at + r.randrange(6)
        with open(base + ".dmk", "wb") as f:
            f.write(unwritable(image, bad) if seed > DEAD else dskierr_probe.dmk(image, {bad}))
        return lines, f"{kind} {what} {bad}", image, base + ".dmk"
    if kind == "none":
        return lines, kind, image, None
    with open(base + ".dsk", "wb") as f:
        f.write(image)
    if kind == "prot":
        os.chmod(base + ".dsk", 0o444)
    return lines, kind, image, base + ".dsk"


def catalog(image):
    """The names and lengths in the directory, and the clusters in use in each copy of the FAT."""
    names = [image[i:i + 11].decode("latin1") + " %d" % int.from_bytes(image[i + 28:i + 32], "little") for i in range(7 * 512, 14 * 512, 32) if image[i] not in (0, 0xE5)]
    return sorted(names) + ["%d in use" % sum(1 for c in range(2, 715) if (image[f + c * 3 // 2] | image[f + c * 3 // 2 + 1] << 8) >> 4 * (c & 1) & 0xFFF) for f in (512, 2048)]


def run(job):
    seed, machine = job
    lines, _, image, path = make(seed, machine)
    date = [""] if "3300" in machine or "MSX1" in machine else []
    drive, disks, after = "a", {"a": image}, []
    if machine in TWO:
        good = bytearray(msxrun.disk({**GOOD, "PROG.BAS": "\r\n".join(lines) + "\r\n\x1a"}))
        good[0x20:0x2B] = image[0x20:0x2B]
        drive = "ab"[seed % 2]
        disks = {"a": image, "b": bytes(good)} if drive == "a" else {"a": bytes(good), "b": bytes(good)}
    fail = "diska eject" if path is None else "diska {%s}" % path
    lines, swap = ["!" + fail.replace("diska", f"disk{drive}")], machine.endswith(" swap")
    if swap:
        other = probe_tmp.tmp(f"baddisk-good{seed}{machine.replace('+', '-').replace(' ', '-')}") + ".dsk"
        with open(other, "wb") as f:
            f.write(good)
        put = {drive: fail, "ba"[drive == "b"]: "diska {%s}" % other}
        lines, disks = ["!set ::sw_a {%s}; set ::sw_b {%s}; %s" % (put["a"], put["b"], put["a"]), "!" + SWAP], {"a": disks["a"]}
    s = msxrun.session(machine.split()[0], date + ["SCREEN 0:WIDTH 40" + ":KEY OFF" * swap, 'LOAD "PROG.BAS"', *lines, "RUN", 'LPRINT "END"'], disks=disks, limit=900, silent=60)
    if machine in TWO:
        rest = open(other, "rb").read() if swap else s.disks["b" if drive == "a" else "a"]
        after = catalog(rest) + (catalog(open(path, "rb").read()) if path and path.endswith(".dsk") else [])
        after += ["asked for " + "".join(s.notes.split())] if swap else []
    return bytes(s.printer).decode("latin1").replace("\r", "").split("\n") + after


def answers(jobs):
    with ThreadPoolExecutor(8) as ex:
        return dict(zip(jobs, ex.map(run, jobs)))


def compare(pair, want, got):
    bad = 0
    for seed, a in want.items():
        b = got[seed]
        if "END" not in a or a == b:
            continue            # the original has not come to the end: no answer
        bad += 1
        lines, kind = gen(seed, pair[-1] in "bs")[0], make(seed, "show" + pair)[1]
        if a[:a.index("END")] == b[:b.index("END")] if "END" in b else False:
            print(f"{pair}, seed {seed}, disk: {kind}: the disks differ\n    original only {sorted(set(a) - set(b))}\n    ours only     {sorted(set(b) - set(a))}")
            continue
        i = next((i for i, (p, q) in enumerate(zip(a, b)) if p != q), min(len(a), len(b)))
        print(f"{pair}, seed {seed}, disk: {kind}")
        for k in range(max(0, i - 3), i + 3):
            line = next((x for x in lines if f" K={k + 1}:" in x), "") if seed >= 0 else ""
            print(f"    {line[:88]:88s} | {(a[k] if k < len(a) else '-')[:30]:30s} | {(b[k] if k < len(b) else '-')[:30]}")
    ended = sum("END" in a for a in want.values())
    print(f"baddisk {pair}: {ended} programs, {bad} differ")
    return bad != 0 or not ended


def main(argv):
    if argv[:1] == ["--check"]:
        stored = json.load(open(ANSWERS))
        want = {p: {int(s): stored[p][s] if isinstance(stored[p][s], list) else stored[stored[p][s]][s] for s in stored[p]} for p in argv[1:] or stored}
        got = answers([(s, PAIRS[p][1]) for p in want for s in want[p]])
        return max([compare(p, want[p], {s: got[s, PAIRS[p][1]] for s in want[p]}) for p in want])
    if len(argv) < 2 or argv[0] not in ("--hunt", "--record"):
        print(__doc__)
        return 2
    first, last = (int(x) for x in argv[1].rsplit("-", 1))
    seeds, pairs = [*(SAVES if first <= DEAD else ()), *range(first, last + 1)] if argv[0] == "--record" else range(first, last + 1), argv[2:] or list(PAIRS)
    if argv[0] == "--hunt":
        got = answers([(s, m) for p in pairs for s in seeds for m in PAIRS[p]])
        return max([compare(p, {s: got[s, PAIRS[p][0]] for s in seeds}, {s: got[s, PAIRS[p][1]] for s in seeds}) for p in pairs])
    jobs = {p: [s for s in seeds if s > 0 or p[-1] not in "bs"] for p in pairs}
    got, stored = answers([(s, PAIRS[p][0]) for p in pairs for s in jobs[p]]), json.load(open(ANSWERS)) if argv[2:] else {}
    for p in pairs:             # an answer that another original gave is named by its pair
        stored[p] = {s: a for s, a in stored.get(p, {}).items() if (int(s) > DEAD) != (first > DEAD)}
        for s in jobs[p]:
            a = got[s, PAIRS[p][0]]
            if "END" in a:
                stored[p][str(s)] = next((q for q in stored if q != p and stored[q].get(str(s)) == a), a)
    with open(ANSWERS, "w") as f:
        json.dump(stored, f, indent=0)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
