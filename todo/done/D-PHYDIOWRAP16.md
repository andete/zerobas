- [x] **D-PHYDIOWRAP16 — PHYDIO PAST SECTOR $FFFF GOES ON AT SECTOR 0; THE REFERENCE REFUSES THE CALL UP FRONT**
      🎚️ TIER 6 — every error (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/bios/PHYDIO.md R-PD-PAST (evidence/XDSK6_run1.out D73): a 2-sector read from $FFFF.
      The VG-8020 + NMS 1200 refuses it before any sector (A 2, F $41, B 2, the buffer untouched) -- the last sector
      DE + B - 1 must fit 16 bits; a 1-sector read of $FFFF works. zerobas's DSKIO reads $FFFF and then sector 0 (the
      boot sector). The fix is DSKIO's (disk/), with D-PHYDIOMEDIA's and D-PHYDIOGEOM's.
      🔨 **FIXED -- CLOSED (2026-12-03):** dskio_ext (the $4010 entry) ends in dxe_wrap: a transfer whose last sector
        DE + B - 1 (B 0: 256) does not fit 16 bits answers A 2, Cy, B as asked, before any sector. XDSK6 re-run
        ([`XDSK6_wrap.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XDSK6_wrap.out), docs/bios/PHYDIO.md re-rendered from it): D73 (2 from $FFFF) A 2, B 2, the buffer untouched on
        both; D69-D72 unchanged (predicted: hit). 20 B in front of $5C11 (evidence/wrap16_edit.py@75c35e018; carve_55ff.py@75c35e018's
        room). F is D-PHYDIOREGS's. The internal dskio (the FAT engine's) is not checked: it never asks past $FFFF.
