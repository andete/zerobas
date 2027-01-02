#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""jumpaddr-acceptance: a jump that is taken turns its line number, in the program, into the line's address.

CLEAN-ROOM: typed BASIC; the program reads its own text and PTRFLG ($F6A9) with PEEK, and prints what it does.

Three groups, the VG-8020 against zerobas:
  text   which references are numbers (n20) and which addresses (@20) afterwards: the 38 programs of
         probes/basic/lineptr2_probe.py
  flag   PTRFLG after a jump, NEW, an edit, DELETE, RENUM, CSAVE
  run    programs that are edited, renumbered or listed between two runs still do what they say; the error of a typed line number that is not there

    python3 -u probes/basic/basic_probe_jumpaddr.py [group ...]

Exit 0 all agree; 1 a divergence; 2 the reference gave no reading.
"""
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "probes", "basic"))
import lineptr2_probe  # noqa: E402
import omsx_repl  # noqa: E402

REF, OURS = "Philips_VG_8020", os.environ.get("ZEROBAS_NODISK_MACHINE", "zerobas_MSX1_EU")
LOOK = ["CLS", "FORI=32769TOPEEK(&HF6C2)+256*PEEK(&HF6C3)-1:?HEX$(PEEK(I));" + '".";:NEXT']
P = ["10 GOTO20", "20 END"]
E = 'PRINT"[";ERR;ERL;"]"'
F = 'PRINT"[";PEEK(&HF6A9);"]"'
FLAG = {"stored": P, "RUN": P + ["RUN"], "NEW": P + ["RUN", "NEW"], "CLEAR": P + ["RUN", "CLEAR"], "LIST": P + ["RUN", "LIST"],
        "a line more": P + ["RUN", "30 REM"], "a line gone": P + ["RUN", "20"], "no such line": P + ["RUN", "25"],
        "RENUM": P + ["RUN", "RENUM"], "RENUM refused": P + ["RUN", "RENUM10,20,0"], "DELETE refused": P + ["RUN", "DELETE15"],
        "CSAVE": P + ["RUN", "CSAVE\"A\""], "SAVE CAS:": P + ["RUN", "SAVE\"CAS:A\""],
        "typed GOTO": ["10 END", "GOTO10"], "typed GOSUB": ["10 RETURN", "GOSUB10"], "no jump": ["10 END", "RUN"]}
S = ["10 PRINT\"[\";:FORI=1TO3:GOSUB100:NEXT", "20 ON2GOTO50,30", "30 IFI=4THEN60ELSE50", "50 PRINT\"N\";", "60 PRINT\"]\":END",
     "100 PRINTI;:GOSUB120:RETURN", "120 PRINT\"s\";:RETURN"]
RUN = {"twice": S + ["RUN", "RUN"], "a line in front": S + ["RUN", "5 A$=\"longer text\"", "RUN"],
       "a line between": S + ["RUN", "70 REM a remark of some length", "RUN"], "a target gone": S + ["RUN", "60", "RUN"],
       "a target replaced": S + ["RUN", "120 PRINT\"other\";:RETURN", "RUN"], "RENUM": S + ["RUN", "RENUM1000,,7", "RUN"],
       "DELETE": ["1 REM one", "2 REM two"] + S + ["RUN", "DELETE1-2", "RUN"], "LIST": S + ["RUN", "CLS", "LIST10-30"],
       "RESUME n": ["10 ONERRORGOTO90", "20 FORI=1TO2:ERROR70", "40 NEXT:PRINT\"[\";I;\"]\":END", "90 I=I+1:RESUME40", "RUN", "5 REM", "RUN"],
       "RUN n": ["10 PRINT\"[a]\"", "20 IFPEEK(&HE000)=1THENPOKE&HE000,0:END", "30 POKE&HE000,1:RUN20", "POKE&HE000,0", "RUN", "RUN"],
       "a trap's line": ["10 ONINTERVAL=5GOSUB90:INTERVALON", "20 IFT<3THEN20", "30 PRINT\"[\";T;\"]\":END", "90 T=T+1:RETURN", "RUN", "5 REM", "RUN"],
       "no such line": ["10 GOTO20", "20 GOTO35", "RUN", "RUN"], "typed, after END": P + ["RUN", "25", E], "typed, after STOP": ["10 STOP", "RUN", "CLS", "25", E],
       "typed, trapped": ["10 ONERRORGOTO90", "20 END", "90 PRINT\"[\";ERR;ERL;\"]\":END", "RUN", "25"],
       "typed loop": ["10 A=A+1:RETURN", "FORI=1TO5:GOSUB10:NEXT:PRINT\"[\";A;\"]\""]}


def text_reading(raw):
    text = re.sub(r"\s+", "", raw.split("EXT")[-1])
    b = [int(x, 16) for x in re.split(r"Ok|ZB", text)[0].split(".") if re.fullmatch(r"[0-9A-F]{1,2}", x)]
    try:
        return lineptr2_probe.refs(b) or f"{len(b)} bytes, no reference"
    except IndexError:
        return None


def said(raw):
    screen = " ".join(raw.split())
    got = re.findall(r"\[[^\]\"$]*\]|[A-Z][a-z]+(?: [a-z]+)+ in \d+", screen)
    return " ".join(got) or (screen.split("LIST10-30")[-1][:150].split(" ZB")[0].split(" Ok")[0] if "LIST10" in screen else None)


GROUPS = {"text": ({k: p + e + LOOK for k, (p, e) in lineptr2_probe.CASES.items()}, text_reading),
          "flag": ({k: v + [F] for k, v in FLAG.items()}, said), "run": (RUN, said)}


def main():
    bad = 0
    for group in sys.argv[1:] or GROUPS:
        cases, read = GROUPS[group]
        got = [omsx_repl.run_cases(m, [("direct", c) for c in cases.values()], batch=False, run_gap=6.0, step=25.0 if group == "flag" else 2.5, timeout=400) for m in (REF, OURS)]
        for name, r, z in zip(cases, *got):
            r, z = read(r or ""), read(z or "")
            if r is None:
                print(f"INSTRUMENT FAULT: {REF} gave no reading for {group} {name}")
                return 2
            bad += r != z
            print(f"{'ok  ' if r == z else 'DIFF'} {group} {name:18} {r}" + ("" if r == z else f" | ours {z}"), flush=True)
    print(f"\n{'FAIL' if bad else 'PASS'}: a taken jump's line number becomes an address ({bad} divergence(s))")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
