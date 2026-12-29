# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test, no emulator: file name patterns, as FILES, KILL, NAME and COPY use them.

Two routines of the disk ROM:
  * nm_take (disk/fat.asm) takes the 11 places of a name from BASIC; a `*` fills the rest of its field with `?`.
  * name_cmp (basic/fat-prim-body.inc) compares such a pattern (DE) with a directory entry (HL); `?` is any
    character (Z = match).

What to expect is the documented meaning of `*` and `?` in an 8.3 name, never a ROM's output.
"""

import os
from _tmp import tp
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import Machine, zero  # noqa: E402

# Where the disk ROM is.
DISK_BASE = 0x4000

DISK_ROM = tp("zb_wildcard_disk.rom")
DISK_SYM = tp("zb_wildcard_disk.sym")


def build():
    subprocess.run(["pasmo", "-I", "disk", "--bin", "disk/disk.asm", DISK_ROM, DISK_SYM],
                   check=True, capture_output=True, cwd=ROOT)


def run():
    build()
    m = Machine(DISK_ROM, DISK_SYM, rom_base=DISK_BASE)
    s = m.sym
    fails = 0

    def report(label, got, want):
        nonlocal fails
        ok = got == want
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {label:34} -> {got!r}" + ("" if ok else f"   want {want!r}"))

    NAME = s["DISK_FCB_NAME"]

    def expand(field):
        """BASIC's 11 places, as its parse leaves them in FILNAM."""
        m.mem[s["FILNAM"]:s["FILNAM"] + 11] = field.encode("ascii")
        m.mem[NAME:NAME + 11] = b"#" * 11
        m.call("nm_take", a=1)
        return bytes(m.mem[NAME:NAME + 11]).decode("latin1")

    m.trap("fbf_bad", lambda mm: (m.mem.__setitem__(slice(NAME, NAME + 11), b"<reject>   "), mm.abort_call()))
    report("expand FILE.BAS", expand("FILE    BAS"), "FILE    BAS")
    report("expand *.BAS",    expand("*       BAS"), "????????BAS")
    report("expand *.*",      expand("*       *  "), "???????????")   # all files
    report("expand A*.*",     expand("A*      *  "), "A??????????")
    report("expand * (name wild, no extension)", expand("*          "), "????????   ")
    report("expand FOO.B*",   expand("FOO     B* "), "FOO     B??")
    report("expand DATA*.TX", expand("DATA*   TX "), "DATA????TX ")
    report("expand ??.BAS",   expand("??      BAS"), "??      BAS")   # literal '?' kept
    report("a character behind a blank", expand("A B     BAS"), "<reject>   ")

    # name_cmp wildcard matching: DE = pattern, HL = entry; Z = match.
    PAT = 0xC500
    ENT = 0xC520

    def match(pattern, entry):
        m.mem[PAT:PAT + 11] = pattern.encode("latin1")
        m.mem[ENT:ENT + 11] = entry.encode("latin1")
        cpu = m.call("name_cmp", de=PAT, hl=ENT)
        return zero(cpu)

    report("match ????????BAS vs FILE   BAS", match("????????BAS", "FILE    BAS"), True)
    report("match ????????BAS vs FILE   BIN", match("????????BAS", "FILE    BIN"), False)
    report("match A?????????? vs APPLE  TXT", match("A??????????", "APPLE   TXT"), True)
    report("match A?????????? vs BANANA TXT", match("A??????????", "BANANA  TXT"), False)
    report("match exact FILE   BAS (self)",   match("FILE    BAS", "FILE    BAS"), True)
    report("match ??????? ?BAS wild-last",    match("???????????", "ZZZZ    ZZZ"), True)
    report("match FOO     B?? vs FOO    BAK",  match("FOO     B??", "FOO     BAK"), True)
    report("match FOO     B?? vs FOO    TXT",  match("FOO     B??", "FOO     TXT"), False)

    print()
    print("ALL PASS — 8.3 '*'/'?' wildcard expansion + matching"
          if not fails else f"{fails} CASE(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
