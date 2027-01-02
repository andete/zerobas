#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""LOAD of a text program: every file length around a multiple of 256, with a Ctrl-Z at the end and without one.

Each program is remarks up to its last line, which prints END, so a byte lost at the start,
at a record's edge or at the end, or one read past the end, shows.

    python3 probes/disk/textload_probe.py [MACHINE ...]          the NMS 8250, or the machines named
    python3 probes/disk/textload_probe.py --check MACHINE ...    every program has to print END

CLEAN-ROOM: typed commands, our own files and the text screen.
"""
import pathlib
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "probes/lib")]
import msxrun  # noqa: E402

LENGTHS = [n for b in (256, 512, 768) for n in range(b - 2, b + 4)] + [200, 425]


def program(size, mark):
    end = b'9000 PRINT"END"' + (b"\r\n\x1a" if mark else b"\r\n")
    text, line = b"", 10
    while len(text) + len(end) < size - 60:
        text += b"%d REM %s\r\n" % (line, b"A" * 20)
        line += 10
    head = b"%d REM " % line
    return text + head + b"B" * (size - len(text) - len(end) - len(head) - 2) + b"\r\n" + end


def run(job):
    machine, sizes = job
    files = {f"{'Z' if mark else 'N'}{n}.BAS": program(n, mark) for n in sizes for mark in (True, False)}
    lines = ["", "SCREEN0:WIDTH37"]
    for name in files:
        lines += ["CLS", f'RUN"{name}']
    screens = msxrun.session(machine, lines, disks={"a": msxrun.disk(files)}, silent=5, limit=500).screens
    out = []
    for k, name in enumerate(files):
        rows = [r.strip() for r in screens[3 + 2 * k] if r.strip()] if len(screens) > 3 + 2 * k else []
        after = rows[rows.index(f'RUN"{name}') + 1:] if f'RUN"{name}' in rows else ["?"]
        out.append((name, "/".join(after[:2])))
    return out


def main():
    check = "--check" in sys.argv
    machines = [a for a in sys.argv[1:] if a != "--check"] or ["Philips_NMS_8250"]
    jobs = [(m, LENGTHS[k::4]) for m in machines for k in range(4)]
    bad = total = 0
    with ThreadPoolExecutor(4) as ex:
        for (machine, _), rows in zip(jobs, ex.map(run, jobs)):
            for name, got in rows:
                total += 1
                bad += got != "END/Ok"
                if got != "END/Ok" or not check:
                    print(f"{machine} {name}: {got}")
    print(f"textload: {total - bad} of {total} programs loaded whole")
    return 1 if check and bad else 0


if __name__ == "__main__":
    sys.exit(main())
