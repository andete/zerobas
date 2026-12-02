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
