- [x] **D-PHYDIOGEOM — A $FF disk has 80 tracks in zerobas's DSKIO; the reference's has 40**
      🎚️ TIER 6 — every error (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/bios/PHYDIO.md R-PD-PAST (evidence/XDSK4_run1.out D49): PHYDIO with media $FF,
      sector 700 (track 43 of a 2-side x 8-sector disk): the VG-8020 + NMS 1200 refuses it as past (A 2), zerobas's
      DSKIO reads it. Both place sectors by the media byte's geometry and wrap the same 8-bit side-and-track count; only the track
      count differs ($FF: 40 tracks on the reference, the standard 2DD-40 format). The fix is DSKIO's (disk/), with
      D-PHYDIOMEDIA's; disk.rom's room: read `make basic-reloc` first.
      ✅ **CLOSED 2026-12-21: keep ours** — the CF-3300 also gives a $FF disk 80 tracks: it reads $FF sector 700
      (case 49) and refuses 1439 (case 22), as zerobas does (evidence/XDSK4_cf3300.out@a5bdd1314, XDSK2_cf3300.out). The disk
      build follows the CF-3300 (not a style split); the NMS 1200's 40 tracks stay on PHYDIO.md's row D.
