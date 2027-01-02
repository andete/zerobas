#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""usrcall_probe.py -- what BASIC hands to machine code: the registers of a USR routine, and the name of a CALL statement in PROCNM.

    python3 probes/cartridge/usrcall_probe.py REFERENCE...            the answers, for usrcall_probe.out
    python3 probes/cartridge/usrcall_probe.py --check MACHINE...      each machine's answers beside the recorded VG-8020's

USR: a routine of our own at $D000 stores A, HL and DE and, for a string with DE at $4000 or up, copies the descriptor DE points to and its text;
the program prints the type, HL, the length and the text, or `low` for an address below $4000 (not read). CALL: a name no ROM knows, then the 16 bytes of PROCNM ($FD89, published).
CLEAN-ROOM: typed lines go in, the text screen comes out; the only machine code run by hand is our own.
"""
import concurrent.futures, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "basic")]
from fmstmt_probe import part  # noqa: E402
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "usrcall_probe.out")
USR = [
    'CLEAR 200,&HCFFF', '10 FORI=0TO42:READA$:POKE&HD000+I,VAL("&H"+A$):NEXT:DEFUSR=&HD000',
    "20 DATA ED,53,0,D1,22,2,D1,32,4,D1,FE,3,C0,7A,FE,40,D8,EB,11,8,D1,1", "21 DATA 3,0,ED,B0,2A,9,D1,3A,8,D1,B7,C8,4F,6,0,11,10,D1,ED,B0,C9", None,
    '60 PRINTPEEK(&HD104);HEX$(PEEK(&HD102)+256*PEEK(&HD103));" ";:IFPEEK(&HD104)<>3THENEND', '70 IFPEEK(&HD101)<64THENPRINT"low":END',
    '80 L=PEEK(&HD108):PRINTL;:IFL=0THENEND', '90 FORI=1TOL:PRINT"[";CHR$(PEEK(&HD10F+I));"]";:NEXT:PRINT', "CLS", "RUN"]
ARGS = ['B$=USR(Z$)', 'B$=USR("AB")', 'Z$="Q":B$=USR(Z$)', 'Z$="Q":B$=USR(Z$+"A")', 'B$=USR(STR$(7))', 'B$=USR("")', "B=USR(5%)", "B=USR(5!)", "B=USR(5#)"]
NAMES = ["CALL AB (1)", "CALL  AB", "CALL AB  CD (1)", "CALL AB ", "CALL a b:PRINT", "_ AB CD", "CALL ABCDEFGHIJKLMNO", "CALL ABCDEFGHIJKLM O", "CALL AB,1",
         "CALL AB 12", "CALL AB$ C=", 'CALL AB"C D"', "CALL AB'C"]
SHOW = "FORI=0TO15:PRINTHEX$(PEEK(&HFD89+I));\" \";:NEXT"
CASES = [[x or "50 " + a for x in USR] for a in ARGS] + [[n, SHOW] for n in NAMES]
LABELS = [a for a in ARGS] + NAMES


def answers(machine):
    return [f"{n}  => {a}" for n, a in zip(LABELS, part((machine, CASES)), strict=True)]


if __name__ == "__main__":
    check, machines = "--check" in sys.argv, [a for a in sys.argv[1:] if not a.startswith("-")]
    with concurrent.futures.ThreadPoolExecutor(4) as ex: res = dict(zip(machines, ex.map(answers, machines), strict=True))
    if not check:
        print("# command: python3 probes/cartridge/usrcall_probe.py " + " ".join(machines))
        for m in machines: print(f"== {m}\n" + "\n".join(res[m]))
        sys.exit(0)
    want, bad = open(OUT).read().split("== ")[1].split("\n")[1:len(CASES) + 1], 0
    for m in machines:
        diff = [(w, g) for w, g in zip(want, res[m], strict=True) if w != g]
        bad += len(diff)
        print(f"{m}: {len(want)} cases beside the VG-8020, {len(diff)} different")
        for w, g in diff: print(f"   want {w}\n   got  {g.split('  => ')[-1]}")
    sys.exit(1 if bad else 0)
