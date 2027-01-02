- [x] **D-PHYDIOPAST — A READ PAST THE DISK'S LAST SECTOR RETURNS ERROR 8 ON ZEROBAS, 2 ON THE REFERENCE**
      🎚️ TIER 6 — every error (filed 2026-11-20).
      🤖 **AUTONOMOUS** — docs/bios/PHYDIO.md (XDSK1_run2.out, XDSK2_run1.out, row D: the VG-8020 + NMS 1200 against
      zerobas's disk build). zerobas's H.PHYD ($FFA7) goes to its own DSKIO ($4010, disk/init.asm installs the hook), so
      the fix is DSKIO's -- the next region of the disk BIOS. ⚠️ ROOM: disk.rom's interior holes read 0 B free on
      2026-11-20 (`make basic-reloc`, tools/check_disk_walls.py): a carve first. Priced when picked up.
      R-PD-PAST (cases D03, D10, D14, D15): the reference reads the sectors before 1440, then A 2 ("not ready"), F
      $41, B the sectors not read. zerobas the same sectors and B, but A 8, F $09. A WRITE past the end is 8 on both
      (R-PD-WPAST).
      ✅ **ALREADY FIXED -- CLOSED (2026-12-03):** D-DSKIOCYL (2026-11-26) made a read on a track past the drive's 80
        answer 2 at once; nobody re-ran this spec after it. The six PHYDIO spec rounds re-run on 2026-12-03
        (`evidence/XDSK1_run1203.out@a5bdd1314` .. `XDSK6_run1203.out`, docs/bios/PHYDIO.md re-rendered from them): cases D03, D10,
        D14, D15 read A 2, F $41, B 1 on zerobas, the reference's. R-PD-PAST still lists them as differing -- on C,
        DE and HL only, which is D-PHYDIOREGS; D04 (B 0) is D-PHYDIOB0.
