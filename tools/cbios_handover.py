#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The next C-BIOS as one patch, with BASIC and both disk ROMs, all as they are at one tag of zerobas.

The patch is on the base in cbios/UPSTREAM: everything changed in cbios/ here, and the sources of BASIC and the disk ROMs.

    python3 tools/cbios_handover.py CBIOS_CHECKOUT TAG OUT_DIR

TAG is cbios-handover-N, or any commit for a rehearsal. BASIC (basic/*.asm, *.inc) goes to src/basic/, where src/main.asm finds it,
disk/ to src/disk/, and disk2/ (MSX-DOS 2) to src/disk2/, with the addresses that disk2/build.py works out. OUT_DIR gets cbios/, the
whole tree built and compared with our own ROMs, and cbios.patch, which `git apply` takes on the base commit. Our own ROMs are those
in build/, so the sources here have to be the tag's. The C-BIOS checkout is only read."""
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


DOS2_README = """zerobas's MSX-DOS 2 ROM (BSD-2-Clause, see each file's header), built as
cbios_dos2.rom for the cartridge, which does as kernel 2.20, and as
cbios_dos2_msxtr.rom for the turbo R, as its kernel 2.31: four banks of 16 KB.
These files are a verbatim copy of disk2/ at zerobas tag {tag} ({commit}).
Pasmo only.
places/ and places_msxtr/ are made by zerobas's disk2/build.py: the version,
the addresses of the two pieces that move to RAM at the start, and the list of
the words that hold one.
Changing a source here makes them wrong: change it in zerobas, and copy again.
"""


def write(path: str, data: bytes) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def disk_sources(tag: str, src: str, out: str, pasmo: str) -> tuple:
    """src/disk/ and src/disk2/ as they are at `tag`: the number of files in src/disk/, and what is wrong"""
    names = git(ROOT, "ls-tree", "-r", "--name-only", tag, "disk", "disk2").decode().splitlines()
    text = {n: git(ROOT, "show", f"{tag}:{n}") for n in names if re.fullmatch(r"disk2?/[^/]+\.(asm|inc)", n)}
    shared = {n for name, t in text.items() if name.startswith("disk/") for n in re.findall(rb'^[^;\n]*include\s+"(basic/[^"]+)"', t, re.M)}
    text.update({"disk/" + n.decode(): git(ROOT, "show", f"{tag}:{n.decode()}") for n in shared})
    old = {os.path.relpath(p, src) for p in glob.glob(src + "/disk/**/*", recursive=True) if os.path.isfile(p)}
    bad = [f"src/{n} is not in {tag}: take it out by hand" for n in sorted(old - set(text) - {"disk/README.txt"})]
    for n, t in text.items():
        write(os.path.join(src, n), t)
        if n.startswith("disk2/"):
            write(os.path.join(out, n), t)              # where build.py works
    write(os.path.join(out, "disk2", "build.py"), git(ROOT, "show", f"{tag}:disk2/build.py"))
    for kernel, tail in (("220", ""), ("231", "_msxtr")):
        subprocess.run([sys.executable, os.path.join(out, "disk2", "build.py"), "--kernel", kernel, os.path.join(out, f"dos2{tail}.rom")], check=True,
                       stdout=subprocess.DEVNULL, env=dict(os.environ, PASMO=pasmo))
        for n in ("shift.inc", "version.inc", "resident.inc", "resident.rel", "slots.inc", "slots.rel", "kernel.rel"):
            with open(os.path.join(out, "dos2" + tail, "shift0", n), "rb") as f:
                write(os.path.join(src, "disk2", "places" + tail, n), f.read())
    return sum(n.startswith("disk/") for n in text), bad


def main() -> int:
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    checkout, tag, out = sys.argv[1], sys.argv[2], os.path.abspath(sys.argv[3])
    if subprocess.run(["git", "-C", ROOT, "diff", "--quiet", tag, "--", "basic", "cbios", "disk/*.asm", "disk/*.inc", "disk2"]).returncode:
        sys.exit(f"cbios_handover: the sources here are not those of {tag}, so build/ has other ROMs")
    base = re.search(r"^base: (\w+)", git(ROOT, "show", f"{tag}:cbios/UPSTREAM").decode(), re.M)[1]
    tree = os.path.join(out, "cbios")
    if os.path.exists(tree):
        sys.exit(f"cbios_handover: {tree} is there already")
    os.makedirs(tree)
    tarfile.open(fileobj=io.BytesIO(git(checkout, "archive", base))).extractall(tree, filter="data")
    git(tree, "init", "-q")
    git(tree, "add", "-A", "-f")
    who = ("-c", "user.name=zerobas", "-c", "user.email=zerobas@localhost")
    git(tree, *who, "commit", "-q", "-m", f"C-BIOS {base}")

    here = os.path.join(out, "zerobas")
    tarfile.open(fileobj=io.BytesIO(git(ROOT, "archive", tag, "cbios", "basic"))).extractall(here, filter="data")
    names = git(ROOT, "ls-tree", "-r", "--name-only", tag, "cbios", "basic").decode().splitlines()
    ours = [(n, n[len("cbios/"):]) for n in names if n.startswith("cbios/") and n != "cbios/UPSTREAM"]
    basic = [(n, "src/" + n) for n in names if re.fullmatch(r"basic/.+\.(asm|inc)", n)]
    for name in git(tree, "ls-files").decode().splitlines():        # what we dropped
        if not name.startswith("src/disk/") and name not in dict((rel, 1) for _, rel in ours):
            os.remove(os.path.join(tree, name))
    for name, rel in ours + basic:
        os.makedirs(os.path.dirname(os.path.join(tree, rel)), exist_ok=True)
        shutil.copy(os.path.join(here, name), os.path.join(tree, rel))

    pasmo = os.environ.get("PASMO", "pasmo")
    commit = git(ROOT, "rev-parse", "--short=9", tag + "^{commit}").decode().strip()
    count, bad = disk_sources(tag, os.path.join(tree, "src"), out, pasmo)
    with open(os.path.join(tree, "src", "disk2", "README.txt"), "w") as f:
        f.write(DOS2_README.format(tag=tag, commit=commit))
    subprocess.run(["make", "-C", tree, f"PASMO={pasmo}"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    bin_dir, n = os.path.join(tree, "derived", "bin"), 0
    rom = sha1(os.path.join(bin_dir, "cbios_disk.rom"))
    for name, mine in (("cbios_disk.rom", "disk.rom"), ("cbios_dos2.rom", "dos2.rom"), ("cbios_dos2_msxtr.rom", "dos2_msxtr.rom")):
        if sha1(os.path.join(bin_dir, name)) != sha1(os.path.join(ROOT, "build", mine)):
            bad.append(f"{name} is not build/{mine}")
    for path in sorted(glob.glob(bin_dir + "/*.rom")):
        name = os.path.basename(path)
        if name in ("cbios_disk.rom", "cbios_dos2.rom", "cbios_dos2_msxtr.rom", "cbios_music_cart.rom") or name.startswith(("cbios_main_msxtr", "cbios_sub_msxtr")):
            continue                            # compared above, or as a part of a larger ROM
        n += 1
        if sha1(path) != sha1(our_rom(name)):
            bad.append(f"{name} differs from ours")
    readme = os.path.join(tree, "src", "disk", "README.txt")
    text = open(readme).read()
    text = re.sub(r"cbios-(?:disk-rom|handover)-\d+ \(\w+\)", f"{tag} ({commit})", text)
    text = re.sub(r"These \d+ files", f"These {count} files", text)
    text = re.sub(r"\b[0-9a-f]{40}\b", rom, text)
    with open(readme, "w") as f:
        f.write(text)
    git(tree, "add", "-A")                                                     # derived/ is ignored
    with open(os.path.join(out, "cbios.patch"), "wb") as f:
        f.write(git(tree, "diff", "--cached", "--binary", "HEAD"))
    print(git(tree, "diff", "--cached", "--stat", "HEAD").decode() + f"zerobas {tag} ({commit}), disk ROM {rom}\n{n} ROMs compared with ours")
    print("\n".join("🔴 " + b for b in bad) or "all the same")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
