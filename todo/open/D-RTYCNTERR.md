- [ ] **D-RTYCNTERR — Under MS-BASIC the disk ROM keeps its disk-error code in $FC9A (RTYCNT)**
      🎚️ TIER 2 — no misbehaviour measured, but the cell is the host's, not ours.
      🔭 **SCOUT-THEN-ASK** — moving DISKOP_ERR moves a zerobas BASIC cell (its main ROM reads it): RAM
        placement is Joost's call.
      (Filed 2026-12-20 from D-FCACKANAST's audit.)

      📏 **MEASURED (evidence/AE_sysvarwrites.out):** ours writes $FC9A at H.RUNC and in BASIC on the VG-8020 and
        the V-25; neither the HBD-F1 nor the CF-3300 (docs/ram-atlas.md) ever writes it. Only 00 was written in
        the run (no disk error happened); a failed read leaves its code there, and hkn_done raises it.
      ➡️ **TO DO:** measure who reads RTYCNT on the MS-BASIC hosts (VG-8020, V-25, CF-3300: a read watchpoint
        logging only page@slot, no code); then propose a disk-own cell for the disk ROM's copy, or keep $FC9A if
        no host reads it, and ask Joost.
