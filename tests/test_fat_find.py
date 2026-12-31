# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: disk-ROM directory search — name_cmp/toupper + fat_find, no emulator.

Two levels, both clean-room (our own routines fat.asm/runtime.asm, our own
synthetic directory, public FAT/MSX-DOS dir-entry layout — no stock disassembly):

  * cpy_up11: a name in capitals, the second half of a kanji kept;
  * name_cmp: compare two 11-byte 8.3 name fields byte for byte;
    Z set iff equal. Pure in-RAM logic — tested directly, no I/O.
  * fat_find: scan the root directory for a name. Reads each root sector via
    read_sector (MOCKED with a synthetic 1-sector root dir), 16 entries/sector,
    skipping $00 (end-of-dir), $E5 (deleted) and volume-label/subdir entries
    (attr & $18). On a hit HL is the entry, with the first cluster (+26) and the size (+28).

The synthetic root sector (entry 0..: COMMAND.COM, a deleted slot, a volume
label, README.TXT, then the $00 end-marker) exercises every skip path plus the
found and not-found (hit end-marker) outcomes, and a name typed in small letters.
"""

import os
from _tmp import tp
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import Machine, carry, zero  # noqa: E402

# Where the image under test loads (its ORG).
DISK_BASE = 0x4000

ROM = tp("zb_fatfind_ut.rom")
SYM = tp("zb_fatfind_ut.sym")

FIRSTROOT = 7        # first root-dir sector (720 KB BPB)
ROOTSECS = 1         # one sector = 16 entries, enough for this fixture
NAME_A = 0xC000      # scratch for name_cmp operands
NAME_B = 0xC010
SEARCH = 0xC020      # scratch for the fat_find search name


def n83(name):
    """11-byte 8.3 field from 'BASE.EXT' or an already-padded 11-char string."""
    if "." in name:
        base, ext = name.split(".")
    else:
        base, ext = name, ""
    return (base.ljust(8) + ext.ljust(3)).encode("latin1")[:11]


def dir_entry(name, attr, cluster, size, first_byte=None):
    e = bytearray(32)
    e[0:11] = n83(name)
    if first_byte is not None:
        e[0] = first_byte          # $E5 deleted / $00 end-marker
    e[11] = attr
    struct.pack_into("<H", e, 26, cluster)
    struct.pack_into("<I", e, 28, size)
    return bytes(e)


def build_root_sector():
    ents = [
        dir_entry("COMMAND.COM", 0x20, 2, 16000),
        dir_entry("OLD.BAK", 0x20, 9, 500, first_byte=0xE5),   # deleted -> skip
        dir_entry("MYVOL", 0x08, 0, 0),                        # volume label -> skip
        dir_entry("README.TXT", 0x20, 5, 1234),                # <- target
    ]
    sec = b"".join(ents)
    sec += b"\x00" * (512 - len(sec))          # entry 4 first byte $00 = end-of-dir
    return sec


def build():
    src = os.path.join(ROOT, "disk", "disk.asm")
    subprocess.run(["pasmo", "-I", os.path.join(ROOT, "disk"), "--bin", src, ROM, SYM],
                   check=True, capture_output=True)


def run():
    build()
    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    # --- name_cmp (pure) --------------------------------------------
    cases = [
        ("README  TXT", "README  TXT", True,  "exact match"),
        ("readme  txt", "README  TXT", False, "an entry in small letters"),
        ("READ12  TXT", "READ12  TXT", True,  "digits/spaces unchanged"),
        ("README  TXT", "READMEXTXT ", False, "mismatch"),
    ]
    for a, b, want_eq, label in cases:
        m.poke(NAME_A, n83(a))
        m.poke(NAME_B, n83(b))
        cpu = m.call("name_cmp", hl=NAME_A, de=NAME_B)
        check(zero(cpu) == want_eq, f"name_cmp {label}: Z={zero(cpu)} (want {want_eq})")

    # --- cpy_up11: KANJ_TAB's two ranges of first halves ----------------------
    for table, name, want in [
        (b"\0\0\0\0", b"\x82ab     txt", b"\x82AB     TXT"),
        (b"\x80\xa0\xe0\xfd", b"\x82ab     txt", b"\x82aB     TXT"),
        (b"\x80\xa0\xe0\xfd", b"a\xfca\xfdb   \x9fzz", b"A\xfca\xfdB   \x9fzZ"),
        (b"\x80\xa0\xe0\xfd", b"\x82\x82aa    t\xe0a", b"\x82\x82AA    T\xe0a"),
        (b"\x80\xa0\xe0\xfd", b"aaaaaaa\x82txt", None),
        (b"\x80\xa0\xe0\xfd", b"a       tx\x82", None),
    ]:
        m.poke(m.sym["KANJ_TAB"], table)
        m.poke(NAME_A, name)
        cpu = m.call("cpy_up11", hl=NAME_A, de=NAME_B)
        got = None if carry(cpu) else bytes(m.peek(NAME_B, 11))
        check(got == want, f"cpy_up11 {name!r}, table {table.hex()}: {got!r} (want {want!r})")
    m.poke(m.sym["KANJ_TAB"], b"\0\0\0\0")

    # --- fat_find (dir scan, mocked I/O) --------------------------------------
    sector = build_root_sector()

    def mock_read_sector(mm):
        mm.poke(mm.cpu.hl, sector)             # HL = SECTOR_BUF destination
        mm.cpu.f &= ~0x01

    m.trap("read_sector", mock_read_sector)

    def find(name):
        m.set_layout(FIRDIR=FIRSTROOT, FIRREC=FIRSTROOT + ROOTSECS)
        m.poke(SEARCH, n83(name))
        return m.call("fat_find", hl=SEARCH)

    # found: README.TXT -> Cy=0, first cluster 5, size 1234
    cpu = find("README.TXT")
    found = not carry(cpu)
    check(found, "fat_find README.TXT -> Cy=0 (found)")
    if found:
        fc, sz = struct.unpack("<HI", bytes(m.peek(cpu.hl + 26, 6)))   # HL = the directory entry
        check(fc == 5, f"  the entry's first cluster = {fc} (want 5)")
        check(sz == 1234, f"  the entry's size = {sz} (want 1234)")

    # the same file, its name typed in small letters
    check(not carry(find("readme.txt")), "fat_find readme.txt (lowercase) -> found")

    # not found: skips deleted/volume, hits the $00 end-marker -> Cy=1
    check(carry(find("NOSUCH.TXT")), "fat_find NOSUCH.TXT -> Cy=1 (not found)")
    # the deleted and volume-label entries must NOT be matchable
    check(carry(find("OLD.BAK")), "fat_find OLD.BAK (deleted) -> Cy=1 (skipped)")
    check(carry(find("MYVOL")), "fat_find MYVOL (volume label) -> Cy=1 (skipped)")

    print()
    print("ALL PASS — name_cmp + fat_find directory search"
          if not fails else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
