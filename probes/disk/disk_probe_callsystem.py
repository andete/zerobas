# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-CALLSYSTEM (gate: callsystem-acceptance): CALL SYSTEM, back to MSX-DOS.
Measured 2026-10-09 (evidence/callsystem_probe.py@3934b4f4d, callsystem_swap.py): on the
CF-3300 it returns WARM to A> after a DOS boot, closing the open files first,
and is Illegal function call after a data-disk boot; zerobas said Syntax error.

  nosys     data disk: `CALL SYSTEM`                 -> 5, BASIC goes on
  nosysprg  data disk: in a program, ON ERROR        -> ERR 5 ERL 20
  nosysund  data disk: `_SYSTEM`                     -> 5
  dosarg    after DOS: `CALL SYSTEM("DIR")`          -> Syntax error, still BASIC
  dos       after DOS: `CALL SYSTEM`, `DIR MSXDOS.SYS` -> A>, no banner, the key
            row gone, the BASIC text above kept
  dosprog   after DOS: from a program line           -> the same
  dosfile   after DOS: an OPEN output file           -> closed (TYPE shows it)
  doscom    after DOS: COMMAND.COM deleted           -> MSXDOS.SYS asks for it
  f346data  data disk: PEEK(&HF346)                  -> 0   (D-F346, 2026-10-23)
  f346dos   after DOS: PEEK(&HF346)                  -> 255
  f346poke  data disk: POKE &HF346,1:CALL SYSTEM     -> the gate passes, the disk does
            not boot: Syntax error (Joost: "poke &hf346,1 [and] you can do call system")
  f346zero  after DOS: POKE &HF346,0:CALL SYSTEM     -> Illegal function call

Each row prints `ROW <name> CF=[...] ZB=[...] <verdict>`.
Exit 0 all agree; 1 a divergence; 2 the CF-3300 gave no reading / no DOS disk.
Clean-room: typed keys in, the text screen out. CF-3300 vs zerobas DISK, each on
a private copy of disk/test720.dsk (data rows) or of the MSX-DOS 1 system disk
disk_bdos_acceptance.py uses (--dos-disk to override; refused if absent).
"""
import argparse, os, re, shutil, sys
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
import omsx_repl                                    # noqa: E402
import omsx_session                                 # noqa: E402
import probe_tmp                                    # noqa: E402

DEFAULT_DOS_DISK = omsx_session.dos_disk()
TO_BASIC = ["", "", "BASIC", "SCREEN 0:WIDTH 40"]   # date prompt, time, then BASIC
ROWS = {
    "nosys":    ("data", ["CALL SYSTEM", 'PRINT "[OK]"']),
    "nosysprg": ("data", ["10 ON ERROR GOTO 90", "20 CALL SYSTEM", '30 PRINT "[BACK]":END',
                          '90 PRINT "ERR";ERR;"ERL";ERL:END', "RUN"]),
    "nosysund": ("data", ["_SYSTEM", 'PRINT "[OK]"']),
    "dosarg":   ("dos", TO_BASIC + ['CALL SYSTEM("DIR")', 'PRINT "[STILL BASIC]"']),
    "dos":      ("dos", TO_BASIC + ["CALL SYSTEM", "DIR MSXDOS.SYS"]),
    "dosprog":  ("dos", TO_BASIC + ["10 CALL SYSTEM", '20 PRINT "[AFTER]"', "RUN",
                                    "DIR MSXDOS.SYS"]),
    "dosfile":  ("dos", TO_BASIC + ['OPEN "X.TXT" FOR OUTPUT AS 1', 'PRINT #1,"HELLO"',
                                    "CALL SYSTEM", "TYPE X.TXT"]),
    "doscom":   ("dos", TO_BASIC + ['KILL "COMMAND.COM"', "CALL SYSTEM"]),
    # D-F346: CALL SYSTEM goes by the work-area cell $F346 (evidence/f346_run.out:
    # with the DOS disk swapped in, POKE 1 reaches A> -- that row needs a disk swap,
    # so here the gate is seen passing by the Syntax error of a disk that does not boot).
    "f346data": ("data", ["PRINT PEEK(&HF346)"]),
    "f346dos":  ("dos", TO_BASIC + ["PRINT PEEK(&HF346)"]),
    "f346poke": ("data", ["POKE &HF346,1:CALL SYSTEM", 'PRINT "[OK]"']),
    "f346zero": ("dos", TO_BASIC + ["POKE &HF346,0:CALL SYSTEM", 'PRINT "[OK]"']),
}


def rows(scr):
    if scr is None:
        return None
    r = [scr[i:i + 40].rstrip() for i in range(0, len(scr), 40)]
    # DIR's date: its order is the machine's own (probes/start/dosdateorder_probe.py)
    r = [re.sub(r"[ \d]\d-\d\d-\d\d\b", "(date)  ", x) for x in r]
    # the BASIC prompt is the one thing that may differ (Ok / ZB): drop it
    return " | ".join(x for x in r if x and x.strip() not in ("Ok", "ZB"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dos-disk", default=DEFAULT_DOS_DISK)
    # D-CALLSTMT (2026-11-14): the ZB side may be another machine -- the CF-3300's own
    # BASIC with OUR disk ROM (National_CF-3300_ZEROBASDISK), where CALL reaches the
    # disk ROM's STATEMENT handler instead of zerobas-BASIC's hooks.
    ap.add_argument("--zb-machine", default="zerobas_MSX1_EU_DISK")
    ap.add_argument("only", nargs="*")
    args = ap.parse_args()
    only = args.only or list(ROWS)
    if any(ROWS[n][0] == "dos" for n in only) and not os.path.isfile(args.dos_disk):
        print(f"INSTRUMENT FAULT: no MSX-DOS 1 system disk at {args.dos_disk} (--dos-disk)")
        return 2
    bad, blind = [], []
    for name in only:
        src, lines = ROWS[name]
        got = {}
        for side, m in (("CF", "National_CF-3300"), ("ZB", args.zb_machine)):
            dsk = probe_tmp.tmp(f"callsystem_{name}_{m}.dsk")
            shutil.copyfile(args.dos_disk if src == "dos" else
                            os.path.join(REPO, "disk", "test720.dsk"), dsk)
            reset = ("",) if src == "dos" else ("", "SCREEN 0:WIDTH 40")
            try:
                got[side] = rows(omsx_repl.run_cases(m, [("direct", lines)], batch=False,
                                                     diska=dsk, boot=14.0, reset=reset,
                                                     step=5.0, run_gap=20.0)[0])
            except SystemExit as e:
                # 🔴 omsx_repl RAISES on a mangled delivery, which ended the
                # whole run at the first such row -- and a knife harness then
                # scored the rows never printed as UNMOVED (K-CS4, 2026-10-09).
                # On zerobas's side it is a reading (a DOS date prompt ate the
                # typed line); on the reference's it is no reading at all.
                got[side] = None if side == "CF" else \
                    "<APPARATUS: " + str(e).splitlines()[0][:70] + ">"
        if got["CF"] is None:
            blind.append(name)
            verdict = "NO-REFERENCE"
        elif got["CF"] == got["ZB"]:
            verdict = "SAME"
        else:
            verdict = "DIVERGES"
            bad.append(name)
        print(f"ROW {name} CF=[{got['CF']}] ZB=[{got['ZB']}] {verdict}", flush=True)
    if blind:
        print(f"\nINSTRUMENT FAULT: the CF-3300 gave no reading on {', '.join(blind)}")
        return 2
    print(f"\n{'PASS' if not bad else 'FAIL'}: CALL SYSTEM ({len(only) - len(bad)}/{len(only)})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
