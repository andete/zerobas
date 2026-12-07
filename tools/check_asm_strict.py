#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""check_asm_strict -- turn pasmo's silent failures into errors.

pasmo exits 0 when an `org` lands on bytes already emitted (the later bytes win) and when a `ds <pin> - $`
goes negative (it becomes a ~64 KB DEFS that wraps round the address space). Both show in pasmo's own `-d`
trace as one address written twice. This re-assembles each image with `-d`, rebuilds the image from the
trace's last pass, refuses unless that equals the build's image byte for byte (so a misread trace cannot pass),
and fails on any address written twice.

    python3 tools/check_asm_strict.py            # every image; needs a built tree
    python3 tools/check_asm_strict.py --selftest # plants both faults in a scratch source
"""
import os
import re
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import probe_tmp                       # noqa: E402,F401 -- one temp root
PASMO = os.environ.get("PASMO", "pasmo")
IMAGES = {   # name: (pasmo args up to the source, the source, the build's image) -- as the Makefile builds them
    "disk": (["-I", "disk", "--bin"], "disk/disk.asm", "build/disk.rom"),
    "sub": (["-I", "sub", "--bin"], "sub/sub.asm", "build/sub.rom"),
    "main": (["--bin"], "basic/main.asm", "build/basic-full.bin"),
}
REC = re.compile(r"^([0-9A-F]{4}):([0-9A-F]*)(?:\t(.*))?$")


def trace(args, src, cwd):
    """pasmo -d over src; returns (last pass's lines, the image pasmo wrote, rc)."""
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "img.bin")
        r = subprocess.run([PASMO, "-d", *args, src, out], cwd=cwd, capture_output=True, text=True)
        img = open(out, "rb").read() if os.path.exists(out) else b""
    lines = r.stdout.splitlines()
    # every pass prints the same opening lines; the last pass starts at the last place they recur
    head = lines[:40]
    starts = [i for i in range(len(lines)) if lines[i:i + len(head)] == head]
    return lines[starts[-1]:] if starts else [], img, r.returncode


def check(lines, img):
    """(errors, rebuilt image) from one pass of the trace."""
    seen, errors, last_label = {}, [], "(start)"
    for n, ln in enumerate(lines):
        m = REC.match(ln)
        if not m:
            continue
        addr, hexb, what = int(m.group(1), 16), m.group(2), (m.group(3) or "").strip()
        if what.startswith("label "):
            last_label = what[6:]
            continue
        for k in range(len(hexb) // 2):
            a = addr + k
            if a > 0xFFFF:
                errors.append(f"${addr:04X} after {last_label}: emits past $FFFF")
                break
            if a in seen:
                errors.append(f"${a:04X} written twice: after {seen[a][0]}, then after {last_label} "
                              f"({what or 'continued data'}) -- an overlapping org or a negative ds")
                break
            seen[a] = (last_label, int(hexb[2 * k:2 * k + 2], 16))
    if not seen:
        return errors, b""
    lo, hi = min(seen), max(seen)
    span = re.search(r"Emiting raw binary from ([0-9A-F]{4}) to ([0-9A-F]{4})", "\n".join(lines[-3:]))
    if span:   # pasmo's own range: an `org` that emits nothing still sets where the image starts
        lo, hi = int(span.group(1), 16), int(span.group(2), 16)
    rebuilt = bytes(seen.get(a, (None, 0))[1] for a in range(lo, hi + 1))
    return errors, rebuilt


def run_image(name):
    args, src, want = IMAGES[name]
    path = os.path.join(REPO, want)
    if not os.path.exists(path):
        return [f"{want} missing: build first (make -s all)"]
    lines, img, rc = trace(args, src, REPO)
    built = open(path, "rb").read()
    if rc or img != built:
        return [f"REFUSING: `pasmo -d` did not rebuild {want} byte for byte (rc {rc})"]
    errors, rebuilt = check(lines, img)
    if not errors and rebuilt != img:
        return [f"REFUSING: the trace of {want} does not add up to the image ({len(rebuilt)} vs {len(img)} B)"
                " -- the trace was misread"]
    return errors[:10]


def selftest():
    cases = {   # source: must it fail?
        "\torg $100\nst:\tld a,1\n\tjr st\n\tds $108 - $\n": False,
        "\torg $100\n\tdb 1,2,3,4\n\torg $102\n\tdb 7,8\n": True,           # overlapping org
        "\torg $100\n\tdb 1,2,3,4\n\tds $102 - $\n\tdb 9\n": True,          # negative ds
        "\torg $200\n\tdb 1\n\torg $100\n\tdb 2\n": False,                  # backward org, no overlap
    }
    bad = 0
    with tempfile.TemporaryDirectory() as td:
        for src, must_fail in cases.items():
            open(os.path.join(td, "t.asm"), "w").write(src)
            lines, img, rc = trace(["--bin"], "t.asm", td)
            errors, rebuilt = check(lines, img)
            got = bool(errors)
            if got != must_fail or (not got and rebuilt != img):
                bad += 1
                print(f"selftest FAIL: expected {'an error' if must_fail else 'clean'}, got {errors} for:\n{src}")
    print(f"check_asm_strict selftest: {len(cases) - bad}/{len(cases)} ok")
    return 1 if bad else 0


def main():
    if "--selftest" in sys.argv[1:]:
        return selftest()
    fails = 0
    for name in IMAGES:
        errors = run_image(name)
        print(f"{name}: {'OK' if not errors else 'FAIL'}")
        for e in errors:
            print(f"  {e}")
        fails += bool(errors)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
