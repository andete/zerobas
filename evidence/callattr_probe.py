#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""callattr_probe.py -- CALL with a name nobody knows, how CALL lists, and ATTR$ without an extension (docs/keywords/CALL.md, ATTR$.md).

    python3 evidence/callattr_probe.py [MACHINE...] > evidence/callattr_probe.out

CLEAN-ROOM: typed lines go in, the text on the screen is read back.
"""
import concurrent.futures, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fmstmt_probe import part  # noqa: E402
CASES = [["CALL ZZQ"], ["_ZZQ"], ["CALL"], ["_"], ["CALL 5"], ['CALL "A"'], ["CALL ZZQ(1,2)"], ["CALLZZQ"], ["CALL ZZQ:PRINT 5"],
         ["10 _zzq(1):CALL zzq", "LIST"], ["10 CALLzzq", "LIST"], ["CALL=5"],
         ["10 ON ERROR GOTO 30", "20 CALL ZZQ:CALL:PRINT ATTR$:END", "30 PRINT ERR;:RESUME NEXT", "RUN"],
         ["PRINT ATTR$"], ["A$=ATTR$(1)"], ["ATTR$=5"], ["PRINT ATTR$(0,1)+1"], ["10 a$=attr$ (1)", "LIST"]]


def main():
    machines = sys.argv[1:] or ["Philips_VG_8020", "Panasonic_FS-A1WSX", "zerobas_MSX1_EU", "zerobas_MSX2P_JP"]
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        got = list(ex.map(part, [(m, CASES) for m in machines]))
    print("# command: python3 evidence/callattr_probe.py", *sys.argv[1:])
    print("# machines:", " ".join(machines))
    for i, case in enumerate(CASES):
        a = [g[i] for g in got]
        print(f"{' / '.join(case)}  => {a[0] if len(set(a)) == 1 else ' | '.join(a)}")


if __name__ == "__main__":
    main()
