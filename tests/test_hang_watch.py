#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""tools/hang_watch.py: a script with a stuck worker ends with the stacks of both, its neighbour is left alone, a quick command keeps its exit code.
A script that starts while ps is looking is left alone. And the wake-up of probes/lib/omsx_preflight.py, without which a worker can miss the signal that ends it, runs in every kind of worker, not in the script itself."""
import multiprocessing
import os
import signal
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WATCH = os.path.join(ROOT, "tools", "hang_watch.py")
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import omsx_preflight  # noqa: E402,F401  (it sets the signals up)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import hang_watch  # noqa: E402


def stuck_worker(lock):
    lock.acquire()


def hang():
    context = multiprocessing.get_context("fork")
    lock = context.Lock()
    lock.acquire()
    p = context.Process(target=stuck_worker, args=(lock,))
    p.start()
    p.join()


def timer(_):
    return signal.getitimer(signal.ITIMER_REAL)[1]


def stopped(age, running):
    """does the watch stop a script that ps says is `age` seconds old?"""
    sent, old = [], (hang_watch.processes, hang_watch.send)
    hang_watch.processes = lambda: {} if signal.SIGTERM in sent else {5: (1, age, "python3 -u probes/basic/scrstmt2_probe.py")}
    hang_watch.send = lambda pid, sig: sent.append(sig)
    hang_watch.look(1, 600, running)
    hang_watch.processes, hang_watch.send = old
    return bool(sent)


def main():
    me = f"{sys.executable} tests/test_hang_watch.py"
    r = subprocess.run([sys.executable, WATCH, "3", "sh", "-c", f"{me} hang; echo code $?; {me} quick; exit 7"], cwd=ROOT, capture_output=True, text=True, timeout=60)
    checks = {"the worker's place": "in stuck_worker" in r.stderr, "the script's place": "in hang" in r.stderr, "the script ended": "code 0" not in r.stdout and "code" in r.stdout,
              "the next script ran": "quick is done" in r.stdout, "the command's exit code": r.returncode == 7}
    checks["an old script is stopped"] = stopped(700, 900)
    checks["one that is older than the watch is not: ps saw it start"] = not stopped(38109073018720, 900) and not stopped(20, 900)
    for how in ("fork", "spawn", "forkserver"):
        with multiprocessing.get_context(how).Pool(2) as pool:
            checks[f"the wake-up in a worker, {how}"] = all(0 < x <= 1 for x in pool.map(timer, range(2)))
    checks["no wake-up in the script"] = timer(0) == 0
    for name, ok in checks.items():
        print(("PASS " if ok else "FAIL ") + name)
    if not all(checks.values()):
        print(r.stdout[-1500:], r.stderr[-3000:])
    return not all(checks.values())


if __name__ == "__main__":
    if sys.argv[1:] == ["hang"]:
        hang()
    elif sys.argv[1:] == ["quick"]:
        time.sleep(1)
        print("quick is done")
    else:
        sys.exit(main())
