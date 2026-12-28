- [x] **D-DSKIBCOPY — `COPY "A:X" TO "B:Y"` on one drive reads the source from B:'s diskette; the CF-3300 swaps**
      (Found 2026-10-27 by D-DSKIB; the copy is `COPY "A:X" TO "B:Y"`.)
      🎚️ TIER 3 — across the two logical drives ours reads the source from the DESTINATION's diskette (raised
        2026-12-18 from tier 6, which counted only the prompts).
      🤖 **AUTONOMOUS** — the CF-3300 settles it; measure a bigger file first.
      📏 [`dskib_run3.out`](../../evidence/dskib_run3.out) `copyab`: B:, A:, B:, A: for one small file
      (it swaps per buffer); zerobas names one drive per operation, so it prompts
      once. The copy is the same. Measure how the count scales with the file's size
      before modelling it.
      📏 **MEASURED BY SIZE (2026-12-18, [AE_copyab_swaps.out](../../evidence/AE_copyab_swaps.out), evidence/copyab_probe.py@75c35e018):**
        the CF-3300 changes the logical drive 2 + 2 x chunks times: B:, A:, then B: / A: per buffer -- 4 swaps for
        254 B .. 16 KB, 6 for 25 KB and 30 KB (the buffer is about BASIC's free RAM). Ours: one swap, to B:, never
        back. 🔴 THE REAL DIFFERENCE: hkc_body (disk/kernel-date.asm) mounts once, the destination's drive (the last
        name parsed), and reads the source from that same disk. With one physical drive and two diskettes the
        source is looked for on the B: diskette -- File not found, or the wrong file copied. The emulator hides it
        (A: and B: are one image). MSX-DOS's COPY is not affected: every BDOS call selects its own drive.
      ➡️ THE FIX (fidelity first): for a source and destination on different logical drives, copy through a RAM
        buffer as the CF-3300 does -- select A:, read up to a buffer of sectors (BASIC's free RAM, STREND .. the
        stack less a margin), select B:, write them, repeat; the FAT image per drive (A at $E595, B at $DF94 since
        D-DRVBIMAGE) and the swap's flush make each side's state survive. Cost: disk-ROM bytes (a carve first) and
        keeping the read iterator / write cursor across the swaps. Same-drive COPY keeps its sector loop.

      ✅ **DONE (2026-12-18):** hkc_body (disk/kernel-date.asm) copies in passes through BASIC's free RAM, from STREND
        up to 536 bytes under STKTOP, the CF-3300's bounds ([AE_copyram_cf.out](../../evidence/AE_copyram_cf.out),
        evidence/copyram_probe.py@75c35e018: its buffer is $800E-$D65E for a 25 KB copy). Each pass reads on the source's drive
        and writes on the destination's. The two drive codes trade places in DK_FCB_DRV at every select. The other
        one is kept in COPY_LEFT's unused top byte, so no new RAM cell is used. Every COPY takes this path; on one
        logical drive the selects are silent mounts.
        Swaps now match the CF-3300 at 254 B, 2 KB, 16 KB and 25 KB: 4, 4, 4 and 6
        (evidence/copyab_probe.py@75c35e018). With two diskettes, each inserted at its own prompt, B2 on diskette B holds BIG's
        bytes from diskette A on both machines. The ROM before the fix fails the same probe: one insert, then File
        not found ([AE_copyab2_twodisks.out](../../evidence/AE_copyab2_twodisks.out), evidence/copyab2_probe.py@75c35e018).
        The room came from a carve: fdl_free through hl_isdata, one end-of-chain helper (fnc_eoc) for three walks,
        COPY's source open check by pointer instead of a name swap, fac_mag32's impossible carries, and small helpers
        moved into the pads.
        Left open: with BASIC's current drive moved to B: by a $F37D SELDSK, a name without a drive letter counts as
        A: in the self-copy test.
