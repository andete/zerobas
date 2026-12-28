#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: calls GTPAD ($00DB) from our own cartridge and reads our own log in RAM; nothing of a reference ROM is read.
"""GTPAD with a scripted pen: the pen's events are written into an openMSX replay, so no mouse and no window are needed.

    python3 probes/bios/pad_replay.py [MACHINE ...]      default: C-BIOS's MSX1, MSX2, MSX2+ and turbo R machines

steps: the pen touches, moves twice and lifts; the position must follow and stay after the lift.
lifts: the pen touches and lifts at uneven moments; every position read must be one the pen had.
jumps: the same while the pen jumps without lifting (X and Y are read one after the other), also between 0 and 255,
which a VG-8020, a CF-3300 and an NMS 8250 do not take for neighbours.
nudge: it moves 4 in both. A VG-8020 and a CF-3300 take that as the same place and may give the old X with the new Y;
from 5 on they read again. So here a mixed position must turn up, and a pad that trembles does not hold the caller up."""
import collections
import concurrent.futures
import gzip
import itertools
import os
import re
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path[:0] = [os.path.join(ROOT, d) for d in ("probes/lib", "tools")]
import probe_tmp                                      # noqa: E402,F401
import tempfile                                       # noqa: E402
import omsx_preflight                                 # noqa: E402

SEC, LOG, SIZE = 3436363520, 0xC000, 4000             # openMSX's clock; samples of three bytes: PAD(0), PAD(1), PAD(2)
MACHINES = ["zerobas_MSX1_EU", "zerobas_MSX2_EU", "zerobas_MSX2P_JP", "zerobas_MSXTR_JP_DISK"]
LATE = {"zerobas_MSXTR_JP_DISK": 30.0, "Panasonic_FS-A1GT": 30.0}         # when the pen starts: these boot slower
ASM = """                org     $4000
                db      "AB"
                dw      start, 0, 0, 0, 0, 0, 0
start:          ld      hl,$C000
                ld      bc,3 * %d
clear:          ld      (hl),0
                inc     hl
                dec     bc
                ld      a,b
                or      c
                jr      nz,clear
wait:           ld      a,PORT
                call    $00DB
                or      a
                jr      z,wait          ; the log starts at the first touch
                ld      hl,$C000
loop:           push    hl
                ld      a,PORT
                call    $00DB
                pop     hl
                ld      (hl),a
                push    hl
                ld      a,PORT + 3
                call    $00DB
                ld      a,PORT + 1
                call    $00DB
                pop     hl
                inc     hl
                ld      (hl),a
                push    hl
                ld      a,PORT + 2
                call    $00DB
                pop     hl
                inc     hl
                ld      (hl),a
                inc     hl
                ex      de,hl
                ld      hl,$C000 + 3 * %d
                or      a
                sbc     hl,de
                ex      de,hl
                jr      nz,loop
done:           jr      done
                ds      $8000 - $
""" % (SIZE, SIZE)


def steps(t0):
    return [(t0, 40, 60, 1), (t0 + .1, 200, 60, 1), (t0 + .2, 90, 150, 1), (t0 + .3, 90, 150, 0)]


def lifts(t0, shift=0.0):
    out, t, at = [], t0, [(40, 60), (200, 150), (90, 220), (150, 30)]
    for k in range(400):
        x, y = at[k % 4]
        out += [(t, x, y, 1), (t + .0123, x, y, 0)]
        t += .0123 + .0052 + (k % 7) * .0003 + shift
    return out


def moves(t0, at):
    return [(t0 + k * .0213 + (k % 11) * .0007, *at[k % len(at)], 1) for k in range(400)]


def event(t, x, y, touch, port):
    return (f'      <item type="TouchpadState">\n        <StateChange>\n          <time>\n            <time>{int(t * SEC)}</time>\n'
            f"          </time>\n        </StateChange>\n        <x>{x}</x>\n        <y>{y}</y>\n"
            f"        <touch>{'true' if touch else 'false'}</touch>\n        <button>false</button>\n      </item>\n")


def openmsx(td, script, *args):
    with open(os.path.join(td, "t.tcl"), "w") as f:
        f.write("set throttle off\n" + script)
    env = dict(os.environ, OPENMSX_HOME=td)
    env.setdefault("OPENMSX_USER_DATA", os.path.expanduser("~/.openMSX/share"))
    p = subprocess.Popen(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-command", "set renderer none", *args,
                                                 "-control", "stdio", "-script", os.path.join(td, "t.tcl")]),
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    try:
        return p.communicate(timeout=60)[0].decode("latin-1")       # its input is closed: a script that fails ends too
    except subprocess.TimeoutExpired:
        p.kill()
        return "time-out"


def record(shared, machine, port, t0=9.0):
    """a replay of the cartridge in which nothing happens, as text; the pen's events go into copies of it. They need the cartridge in `shared`."""
    with tempfile.TemporaryDirectory(prefix="pad_") as td:
        asm, omr, rom = os.path.join(td, "p.asm"), os.path.join(td, "p.omr"), os.path.join(shared, f"{machine}_{port}.rom")
        with open(asm, "w") as f:
            f.write(f"PORT: equ {4 * port}\n" + ASM)
        subprocess.run([os.environ.get("PASMO", "pasmo"), asm, rom], check=True, stdout=subprocess.DEVNULL)
        joy = "joyport" + "ab"[port]
        said = openmsx(td, f"reverse start\ncatch {{unplug {joy}}}\nplug {joy} touchpad\nafter time {t0 + 12} {{ reverse savereplay {omr}; exit }}\n"
                       "set power on\n", "-machine", machine, "-cart", rom)
        if not os.path.exists(omr):
            return None, said[-300:]
        text = open(omr, "rb").read()
        return (gzip.decompress(text) if text[:2] == b"\x1f\x8b" else text).decode("latin-1"), ""


def run(machine, port, script, empty, t0=9.0):
    """the samples GTPAD gave while the pen did what script says"""
    text, why = empty
    if text is None:
        return None, why
    with tempfile.TemporaryDirectory(prefix="pad_") as td:
        omr, out = (os.path.join(td, n) for n in ("p.omr", "out"))
        end = list(re.finditer(r'[ \t]*<item (id="\d+" )?type="EndLog"', text))[-1]        # an older openMSX numbers its items
        more = "".join(event(*e, port) for e in script(t0))
        if end[1]:
            n = itertools.count(1 + max(map(int, re.findall(r'\bid="(\d+)"', text))))
            more = re.sub(r"<item ", lambda _m: f'<item id="{next(n)}" ', more)
        text = text[:end.start()] + more + text[end.start():]
        with open(omr, "wb") as f:
            f.write(gzip.compress(text.encode("latin-1")))
        said = openmsx(td, f"""reverse loadreplay -goto begin {omr}
after time {t0 + 11.5} {{ set f [open {out} w]; fconfigure $f -translation binary; puts -nonewline $f [debug read_block memory {LOG} {3 * SIZE}]; close $f; exit }}
""", "-machine", machine)
        if not os.path.exists(out):
            return None, said[-300:]
        b = open(out, "rb").read()
        got = [tuple(b[i:i + 3]) for i in range(0, len(b), 3)]
        while got and got[-1] == (0, 0, 0):                         # the part of the log a slow machine did not reach
            got.pop()
        got = got[:-1] if len(got) < SIZE else got                  # its last sample may be half written
        return (got, "") if got else (None, "the pen was never seen")


def main():
    machines = sys.argv[1:] or MACHINES
    more = [("lifts, a little slower", lambda t: lifts(t, .0004)), ("lifts, slower", lambda t: lifts(t, .0011))]
    walks = [("jumps", lambda t: moves(t, [(40, 60), (200, 150), (90, 220), (150, 30)])),
             ("from edge to edge", lambda t: moves(t, [(0, 0), (255, 255)])),
             ("a jump of 5", lambda t: moves(t, [(100, 100), (105, 105)])), ("nudge", lambda t: moves(t, [(100, 100), (104, 104)]))]
    jobs = [(m, p, s) for m in machines for p in (0, 1) for s in [("steps", steps), ("lifts", lifts), *more, *walks]]
    with concurrent.futures.ThreadPoolExecutor(4) as ex, tempfile.TemporaryDirectory(prefix="pad_") as shared:
        pads = [(m, p) for m in machines for p in (0, 1)]
        empty = dict(zip(pads, ex.map(lambda j: record(shared, *j, LATE.get(j[0], 9.0)), pads)))
        res = list(ex.map(lambda j: run(j[0], j[1], j[2][1], empty[j[:2]], LATE.get(j[0], 9.0)), jobs))
    bad = 0
    for (m, p, (name, script)), (got, why) in zip(jobs, res):
        where = f"{m} port {p + 1}, {name}"
        if got is None:
            bad += 1
            print(f"🔴 {where}: no reading: {why}")
            continue
        real = {e[1:3] for e in script(0)}
        wrong = collections.Counter(g[1:] for g in got if g[1:] not in real)
        if name == "nudge":
            mixed, wrong = sum(wrong.values()), {w: n for w, n in wrong.items() if w not in ((100, 104), (104, 100))}
            if not mixed:
                wrong = {"no mixed position": 1}
        seen = [g for g in dict.fromkeys(got) if g[1:] in real]
        lost = name == "steps" and seen != [(255, 40, 60), (255, 200, 60), (255, 90, 150), (0, 90, 150)]
        bad += bool(wrong) or lost
        print(f"{'🔴' if wrong or lost else 'ok  '} {where}: {len(got)} samples, {sum(wrong.values())} with a position the pen never had",
              dict(wrong.most_common(4)) if wrong else "", f"the pen's path is {seen}" if lost else "")
    print("pad_replay: " + ("FAIL" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
