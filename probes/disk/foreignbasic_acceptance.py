#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC's acceptance (2026-12-04): zerobas's disk ROM under a FOREIGN BASIC, against the reference.

The target (Joost 2026-12-03): "bring the disk rom basic abi to a finish so the disk rom extension can also run disk
basic with e.g. a vg8020". Each row boots, on a fresh copy of disk/test720.dsk,

  ZB_FOREIGN_VG_8020     the Philips VG-8020 (its own MSX BASIC 1.0) + zerobas's disk ROM in slot 1
  REF_VG_8020_NMS_1200   the Philips VG-8020 + the Philips NMS 1200            (tools/install-foreign-machines.py)
  National_CF-3300       for the rows in REF_FOR only: the disk interface ours implements (FORMAT's dialogue)

answers the date prompt, clears the screen, types the row's lines and compares the WHOLE screen. The reference side
is a fixed ROM pair, served by the reference cache after its first run (probe_refcache).

OPEN rows (OPEN below) are what D-FOREIGNBASIC has not delivered yet: they are EXPECTED to differ, and one that
starts to agree turns the suite RED ("XPASS") until it is moved out of OPEN -- so "done" is this set being empty.

Normalised before comparing, each a KNOWN divergence with its own record:
  * the disk ROM's line: "zerobas Disk BASIC" vs "Disk BASIC version 1.0" (D-FOREIGNBASIC step 3: the text is
    Joost's "ZB Disk BASIC 1.0" -- a chosen difference, not a defect);
  * "Bytes free": ours 2 B fewer. The disk ROM's RAM claim is the CF-3300's (HIMEM $DE77, as disk/equates.inc
    DISK_HIMEM); the NMS 1200 claims 2 B less ($DE79). The CF-3300 + its own BASIC gives the same 23408 as ours
    (evidence/AE_fre2.out) -- the disk interface's own figure, as the FORMAT row's (REF_FOR).

Vacuity: a row whose REFERENCE screen is empty, or lacks the row's own anchor text, is an instrument fault (exit 2).
Clean-room: both machines are black boxes; screens only.

Usage: python3 probes/disk/foreignbasic_acceptance.py [--only ROW] [--list]
Exit: 0 every row as expected; 1 a divergence or an XPASS; 2 an instrument fault.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402
from disk_probe_callsystem import DEFAULT_DOS_DISK, TO_BASIC  # noqa: E402  (the MSX-DOS 1 disk, A> -> BASIC)
sys.path.insert(0, os.path.join(REPO, "tools"))
import make_test_dsk as mtd  # noqa: E402  (the FAT12 image builder behind disk/test720.dsk)

ZB = "ZB_FOREIGN_VG_8020"
REF = "REF_VG_8020_NMS_1200"
DSK = os.path.join(REPO, "disk", "test720.dsk")

# (name, lines, anchor the REFERENCE screen must contain -- the vacuity guard)
ROWS = [
    ("banner", None, "Bytes free"),
    # The boot hand-over runs AUTOEXEC.BAS when the disk holds it (BOOT_DISKS): tokenised, ASCII, an empty file.
    ("autotok", None, "[3h]"),
    ("autoasc", None, "[A]"),
    ("autoempty", None, "Bytes free"),
    ("files", ['FILES'], "PROG"),
    ("files_pat", ['FILES "*.BAS"'], "PROG2"),
    ("files_nf", ['FILES "NOPE"'], "File not found"),
    ("dskf", ['PRINT "[";DSKF(0);"]"'], "["),
    ("kill", ['KILL "HI.TXT":FILES'], "PROG"),
    ("name", ['NAME "HI.TXT" AS "HO.TXT":FILES'], "HO"),
    ("copy", ['COPY "HI.TXT" TO "H2.TXT":FILES'], "H2"),
    ("errs_lo", [f"ERROR {n}" for n in range(60, 66)], "Bad"),
    ("errs_hi", [f"ERROR {n}" for n in range(66, 72)], "Disk"),
    ("prog", ['10 PRINT "HI"', 'RUN', 'LIST'], "HI"),
    ("syntax", ['FOO'], "Syntax error"),
    # MSX-DOS booted, then A>BASIC: the disk verbs must still be there (before 2026-12-08 the restart went
    # through the main ROM's $4002, which is no cartridge INIT on another BASIC, and every one was
    # Illegal function call: evidence/AE_fbdosverbs.out@a5bdd1314).
    ("dosbasic", TO_BASIC + ['FILES "*.SYS"', 'PRINT "[";DSKF(0);"]"', 'KILL "COMMAND.COM"', 'FILES "*.COM"'],
     "MSXDOS"),
    # --- OPEN: D-FOREIGNBASIC's remaining work (Joost 2026-12-04: boot finish, DSKI$ / DSKO$, FORMAT with
    #     D-BIOSFORMAT, MKx$ / CVx last)
    ("dski", ['PRINT "[";LEN(DSKI$(0,0));"]"'], "["),
    ("dsko", ['DSKO$ 0,700:PRINT "[W]"'], "[W]"),
    ("format", ['CALL FORMAT', 'A'], "?"),     # past the drive prompt (both machines print the same one -- the
                                                 # first run's XPASS, 2026-12-04): the menu that follows
    ("mki", ['PRINT "[";CVI(MKI$(258));"]"'], "["),
    ("mks", ['PRINT "[";CVS(MKS$(1.5));CVD(MKD$(-2.25));LEN(MKS$(1));LEN(MKD$(1));"]"'], "["),
    ("mksint", ['PRINT "[";CVS(MKS$(7));CVD(MKD$(-7));CVS(MKS$(32767));"]"'], "["),
    ("mkstr", ['PRINT MKS$("A")'], "Type mismatch"),
    # GET's record number goes through BASIC's own division and INT, called with our ROM in page 1
    ("getbig", ['OPEN "R1" AS #1 LEN=8', 'GET #1,4000000000#', 'PRINT "[";LOC(1);"]"'], "["),
    ("getround", ['OPEN "R1" AS #1 LEN=8', 'GET #1,32768.5#', 'PRINT "[";LOC(1);"]"'], "["),
    ("mkistr", ['PRINT MKI$("A")'], "Type mismatch"),
    # The channel layer in MS-BASIC's hook convention (D-FOREIGNCHAN): LOAD (tokenised, then `,R`), OPEN FOR
    # INPUT, a missing file. PROG3.BAS is `10 PRINT "[3h]"`, HI.TXT one line (disk/test720.dsk).
    ("load", ['LOAD"PROG3.BAS"', 'LIST'], '"[3h]"'),
    ("loadr", ['A=5:LOAD"PROG3.BAS",R', 'PRINT A'], "[3h]"),
    ("openin", ['OPEN"HI.TXT"FOR INPUT AS 1:LINE INPUT#1,A$:PRINT A$:CLOSE 1'], "Hello"),
    ("opennf", ['OPEN"NONE.TXT"FOR INPUT AS 1'], "File not found"),
    # OUTPUT, APPEND and SAVE ,A, each read back through the INPUT side.
    ("openout", ['OPEN"O.TXT"FOR OUTPUT AS 1:PRINT#1,"AB";12:CLOSE 1',
                 'OPEN"O.TXT"FOR INPUT AS 1:LINE INPUT#1,A$:PRINT "[";A$;"]":CLOSE 1'], "[AB 12 ]"),
    ("append", ['OPEN"HI.TXT"FOR APPEND AS 1:PRINT#1,"XY":CLOSE 1',
                'OPEN"HI.TXT"FOR INPUT AS 1:LINE INPUT#1,A$:LINE INPUT#1,B$:PRINT A$;"|";B$:CLOSE 1'], "|XY"),
    ("savea", ['10 PRINT "SV"', 'SAVE"SV.BAS",A', 'NEW', 'LOAD"SV.BAS"', 'LIST'], '"SV"'),
    ("savetok", ['10 PRINT "TK"', '20 A=1:B$="X"', 'SAVE"TK.BAS"', 'NEW', 'LOAD"TK.BAS"', 'LIST', 'RUN',
                 'LOAD"TK.BAS",R'], '"TK"'),
    ("bigout", ['10 OPEN"BIG.TXT"FOR OUTPUT AS 1:FOR I=1 TO 200:PRINT#1,I:NEXT:CLOSE 1',
                '20 OPEN"BIG.TXT"FOR INPUT AS 1:FOR I=1 TO 200:INPUT#1,A:S=S+A:NEXT:CLOSE 1:PRINT "[";S;"]"',
                'RUN', 'FILES'], "[ 20100 ]"),   # 1,000 B: past a 512 B sector and a record
    # A drive prefix, which H.PARD takes (and NODE is skipped).
    ("prefix", ['OPEN"A:HI.TXT"FOR INPUT AS 1:LINE INPUT#1,A$:PRINT A$:CLOSE 1', 'LOAD"a:PROG3.BAS"', 'LIST',
                'OPEN"A:O2.TXT"FOR OUTPUT AS 1:PRINT#1,"P":CLOSE:FILES"O2.TXT"'], "O2"),
    # EOF / LOC / LOF on an input file, then inside expressions, then on a file being written (1,000 B).
    ("eofloc", ['OPEN"HI.TXT"FOR INPUT AS 1:PRINT EOF(1);LOC(1);LOF(1):LINE INPUT#1,A$:PRINT EOF(1);LOC(1);LOF(1)',
                'A=LOF(1)*2+LOC(1):B%=EOF(1)+1:PRINT A;B%;-EOF(1);STR$(LOF(1)):IF EOF(1) THEN PRINT "E" ELSE PRINT "N"',
                'CLOSE 1'], "N"),
    ("eofbig", ['10 OPEN"BIG.TXT"FOR OUTPUT AS 1:FOR I=1 TO 200:PRINT#1,I:NEXT:PRINT LOC(1);LOF(1):CLOSE 1',
                '20 OPEN"BIG.TXT"FOR INPUT AS 1:LINE INPUT#1,A$:PRINT LOC(1);LOF(1);EOF(1)',
                '30 IF EOF(1) THEN PRINT N;LOC(1);EOF(1):CLOSE 1:END',
                '40 LINE INPUT#1,A$:N=N+1:GOTO 30', 'RUN'], "199"),
    # RANDOM: OPEN LEN=, GET / PUT with and without a record number, LOC / LOF, the errors.
    ("randio", ['OPEN"R.DAT"AS 1 LEN=4:PUT 1,3:PRINT LOC(1);LOF(1):GET 1,1:PRINT LOC(1):GET 1:PRINT LOC(1)',
                'PUT #1:PRINT LOC(1);LOF(1):CLOSE:OPEN"R.DAT"AS 1:PRINT LOF(1):CLOSE'], "12"),
    ("randerr", ['OPEN"R.DAT"AS 1 LEN=4:PUT 1,2:GET 1,9', 'PUT 1,0', 'CLOSE:OPEN"R.DAT"AS 1 LEN=0',
                 'OPEN"R.DAT"AS 1 LEN=257', 'OPEN"R.DAT"AS 1 LEN 4'], "Input past end"),
    ("field", ['OPEN"F.DAT"AS 1 LEN=6:FIELD 1,2 AS A$,4 AS B$:LSET A$="X":RSET B$="YZ":PUT 1,2:LSET A$="LONG"',
               'RSET B$="":PUT 1,1:GET 1,2:PRINT "[";A$;"|";B$;"]":GET #1,1:PRINT "[";A$;"|";B$;"]";LEN(B$):CLOSE'],
     "[X |  YZ]"),
    ("fielderr", ['OPEN"F.DAT"AS 1 LEN=4:FIELD 1,3 AS A$,2 AS B$', 'FIELD #1,2 AS C', 'CLOSE:FIELD 1,2 AS A$',
                  'OPEN"HI.TXT"FOR INPUT AS 1:FIELD 1,2 AS A$', 'CLOSE:A$="AB":LSET A$="Q":PRINT A$'], "FIELD overflow"),
    # BSAVE / BLOAD on a disk name: H.PARD takes the statement (disk/kernel-binio.asm). Hex and decimal addresses,
    # the execution address, BLOAD's offset and ,R, VRAM (,S), the errors, a drive prefix, a file BSAVE did not write.
    ("bsave", ['POKE &HC000,42:POKE &HC001,43:BSAVE "B.BIN",&HC000,&HC001', 'POKE &HC000,0:POKE &HC001,0',
               'BLOAD "B.BIN":PRINT PEEK(&HC000);PEEK(&HC001)', 'BSAVE "D.BIN",49152,49153,49152',
               'BLOAD "D.BIN",16:PRINT PEEK(49168);PEEK(49169)', 'FILES "*.BIN"'], " 42  43"),
    ("bloadr", ['POKE &HC000,&HC9:BSAVE "A:R.BIN",&HC000,&HC000', 'BLOAD "R.BIN",R:PRINT "[BACK]"',
                'BLOAD "a:R.BIN",R'], "[BACK]"),
    ("bsvvram", ['VPOKE 0,65:BSAVE "V.BIN",0,1,S', 'VPOKE 0,0:BLOAD "V.BIN",S:PRINT VPEEK(0)'], "65"),
    ("bsverr", ['BSAVE "X.BIN",&HC000', 'BSAVE "X.BIN"', 'BLOAD "NONE.BIN"', 'BLOAD "HI.TXT":PRINT "[T]"'],
     "File not found"),
    # KILL / NAME / COPY of an open file: refused, the file kept (evidence/AE_openkill_ref.out).
    ("openkill", ['OPEN "HI.TXT" FOR INPUT AS 1', 'KILL "HI.TXT"', 'NAME "HI.TXT" AS "HX.TXT"',
                  'COPY "HI.TXT" TO "H3.TXT"', 'CLOSE', 'OPEN "O.TXT" FOR OUTPUT AS 1', 'KILL "O.TXT"',
                  'CLOSE:FILES'], "File still open"),
    # PRINT #'s comma zones and TAB on a disk file: BASIC reads the block's +8 (evidence/AE_printcol_ref.out@a5bdd1314).
    ("printcol", ['OPEN "P" FOR OUTPUT AS 1:PRINT #1,"AB",,"C";TAB(20);"D";SPC(3);"E":PRINT #1,"F",:PRINT #1,"G":CLOSE',
                  'OPEN "P" FOR INPUT AS 1:LINE INPUT #1,A$:LINE INPUT #1,B$:PRINT "[";A$;"]":PRINT "[";B$;"]":CLOSE'],
     "[F"),
    # What a file name may hold: a blank only at a field's end, dots right after the first one ignored.
    ("names", ['OPEN "A B" FOR OUTPUT AS 1', 'OPEN "A.T T" FOR OUTPUT AS 1', 'OPEN "A..B" FOR OUTPUT AS 1:CLOSE',
               'OPEN "C .TXT" FOR OUTPUT AS 1:CLOSE', 'FILES "ABCDEFGH*.C"', 'FILES "A.*.C"', 'FILES "A *"',
               'OPEN "ABCDEFGH I" FOR OUTPUT AS 1', 'FILES "A*..B"', 'FILES "C.*"'], "Bad file name"),
    # MERGE of an ASCII file: the same hooks and the same program on both (evidence/AE_printcol_ref.out@a5bdd1314).
    ("mergea", ['10 PRINT "ONE"', '20 PRINT "TWO"', 'SAVE "M.BAS",A', 'NEW', '5 PRINT "FIVE"', '10 PRINT "TEN"',
                'MERGE "M.BAS"', 'LIST'], "FIVE"),
    # INPUT # over a CR not followed by LF: BASIC gives the byte back through H.BAKU (evidence/AE_baku_ref.out@a5bdd1314).
    ("bakucr", ['OPEN "D" FOR OUTPUT AS 1:PRINT #1,"12,34 ";CHR$(13);"AB";CHR$(13);CHR$(10);CHR$(34);"Q";CHR$(34);",X":CLOSE',
                'OPEN "D" FOR INPUT AS 1:INPUT #1,A,B:INPUT #1,C$:INPUT #1,D$,E$:PRINT A;B;C$;D$;E$:CLOSE'], "ABQX"),
    # CALL SYSTEM is part of the ABI (Joost 2026-12-05). A data disk: no MSX-DOS booted, so error 5.
    ("system", ['CALL SYSTEM', 'PRINT "[OK]"'], "Illegal function call"),
    # A file open under another number is 54 in every mode; a closed one reopens (msn_open).
    ("open54", ['MAXFILES=3', 'OPEN "HI.TXT" FOR INPUT AS 1', 'OPEN "HI.TXT" FOR INPUT AS 2', 'OPEN "HI.TXT" AS 3',
                'CLOSE 1', 'OPEN "HI.TXT" FOR INPUT AS 2:PRINT "[R]"', 'CLOSE'], "already"),
    # A name that starts with `*` goes on past H.POSD ($6F1D): the arguments are parsed before the name is refused;
    # `?` or `*` inside a name is Bad file name at the open. The H.POSD cell holds the NMS 1200's bytes.
    ("wildname", ['BSAVE "*.BIN"', 'BSAVE "*.BIN",&HC000', 'BLOAD "*.BIN"', 'BSAVE "A?.BIN",&HC000,&HC001',
                  'OPEN "A*.TXT" FOR OUTPUT AS 1', 'FOR I=0 TO 4:PRINT HEX$(PEEK(&HFEBC+I));" ";:NEXT'], "Bad file name"),
]
OPEN = set()          # rows not yet expected to agree
# A row whose subject is the DISK INTERFACE, not BASIC, compares against the interface ours implements: the FORMAT
# dialogue is the disk ROM's (NMS 1200 2 choices, CF-3300 4; evidence/AE_step2_format.out), and ours is the
# CF-3300's -- so that row's reference is the CF-3300 (MSX BASIC 1.0 too). D-FOREIGNBASIC slice C, 2026-12-04.
REF_FOR = {"format": "National_CF-3300", "dosbasic": "National_CF-3300"}
# Rows booted from the MSX-DOS 1 system disk instead of disk/test720.dsk. The VG-8020 + NMS 1200 shows a blank
# screen at A> on it (evidence/AE_fbbasent.out@a5bdd1314), so these compare against the CF-3300 too.
DOS_ROWS = {"dosbasic"}


def _boot_disk(content: bytes) -> bytes:
    """A disk holding AUTOEXEC.BAS alone, built on the host (no machine writes it, so neither side's SAVE is in the row)."""
    img = mtd.Fat12Image()
    img.add_file("AUTOEXEC", "BAS", content)
    return img.finish()


# Rows booted from a disk built here instead of disk/test720.dsk; the row's lines are None (the boot screen).
BOOT_DISKS = {
    "autotok": lambda: _boot_disk(mtd.make_basic_file(mtd.prog3_bas_body())),   # 10 PRINT "[3h]", tokenised
    "autoasc": lambda: _boot_disk(b'10 PRINT "[A]"\r\n\x1a'),                  # the same, ASCII
    "autoempty": lambda: _boot_disk(b""),
}

NORM = [(re.compile(r"ZB Disk BASIC 1\.0|Disk BASIC version 1\.0"), "<the disk ROM's line>"),
        (re.compile(r"\b\d+ Bytes free"), "<n> Bytes free")]


def norm(screen: str) -> str:
    # the capture is the 40-column name table in one string: rows FIRST, then the substitutions per row (done on the
    # whole string they shifted every later row by the length difference -- the first run, 2026-12-04)
    rows = [screen[i:i + 40] for i in range(0, len(screen), 40)] if "\n" not in screen else screen.splitlines()
    lines = []
    for ln in rows:
        for rx, sub in NORM:
            ln = rx.sub(sub, ln)
        lines.append(ln.rstrip())
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


def run(machine: str, name: str, lines) -> str:
    dsk = probe_tmp.tmp(f"foreignbasic_{machine}_{name}.dsk")
    if name in BOOT_DISKS:
        with open(dsk, "wb") as f:
            f.write(BOOT_DISKS[name]())
    else:
        shutil.copyfile(DEFAULT_DOS_DISK if name in DOS_ROWS else DSK, dsk)
    if name in DOS_ROWS:                                # DOS answers its own date prompt; TO_BASIC does the rest
        cases, reset = [("direct", list(lines))], ("",)
    elif lines is None:                                   # the boot screen: answer the date prompt, nothing else
        cases, reset = [("direct", ['PRINT "[E]"'])], ("",)
    else:
        cases, reset = [("direct", list(lines))], ("", "CLS")
        if name in REF_FOR:                             # the CF-3300 boots SCREEN 1: the scrape reads SCREEN 0
            reset = ("", "SCREEN 0:WIDTH 40", "CLS")    # (both sides alike; evidence/AE_sliceC_fmtrow.out)
    r = omsx_repl.run_cases(machine, cases, batch=False, reset=reset, boot=14.0, step=5.0 if name in DOS_ROWS else 1.5,
                            run_gap=20.0, diska=dsk)[0]
    return r or ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    rows = [r for r in ROWS if not a.only or r[0] in a.only.split(",")]
    if a.list:
        for n, ln, _ in ROWS:
            print(f"{n:10} {'OPEN ' if n in OPEN else '     '} {ln}")
        return 0
    if any(r[0] in DOS_ROWS for r in rows) and not os.path.isfile(DEFAULT_DOS_DISK):
        print(f"INSTRUMENT FAULT: no MSX-DOS 1 system disk at {DEFAULT_DOS_DISK}")
        return 2
    if not os.path.isfile(DSK):
        print(f"INSTRUMENT FAULT: {DSK} missing (make test-dsk)")
        return 2
    fault = bad = 0
    for name, lines, anchor in rows:
        ref, zb = run(REF_FOR.get(name, REF), name, lines), run(ZB, name, lines)
        if not ref.strip() or anchor not in ref:
            print(f"FAULT  {name}: the reference screen lacks {anchor!r} -- the row measured nothing")
            print("  ref: " + norm(ref).replace("\n", "\n       "))
            fault += 1
            continue
        same = norm(ref) == norm(zb)
        if name in OPEN:
            verdict = "XPASS" if same else "open"
            bad += same
        else:
            verdict = "SAME" if same else "DIFF"
            bad += not same
        print(f"{verdict:5}  {name}")
        if verdict in ("DIFF", "XPASS") or (verdict == "open" and a.only):
            print("  ref: " + norm(ref).replace("\n", "\n       "))
            print("  zb:  " + norm(zb).replace("\n", "\n       "))
    n_open = len([r for r in rows if r[0] in OPEN])
    print(f"foreignbasic: {len(rows)} rows, {n_open} of them OPEN (D-FOREIGNBASIC's remaining work); "
          f"{bad} wrong, {fault} instrument fault(s)")
    if fault:
        return 2
    if bad:
        print("FAIL -- a DIFF is a regression; an XPASS means an OPEN row now agrees: move it out of OPEN")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
