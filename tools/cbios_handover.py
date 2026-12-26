#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The next C-BIOS as one patch: C-BIOS at the base of cbios/UPSTREAM, plus everything changed in cbios/ here, plus the disk ROM's sources.

    python3 tools/cbios_handover.py CBIOS_CHECKOUT DISK_TAG OUT_DIR

What only makes room for zerobas's BASIC (the MERGED_BASIC switch and its two main files) is left out. OUT_DIR gets cbios/, the whole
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
# conditions a C-BIOS without zerobas's BASIC decides one way: True = the branch stays, without its IF
DECIDED = {"IF DEFINED MERGED_BASIC": False, "IF NOT DEFINED MERGED_BASIC": True, "IF BANNER_IN_LOGO": False,
               "IF BANNER_IN_LOGO = 0": True}
# comments that speak of zerobas's BASIC only; one that is reworded there is reported below
COMMENTS = (r"; MERGED_BASIC is defined by.*?\n\n", r"; A merged BASIC brings its own body.*?so it is left out\.\n",
            r"; With a merged BASIC the boot scan.*?text is left out\.\n", r"; With a merged BASIC, the BASIC occupies.*?addresses below\.\n",
            r"; A ROM with a merged BASIC never prints[^\n]*\n", r"; MS-BASIC keeps its double-precision add.*?this is its entry\.\n\n?")
REWORDED = (("; C-BIOS's placeholder for a ROM BASIC; a merged BASIC takes its place.\n", "; C-BIOS's placeholder for a ROM BASIC.\n"),
            ("; The padding up to the font: zerobas's BASIC places code here (its basic/island-font.asm).\n", "; The padding up to the font.\n"),
            ("; are not decoded), so a ROM with a merged BASIC leaves them out for room.\n", "; are not decoded).\n"))
ONLY_BASIC = ("merged_basic.asm", "main_msx1_eu_basic.asm", "logo_msx1_basic.asm", "main_msx2_eu_basic.asm", "logo_msx2_basic.asm",
              "sub_msx2_basic.asm", "main_msx2+_jp_basic.asm", "logo_msx2+_basic.asm", "sub_msx2+_basic.asm", "main_msxtr_jp_basic.asm", "sub_msxtr_basic.asm",
              "basic_sub.asm", "basic_ramdisk.asm")


def without_basic(text: str) -> str:
    """the source as it assembles without MERGED_BASIC; other conditions stay"""
    out, stack, cut = [], [], False             # stack: None = another condition, else True / False = this branch is kept
    for ln in text.splitlines(True):
        code = ln.split(";")[0].strip()
        if re.match(r"IF\b", code):
            stack.append(DECIDED.get(re.sub(r"\s+", " ", code)))
            if stack[-1] is not None:
                cut = True
                continue
        elif re.match(r"ELSE\b", code) and stack[-1] is not None:
            stack[-1], cut = not stack[-1], True
            continue
        elif re.match(r"ENDIF\b", code) and stack.pop() is not None:
            cut = True
            continue
        if False in stack:
            continue
        if not (cut and not ln.strip() and out and not out[-1].strip()):     # no second blank line where something went
            out.append(ln)
        cut = cut and not ln.strip()
    text = "".join(out)
    for pattern in COMMENTS:
        text = re.sub(pattern, "", text, flags=re.S)
    for ours, theirs in REWORDED:
        text = text.replace(ours, theirs)
    text = re.sub(r"BANNER_IN_LOGO:.*\n\n?", "", text)
    if stack:
        sys.exit("cbios_handover: an IF without its ENDIF")
    return text


def sha1(path: str) -> str:
    return hashlib.sha1(open(path, "rb").read()).hexdigest()


def git(where: str, *a: str) -> bytes:
    return subprocess.run(["git", "-C", where, *a], check=True, stdout=subprocess.PIPE).stdout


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

    for name in git(ROOT, "ls-files", "cbios").decode().splitlines():
        rel = name[len("cbios/"):]
        if rel == "UPSTREAM" or os.path.basename(rel) in ONLY_BASIC:
            continue
        data = open(os.path.join(ROOT, name), "rb").read()
        if rel.endswith(".asm"):
            data = without_basic(data.decode("latin-1")).encode("latin-1")
        os.makedirs(os.path.dirname(os.path.join(tree, rel)), exist_ok=True)
        with open(os.path.join(tree, rel), "wb") as f:
            f.write(data)
        shutil.copymode(os.path.join(ROOT, name), os.path.join(tree, rel))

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
        ours = os.path.join(ROOT, "cbios/derived/bin", os.path.basename(path))
        if os.path.exists(ours):
            n += 1
            if sha1(path) != sha1(ours):
                bad.append(f"{os.path.basename(path)} differs from ours")
    readme = os.path.join(disk, "README.txt")
    text = open(readme).read()
    text = re.sub(r"cbios-disk-rom-\d+ \(\w+\)", f"{tag} ({git(ROOT, 'rev-parse', '--short=9', tag + '^{commit}').decode().strip()})", text)
    text = re.sub(r"\b[0-9a-f]{40}\b", rom, text)
    with open(readme, "w") as f:
        f.write(text)
    for word in ("MERGED_BASIC", "merged_basic", "BANNER_IN_LOGO", "merged BASIC", "merged into this ROM", "zerobas's BASIC"):
        hit = subprocess.run(["grep", "-rln", "--include=*.asm", word, os.path.join(tree, "src")], stdout=subprocess.PIPE, text=True).stdout.split()
        bad += [f"{word} is left in {os.path.relpath(h, tree)}" for h in hit]
    git(tree, "add", "-A")                                                     # derived/ is ignored
    with open(os.path.join(out, "cbios.patch"), "wb") as f:
        f.write(git(tree, "diff", "--cached", "--binary", "HEAD"))
    print(git(tree, "diff", "--cached", "--stat", "HEAD").decode() + f"disk ROM {rom} ({tag})\n{n} ROMs compared with ours")
    print("\n".join("🔴 " + b for b in bad) or "all the same")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
