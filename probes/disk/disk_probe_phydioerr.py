#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DISKCONTRACT gaps 2 / 3 (2026-11-17): BIOS PHYDIO ($0144 -> H.PHYD -> the disk ROM's
DSKIO) on its ERROR paths and a WRITE, called directly -- the National_CF-3300 (stock)
against zerobas's shipped disk machine. The register path a C-BIOS program without BASIC
uses; only a good read of sector 0 was compared (disk_probe_phydio.py).

Each row: our USR stub sets A = drive 0, B = sectors, C = media $F9, DE = the sector,
HL = $D200, Cy = write / read, calls PHYDIO and stores AF / BC; BASIC prints Cy, A
(the error code), B (the sectors not transferred). Write rows also compare the written
sector in both images afterwards.

  read_ok      sector 0, the control
  write_ok     $AA x 512 to sector 13 of a writable image          (gap 3: a direct write)
  write_wp     the same write to a READ-ONLY image file -- openMSX mounts it write-protected
  read_nodisk  sector 0 with NO disk in the drive
  read_far     sector 2000 of a 1440-sector disk
  (gap 3, 2026-12-02) write_nodisk / write_far / write_multi (3 sectors) / write_media (C $F8 on a $F9 disk), and
  read_multi / read_media as their read-side controls

    python3 -u probes/disk/disk_probe_phydioerr.py [ROW ...]   (`make phydioerr-acceptance`)
Exit 0 all SAME; 1 a divergence; 2 the CF-3300 gave no reading.
"""
import os
import re
import shutil
import stat
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402

REF = "National_CF-3300"
OURS = os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK")
PHYDIO = 0x0144
FIXTURE = os.path.join(REPO, "disk", "test720.dsk")
# name -> (write?, sector, disk: "rw" / "ro" / None)
ROWS = {"read_ok": (False, 0, "rw"), "write_ok": (True, 13, "rw"), "write_wp": (True, 13, "ro"),
        "read_nodisk": (False, 0, None), "read_far": (False, 2000, "rw"),
        # the boundary (read_far split CF A=2 / ZB A=8): which rule does the CF-3300 use?
        "read_last": (False, 1439, "rw"), "read_1440": (False, 1440, "rw"),
        "read_1500": (False, 1500, "rw"), "read_ffff": (False, 0xFFFF, "rw"),
        # D-DISKCONTRACT gap 3 (2026-12-02): the WRITE side's error paths and multi-sector transfers -- a row may carry
        # (..., sectors, media byte); the default is 1 sector, media $F9
        "write_nodisk": (True, 13, None), "write_far": (True, 2000, "rw"),
        "write_multi": (True, 13, "rw", 3), "read_multi": (False, 13, "rw", 3),
        "write_media": (True, 13, "rw", 1, 0xF8), "read_media": (False, 0, "rw", 1, 0xF8),
        # gap 3's last (2026-12-02): 3 sectors from 16 -- 16, 17 on cylinder 0 (side 1), 18 on cylinder 1
        "write_cyl": (True, 16, "rw", 3), "read_cyl": (False, 16, "rw", 3),
        # D-DISKCONTRACT gap 8's empty-drive DSKFMT run (2026-12-02): DSKIO with media $EE (no media byte) -- with a disk
        "read_badmedia": (False, 0, "rw", 1, 0xEE)}


# KNOWN, PINNED divergences (filed TODO D-DSKIOCYL, TIER 6): a sector on a cylinder past the
# last (80+ on this 720 KB disk) -- the CF-3300 answers A = 2 (not ready), zerobas A = 8
# (record not found, the FDC's status mapped faithfully). $FFFF wraps back in range on both.
# Both sides' readings are PINNED: a change on either side fails the row.
# FIXED 2026-11-26 (disk/driver.asm dskio_head: a track >= 80 answers 2 at once) -- the pins dropped; a pin set
# here again is a new KNOWN difference (scratchpad/AE_dskiocyl1.out).
KNOWN_ITEM = {"write_far": "D-DSKIOCYLW", "read_badmedia": "D-DSKIOMEDIA"}
KNOWN = {
    # D-DSKIOCYLW (2026-12-02), PINNED: a WRITE past the last cylinder -- the CF-3300 answers A = 8 (record not found)
    # after a long wait (~40 s emulated: no reading within the 25 s window), zerobas A = 2 at once (dskio_head's
    # D-DSKIOCYL rule answers 2 for a track >= 80 in BOTH directions; the CF-3300's READ there is 2, its write 8).
    "write_far": ("[R F 1  A 8  B 1 ]", "[R F 1  A 2  B 1 ]"),
    # D-DSKIOMEDIA (2026-12-02), PINNED: DSKIO with media $EE -- the CF-3300 refuses it (A = 12, with a disk or without),
    # zerobas reads the sector.
    "read_badmedia": ("[R F 1  A 12  B 1 ]", "[R F 0  A 0  B 0 ]"),
}
# rows the CF-3300 takes longer than the default 25 s over (write_far: scratchpad/AE_g3_writefar_cf.out)
RUN_GAP = {"write_far": 60.0}


def stub(write, sector, count=1, media=0xF9):
    # or a | scf / ld bc,COUNT*256+MEDIA (B the sectors, C the media byte) / ld de,SECTOR / ld hl,$D200 / ld a,0 /
    # call PHYDIO / push af / ld ($D104),bc / pop hl / ld ($D106),hl / ret
    return [0x37 if write else 0xB7, 0x01, media, count, 0x11, sector & 255, sector >> 8,
            0x21, 0x00, 0xD2, 0x3E, 0x00, 0xCD, PHYDIO & 255, PHYDIO >> 8, 0xF5,
            0xED, 0x43, 0x04, 0xD1, 0xE1, 0x22, 0x06, 0xD1, 0xC9]


def prog(write, sector, count=1, media=0xF9):
    s = stub(write, sector, count, media)
    fill = "&HAA" if write else "0"
    return ["NEW", f"10 CLEAR 200,&HCFFF:FOR I=0 TO {512 * count - 1}:POKE &HD200+I,{fill}:NEXT",
            f"20 FOR I=0 TO {len(s) - 1}:READ X:POKE &HD000+I,X:NEXT",
            "30 DEFUSR=&HD000:Q=USR(0)",
            '50 PRINT "[R F";PEEK(&HD106) AND 1;" A";PEEK(&HD107);" B";PEEK(&HD105);"]"',
            "60 DATA " + ",".join(str(b) for b in s), "RUN"]


def image(tag, kind):
    if kind is None:
        return None
    path = probe_tmp.tmp(f"phydioerr_{tag}.dsk")
    if os.path.exists(path):
        os.chmod(path, stat.S_IWUSR | stat.S_IRUSR)
    shutil.copy(FIXTURE, path)
    if kind == "ro":
        os.chmod(path, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
    return path


def read(machine, tag, write, sector, kind, count=1, media=0xF9, run_gap=25.0):
    dsk = image(tag, kind)
    scr = omsx_repl.run_cases(machine, [("direct", prog(write, sector, count, media))], batch=False,
                              diska=dsk, reset=("", "SCREEN 0:WIDTH 40"), step=3.0,
                              run_gap=run_gap)[0] or ""
    rows = [scr[i:i + 40].strip() for i in range(0, len(scr), 40)]
    reg = next((r for r in rows if r.startswith("[R")), None)
    err = next((r for r in rows if "rror" in r or "ffline" in r or "rotect" in r), None)
    got = reg or (f"<{err}>" if err else None)
    sec = None
    if dsk and write:
        with open(dsk, "rb") as f:
            f.seek(sector * 512)
            sec = f.read(512 * count)
        if KEEP:                                    # D-DISKCONTRACT gap 3: the whole written image, for img_cmp
            os.makedirs(KEEP, exist_ok=True)
            shutil.copy(dsk, os.path.join(KEEP, tag + ".dsk"))
    return got, sec


KEEP = ""


def main():
    global KEEP
    args = sys.argv[1:]
    if args[:1] == ["--keep"]:                      # --keep DIR: each written image kept as DIR/<side>_<row>.dsk
        KEEP, args = args[1], args[2:]              # (run with ZEROBAS_REFCACHE=0, or the CF-3300's is replayed)
    only = args or list(ROWS)
    bad = blind = 0
    for name in only:
        write, sector, kind, *more = ROWS[name]
        count = more[0] if more else 1
        got = {side: read(m, f"{side}_{name}", write, sector, kind, *more, run_gap=RUN_GAP.get(name, 25.0))
               for side, m in (("CF", REF), ("ZB", OURS))}
        if got["CF"][0] is None:
            verdict, blind = "NO-READING", blind + 1
        else:
            same = got["CF"][0] == got["ZB"][0]
            img = ""
            if write:
                img_same = got["CF"][1] == got["ZB"][1]
                fill = got["CF"][1] is not None and got["CF"][1] == b"\xAA" * (512 * count)
                img = f" sector {sector}: {'SAME' if img_same else 'DIFFERS'}" \
                      f" (CF {'written' if fill else 'not written'})"
                same = same and img_same
            verdict = "SAME" if same else "DIVERGES"
            if name in KNOWN:
                same = (got["CF"][0], got["ZB"][0]) == KNOWN[name]
                verdict = f"KNOWN ({KNOWN_ITEM[name]}, pinned)" if same else "DIVERGES (the pin moved)"
            bad += not same
            print(f"ROW {name:11} CF={got['CF'][0]} ZB={got['ZB'][0]}{img} {verdict}", flush=True)
            continue
        print(f"ROW {name:11} CF={got['CF'][0]} ZB={got['ZB'][0]} {verdict}", flush=True)
    if blind:
        print("INSTRUMENT FAULT: the CF-3300 gave no reading")
        return 2
    print(f"{'PASS' if not bad else 'FAIL'}: PHYDIO's error paths and a write against the "
          f"CF-3300 ({len(only) - bad}/{len(only)})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
