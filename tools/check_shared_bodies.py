#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
r"""shared-body-check: every `.inc` under basic/, overflow/ and disk/ must be assembled.

A shared body that nothing includes is worse than dead code: it reads as a
live routine while free to drift from the real one. `deadcode-check` cannot
see this class, since it reasons about labels in an assembled image and an
unassembled file contributes none.

The match is by basename, because sources include each other across
directories with relative paths (`include "../basic/title-body.inc"` from
`overflow/title.asm`). Comparing against repo-relative paths reports every
cross-directory include as dead.

The tool refuses on a degenerate scan: if the include regex matches almost
nothing (syntax change, moved tree, bad glob) every `.inc` would look dead.
That is an instrument failure, exit 2, never a finding.

A second rule: a shared body may not spell a per-ROM buffer name in code
(see PERROM below).
"""
from __future__ import annotations

import os
import re
import sys
# Imported at module level: probe_tmp sets `tempfile.tempdir` as an import side
# effect (the selftest's planted dir lands under /tmp/zerobas), and
# `tools/check_temp_root.py` scans statically, so a function-local import would
# read as reaching no chokepoint.
sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))), "probes", "lib"))
import probe_tmp                  # noqa: E402,F401 -- sets tempfile.tempdir

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# `disk` must be listed: a shared body included only by disk.rom would
# otherwise read as included by nothing.
DIRS = ("basic", "overflow", "disk")
INCLUDE = re.compile(r'^\s*include\s+"([^"]+)"', re.I | re.M)
ALLOW = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "shared-body-allow.txt")
# A scan finding fewer includes than this is not a tree this tool understands.
# The real count is ~100; the floor only has to sit well above "the regex broke".
MIN_INCLUDES = 20


def sources():
    for d in DIRS:
        p = os.path.join(ROOT, d)
        for name in sorted(os.listdir(p)):
            if name.endswith((".asm", ".inc")):
                yield os.path.join(d, name)


def included_basenames(files):
    out = set()
    for rel in files:
        text = open(os.path.join(ROOT, rel), errors="replace").read()
        for m in INCLUDE.finditer(text):
            out.add(os.path.basename(m.group(1)))
    return out


def allowlist():
    """basename -> reason. A dead body may be kept, but only with a reason."""
    out = {}
    if not os.path.exists(ALLOW):
        return out
    for line in open(ALLOW, errors="replace"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, _, why = line.partition(" ")
        out[name] = why.strip()
    return out



# --- second rule: a shared body may not spell a per-ROM buffer name ----------
# In main and sub FSECTOR_BUF/FWBUF alias the neutral FAT_DBUF/FAT_MBUF, so a
# body using the per-ROM name assembles clean there. In `disk.rom`
# `FSECTOR_BUF` resolves through the generated ABI to main's cell; the two are
# one address today (disk/disk.asm asserts it), but a body spelling main's name
# would read or write the wrong buffer the moment they differ. Converting
# the name is a no-op where the names alias (both ROMs came out byte-identical).
# Comments are exempt: `fatio-body.inc` and another body state the rule in
# prose and must name the wrong name to do it.
PERROM = re.compile(r"\b(FSECTOR_BUF|FWBUF)\b")
NEUTRAL = {"FSECTOR_BUF": "FAT_DBUF", "FWBUF": "FAT_MBUF"}


# A declaration is not a reference. `basic/sysvars.inc` binds these names
# (`FWBUF equ $E7C0`, `FAT_MBUF equ FWBUF`) and the generated ABI imports main's
# into disk.rom; both must keep spelling them. The rule covers bodies that read
# or write through the name.
EQU_DEF = re.compile(r"^\s*\w+\s+equ\b", re.IGNORECASE)
PERROM_EXEMPT_FILES = ("basic/sysvars.inc", "disk/equates.inc",
                       "disk/basic-resident-abi.inc", "overflow/equates.inc")


def perrom_hits(rel):
    """[(line, text, name)] for code references only.

    Comments, `equ` definitions and the files that bind or import these names
    are exempt.
    """
    out = []
    if rel.replace(os.sep, "/") in PERROM_EXEMPT_FILES:
        return out
    try:
        lines = open(os.path.join(ROOT, rel), errors="replace").readlines()
    except OSError:
        return out
    for i, ln in enumerate(lines, 1):
        code = ln.split(";", 1)[0]
        if EQU_DEF.match(code):
            continue
        m = PERROM.search(code)
        if m:
            out.append((i, code.strip(), m.group(1)))
    return out


def check(verbose=True):
    files = list(sources())
    inc = included_basenames(files)
    if len(inc) < MIN_INCLUDES:
        print(f"🔴 INSTRUMENT FAILURE: only {len(inc)} include(s) found across "
              f"{len(files)} source file(s) (floor {MIN_INCLUDES}). Every .inc "
              f"would read as dead. Refused, not reported.")
        return 2
    allow = allowlist()
    dead, kept = [], []
    for rel in files:
        if not rel.endswith(".inc"):
            continue
        base = os.path.basename(rel)
        if base in inc:
            continue
        (kept if base in allow else dead).append(rel)
    if verbose:
        n_inc = sum(1 for r in files if r.endswith(".inc"))
        print(f"shared-body-check: {n_inc} .inc file(s), {len(inc)} include "
              f"target(s) across {len(files)} source file(s)")
        for rel in kept:
            print(f"  [allowed] {rel} — {allow[os.path.basename(rel)]}")
        for rel in dead:
            print(f"  🔴 {rel}: included by NOTHING. It is not assembled, so "
                  f"nothing in it is checked by any other gate — and if it "
                  f"duplicates a live routine it now reads as that routine "
                  f"while being free to drift from it. Delete it, include it, "
                  f"or allowlist it with a reason in "
                  f"{os.path.relpath(ALLOW, ROOT)}.")
        if not dead:
            print("  clean — every .inc is assembled (or allowlisted with a "
                  "reason)")

    # --- rule 2: no per-ROM buffer name in a shared body's code --------------
    named = []
    for rel in files:
        if not rel.endswith(".inc"):
            continue
        for line, text, which in perrom_hits(rel):
            named.append((rel, line, text, which))
    if verbose:
        if named:
            print(f"\n  🔴 {len(named)} per-ROM buffer name(s) in shared body "
                  f"CODE. In main and sub these ALIAS the neutral name, so the "
                  f"build is silent; in disk.rom they are DIFFERENT ADDRESSES "
                  f"and the body reads or writes the wrong buffer. Spell "
                  f"FAT_DBUF / FAT_MBUF:")
            for rel, line, text, which in named:
                print(f"     {rel}:{line}  {text[:60]}"
                      f"   -> {NEUTRAL[which]}")
        else:
            print("  clean — no shared body spells FSECTOR_BUF or FWBUF in "
                  "code (comments are exempt: two bodies state the rule)")
    return 1 if (dead or named) else 0


def selftest():
    ok = True

    def arm(name, cond):
        nonlocal ok
        print(f"{'PASS' if cond else 'FAIL'}  {name}")
        ok = ok and bool(cond)

    files = list(sources())
    inc = included_basenames(files)
    # Control: a file included only across the directory boundary by a relative
    # path, which is why the match is by basename.
    arm("S1 a cross-directory relative include is seen "
        "(title-body.inc, included as '../basic/title-body.inc')",
        "title-body.inc" in inc)
    arm(f"S2 the scan is not degenerate ({len(inc)} includes, "
        f"floor {MIN_INCLUDES})", len(inc) >= MIN_INCLUDES)
    # Negative control: without it the checker could match nothing and still
    # report clean.
    arm("S3 a name that is NOT included is not reported as included",
        "no-such-body.inc" not in inc)
    # the degenerate-input refusal, driven rather than asserted
    saved = globals()["INCLUDE"]
    try:
        globals()["INCLUDE"] = re.compile(r"^\s*zzz-no-match\s+\"([^\"]+)\"", re.M)
        arm("S4 a regex that matches nothing REFUSES (exit 2) rather than "
            "reporting every .inc dead", check(verbose=False) == 2)
    finally:
        globals()["INCLUDE"] = saved
    # --- rule 2's arms, each with a negative control ----------------------
    # The plant is a file, not a string, because perrom_hits reads the tree: an
    # arm that only exercised the regex would pass while the file walk was blind.
    import tempfile
    d = tempfile.mkdtemp(prefix="sharedbody-")
    plant = os.path.join(d, "planted-body.inc")
    with open(plant, "w") as f:
        f.write("; FSECTOR_BUF in a comment is EXEMPT -- two bodies state the "
                "rule\n")
        f.write("PLANTED_ALIAS   equ     FWBUF       ; an equ DEFINITION is "
                "exempt too\n")
        f.write("                ld      hl,FSECTOR_BUF\n")
        f.write("                ld      de,FWBUF+1  ; FSECTOR_BUF here is a "
                "comment\n")
    saved_root = globals()["ROOT"]
    try:
        globals()["ROOT"] = d
        hits = perrom_hits("planted-body.inc")
    finally:
        globals()["ROOT"] = saved_root
    arm("S5 a per-ROM name in CODE is reported (2 of them)", len(hits) == 2)
    arm("S6 NEGATIVE: the one in a COMMENT is not",
        all("comment" not in t for _l, t, _w in hits))
    arm("S7 NEGATIVE: an `equ` DEFINITION is not -- sysvars.inc binds these "
        "names and must go on spelling them", "equ" not in
        " ".join(t for _l, t, _w in hits).lower())
    arm("S8 each hit names the neutral spelling to use",
        {NEUTRAL[w] for _l, _t, w in hits} == {"FAT_DBUF", "FAT_MBUF"})
    arm("S9 NEGATIVE: a declaration FILE is exempt whole -- sysvars.inc has "
        "many and must report none", perrom_hits("basic/sysvars.inc") == [])
    arm("S10 the live tree is CLEAN of the class (31 references were "
        "converted on 2026-09-21; both ROMs came out byte-identical)",
        not [1 for rel in sources() if rel.endswith(".inc")
             for _h in perrom_hits(rel)])
    import shutil
    shutil.rmtree(d, ignore_errors=True)
    print("selftest:", "GREEN" if ok else "🔴 RED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv else check())
