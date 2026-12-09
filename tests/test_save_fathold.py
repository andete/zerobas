# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: a tokenised SAVE writes the FAT once, whole, AFTER the directory entry
(the CF-3300's order), whatever the chain's length, and decodes back exactly.

ms_bins (H.BINS, after msn_open in mode $80: create, one dout_put per program byte,
close) on the host Z80 against a freshly generated empty 720 KB volume (tools/make_test_dsk.py
--empty, the Makefile's disk/empty720.dsk recipe), with NOTHING trapped but the sector I/O
and the hook exits. Every FAT patch dirties the RAM image and fat_dir_update's img_flush
writes the whole FAT once at the end. The image is then decoded by this file's own FAT12
and directory reader, never the ROM's:

  plain   a 14 KB program on an empty disk: the entry, its size, the chain, every
          byte, both FAT copies equal, each FAT sector written once, entry first.
  cross   clusters 2..335 already used: the chain crosses FAT sectors 1 / 2 (341
          straddles).
  full    a volume with too few free clusters: error 66 raised, both copies equal.

Clean-room: our own routines and a public FAT12 / 8.3 layout.
"""
import os
import subprocess
import sys

from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import test_hk_dpbload as D  # noqa: E402  (the FAT12 model, the hook exits and the disk build)

# The empty volume is generated here, as the Makefile's $(DISK_EMPTY_DSK) rule makes it:
# disk/empty720.dsk is a build product, absent on a fresh checkout.
_EMPTY = tp("save_fathold_empty720.dsk")
subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_test_dsk.py"),
                "--empty", _EMPTY], check=True, capture_output=True)
IMG = open(_EMPTY, "rb").read()
SPC, FAT0, FATSECS, NFATS, ROOT0, ROOTSECS, DATA0 = 2, 1, 3, 2, 7, 7, 14
TXT = 0x8001


def fat_get(fat, c):
    o = c * 3 // 2
    v = fat[o] | fat[o + 1] << 8
    return v >> 4 if c & 1 else v & 0xFFF


def fat_set(fat, c, val):
    o = c * 3 // 2
    v = fat[o] | fat[o + 1] << 8
    v = (v & 0x000F) | (val << 4) if c & 1 else (v & 0xF000) | val
    fat[o], fat[o + 1] = v & 0xFF, v >> 8


def save(n, preused=0, freeleft=None):
    disk = bytearray(IMG)
    fat = bytearray(disk[FAT0 * 512:(FAT0 + FATSECS) * 512])
    for c in range(2, 2 + preused):
        fat_set(fat, c, 0xFF7)
    if freeleft is not None:
        for c in range(2 + freeleft, 714):
            fat_set(fat, c, 0xFF7)
    for k in range(NFATS):
        disk[(FAT0 + k * FATSECS) * 512:(FAT0 + (k + 1) * FATSECS) * 512] = fat
    log = []
    m = D.machine(D.Disk(writable=True))
    s = m.sym

    def rd(mm):
        log.append(("R", mm.cpu.de))
        mm.poke(mm.cpu.hl, bytes(disk[mm.cpu.de * 512:(mm.cpu.de + 1) * 512]))
        mm.cpu.f &= ~1

    def wr(mm):
        log.append(("W", mm.cpu.de))
        disk[mm.cpu.de * 512:(mm.cpu.de + 1) * 512] = mm.peek(mm.cpu.hl, 512)
        mm.cpu.f &= ~1

    m.trap("read_sector", rd)
    m.trap("fatprim_write_sector", wr)
    m.poke_w(s["DATE_DAYS"], 1461)
    m.poke(s["DSK_CURDRV"], 0)                  # drive A: the FAT written back once
    prog = bytes((i * 7 + 3) & 0xFF for i in range(n))
    m.poke(TXT, prog)
    m.poke_w(s["TXTTAB"], TXT)
    m.poke_w(s["VARTAB"], TXT + n)              # the image is TXTTAB up to VARTAB
    out = D.open_block(m, "BIG.BAS", 0x80)
    if not out:
        out = D.hook_frame(m, "ms_bins", max_steps=200_000_000)
    copies = all(disk[(FAT0 + k * FATSECS) * 512:(FAT0 + (k + 1) * FATSECS) * 512]
                 == disk[FAT0 * 512:(FAT0 + FATSECS) * 512] for k in range(NFATS))
    fat = disk[FAT0 * 512:(FAT0 + FATSECS) * 512]
    entry = None
    for sec in range(ROOT0, ROOT0 + ROOTSECS):
        for off in range(0, 512, 32):
            e = disk[sec * 512 + off:sec * 512 + off + 32]
            if e[:11] == b"BIG     BAS":
                entry = e
    got = b""
    chain = []
    if entry is not None:
        c = entry[26] | entry[27] << 8
        size = int.from_bytes(entry[28:32], "little")
        while 2 <= c < 0xFF8 and len(chain) < 800:
            chain.append(c)
            first = DATA0 + (c - 2) * SPC
            got += bytes(disk[first * 512:(first + SPC) * 512])
            c = fat_get(fat, c)
        got = got[:size]
    return dict(out=out, copies=copies, entry=entry, chain=chain,
                ok=got == b"\xFF" + prog, log=log, fat=fat,
                clean=not m.mem[s["IMG_ST"]] & 0x80)


def run():
    D.build()
    fails = 0

    def check(label, ok, detail):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {label}: {detail}")

    r = save(14000)
    fatw = [sec for k, sec in r["log"] if k == "W" and FAT0 <= sec < FAT0 + NFATS * FATSECS]
    # the FAT is written ONCE, whole, at the end -- after the entry (the CF-3300's order: data,
    # directory, FAT copy 1 + read back, copy 2 + read back)
    tail = r["log"][-13:]
    want_tail = [("W", ROOT0)] + [("W", 1), ("W", 2), ("W", 3), ("R", 1), ("R", 2), ("R", 3),
                                  ("W", 4), ("W", 5), ("W", 6), ("R", 4), ("R", 5), ("R", 6)]
    check("plain: a 14 KB SAVE", r["out"] == {} and r["ok"] and r["copies"]
          and len(r["chain"]) == 14 and fatw == [1, 2, 3, 4, 5, 6] and tail == want_tail and r["clean"],
          f"exit {r['out']}, content {r['ok']}, chain {len(r['chain'])} (want 14), "
          f"copies equal {r['copies']}, FAT writes {fatw} (want each copy once, whole), "
          f"the end {tail} (want the entry, then copy 1 + read back, copy 2 + read back), "
          f"clean after {r['clean']}, {len(r['log'])} sector commands")
    r = save(14000, preused=334)
    check("cross: the chain crosses FAT sectors 1 / 2", r["out"] == {} and r["ok"]
          and r["copies"] and r["chain"][:1] == [336] and len(r["chain"]) == 14,
          f"exit {r['out']}, content {r['ok']}, chain {r['chain'][:1]}..{r['chain'][-1:]}, "
          f"copies equal {r['copies']}")
    r = save(14000, freeleft=3)
    check("full: too few free clusters", r["out"] == {"end": "err", "a": 66} and r["copies"],
          f"exit {r['out']} (want error 66), copies equal {r['copies']}")
    print()
    print("ALL PASS -- a SAVE writes the FAT once, after the entry"
          if not fails else f"{fails} CASE(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
