#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The next C-BIOS as one patch: C-BIOS at the base of cbios/UPSTREAM, plus everything changed in cbios/ here, plus the sources of BASIC and
the disk ROM.

    python3 tools/cbios_handover.py CBIOS_CHECKOUT DISK_TAG OUT_DIR

BASIC (basic/*.asm, *.inc) goes to src/basic/, where src/main.asm finds it. OUT_DIR gets cbios/, the whole
tree built and compared with our own ROMs, and cbios.patch, which `git am` or `git apply` takes on the base commit. The C-BIOS
checkout is only read."""
import glob
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import install_machines  # noqa: E402


def sha1(path: str) -> str:
    return hashlib.sha1(open(path, "rb").read()).hexdigest()


def git(where: str, *a: str) -> bytes:
    return subprocess.run(["git", "-C", where, *a], check=True, stdout=subprocess.PIPE).stdout


def our_rom(name: str) -> str:
    """zerobas's own build of a ROM of C-BIOS"""
    chip = re.fullmatch(r"cbios_msxtr(?:_(\w+))?\.rom", name)
    return install_machines.main_rom_of("MSXTR", (chip[1] or "").upper()) if chip else install_machines.rom_path(name)


def main() -> int:
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    checkout, tag, out = sys.argv[1], sys.argv[2], os.path.abspath(sys.argv[3])
    base = re.search(r"^base: (\w+)", open(os.path.join(ROOT, "cbios/UPSTREAM")).read(), re.M)[1]
    tree = os.path.join(out, "cbios")
    if os.path.exists(tree):
        sys.exit(f"cbios_handover: {tree} is there already")
    os.makedirs(tree)
    tarfile.open(fileobj=io.BytesIO(git(checkout, "archive", base))).extractall(tree, filter="data")
    git(tree, "init", "-q")
    git(tree, "add", "-A", "-f")
    who = ("-c", "user.name=zerobas", "-c", "user.email=zerobas@localhost")
    git(tree, *who, "commit", "-q", "-m", f"C-BIOS {base}")

    ours = [(n, n[len("cbios/"):]) for n in git(ROOT, "ls-files", "cbios").decode().splitlines() if n != "cbios/UPSTREAM"]
    basic = [(n, "src/" + n) for n in git(ROOT, "ls-files", "basic/*.asm", "basic/*.inc").decode().splitlines()]
    for name in git(tree, "ls-files").decode().splitlines():        # what we dropped
        if not name.startswith("src/disk/") and name not in dict((rel, 1) for _, rel in ours):
            os.remove(os.path.join(tree, name))
    for name, rel in ours + basic:
        os.makedirs(os.path.dirname(os.path.join(tree, rel)), exist_ok=True)
        shutil.copy(os.path.join(ROOT, name), os.path.join(tree, rel))

    disk = os.path.join(tree, "src", "disk")
    for path in glob.glob(disk + "/**/*", recursive=True):
        rel = os.path.relpath(path, disk)
        if os.path.isfile(path) and rel != "README.txt":
            with open(path, "wb") as f:
                f.write(git(ROOT, "show", f"{tag}:{rel if rel.startswith('basic/') else 'disk/' + rel}"))
    pasmo = os.environ.get("PASMO", "pasmo")
    subprocess.run(["make", "-C", tree, f"PASMO={pasmo}"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    bin_dir, bad, n = os.path.join(tree, "derived", "bin"), [], 0
    rom = sha1(os.path.join(bin_dir, "cbios_disk.rom"))
    if rom != sha1(os.path.join(ROOT, "build", "disk.rom")):
        bad.append("cbios_disk.rom is not build/disk.rom")
    for path in sorted(glob.glob(bin_dir + "/*.rom")):
        name = os.path.basename(path)
        if name in ("cbios_disk.rom", "cbios_music_cart.rom") or name.startswith(("cbios_main_msxtr", "cbios_sub_msxtr")):
            continue                            # compared above, or as a part of a larger ROM
        n += 1
        if sha1(path) != sha1(our_rom(name)):
            bad.append(f"{name} differs from ours")
    readme = os.path.join(disk, "README.txt")
    text = open(readme).read()
    text = re.sub(r"cbios-disk-rom-\d+ \(\w+\)", f"{tag} ({git(ROOT, 'rev-parse', '--short=9', tag + '^{commit}').decode().strip()})", text)
    text = re.sub(r"\b[0-9a-f]{40}\b", rom, text)
    with open(readme, "w") as f:
        f.write(text)
    git(tree, "add", "-A")                                                     # derived/ is ignored
    with open(os.path.join(out, "cbios.patch"), "wb") as f:
        f.write(git(tree, "diff", "--cached", "--binary", "HEAD"))
    print(git(tree, "diff", "--cached", "--stat", "HEAD").decode() + f"disk ROM {rom} ({tag})\n{n} ROMs compared with ours")
    print("\n".join("🔴 " + b for b in bad) or "all the same")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
