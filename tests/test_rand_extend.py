# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: D-RECSLOW (2026-11-05) -- a random PUT that extends the chain holds
the FAT sector across every mark and link, and writes it once.
🔨 D-COPYSLOW step 3 S3 (2026-12-01): it writes NO FAT sector at all now -- every mark
and link dirties the RAM image (IMG_ST bit 7), and the channel's CLOSE writes it back
(img_flush, called here after the PUTs: copy 1 written and read back, then copy 2),
the CF-3300's "none before CLOSE" (scratchpad/recslow_fdc.out).

fat_rand_put on the host Z80 with NOTHING trapped but the sector I/O (and the
directory stamp): a fresh 720 KB FAT, an empty LEN=1 file, one PUT at record N.
The chain is decoded from the IMAGE afterwards by this file's own FAT12 reader,
never the ROM's. Cases:

  far     record 32767: a 32-cluster chain, both FAT copies equal, the record in
          the right data sector, and few sector commands (it was ~6 per cluster;
          the bound is what makes the test fail if the hold stops holding).
  cross   clusters 2..335 already used: the new chain crosses FAT sectors 1/2 and
          the entry that straddles them (341).
  full    12 clusters on the volume, 32 needed: Disk full (66) and NOTHING claimed -- the CF-3300's PUT checks
          first (D-FULLWRITE (3), scratchpad/AE_putfull.out); until 2026-12-02 the chain took all 12 and kept them
          pending, everything claimed on both copies.

The first build of this slice linked to a garbage cluster and wrote the "FAT
sector" over data sectors; an emulator command count only looked odd. This rig
saw a 1-cluster chain at once (scratchpad/recslow_host.py, its origin).
Clean-room: our own routines (disk/kernel.asm, disk/fat.asm, basic/fat-prim-body.inc),
public FAT12 layout.
"""
import os
import subprocess
import sys

from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import Machine, carry  # noqa: E402

ROM, SYM = tp("rand_extend_disk.rom"), tp("rand_extend_disk.sym")
ROW, BLK, CHAN = 0xD000, 0xC000, 1   # ROW is re-derived per rig (the real row for CHAN)
FTAB = 0xBF00                         # the rig's FILTAB table


def build():
    subprocess.run(["pasmo", "-I", "disk", "--bin", "disk/disk.asm", ROM, SYM],
                   check=True, capture_output=True, cwd=ROOT)


def fresh_fat(preused):
    fat = bytearray(b"\xF9\xFF\xFF" + bytes(1533))
    for c in range(2, 2 + preused):
        o = c * 3 // 2
        v = fat[o] | fat[o + 1] << 8
        v = (v & 0x000F) | (0xFF7 << 4) if c & 1 else (v & 0xF000) | 0xFF7
        fat[o], fat[o + 1] = v & 0xFF, v >> 8
    disk = {}
    for i in range(3):
        disk[1 + i] = bytearray(fat[i * 512:(i + 1) * 512])
        disk[4 + i] = bytearray(fat[i * 512:(i + 1) * 512])
    return disk


def put(recno, preused=0, tot=2 + 713, more=()):
    disk, log = fresh_fat(preused), []
    m = Machine(ROM, SYM, rom_base=0x4000)
    s = m.sym

    def rd(mm):
        log.append(("R", mm.cpu.de))
        mm.poke(mm.cpu.hl, bytes(disk.get(mm.cpu.de, bytearray(512))))
        mm.cpu.f &= ~1

    def wr(mm):
        log.append(("W", mm.cpu.de))
        disk[mm.cpu.de] = bytearray(mm.peek(mm.cpu.hl, 512))
        mm.cpu.f &= ~1

    # D-PUTCACHE: trap BELOW read_sector / fatprim_write_sector, at the DSKIO both
    # end in (the direction is the carry), so read_sector's held-sector check runs.
    # D-COPYSLOW step 3 S1 (2026-12-01): a DSKIO call carries B sectors (img_load reads
    # the whole FAT in one); each is logged as one sector command.
    def dskio(mm):
        n, de, hl = mm.cpu.b, mm.cpu.de, mm.cpu.hl
        for k in range(n):
            mm.cpu.de, mm.cpu.hl = de + k, hl + 512 * k
            (wr if mm.cpu.f & 1 else rd)(mm)
    m.trap("dskio_calslt", dskio)
    m.trap("fat_dir_update", lambda mm: mm.cpu.__setattr__("f", mm.cpu.f & ~1))
    m.poke(s["FAT_SECPERCLUS"], 2)
    m.poke_w(s["FAT_FATSTART"], 1)
    m.poke(s["FAT_NUMFATS"], 2)
    m.poke_w(s["FAT_SECPERFAT"], 3)
    m.poke_w(s["FAT_FIRSTDATA"], 14)
    m.poke_w(s["FAT_TOTCLUS"], tot)
    m.poke(s["DISKOP_ERR"], 0)
    m.poke(s["DSK_CURDRV"], 0)  # drive A: the image is written back, not through (D-COPYSLOW step 3 S3)
    # D-COPYSLOW step 3 S1: the mount's FAT image (it was FAT_FATSEC := $FFFF, "no sector
    # in FAT_MBUF"); its 3 reads are the mount's, not the PUT's, so the log starts after.
    m.call("img_load")
    log.clear()
    # D-COPYSLOW step 1a: the disk ROM finds the block through MS-BASIC's FILE TABLE (FILTAB + 2*ch, BASIC fills it --
    # filtab_fill) and the row's channel from the row's ADDRESS, so the row sits where dout_row puts it and the
    # table names the block; the row's DOUT_BLK pointer is gone
    global ROW
    m.poke_w(s["CLAIM_D"], s["GETWRK_AREA"])        # the plain boot's claim cells (step 1b: dout_slot0)
    m.poke(s["DRVCNT"], 2)
    ROW = s["DISK_HIMEM"] + 62 + 37 * (CHAN - 1)    # the CF-3300's FCB slot for CHAN
    m.poke(ROW, bytes(37))
    m.poke_w(s["FILTAB"], FTAB)
    m.poke_w(FTAB + 2 * CHAN, BLK)
    m.poke(s["FCH_ACTIVE"], CHAN)
    m.poke_w(s["FCH_RECLENS"] + CHAN * 2, 1)
    m.poke(ROW + 33, (recno - 1).to_bytes(4, "little"))
    m.poke(BLK + 9, b"Z")
    m.poke(s["GP_FLAGS"], 1)
    cpu = m.call("fat_rand_put", ix=ROW, max_steps=50_000_000)
    cf = carry(cpu)             # (m.call hands back the LIVE cpu: read it before the flush)
    putlog = list(log)          # the PUT's own sector commands
    dirty = bool(m.mem[s["IMG_ST"]] & 0x80)
    m.call("rh_flush")          # D-PUTCACHE: the held record sector out, as CLOSE does
    # D-PUTWALK: further PUTs on the SAME channel -- each one's FAT-sector reads and
    # the data sector it lands in, then the record's byte read back off the disk
    later = []
    for rn, ch in more:
        n0 = len(log)
        m.poke(ROW + 33, (int(rn) - 1).to_bytes(4, "little"))
        m.poke(BLK + 9, ch.encode())
        cpu2 = m.call("fat_rand_put", ix=ROW, max_steps=50_000_000)
        cf2 = carry(cpu2)
        m.call("rh_flush")
        fatr = sum(1 for k, d in log[n0:] if k == "R" and 1 <= d <= 6)
        later.append(dict(rn=rn, cf=cf2, fatreads=fatr, phys=m.mem[s["GP_PHYS"]] | m.mem[s["GP_PHYS"] + 1] << 8))
    # 🔨 D-COPYSLOW step 3 S3 (2026-12-01): the channel's CLOSE writes the FAT back -- the entry
    # (fat_dir_update, trapped here), then img_flush: every copy written, then read back.
    n0 = len(log)
    cpu3 = m.call("img_flush")
    flushlog = log[n0:]
    clean = not carry(cpu3) and not m.mem[s["IMG_ST"]] & 0x80
    fat = disk[1] + disk[2] + disk[3]

    def ent(c):
        o = c * 3 // 2
        v = fat[o] | fat[o + 1] << 8
        return v >> 4 if c & 1 else v & 0xFFF

    first = m.mem[ROW + s["DOUT_FIRST"]] | m.mem[ROW + s["DOUT_FIRST"] + 1] << 8
    chain, c = [], first
    while 2 <= c < 0xFF8 and len(chain) < 800:
        chain.append(c)
        c = ent(c)
    return dict(cf=cf, err=m.mem[s["DISKOP_ERR"]], dirty=dirty, clean=clean,
                putlog=putlog, flushlog=flushlog,
                chain=chain, end=c, copies=all(disk[i] == disk[i + 3] for i in (1, 2, 3)),
                log=log, disk=disk, later=later)


# the CF-3300's write-back (M1 / M2): copy 1 written whole and read back, then copy 2
FLUSH = [("W", 1), ("W", 2), ("W", 3), ("R", 1), ("R", 2), ("R", 3),
         ("W", 4), ("W", 5), ("W", 6), ("R", 4), ("R", 5), ("R", 6)]


def run():
    build()
    fails = 0

    def check(label, ok, detail):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {label}: {detail}")

    r = put(32767)
    want_sec = 14 + (r["chain"][-1] - 2) * 2 + 1 if r["chain"] else None
    check("far: record 32767 at LEN=1",
          not r["cf"] and len(r["chain"]) == 32 and r["end"] >= 0xFF8 and r["copies"]
          and r["dirty"] and r["clean"] and len(r["putlog"]) <= 2
          and not any(1 <= d <= 6 for _k, d in r["putlog"]) and r["flushlog"] == FLUSH
          and r["disk"].get(want_sec, b" ")[510] == ord("Z"),
          f"chain {len(r['chain'])} (want 32), copies equal {r['copies']}, the PUT's "
          f"{len(r['putlog'])} sector commands (<= 2, no FAT one: D-COPYSLOW step 3 S3, the CF's "
          f"'none before CLOSE'), dirty {r['dirty']}, the CLOSE's write-back {r['flushlog']} "
          f"(want copy 1 then copy 2, each read back), clean after {r['clean']}")
    # 🎯 D-PUTWALK (2026-11-08): the walk starts where the last one ended. Record 4000
    # at LEN=1 makes a 4-cluster chain (indexes 0..3) and leaves the cache at index 3;
    # record 3001 (index 2) lies BEFORE it and walks from the first cluster; 3002 is
    # in the SAME cluster and must read NO FAT sector; 3600 (index 3) is one step on,
    # inside the chain: at most one FAT read; record 5 walks from the first again.
    # (A first cut put 3600 past the end of a 3000-byte file: that PUT EXTENDS the
    # chain, and its FAT reads / writes are the allocation's, not the walk's.)
    # Each lands where the chain says, and its byte is on the disk.
    r = put(4000, more=(("3001", "A"), ("3002", "D"), ("3600", "B"), ("5", "C")))
    lat = {x["rn"]: x for x in r["later"]}
    ch = r["chain"]

    def phys(recno):
        sec = (recno - 1) // 512
        return 14 + (ch[sec // 2] - 2) * 2 + sec % 2

    ok = (not r["cf"] and all(not x["cf"] for x in r["later"]) and len(ch) == 4
          and lat["3002"]["fatreads"] == 0 and lat["3600"]["fatreads"] <= 1
          and all(lat[k]["phys"] == phys(int(k)) for k in lat)
          and all(r["disk"].get(phys(int(k)), b" ")[(int(k) - 1) % 512] == ord(v)
                  for k, v in (("3001", "A"), ("3002", "D"), ("3600", "B"), ("5", "C"))))
    check("walk cache: a PUT in the same cluster reads no FAT sector", ok,
          f"chain {len(ch)}; " + ", ".join(
              f"rec {x['rn']}: {x['fatreads']} FAT reads, phys {x['phys']} (want {phys(int(x['rn']))})"
              for x in r["later"]))
    r = put(16000, preused=334)
    check("cross: the chain crosses FAT sectors 1/2 (entry 341 straddles)",
          not r["cf"] and len(r["chain"]) == 16 and r["chain"][0] == 336
          and r["chain"][-1] == 351 and r["copies"] and r["clean"],
          f"chain {r['chain'][:1]}..{r['chain'][-1:]} x{len(r['chain'])}, copies equal {r['copies']}")
    r = put(32767, tot=14)
    check("full: a PUT that cannot fit claims nothing (D-FULLWRITE (3))",
          r["cf"] and r["err"] == 66 and len(r["chain"]) == 0
          and r["copies"] and not r["dirty"] and r["clean"],
          f"CF {r['cf']}, DISKOP_ERR {r['err']} (want 66), chain {len(r['chain'])} (want 0: the CF-3300 claims "
          f"none), copies equal {r['copies']}, the image dirty after the failed PUT: {r['dirty']} (want False)")
    print()
    print("ALL PASS -- a random PUT's chain extension writes no FAT; the CLOSE writes it back once"
          if not fails else f"{fails} CASE(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
