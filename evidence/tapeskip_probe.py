#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How a tape search passes the files it does not want: the calls to the published tape entries, their registers and
their counts, while CLOAD, LOAD, BLOAD and OPEN look for the last file of a tape that holds one of each kind.
Each machine reads a tape it wrote itself.

CLEAN-ROOM: registers and work-area cells at the published BIOS entries $00E1-$00F0 and $00A2, nothing of a ROM read.

    python3 evidence/tapeskip_probe.py [MACHINE ...]      (default: Philips_VG_8020 Philips_NMS_8250)
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fileflow_probe as F  # noqa: E402

WRITE = 'SAVE"CAS:AB"|CSAVE"EF"|BSAVE"CAS:GH",&HC000,&HC010|'
JOBS = [("CLOAD", WRITE + 'CSAVE"WX"|@play|CLOAD"WX"'),
        ("CLOADV", WRITE + 'CSAVE"WX"|@play|CLOAD?"WX"'),
        ("LOAD", WRITE + 'SAVE"CAS:WX"|@play|LOAD"CAS:WX"'),
        ("BLOAD", WRITE + 'BSAVE"CAS:WX",&HC000,&HC002|@play|BLOAD"CAS:WX"'),
        ("PROG", WRITE + '@play|10 OPEN"CAS:"FOR INPUT AS#1:CLOSE:BLOAD"CAS:"|RUN')]


def main(argv):
    ms = argv or ["Philips_VG_8020", "Philips_NMS_8250"]
    # every line may take as long as a whole search
    jobs = [(m, d) for m in ms for d in JOBS]
    print("# command: python3 evidence/tapeskip_probe.py " + " ".join(ms))
    with ThreadPoolExecutor(5) as ex:
        for (m, d), rows in zip(jobs, ex.map(lambda j: F.run((j[0], ("CAS", j[1][1])), wait=60), jobs)):
            print(f"== {m} {d[0]}")
            for r in rows[3:] if d[0] == "CLOAD" else rows[-1:]:
                print("  " + r)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
