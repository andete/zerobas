#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: other makers' disk ROMs run as black boxes; only the screens of our own programs are read.
"""Our BASIC with a real machine's disk ROM in the place of ours, against MS-BASIC with a real disk ROM.
`make realdisk-acceptance`, or this script with the names of the programs to run.

A disk ROM does its statements through hooks, and calls BASIC back at fixed addresses. So a real one works with our
BASIC only if those addresses, their registers and the words on the stack are there. Each program below runs from
AUTOEXEC.BAS, and its screen has to be the one of the VG-8020 with an NMS 1200 (REF_VG_8020_NMS_1200, run live).

The programs are those of `make startprogs-acceptance` that use a disk, and the statements below.
--disk NAME ... picks disk ROMs. One whose ROM is not installed is named and left out; none at all is a failure.
It needs reference ROMs, so it runs on the author's machine and not in CI (tests/suites.txt).
"""
import argparse
import concurrent.futures
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, p) for p in ("probes/lib", "probes/basic", "probes/disk", "tools")]
import probe_tmp                        # noqa: E402,F401 -- sets tempfile.tempdir
import tempfile                         # noqa: E402
import omsx_preflight                   # noqa: E402
import openmsx_paths                    # noqa: E402
import basic_probe_startprogs as L      # noqa: E402

REF = "REF_VG_8020_NMS_1200"
DISK_ROMS = {"NMS1200": "extensions/Philips_NMS_1200.xml", "CF3300": "machines/National_CF-3300.xml",
             "NMS8250": "machines/Philips_NMS_8250.xml", "A1F": "machines/Panasonic_FS-A1F.xml",
             "HBF500": "machines/Sony_HB-F500.xml"}
E = "SCREEN 0:WIDTH 40:KEY OFF"
STATEMENTS = {
    "copy1": ['COPY "A.TXT" TO "C.TXT":PRINT "NEXT"', 'COPY "*.TXT" TO "*.BAK":PRINT "N2"',
              'IF 1 THEN COPY "A.TXT" TO "D.TXT":PRINT "N3" ELSE PRINT "NO"'],
    "killname": ['KILL "A.TXT":PRINT "NEXT"', 'NAME "B.TXT" AS "D.TXT":PRINT "N2"', 'FILES "*.TXT":PRINT'],
    "stack": ['X=FRE(0):FOR I=1 TO 12:COPY "A.TXT" TO "C.TXT":KILL "C.TXT":NEXT:PRINT "DONE";I;X-FRE(0)'],
    "runr": ['IF PEEK(&HD000)=9 THEN POKE &HD000,0:PRINT "RUNS";EOF(1);LOF(1):CLOSE:END',
             'POKE &HD000,9:SAVE "SELF.BAS":PRINT "SAVED"', 'OPEN "A.TXT" FOR INPUT AS #1:RUN "SELF.BAS",R'],
    "random": ['OPEN "R.DAT" AS #1 LEN=8:PRINT "O"', 'FIELD #1,4 AS A$,4 AS B$:PRINT "F"', 'LSET A$="AB":PRINT "L"',
               'RSET B$="CD":PRINT "R"', 'PUT #1,1:PRINT "P"', 'GET #1,1:PRINT A$;B$',
               'PRINT LOF(1);LOC(1):CLOSE:PRINT "OK"'],
    "random3": ['OPEN "R.DAT" AS #1 LEN=16:FIELD #1,16 AS A$:LSET A$="Q":PUT #1,3:PRINT LOF(1);LOC(1);DSKF(0)',
                'GET #1,3:PRINT A$;"/":CLOSE #1:NAME "R.DAT" AS "S.DAT":FILES "*.DAT":PRINT', 'KILL "S.DAT":FILES "*.*":PRINT'],
    # LSET and RSET of a text that stands in the program: it gets a place of its own first
    "lsetlit": ['X$="x":Y$="abc":LSET X$="q":RSET Y$="z":PRINT X$;"/";Y$;"/"', 'X$="x":LSET X$="qrs":LSET X$=X$+"t":PRINT X$', 'PRINT "OK"'],
    # a file number above MAXFILES
    "fieldnum": ['MAXFILES=2:ON ERROR GOTO 60:OPEN "R.DAT" AS #1 LEN=4', "FIELD #3,4 AS A$", "FIELD 18,4 AS A$", "FIELD #2,4 AS A$", "GOTO 70", "PRINT ERR;ERL:RESUME NEXT",
                 'PRINT "OK"'],
    # the record's number as a variable of every type, and past an integer
    "recnum": ['OPEN "R.DAT" AS #1 LEN=4:FIELD #1,4 AS A$:I=3:LSET A$="ABC":PUT #1,I:PRINT LOF(1);LOC(1)',
               'FOR I=1 TO 2:LSET A$=STR$(I):PUT #1,I:NEXT:PRINT LOC(1)', 'I!=2:GET #1,I!:PRINT A$:I%=1:GET #1,I%:PRINT A$:I#=3:GET #1,I#:PRINT A$',
               'I=1.7:GET #1,I:PRINT A$;LOC(1):GET #1,I+1:PRINT A$;LOC(1)', "ON ERROR GOTO 90", "I=0:GET #1,I", "I=-1:GET #1,I", "GOTO 100",
               "PRINT ERR;ERL:RESUME NEXT", 'PRINT "OK"'],
    "openerr": ["ON ERROR GOTO 60", 'OPEN "R.DAT" AS #1 LEN=-1', 'OPEN "R.DAT" AS #1 LEN=8:FIELD #1,9 AS A$', "CLOSE:GOTO 70",
                "PRINT ERR;ERL:RESUME NEXT", 'PRINT "OK"'],
    "mki": ["PRINT CVI(MKI$(5));CVS(MKS$(1.5));CVD(MKD$(2.5))", "A!=2.5:A%=7:PRINT CVD(MKD$(A!));CVD(MKD$(A%));CVS(MKS$(A%));CVI(MKI$(A!))",
            "PRINT CVS(MKS$(1/3));CVD(MKD$(1/3))", "ON ERROR GOTO 80", "A$=MKI$(40000!)", 'A$=MKI$("X")', "GOTO 90",
            "PRINT ERR;ERL:RESUME NEXT", 'PRINT "OK"'],
    "bsave": ['BSAVE "B.BIN",&HC000,&HC010:PRINT "1"', 'BSAVE "B.BIN",&HC000,&HC010,&HC001:PRINT "2"',
              'BSAVE "V.BIN",0,16,S:PRINT "3"', 'BLOAD "B.BIN":PRINT "4"', 'FILES "*.BIN":PRINT'],
    "save": ['GOSUB 60:SAVE "P.BAS":PRINT "5"', 'SAVE "Q.BAS",A:PRINT "6"', 'GOSUB 60:PRINT "7":FILES "*.BAS":PRINT', "GOTO 70",
             'PRINT "SUB":RETURN', 'PRINT "OK"'],
    "drive": ['FILES "A:":PRINT', 'FILES "A:*.TXT":PRINT', 'COPY "A:A.TXT" TO "A:E.TXT":OPEN "A:E.TXT" FOR INPUT AS #1:PRINT INPUT$(3,1):CLOSE',
              "ON ERROR GOTO 110", 'COPY "A.TXT" TO "A:":PRINT "SAME"', 'NAME "A.TXT" AS "A:"', 'FILES "C:"', 'KILL "A:"', "GOTO 120",
              "PRINT ERR;ERL:RESUME NEXT", 'PRINT "OK"'],
    "seq": ['MAXFILES=2:OPEN "T.TXT" FOR OUTPUT AS #1:PRINT #1,"AB":PRINT #1,"C,D":CLOSE:PRINT 1',
            'OPEN "T.TXT" FOR INPUT AS #1:LINE INPUT #1,A$:INPUT #1,B$,C$:PRINT EOF(1);LOF(1);LOC(1);A$;B$;C$:CLOSE',
            'OPEN "T.TXT" FOR APPEND AS #1:PRINT #1,"X":CLOSE:PRINT DSKF(0)',
            # no drives: the disk ROM has to leave them to BASIC
            'OPEN "CRT:" AS #1:PRINT #1,"SCR":CLOSE:OPEN "GRP:" FOR OUTPUT AS #1:OPEN "LPT:" FOR OUTPUT AS #2:CLOSE:SAVE "CRT:"'],
    # a line that writes over its own link and number: the program goes on with the line behind it
    "over": ['A=PEEK(&H8001)+256*PEEK(&H8002):FOR I=0 TO 3:POKE A+I,128:NEXT:PRINT "1"', 'PRINT "2"', 'PRINT "3"'],
}
TEXTS = {"A.TXT": b"one", "B.TXT": b"two"}


def statement(lines):
    lines = [E, *lines]
    return {"AUTOEXEC.BAS": L.bas(*lines, f"GOTO {10 * len(lines) + 10}"), **TEXTS}


def controller(share, name):
    """The disk controller of a machine in openMSX's list, or None when its ROM is not installed."""
    text = open(os.path.join(share, DISK_ROMS[name])).read()
    m = re.search(r"<(WD2793|TC8566AF)\b.*?</\1>", text, re.S)
    if not m:
        sys.exit(f"{name}: no disk controller in {DISK_ROMS[name]}")
    return re.sub(r"<drives>\d</drives>", "<drives>1</drives>", m[0])


def reference_screen(tmp, name, files, secs):
    """The screen of the reference, with the user's own openMSX folder."""
    d = os.path.join(tmp, "ref_" + name)
    os.makedirs(d)
    for f, data in files.items():
        open(os.path.join(d, f), "wb").write(data)
    tcl = d + ".tcl"
    open(tcl, "w").write(
        "set renderer none; set throttle off; set power on\n"
        f"after time {secs} {{set o {{}}; for {{set i 0}} {{$i<960}} {{incr i}} "
        "{append o [format %02X [debug read VRAM $i]]}; puts stderr \"SCR $o\"; exit}\n")
    env = {k: v for k, v in os.environ.items() if k != "OPENMSX_USER_DATA"}
    err = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", REF, "-diska", d, "-script", tcl]),
                         capture_output=True, text=True, env=env).stderr
    m = re.search(r"SCR (\w+)", err)
    if not m:
        return ["<NO SCREEN> " + err[-200:]]
    b = bytes.fromhex(m[1])
    return ["".join(chr(c) if 32 <= c < 127 else " " for c in b[i:i + 40]) for i in range(0, 960, 40)]


def tidy(rows):
    return [" ".join(r.split()) for r in rows if r.strip() and not r.split()[0] in ("color", "Ok")]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("only", nargs="*")
    ap.add_argument("--disk", nargs="+", choices=list(DISK_ROMS), default=list(DISK_ROMS))
    a = ap.parse_args()
    programs = {**L.DISKS, **{n: statement(s) for n, s in STATEMENTS.items()}}
    if a.only:
        programs = {n: programs[n] for n in a.only}
    base = "FULLD"
    tmp = tempfile.mkdtemp(prefix="zb_realdisk_")
    os.makedirs(f"{tmp}/machines")
    share = openmsx_paths.find_share()
    os.symlink(os.path.join(openmsx_paths.find_user_share(), "systemroms"), os.path.join(tmp, "systemroms"))
    xml = open(omsx_preflight.machine_xml("zerobas_MSX1_EU_DISK")).read()
    for name in a.disk:
        text, n = re.subn(r'<WD2793 id="zerobas-disk FDC">.*?</WD2793>', lambda _: controller(share, name), xml, flags=re.S)
        assert n == 1, "our disk ROM is not in the machine file where expected"
        open(f"{tmp}/machines/{base}_{name}.xml", "w").write(text)
    os.environ["OPENMSX_USER_DATA"] = tmp
    jobs = {}
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for n, files in programs.items():
            secs = 60 if n in ("copybig", "stack") else 24
            jobs[None, n] = pool.submit(reference_screen, tmp, n, files, secs)
            for name in a.disk:
                d = f"{tmp}/{n}_{name}"
                os.makedirs(d)
                for f, data in files.items():
                    open(os.path.join(d, f), "wb").write(data)
                jobs[name, n] = pool.submit(L.screen, tmp, "d" + n, f"{base}_{name}", ["-diska", d], secs)
    ref = {n: tidy(jobs[None, n].result()) for n in programs}
    bad = [n for n, r in ref.items() if not r or r[0].startswith("<NO")]
    if bad:
        print("RED: no reference screen for", ", ".join(bad), ref[bad[0]])
        return 1
    red = ran = 0
    for name in a.disk:
        got = {n: tidy(jobs[name, n].result()) for n in programs}
        if all(g and g[0].startswith("<NO") for g in got.values()):
            print(f"{name}: left out, its machine does not start: {next(iter(got.values()))[0][-120:]}")
            continue
        ran += 1
        wrong = [n for n in programs if got[n] != ref[n]]
        red += len(wrong)
        print(f"{name}: {len(programs) - len(wrong)} of {len(programs)} programs as on {REF}")
        for n in wrong:
            print(f"   {n}: {' | '.join(got[n])}\n      reference: {' | '.join(ref[n])}")
    print(f"realdisk-acceptance: {'GREEN' if ran and not red else 'RED'} ({ran} disk ROMs, {len(programs)} programs)")
    return 0 if ran and not red else 1


if __name__ == "__main__":
    sys.exit(main())
