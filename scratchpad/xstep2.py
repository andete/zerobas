#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 2 of the plan (2026-12-04, Joost: "do step 2"): ONE measuring run for the remaining verbs --
DSKI$ / DSKO$ (the buffer pointer, a write read back, the errors, ERR in a program), the CALL FORMAT dialogue to its
end, and an AUTOEXEC.BAS boot -- on the VG-8020 + NMS 1200 (the foreign-BASIC reference), the National CF-3300
(zerobas's reference) and zerobas DISK; the AUTOEXEC row on ours under the VG-8020 too. Screens and work-area cells
only (PEEK of RAM >= $8000); the disk images are our own (disk/test720.dsk), never read back after a reference
formatted them. Usage: python3 -u scratchpad/xstep2.py [ROW ...]"""
import os
import shutil
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "probes", "disk"))
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

REF, CF, ZB, ZBF = "REF_VG_8020_NMS_1200", "National_CF-3300", "C-BIOS_MSX1_EU_REPACK_DISK", "ZB_FOREIGN_VG_8020"
PTR = 'P=PEEK(&HF351)+256*PEEK(&HF352)'
ROWS = {
    "bufptr": ([REF, CF, ZB], [
        'PRINT HEX$(PEEK(&HF34D)+256*PEEK(&HF34E));" ";HEX$(PEEK(&HF351)+256*PEEK(&HF352))',
        'A$=DSKI$(0,1):PRINT LEN(A$)',
        PTR + ':PRINT HEX$(P):IF P>=&H8000 THEN FOR I=0 TO 7:PRINT HEX$(PEEK(P+I));" ";:NEXT']),
    "dskierr": ([REF, ZBF, CF, ZB], ['PRINT DSKI$(0,1440)', 'PRINT DSKI$(2,0)', 'PRINT DSKI$(0)', 'PRINT DSKI$(0,-1)',
                                'PRINT DSKI$("A",0)', 'PRINT DSKI$(0,1439);"|"']),
    "dskorw": ([REF, ZBF, CF, ZB], [
        PTR + ':IF P>=&H8000 THEN FOR I=0 TO 3:POKE P+I,I+1:NEXT:DSKO$ 0,700:PRINT "W"',
        PTR + ':IF P>=&H8000 THEN FOR I=0 TO 3:POKE P+I,0:NEXT:A$=DSKI$(0,700):FOR I=0 TO 3:PRINT PEEK(P+I);:NEXT']),
    "dskoerr": ([REF, ZBF, CF, ZB], ['DSKO$ 0,1440', 'DSKO$ 2,0', 'DSKO$ 0', 'DSKO$ 0,700,1', 'DSKO$', 'DSKO$ 0,-1']),
    "dskprog": ([REF, ZBF, CF, ZB], ['10 ON ERROR GOTO 60', '20 A$=DSKI$(0,1440)', '30 DSKO$ 2,0', '40 A$=DSKI$(0,1)',
                                '50 PRINT "L";LEN(A$):END', '60 PRINT "E";ERR;ERL:RESUME NEXT', 'RUN']),
    # FORMAT's own key reads swallow what is typed (no echo): these rows run with the echo guard off (NOGUARD); the
    # "Strike a key" is a line of its own ('K' -- its Enter then reaches BASIC after the format)
    "format": ([REF, ZBF, CF, ZB], ['CALL FORMAT', 'A', '2', '@WAIT3', 'K', '@WAIT120', 'PRINT DSKF(0)', 'FILES']),
    "fmtbad": ([REF, CF, ZB], ['CALL FORMAT', 'C', '@WAIT3', 'A', '9', '@WAIT3', '1', '@WAIT3', 'K', '@WAIT120',
                               'PRINT "[E]";DSKF(0)']),
    "fmt1": ([REF, CF, ZB], ['CALL FORMAT', 'A', '1', '@WAIT3', 'K', '@WAIT120', 'PRINT DSKF(0)']),
    "autoexec": ([REF, ZBF, CF, ZB], None),
}


NOGUARD = {"format", "fmtbad", "fmt1"}
SPLIT = {"dskierr", "dskoerr"}
STEP = {"dskierr": 8.0, "dskoerr": 8.0, "dskprog": 3.0}   # an I/O error retries for seconds


def disk(name, autoexec=False):
    dsk = probe_tmp.tmp(f"xstep2_{name}.dsk")
    img = bytearray(open(os.path.join(REPO, "disk", "test720.dsk"), "rb").read())
    if autoexec:
        fat12_add(img, "AUTOEXEC", "BAS", b'10 PRINT "AUTO";FRE(0)\r\n\x1a')
    open(dsk, "wb").write(img)
    return dsk


def main():
    only = os.environ.get("XSTEP2_ONLY")      # a comma list of machines (slice B: ours + zerobas only)
    want = sys.argv[1:] or list(ROWS)
    for row in want:
        machines, lines = ROWS[row]
        for m in machines:
            if only and m not in only.split(","):
                continue
            if lines is None:
                cases, reset = [("direct", ['PRINT "[E]"'])], ("",)
            else:
                # SCREEN 0:WIDTH 40 first: the CF-3300 boots SCREEN 1, and the scrape reads the text plane
                # a disk-change prompt ("Insert diskette for drive B:") eats the next line's first key: the error
                # rows boot once per line (SPLIT)
                cases = [("direct", [ln]) for ln in lines] if row in SPLIT else [("direct", list(lines))]
                reset = ("", "SCREEN 0:WIDTH 40", "CLS")
            os.environ["ZEROBAS_ECHOGUARD"] = "off" if row in NOGUARD else "on"
            try:
                rs = omsx_repl.run_cases(m, cases, batch=False, reset=reset, boot=14.0, step=STEP.get(row, 3.0),
                                         run_gap=20.0, diska=disk(f"{row}_{m}", autoexec=lines is None))
                r = "\n".join(x or "<NO OUTPUT>" for x in rs) if row in SPLIT else (rs[0] or "")
            except BaseException as e:                      # an apparatus refusal: say so, go on with the next
                print(f"== {row} / {m}\n  <APPARATUS: {str(e).splitlines()[0][:150]}>")
                continue
            rows = [x[i:i + 40].rstrip() for x in r.split("\n") for i in range(0, len(x), 40)]
            print(f"== {row} / {m}")
            print("\n".join("  " + x for x in rows if x.strip()) or "  <NO OUTPUT>")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
