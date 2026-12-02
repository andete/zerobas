- [ ] **D-DOSDRVBX's EDGES, NOT MEASURED: SNEXT AFTER ANOTHER DRIVE'S CALL, GETALLOC'S OWN DRIVE, A SEQUENTIAL READ THAT
      DOES NOT MOUNT (D-DOSDRVBX2, filed 2026-12-02 when D-DOSDRVBX closed).**
      🎚️ TIER 6 — every edge: each needs a program mixing drives on a one-drive machine.
      🤖 **AUTONOMOUS** — black box against the CF-3300, a BDOS exerciser (bdos-acceptance's style).
      D-DOSDRVBX makes every BDOS FCB function take its drive from the FCB under MSX-DOS (disk/kernel.asm fcb_ix /
      fcb_drv, at each body's head). Not measured: (1) SFIRST on B:, an FCB function on A:, then SNEXT -- zerobas's
      SNEXT follows the LAST drive named (it keeps no search drive of its own); (2) GETALLOC ($1B) mounts the drive the
      last FCB function named and does not read its own E; (3) RDSEQ / WRSEQ / RDRND / WRRND prompt only when they mount
      -- a read that does not mount goes to whatever disk is in the drive (D-COPYSLOW's per-call state). Measure each on
      the CF-3300 first.
      📏 **(2) MEASURED (2026-12-02): GETALLOC E = 2 on the one-drive CF-3300 asks for drive B.** BDOSXW `--op2 0x1B:2`
        through $0005, a key at 25 s: the CF-3300 shows "Insert diskette for drive B: / and strike a key when ready."
        and answers only after the key (anchor 26.6 s); zerobas shows nothing and answers at 8.8 s -- the registers then
        EQUAL (A 2, BC $0200, DE $02C9, HL $016B: one image) and $F247 0 on both ([`AE_getalloc_b.out`](../../scratchpad/AE_getalloc_b.out),
        [`AE_getalloc_b_scr.out`](../../scratchpad/AE_getalloc_b_scr.out); predicted "the CF-3300 prompts": hit, "$F247 1 there": MISS). ➡️ The fix: `ld a,e` /
        `call dsel_bdos` at getalloc_body's head (the BDOS drive code, the swap prompt) -- 4 B before $7F7C, 0 free.
