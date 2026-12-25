# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-READERL (gate: readerl-acceptance): a DATA item READ refuses is a Syntax
error IN THE DATA LINE, as on the VG-8020 -- ERL, the printed `in <line>` and
`LIST .` all name it, in a program and from a READ typed at the prompt -- while
RESUME NEXT still goes on after the READ. Found 2026-10-09 by D-READFLT's rows
(zerobas named the READ line). On the way: after a refused item zerobas's DATA
line pointer had already moved to the program's end, so the next DATA line was
lost (`after`).

  trapped    10 ON ERROR GOTO 90 / 20 DATA 12X / 30 READ A / 90 PRINT ERR;ERL
  untrap     20 DATA 12X / 30 READ A / RUN         -> the printed message
  listdot    the same, then LIST .
  direct     20 DATA 12X, `READ A` typed, PRINT ERL
  directdot  10 PRINT / 20 DATA 12X, LIST 10, `READ A` typed, LIST .
  after      a refused READ A, RESUME NEXT, READ A$ (the item), READ B (next line)
  reraise    ON ERROR GOTO 0 in a handler (control: the message's line)
  oodrewind  READ past the end, RESUME NEXT, READ again: it starts over (D-DATARESET)
  oodcount   ...and the handler runs ONCE (zerobas ran it twice)
  oodrestore ...to the RESTORE n line, not the top

READ stores its position when the statement ends, so an error in it leaves the position where the
statement began. After RESUME NEXT, D is the next item from there:
  posown     READ B,C runs out on C: D is B's item again, not the first of the program
  posend     READ C with nothing left: D has nothing left either
  posrefused, posover  C's item is refused (X), or too large for C%: D is B's item
  possub     C(99) has no such element: the same
  posrestore after RESTORE 210:READ A and a READ B,C that runs out: the second item of 210
  posptr     DATPTR's distance from the program's start, and DATLIN, after READ A,B

After a refused item the DATA line stays the current line for what runs behind the READ (more cases:
evidence/data_error_line.out):
  curerr, curstop, curgosub, curfor  a later error, STOP, RETURN and NEXT in the READ's line
  currem, curelse, curfirst          REM and a skipped ELSE go on with the line behind the READ's
  curdirect                          READ typed at the prompt, with a handler

A colon between quotes in a DATA does not end it, whoever passes over the text:
  skipif, skipelse   IF looking for its ELSE
  skipresume         RESUME NEXT
  skiprenum          RENUM looking for line numbers behind it
  skipnums           IF passing over numbers whose bytes are 58 (a colon), 34 (a quote) and 0

Prints `ROW <name> VG=[...] ZB=[...] <SAME|DIVERGES>`; exit 0 all agree, 1 a
divergence, 2 the VG-8020 gave no reading.
Clean-room: typed BASIC in, the text screen out. VG-8020 vs zerobas NODISK.
"""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl                                    # noqa: E402


def _pos(first, failing, *data):
    return ["NEW", "10 ON ERROR GOTO 90", "20 " + first, "25 " + failing, '30 READ D:PRINT "D=";D:END',
            "90 IF ERL=30 THEN PRINT ERR:END", "95 RESUME NEXT",
            *(f"{200 + 10 * i} DATA {d}" for i, d in enumerate(data)), "RUN"]


def _cur(behind, *more, data=95):
    return ["NEW", "10 ON ERROR GOTO 90", "20 READ A:" + behind, "30 ERROR 7:END", *more,
            "90 PRINT ERR;ERL;:RESUME NEXT", f"{data} DATA QQ", "99 ERROR 9:END", "RUN"]


CASES = {
    "trapped": ["NEW", "10 ON ERROR GOTO 90", "20 DATA 12X", "30 READ A", "40 END",
                "90 PRINT ERR;ERL:END", "RUN"],
    "untrap": ["NEW", "20 DATA 12X", "30 READ A", "RUN"],
    "listdot": ["NEW", "20 DATA 12X", "30 READ A", "RUN", "LIST ."],
    "direct": ["NEW", "20 DATA 12X", "READ A", "PRINT ERL"],
    "directdot": ["NEW", "10 PRINT", "20 DATA 12X", "LIST 10", "READ A", "LIST ."],
    "after": ["NEW", "10 ON ERROR GOTO 90", "20 DATA 12X", "25 DATA 5", "30 READ A",
              "40 READ A$:READ B:PRINT A$;B:END", "90 RESUME NEXT", "RUN"],
    "reraise": ["NEW", "10 ON ERROR GOTO 100", "20 ERROR 7", "30 END",
                "100 ON ERROR GOTO 0", "RUN"],
    # D-DATARESET (2026-10-13): `Out of DATA` REWINDS the DATA position to the
    # restore point -- after RESUME NEXT the next READ starts over. zerobas stayed
    # exhausted: C read 0 and the handler ran twice.
    "oodrewind": ["NEW", "10 ON ERROR GOTO 100", "20 READ A,B", "30 READ C:PRINT A;C:END",
                  "40 DATA 5", "100 RESUME NEXT", "RUN"],
    "oodcount": ["NEW", "10 ON ERROR GOTO 100", "20 READ A,B", "30 READ C",
                 "40 PRINT A;C;E:END", "50 DATA 5", "100 E=E+1:RESUME NEXT", "RUN"],
    "oodrestore": ["NEW", "10 ON ERROR GOTO 100", "20 RESTORE 60:READ A,B",
                   "30 READ C:PRINT A;C:END", "50 DATA 5", "60 DATA 7", "100 RESUME NEXT", "RUN"],
    "posown": _pos("READ A", "READ B,C", "5,6"),
    "posend": _pos("READ A:READ B", "READ C", "5,6"),
    "posrefused": _pos("READ A", "READ B,C", "5,6,X,8"),
    "posover": _pos("READ A", "READ B,C%", "5,6,99999,8"),
    "possub": _pos("READ A", "READ B,C(99)", "5,6,7,8"),
    "posrestore": _pos("RESTORE 210:READ A", "READ B,C", "5", "6,7"),
    "posptr": ["NEW", "20 READ A,B", "30 PRINT PEEK(&HF6C8)+256*PEEK(&HF6C9)-PEEK(&HF676)-256*PEEK(&HF677);"
               "PEEK(&HF6A3)+256*PEEK(&HF6A4)", "40 DATA 5", "50 DATA 6,7", "RUN"],
    "curerr": _cur("ERROR 5"),
    "curstop": _cur("STOP") + ["CONT"],
    "curgosub": _cur("GOSUB 60:ERROR 5", "60 ERROR 8:RETURN"),
    "curfor": _cur("FOR I=1 TO 2:ERROR 5:NEXT:ERROR 6"),
    "currem": _cur("REM X"),
    "curelse": _cur("IF 1 THEN PRINT 1; ELSE PRINT 2;"),
    "curfirst": _cur("IF 1 THEN PRINT 1; ELSE PRINT 2;", "12 ERROR 4", data=5),
    "curdirect": ["NEW", "10 ON ERROR GOTO 90", "20 END", "90 PRINT ERR;ERL;:RESUME NEXT", "95 DATA QQ", "RUN",
                  "READ A:ERROR 5:PRINT 1"],
    "skipif": ["NEW", '10 IF 0 THEN DATA "A:ELSE PRINT 1:":ELSE PRINT 2', '20 PRINT "X"', "RUN"],
    "skipelse": ["NEW", '10 IF 0 THEN DATA A,"B:ELSE PRINT 1:" ELSE PRINT 2:ELSE PRINT 3', '20 PRINT "X"', "RUN"],
    "skipresume": ["NEW", "10 ON ERROR GOTO 90", '20 ERROR 5:DATA "A:PRINT 1:":PRINT 2:END', "90 RESUME NEXT", "RUN"],
    "skiprenum": ["NEW", '10 DATA "A:GOTO 40":GOTO 40', '40 PRINT "OK"', "RENUM", "LIST"],
    "skipnums": ["NEW", '10 IF 0 THEN A=&H3A3A:A=&H2200:A%=14906:A=34:A!=1.5E10:A#=1.23456789012345:GOTO 10 ELSE PRINT "N"', "RUN"],
}


def rows(scr):
    if scr is None:
        return None
    r = [scr[i:i + 40].rstrip() for i in range(0, len(scr), 40)][:-1]
    if "NEW" in r:
        r = r[r.index("NEW") + 1:]
    return " | ".join(x for x in r if x and x.strip() not in ("Ok", "ZB"))


def main():
    only = sys.argv[1:] or list(CASES)
    bad, blind = [], []
    for name in only:
        got = {}
        for side, m in (("VG", "Philips_VG_8020"), ("ZB", "zerobas_MSX1_EU")):
            got[side] = rows(omsx_repl.run_cases(m, [("direct", CASES[name])], batch=False,
                                                 reset=("", "SCREEN 0:WIDTH 40"),
                                                 step=3.0)[0])
        if got["VG"] is None:
            verdict = "NO-REFERENCE"
            blind.append(name)
        elif got["VG"] == got["ZB"]:
            verdict = "SAME"
        else:
            verdict = "DIVERGES"
            bad.append(name)
        print(f"ROW {name} VG=[{got['VG']}] ZB=[{got['ZB']}] {verdict}", flush=True)
    if blind:
        print(f"\nINSTRUMENT FAULT: the VG-8020 gave no reading on {', '.join(blind)}")
        return 2
    print(f"\n{'PASS' if not bad else 'FAIL'}: a refused DATA item names its own line, and READ goes on from the right one "
          f"({len(only) - len(bad)}/{len(only)})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
