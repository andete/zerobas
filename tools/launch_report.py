#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""launch_report -- which test scripts cost the most, from the log that ZEROBAS_LAUNCH_LOG names.

    ZEROBAS_LAUNCH_LOG=FILE make SUITE...
    python3 tools/launch_report.py FILE [HOW-MANY]

A line per script: the seconds of processor time (its emulators included), how much of that was the system's, the seconds from its first start of
an emulator to its end, and the number of starts. A script that runs several times is added up. probes/lib/omsx_preflight.py writes the log.
"""
import collections
import sys


def report(lines, top=60):
    starts, cost = collections.Counter(), collections.defaultdict(lambda: [0.0, 0.0, 0.0])
    for x in lines:
        kind, name, *n = x.split()
        if kind == "start":
            starts[name] += 1
        else:
            wall, user, system = map(float, n)
            for i, v in enumerate((user + system, system, wall)):
                cost[name][i] += v
    out = [f"{sum(starts.values())} starts, {sum(c[0] for c in cost.values()):.0f} s of processor time", "    cpu  system    wall  starts"]
    for name in sorted({*starts, *cost}, key=lambda k: -cost[k][0])[:top]:
        out.append("{:7.1f} {:7.1f} {:7.1f} {:7}  {}".format(*cost[name], starts[name], name))
    return out


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        print("\n".join(report(f.read().splitlines(), int(sys.argv[2]) if len(sys.argv) > 2 else 60)))
