#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""prompttraps_probe.py -- does a trap a program left on still run once the program has ended, for lines typed at the prompt?

    python3 evidence/prompttraps_probe.py > evidence/prompttraps_probe.out

ON INTERVAL's handler counts in N. It has run while the program did; a typed loop of a few seconds then leaves N alone, on the references
and on ours. CLEAN-ROOM: typed lines go in, the text on the screen is read back.
"""
import concurrent.futures, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fmstmt_probe import part  # noqa: E402

MACHINES = ["Philips_VG_8020", "Philips_NMS_8250", "Panasonic_FS-A1WSX", "zerobas_MSX1_EU", "zerobas_MSX2_EU"]
CASES = [["10 ON INTERVAL=5 GOSUB 100:INTERVAL ON", "20 FOR I=1 TO 300:NEXT:END", "100 N=N+1:RETURN", "RUN", "PRINT N>0:M=N",
          "FOR I=1 TO 900:NEXT:PRINT N-M"]]
if __name__ == "__main__":
    print("# command: python3 evidence/prompttraps_probe.py")
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        for m, r in zip(MACHINES, ex.map(part, [(m, CASES) for m in MACHINES])):
            print(m, "|", r[0])
