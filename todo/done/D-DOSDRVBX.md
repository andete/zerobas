- [x] **UNDER MSX-DOS, `DIR B:` AT A> LISTS DRIVE A WITH NO SWAP PROMPT; THE CF-3300 PROMPTS "Insert diskette for drive B:" (D-DOSDRVBX
      -- D-DOSDRVB's first residual, now shown).**
      🎚️ TIER 3 — common errors (a one-drive user typing a B: name at A>: DIR B:, COPY X B:, the same class as D-DOSDRVB).
      🤖 **AUTONOMOUS** — black box, the CF-3300 the reference; screen and FDC registers only.
      MEASURED 2026-11-28 (D-COPYSLOW Q6, [sessops_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/sessops_probe.py) SESS=driveb, [AE_sessops.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_sessops.out)): at A>, `DIR MSX*.*` then
      `DIR B:MSX*.*` then `DIR A:MSX*.*`. CF-3300: "Insert diskette for drive B: / and strike a key when ready", the key,
      the listing; then "Insert diskette for drive A:" the same way. zerobas: both listings at once, NO prompt either
      time. D-DOSDRVB (closed 2026-11-17) made SELDSK 1 and the DEFAULT drive prompt; its close note named this residual
      ("an FCB naming its drive EXPLICITLY under MSX-DOS -- DK_FCB_DRV stays 0 there") to be filed when something showed
      it. Likely fix site: dsel_bdos (disk/kernel.asm) taking the FCB's own drive byte when it is non-zero -- READ IT
      FIRST; bytes from the disk ROM's holes. Gate: a bdos-acceptance row (BDOSXB-style, an explicit-drive FCB).
      ALSO SEEN (same run): the CF-3300 keeps a SEPARATE FAT image per drive (B's at $DF94, A's at $E595), recorded in
      D-COPYSLOW.
      📏 2026-11-29 (D-COPYSLOW 2.4b-1b): the same cause shows in the per-drive DPBs -- under MSX-DOS a B: operation mounts
      with DSK_CURDRV unchanged (the FCB's drive byte is not followed), so drive B's DPB at $F1AA fills only from Disk
      BASIC's FILES "B:" (evidence/dpbb_probe.py@75c35e018). Fixing the drive selection here fixes both.
      📏 **MEASURED (2026-12-02, zerobas only -- [drvb_probe.py](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/drvb_probe.py): DIR MSX*.* / DIR B:MSX*.* / DIR A:MSX*.* at A>, and at
      each entry to the disk ROM's SFIRST ($4FB8) DE, the FCB copy's first bytes, DK_FCB_DRV):** the FCB copy (DE $DA40)
      arrives with its drive byte = $80 + the NAMED drive -- $80 the default, $82 for B:, $81 for A: -- and DK_FCB_DRV
      stays $00 for all three (BASIC's parser is its only writer, init.asm's power-on 0 under MSX-DOS), so mnt_keep's
      dsel_bdos always selects the default and all three listings are drive A's, no prompt. ➡️ FIX: every BDOS FCB
      function's entry under MSX-DOS sets DK_FCB_DRV := (FCB+0) AND $7F before it mounts.
      🔨 **FIX (2026-12-02, zerobas only, NOT yet measured on the machine):** fcb_ix / fcb_drv (disk/kernel.asm, in
      front of $5C11): with RAM in page 0, DK_FCB_DRV := FCB+0 AND $7F. Called at the head of every BDOS FCB body the
      disk ROM serves -- FOPEN, FCLOSE, FMAKE, FDEL, FREN, FSIZE, SFIRST, RDSEQ / WRSEQ, RDRND / WRRND, RDBLK / WRBLK,
      WRZER (each pinned entry `jp`s straight to its own body: no shared FCB prep to hold it once). SNEXT keeps
      SFIRST's drive; SETRND untouched. BASIC (BIOS in page 0, incl. $F37D) unchanged. Host test:
      tests/test_dosdrvbx.py. RESIDUALS: (1) an FCB function on the other drive between SFIRST and SNEXT moves
      SNEXT's drive too (no search-drive cell); (2) GETALLOC mounts the LAST FCB function's drive (after DIR B: that
      is B:, the footer's); (3) RDSEQ / WRSEQ / RDRND / WRRND that do not mount still read through the current
      drive -- the swap is only at a mount (B's own image / DPB: D-COPYSLOW S4); (4) $F37D from BASIC with an FCB
      naming B: still follows BASIC's DK_FCB_DRV (CF-3300 behaviour unmeasured). Gate: the bdos-acceptance row.
      ✅ **FIXED AND GATED (2026-12-02).** The agent's fix (fcb_ix / fcb_drv, above) on the machine: the session that showed
      the bug (evidence/sessops_probe.py@75c35e018 SESS=driveb, [AE_dosdrvbx_fix.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_dosdrvbx_fix.out)) now prompts for B: and back for A: exactly
      where the CF-3300 does, the final screens the same (🔮 HIT). One known difference stays: drive B's FAT is read 5x
      during its listing (22 FAT reads against the CF-3300's 6) and lands in drive A's image span ($E595) where the
      CF-3300 keeps a separate image for B ($DF94) -- D-COPYSLOW's "drive B's image (not cached yet)", speed only.
      New gate `make dosdrvbx-acceptance` ([disk_probe_dosdrvbx.py](../../probes/disk/disk_probe_dosdrvbx.py): dira / dirb / keyb / dira2 / keya, each
      screen classed): every row SAME ([AE_dosdrvbx_gate1.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_dosdrvbx_gate1.out)); 🔪 KNIFED -- fcb_drv's store removed (the disk ROM's
      hash moved): dirb and dira2 DIVERGE, the three listings SAME ([AE_dosdrvbx_knife.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_dosdrvbx_knife.out)). Suites green: bdos,
      bdos-cfhost, bdosf37d, dossession, dosctl, dosmode, ctlout, copy, catcopy, diskbasic, programs, nobasic, fcb0,
      seqmix, wrblkalt, diskfull, allocorder, seqwmode, p1dta, p1multi, wcache, bootkeys, dskib, bdosunop, strout.
      The fix's unmeasured edges are filed as [D-DOSDRVBX2](D-DOSDRVBX2.md).
