#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Gate: the disk and tape images a run mounts are byte-identical after it.

Inputs are read-only (docs/roadmap.md, "Inputs are read-only"). openMSX writes a
mounted disk image back, so a probe that mounted a shared fixture or an external
sample changed it, and the next suite read the changed bytes. The launcher in
probes/lib/omsx_repl.py now mounts a per-launch copy; this check is the witness
that nothing else still writes an input.

WHAT IS WATCHED (every one that exists; a missing one is skipped, never invented):
  * build outputs `disk/*.dsk` (test720.dsk, empty720.dsk) and any tracked
    `*.dsk` / `*.cas` / `*.wav` / `*.img` image;
  * the tape corpus `$TAPECORPUS_DIR`, recursively;
  * any further directories named in `$ZB_WATCH_DIRS` (os.pathsep separated), for
    example a collection of sample disks.
Each file is recorded as its size and sha256. RED is any file whose bytes changed,
any file that vanished, and any file that appeared in a watched directory.

USAGE
  check_inputs_unchanged.py --snapshot FILE       write the manifest
  check_inputs_unchanged.py --verify FILE         compare the inputs with it
  check_inputs_unchanged.py --run -- CMD ...      snapshot, run CMD, verify
  check_inputs_unchanged.py --launcher-copy       prove the launcher's copy leaves
                                                  every present image untouched
  check_inputs_unchanged.py --selftest            the arms below; rc 2 = instrument fault
Exit 0 clean; 1 an input changed (or CMD failed); 2 the instrument could not measure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import omsx_preflight                                            # noqa: E402
import probe_tmp                                                 # noqa: E402

IMAGE_EXT = (".dsk", ".cas", ".wav", ".img")


def _sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def _tracked_images(root: str) -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit("check_inputs_unchanged: `git ls-files` failed")
    return [os.path.join(root, f) for f in out.stdout.split("\n")
            if f.lower().endswith(IMAGE_EXT)]


def watched(root: str = ROOT, env=None) -> tuple[list[str], list[str]]:
    """(files, dirs): the individual files and the directories to watch, as they
    exist now. Directories are walked recursively when hashed."""
    env = os.environ if env is None else env
    files = set(_tracked_images(root))
    ddir = os.path.join(root, "disk")
    if os.path.isdir(ddir):
        files.update(os.path.join(ddir, n) for n in os.listdir(ddir)
                     if n.lower().endswith(".dsk"))
    dirs = []
    if env.get("TAPECORPUS_DIR"):
        dirs.append(env["TAPECORPUS_DIR"])
    dirs += [d for d in env.get("ZB_WATCH_DIRS", "").split(os.pathsep) if d]
    return sorted(f for f in files if os.path.isfile(f)), [d for d in dirs if os.path.isdir(d)]


def manifest(files: list[str], dirs: list[str]) -> dict:
    """{path: [size, sha256]} over the files and every file under the dirs."""
    paths = set(files)
    for d in dirs:
        for base, _sub, names in os.walk(d):
            paths.update(os.path.join(base, n) for n in names if n != ".DS_Store")
    return {p: [os.path.getsize(p), _sha(p)] for p in sorted(paths)}


def compare(before: dict, after: dict) -> list[str]:
    """The RED lines: changed, vanished and appeared files."""
    red = []
    for p, v in before.items():
        if p not in after:
            red.append(f"VANISHED {p}")
        elif after[p] != v:
            red.append(f"CHANGED  {p}  ({v[0]} -> {after[p][0]} bytes, "
                       f"{v[1][:12]} -> {after[p][1][:12]})")
    red += [f"APPEARED {p}" for p in after if p not in before]
    return red


def _report(red: list[str], n: int) -> int:
    if red:
        print(f"RED: {len(red)} input(s) differ after the run (of {n} watched):")
        for r in red:
            print("  " + r)
        return 1
    print(f"inputs-unchanged: {n} watched file(s) byte-identical")
    return 0


def _snapshot_now() -> dict:
    files, dirs = watched()
    return manifest(files, dirs)


def launcher_copy() -> int:
    """No emulator: hand every present image to the launcher's mount-copy, write
    into what it returns, and require the source to be untouched."""
    import omsx_repl
    files, dirs = watched()
    images = list(files)
    for d in dirs:
        for base, _s, names in os.walk(d):
            images += [os.path.join(base, n) for n in names if n.lower().endswith(IMAGE_EXT)][:3]
            break
    images = [i for i in images if not omsx_repl._is_scratch(i)]
    if not images:
        print("launcher-copy: no image outside scratch space is present; nothing measured")
        return 0
    before = manifest(images, [])
    for n, img in enumerate(images):
        dest = omsx_repl._own_copy(img, probe_tmp.tmp(f"inputs_unchanged_{n}"))
        if dest == img:
            print(f"RED: the launcher would mount {img} itself, not a copy")
            return 1
        try:
            with open(dest, "r+b") as fh:
                fh.write(b"\xe5" * 16)
        finally:
            os.unlink(dest)
    return _report(compare(before, manifest(images, [])), len(images))


def selftest() -> int:
    d = probe_tmp.tmp("inputs-unchanged-selftest")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "corpus"))
    img = os.path.join(d, "a.dsk")
    tape = os.path.join(d, "corpus", "t.cas")
    for p, b in ((img, b"\x00" * 4096), (tape, b"\x1f\xa6\xde\xba")):
        with open(p, "wb") as fh:
            fh.write(b)
    base = manifest([img], [os.path.join(d, "corpus")])

    def after(mut) -> list[str]:
        mut()
        r = compare(base, manifest([img], [os.path.join(d, "corpus")]))
        return r

    arms = []
    arms.append(("A1 untouched inputs are clean", compare(base, manifest([img], [os.path.join(d, "corpus")])) == []))

    def flip():
        with open(img, "r+b") as fh:
            fh.seek(100)
            fh.write(b"\xff")
    r = after(flip)
    arms.append(("A2 one changed byte in a mounted image is RED", len(r) == 1 and r[0].startswith("CHANGED")))

    def regrow():
        with open(img, "ab") as fh:
            fh.write(b"\x00")
    arms.append(("A3 a grown image is RED", any(x.startswith("CHANGED") for x in after(regrow))))

    def rm():
        os.unlink(tape)
    arms.append(("A4 a vanished corpus file is RED", any(x.startswith("VANISHED") for x in after(rm))))

    def add():
        with open(os.path.join(d, "corpus", "new.cas"), "wb") as fh:
            fh.write(b"x")
    arms.append(("A5 a file that appeared in a watched directory is RED",
                 any(x.startswith("APPEARED") for x in after(add))))

    # A6/A7: the wrapper. A command that writes a watched file is RED, one that does not is clean.
    env = dict(os.environ, ZB_WATCH_DIRS=os.path.join(d, "corpus"), TAPECORPUS_DIR="")
    me = [sys.executable, os.path.abspath(__file__)]
    ok = subprocess.run(omsx_preflight.guarded(me + ["--run", "--", "true"]), env=env, capture_output=True, text=True)
    bad = subprocess.run(omsx_preflight.guarded(me + ["--run", "--", "sh", "-c", f"echo x >> {os.path.join(d, 'corpus', 'new.cas')}"]),
                         env=env, capture_output=True, text=True)
    arms.append(("A6 --run of a command that leaves the inputs alone is rc 0", ok.returncode == 0))
    arms.append(("A7 --run of a command that writes a watched file is rc 1 and names it",
                 bad.returncode == 1 and "new.cas" in bad.stdout))

    # A8/A9: the launcher's copy. The fixture must sit outside scratch space, so it goes under build/.
    sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
    import omsx_repl
    fx = os.path.join(ROOT, "build", f"inputs-unchanged-selftest-{os.getpid()}")
    os.makedirs(fx, exist_ok=True)
    try:
        src = os.path.join(fx, "f.dsk")
        with open(src, "wb") as fh:
            fh.write(b"\x11" * 2048)
        m0 = manifest([src], [])
        dest = omsx_repl._own_copy(src, probe_tmp.tmp("inputs-unchanged-copy"))
        with open(dest, "r+b") as fh:
            fh.write(b"\x99")
        arms.append(("A8 the launcher mounts a copy of a fixture, and writing it leaves the fixture intact",
                     dest != src and compare(m0, manifest([src], [])) == [] and open(dest, "rb").read(1) == b"\x99"))
        own = probe_tmp.tmp("already-scratch.dsk")
        with open(own, "wb") as fh:
            fh.write(b"\x22")
        arms.append(("A9 an image already in scratch space is mounted as it is (read-back keeps working)",
                     omsx_repl._own_copy(own, probe_tmp.tmp("x")) == own))
        priv = omsx_repl.private_image(src)
        arms.append(("A10 private_image hands back a scratch copy with the source's bytes",
                     priv != src and omsx_repl._is_scratch(priv) and open(priv, "rb").read() == open(src, "rb").read()))
    finally:
        shutil.rmtree(fx, ignore_errors=True)
    shutil.rmtree(d, ignore_errors=True)

    bad_arms = [n for n, ok_ in arms if not ok_]
    for n, ok_ in arms:
        print(("ok   " if ok_ else "FAIL ") + n)
    if bad_arms:
        print(f"selftest: {len(bad_arms)} arm(s) failed")
        return 2
    print(f"selftest: {len(arms)} arms ok")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--snapshot", metavar="FILE")
    ap.add_argument("--verify", metavar="FILE")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--launcher-copy", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.launcher_copy:
        return launcher_copy()
    if a.snapshot:
        m = _snapshot_now()
        with open(a.snapshot, "w") as fh:
            json.dump(m, fh)
        print(f"inputs-unchanged: {len(m)} watched file(s) recorded in {a.snapshot}")
        return 0
    if a.verify:
        with open(a.verify) as fh:
            before = json.load(fh)
        now = _snapshot_now()
        return _report(compare(before, now), len(before))
    if a.run:
        cmd = [c for c in a.cmd if c != "--"] if a.cmd[:1] == ["--"] else a.cmd
        if not cmd:
            ap.error("--run needs a command after `--`")
        before = _snapshot_now()
        rc = subprocess.run(omsx_preflight.guarded(cmd)).returncode
        red = _report(compare(before, _snapshot_now()), len(before))
        return red or (1 if rc else 0)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
