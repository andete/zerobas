- [ ] **D-DPBFATPTR — The DPB's +19/+20 (the FAT buffer's address): the CF-3300 $E595, ours $FFFF**
      🎚️ TIER 2 — a DPB word a program can read (GETDPB copies +1..+18 only, but the DPB itself is at $F195 / DPBLIST).
      🤖 **AUTONOMOUS** — measure, then match.
      (Filed 2026-12-20, from D-DOSCIBDOS's mount-state snapshots.)

      📏 **SEEN (evidence/MSTATE_cf.out):** drive A's DPB +19/+20 reads 95 E5 on the CF-3300 throughout, FF FF on ours.
        $E595 is also where our drive A FAT image starts (FAT_IMG), so the CF-3300's word may name the same kind of
        buffer.
      ❓ **TO FIND OUT:** drive B's +19/+20 on the CF-3300 (with a disk in B), when it is written (INIT, a mount), and
        whether it changes when the FAT is reloaded. RAM values only.
      ➡️ **THEN:** write FAT_IMG / FAT_IMG_B there at the same moment, if the reading supports it; gate it with a DPB
        row in the BDOS suite.
