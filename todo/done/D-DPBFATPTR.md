- [x] **D-DPBFATPTR — The DPB's +19/+20 (the FAT buffer's address): the CF-3300 $E595, ours $FFFF**
      🎚️ TIER 2 — a DPB word a program can read (GETDPB copies +1..+18 only, but the DPB itself is at $F195 / DPBLIST).
      ✅ **DONE (2026-12-20)** — Joost: follow the reference's buffer header.
      (Filed 2026-12-20, from D-DOSCIBDOS's mount-state snapshots.)

      📏 **SEEN (evidence/MSTATE_cf.out):** drive A's DPB +19/+20 reads 95 E5 on the CF-3300 throughout, FF FF on ours.
        $E595 is also where our drive A FAT image starts (FAT_IMG), so the CF-3300's word may name the same kind of
        buffer.
      ❓ **TO FIND OUT:** drive B's +19/+20 on the CF-3300 (with a disk in B), when it is written (INIT, a mount), and
        whether it changes when the FAT is reloaded. RAM values only.
      ✅ **DONE (2026-12-20, evidence/DPBFATPTR_cf.out):** the CF-3300's INIT writes drive A's +19..20 = $E595, drive
        B's = $DF94 (each drive's FAT buffer; ours sit at the same addresses) and the DPB list's drive-B word $F357 =
        $F1AA, once, disk or not. Ours now writes drive A's and the list word in ig_dpb; the list word was $C9AA
        before (our "+15 sentinel $AA" was that word's low byte, the high byte C-BIOS's RET fill).
      🔎 **BLOCKED ON PLACEMENT:** drive B's +19..20 is $F1BD-$F1BE, our DBUF_DIRTY (the held WRSEQ sector's number).
        It was placed there as "a word both references carry across calls"; that word is this constant pointer.
        The CF-3300 keeps the held state as a buffer header (evidence/WSEQHELD_cf.out): $F23F-$F240 the data
        buffer's sector (our DBUF_TAG's cell, kept after the write), $F241 the drive, $F242 = 1 while held (our
        W50A9_WRKB, which $50A9 clears). 🙋 Joost: follow that layout, or move DBUF_DIRTY elsewhere.
      ✅ **FIXED (2026-12-20, Joost: follow the reference):** the held write sector is kept as the CF-3300 keeps it,
        in its data buffer's header -- DBUF_TAG $F23F the sector, DBUF_DRV $F241 the drive, DBUF_HELD $F242 = 1
        while held (dbuf_hold); the tag survives transfers while a sector is held. DBUF_DIRTY is gone, so drive B's
        +19..20 = $DF94 is written too: all four DPB values and the held header ($F23C-$F242) match the CF-3300.
        Left, noted: after the write ours clears the tag's high byte, the CF-3300 keeps the tag; $F243-$F244 reads
        $F195 on the CF-3300, $FFFF on ours.
      ➡️ **(old plan):** write FAT_IMG / FAT_IMG_B there at the same moment, if the reading supports it; gate it with a DPB
        row in the BDOS suite.
