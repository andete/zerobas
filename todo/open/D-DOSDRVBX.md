- [ ] **UNDER MSX-DOS, `DIR B:` AT A> LISTS DRIVE A WITH NO SWAP PROMPT; THE CF-3300 PROMPTS "Insert diskette for drive B:" (D-DOSDRVBX
      -- D-DOSDRVB's first residual, now shown).**
      🎚️ TIER 3 — common errors (a one-drive user typing a B: name at A>: DIR B:, COPY X B:, the same class as D-DOSDRVB).
      🤖 **AUTONOMOUS** — black box, the CF-3300 the reference; screen and FDC registers only.
      MEASURED 2026-11-28 (D-COPYSLOW Q6, [sessops_probe.py](../../scratchpad/sessops_probe.py) SESS=driveb, [AE_sessops.out](../../scratchpad/AE_sessops.out)): at A>, `DIR MSX*.*` then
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
      BASIC's FILES "B:" (scratchpad/dpbb_probe.py). Fixing the drive selection here fixes both.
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
