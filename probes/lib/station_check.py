#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Checks that a case on a shared openMSX (station.py) sees nothing of the case before it, and what happens when one goes wrong.

    make station-check
"""
import multiprocessing
import os
import signal
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.update(ZEROBAS_REFCACHE="0", ZEROBAS_STATION="1")     # a stored answer would test nothing
os.environ.pop("ZEROBAS_EMU_SLOTS", None)
import probe_tmp  # noqa: E402,F401
import omsx_repl  # noqa: E402
import station  # noqa: E402

PLAIN, DISK = "zerobas_MSX1_EU", "zerobas_MSX1_EU_DISK"
bad = 0


def arm(name, right, seen=""):
    global bad
    bad += not right
    print(f"{'PASS' if right else 'FAIL'}  {name}" + ("" if right else f"   [{' '.join(str(seen).split())[-200:]}]"))


def run(machine, *lines, **kw):
    if machine == DISK:
        kw["diska"] = omsx_repl.private_image("disk/empty720.dsk", f"station_{os.getpid()}.dsk")
    return omsx_repl.run_cases(machine, [("direct", list(lines))], batch=False, **kw)[0] or ""


def pids():
    return {s.pid for _, s in station._free}


def mess(machine):
    """a case that leaves as much behind as it can"""
    return run(machine, "SCREEN0", "10 A=77:DEFINTA-Z:PRINTA", "20 KEY1,\"XX\":POKE&HE000,99:WIDTH30:COLOR1,15", "POKE&HFDC2,201", "RUN",
               *(['OPEN"LEFT"FOROUTPUTAS#1:CLOSE'] if machine == DISK else []), "CLEAR200,&HD000", "SCREEN1", "SCREEN0")


for machine in (PLAIN, DISK):
    look = ("SCREEN0", "LIST", "PRINTA;PEEK(&HE000);PEEK(&HF3B0);PEEK(&HFDC2);FRE(0);PEEK(&HF87F);PEEK(&HF3E9)", *(["FILES"] if machine == DISK else []))
    first = run(machine, *look)
    before = pids()
    mess(machine)
    again = run(machine, *look)
    arm(f"{machine}: a case after a messy one sees a fresh machine", first == again and "Ok" in first and "LEFT" not in again, again)
    arm(f"{machine}: ... and all of them ran in the same openMSX", pids() == before and len(before) > 0, (before, pids()))
os.environ["ZEROBAS_STATION"] = "0"
alone = run(PLAIN, "SCREEN0", "PRINTFRE(0);PEEK(&HF3B0)")
os.environ["ZEROBAS_STATION"] = "1"
shared = run(PLAIN, "SCREEN0", "PRINTFRE(0);PEEK(&HF3B0)")
arm("a shared case answers as one with an openMSX of its own", alone.split() == shared.split() and "Ok" in alone, (alone, shared))

run(PLAIN, "10 GOTO10", "RUN")
arm("after a program that never ends, the next case runs", " 5 " in run(PLAIN, "PRINT2+3"))

victim = station._free[-1][1].pid
os.kill(victim, signal.SIGKILL)
time.sleep(0.3)
said = run(PLAIN, "PRINT2+3")
arm("after openMSX was killed between two cases, the next one gets a new one", " 5 " in said and victim not in pids(), (said, victim, pids()))

job = station.start(omsx_repl.find_omsx(None), PLAIN, None, "/no/such/script", None, os.path.join(probe_tmp.ROOT, f"station_{os.getpid()}.err"))
job.wait(10)
said = open(job.errors).read()
arm("a script that can't run ends at once and says why", "no such file" in said, said)

# the owner is killed: its openMSX goes too
owner = subprocess.Popen([sys.executable, "-c", "import sys, time; sys.path.insert(0, sys.argv[1]); import omsx_repl, station;"
                          f"omsx_repl.run_cases('{PLAIN}', [('direct', ['PRINT1'])], batch=False); print('PID', station._free[-1][1].pid, flush=True); time.sleep(60)",
                          os.path.dirname(os.path.abspath(__file__))], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
pid = next(int(x.split()[1]) for x in owner.stdout if x.startswith("PID"))
owner.kill()
owner.wait()
for _ in range(40):
    time.sleep(0.05)
    try:
        os.kill(pid, 0)
    except OSError:
        break
else:
    pid = 0
arm("an openMSX whose owner was killed ends by itself", pid)

with multiprocessing.get_context("fork").Pool(1) as pool:
    try:
        said = pool.apply_async(omsx_repl.run_cases, ("no_such_machine", [("direct", ["PRINT1"])])).get(timeout=30)
    except multiprocessing.TimeoutError:
        said = "no answer"
    except RuntimeError as e:
        said = "an error"
arm("a machine that can't start is an error for a script with a pool, which would wait for ever", said == "an error", said)
station.end_all()
print(f"station-check: {'GREEN' if not bad else f'{bad} FAILED'}")
sys.exit(1 if bad else 0)
