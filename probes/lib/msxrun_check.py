#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""msxrun_check -- does probes/lib/msxrun.py type what it is given, wait as long as it should, and say what went wrong?

    python3 probes/lib/msxrun_check.py

On our own MSX1 with a drive. CLEAN-ROOM: only our own ROMs run.
"""
import concurrent.futures
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import msxrun  # noqa: E402

MACHINE = "zerobas_MSX1_EU_DISK"
LONG = 'PRINT"%s";LEN("%s")' % ("ABCDEFGHIJ" * 5, "x" * 70)
# what is typed, more arguments, the number of screens, what the last screen or the message has to hold
ROWS = {
    "a line longer than the keyboard buffer": ([LONG], {}, 1, "HIJ 70"),
    "every character that means something to Tcl": (["CLS", '10 REM "[]{}$\\;#', "LIST"], {}, 3, '10 REM "[]{}$\\;#'),
    "a question in between": (["CLS", '10 INPUT"NAME";A$:PRINT"HELLO ";A$', "RUN", "JO"], {}, 4, "HELLO JO"),
    "a key without Enter": (["CLS", "10 A$=INPUT$(1):PRINT ASC(A$)", "RUN", "~a"], {}, 4, "97"),
    "a line that works for a minute without a word": (["CLS", "FOR I=0 TO 30000:NEXT:PRINT I"], {"silent": 100}, 2, "30001"),
    "a file on the disk, and a command to openMSX": (['LOAD"T.BAS"', "!diska eject", "RUN"], {"disks": {"a": msxrun.disk({"T.BAS": '10 PRINT"FROM DISK"'})}}, 3, "FROM DISK"),
    "a typed line that is lost once": (["CLS", "PRINT 6*7"], {"before": """
rename __key __type
proc __key {s} { if {[string match "PRINT*" $s] && ![info exists ::lost]} { set ::lost 1 } else { __type $s } }
"""}, 2, "42"),
    "a program that never ends": (["10 GOTO 10", "RUN"], {"silent": 1000, "limit": 40}, 1, "not done after 40 s, 1 of 2 lines"),
    "a mistake in a command to openMSX": (["CLS", "!nonsense 1", "CLS"], {}, 1, "the script failed: invalid command name"),
}


def one(name):
    lines, more, screens, words = ROWS[name]
    got = msxrun.session(MACHINE, lines, **more)
    text = got.messages if screens < len(lines) else " ".join(got.screens[-1]) if got.screens else ""
    return None if len(got.screens) == screens and words in " ".join(text.split()) else f"{len(got.screens)} screens; {text.strip()[-300:] or got.messages[-300:]}"


def main():
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        bad = {k: v for k, v in zip(ROWS, pool.map(one, ROWS)) if v}
    for name in ROWS:
        print("FAIL" if name in bad else "ok  ", name, bad.get(name, ""))
    back = msxrun.session(MACHINE, ['OPEN"N.TXT"FOR OUTPUT AS#1:PRINT#1,"WRITTEN":CLOSE', 'LPRINT"PRINTED"'], disks={"a": msxrun.disk({})})
    if b"WRITTEN" not in back.disks["a"] or b"PRINTED" not in back.printer:
        bad["back"] = 1
    print("FAIL" if "back" in bad else "ok  ", "the disk as the machine left it, and the printer")
    # several sessions with one start: nothing of one is left for the next, also when one never ends
    look = ["CLS", "PRINT A;PEEK(&HD000);PEEK(&HF3B0)", 'FILES"*.*"', "LIST"]
    many = msxrun.sessions(MACHINE, [look, ["POKE&HD000,5:A=3:WIDTH30", '10 PRINT 1:SAVE"LEFT"', "RUN"], look, ["10 GOTO 10", "RUN"], look],
                           silent=1000, limit=40, disks={"a": msxrun.disk({"T.BAS": '10 PRINT"FROM DISK"'})})
    first, _, second, stuck, third = [x.screens for x in many]
    if len(first) != 4 or not first == second == third or len(stuck) != 1 or "T       .BAS" not in " ".join(first[2]):
        bad["many"] = [len(x.screens) for x in many], first == second, first == third, many[-1].messages[-300:]
    print("FAIL" if "many" in bad else "ok  ", "five sessions with one start", bad.get("many", ""))
    # openMSX stops in the second of three sessions: the readings are complete all the same
    n = msxrun.sessions(MACHINE, [["CLS", f"PRINT {k}*7", "!if {$::g == 1} { ::exit 3 }", "CLS"] for k in (1, 2, 3)])
    if [len(x.screens) for x in n] != [4, 4, 4] or not all(str(7 * k) in " ".join(x.screens[1]) for k, x in enumerate(n, 1)):
        bad["stops"] = [x.screens for x in n]
    print("FAIL" if "stops" in bad else "ok  ", "openMSX stops halfway", bad.get("stops", ""))
    print(f"msxrun: {len(ROWS) + 3 - len(bad)} of {len(ROWS) + 3} as they should be")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
