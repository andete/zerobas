#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""hang_watch -- a test script that runs too long prints where each of its processes and threads stands, and is ended.

    python3 tools/hang_watch.py SECONDS COMMAND...

Runs COMMAND and looks every few seconds at the Python scripts of this tree below it (probes/, evidence/, tests/, tools/). One older than SECONDS
gets SIGUSR1, its Python children too: probes/lib/omsx_preflight.py has faulthandler write the stacks to stderr then. After that it is stopped, so
`make -k` reports it as failed, with the stacks in its output, and goes on. The exit code is COMMAND's.
"""
import os
import re
import signal
import subprocess
import sys
import time

SCRIPT = re.compile(r"\S*python\S*( -\S+)* \S*(probes|evidence|tests|tools)/\S+\.py", re.IGNORECASE)


def seconds(etime):
    """ps's [[days-]hours:]minutes:seconds"""
    days, _, rest = etime.rpartition("-")
    n = 0
    for part in rest.split(":"):
        n = n * 60 + int(part)
    return n + 86400 * int(days or 0)


def below(rows, top):
    """the processes started by `top`, directly or not: {pid: (parent, age, command)}"""
    found, grown = {top}, True
    while grown:
        more = {pid for pid, (parent, _, _) in rows.items() if parent in found} - found
        found, grown = found | more, bool(more)
    return {pid: rows[pid] for pid in found - {top}}


def processes():
    rows = {}
    for x in subprocess.run(["ps", "-Ao", "pid=,ppid=,etime=,command="], capture_output=True, text=True).stdout.splitlines():
        pid, parent, age, command = x.split(None, 3)
        rows[int(pid)] = int(parent), seconds(age), command
    return rows


def send(pid, sig):
    try:
        os.kill(pid, sig)
    except OSError:
        pass


def look(top, limit, running):
    """`running`: how long the watch itself runs. ps gives a process that started while ps was looking an age below zero, which comes out as a
    number of many digits; nothing below `top` can be older than the watch."""
    rows = below(processes(), top)
    scripts = {pid for pid, r in rows.items() if SCRIPT.match(r[2]) and "tools/hang_watch.py" not in r[2]}
    for pid in sorted(scripts):
        parent, age, command = rows[pid]
        if not limit < age <= running + 60 or parent in scripts:           # a worker or a helper goes with the script that started it
            continue
        family = [pid] + sorted(set(below(rows, pid)) & scripts)
        print(f"hang_watch: {age} s, processes {family}: {command[:150]}", file=sys.stderr, flush=True)
        for x in family:
            send(x, signal.SIGUSR1)
            time.sleep(0.5)                             # one after the other, or their lines mix
        send(pid, signal.SIGTERM)
        end = time.time() + 5
        while time.time() < end and set(family) & set(processes()):
            time.sleep(0.2)
        for x in set(family) & set(processes()):
            send(x, signal.SIGKILL)


def main(argv):
    limit = int(argv[0])
    command, start = subprocess.Popen(["/usr/bin/env", *argv[1:]]), time.time()
    while True:
        try:
            return command.wait(timeout=min(10, limit / 3))
        except subprocess.TimeoutExpired:
            look(command.pid, limit, time.time() - start)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
