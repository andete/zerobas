- [ ] **D-FRAMEROOM — `FOR` and `GOSUB` want 256 free bytes, the VG-8020 about half of that**
      🎚️ TIER 6 — every edge: a program that runs with fewer than 256 bytes free.
      🤖 **AUTONOMOUS** — measure the byte-exact edge, then a two-byte compare in ctl_alloc and gosub_push.
      `1 FORI=1TO2:NEXT` with a `GOSUB` behind it runs on the VG-8020 from about 120 bytes less memory than here
      (`CTL_FRAME_MARGIN`, basic/sysvars.inc). `make memedge-acceptance` keeps clear of it (row `runs`). TO DO: the edge for
      FOR, for GOSUB and for a trap; whether 110 (STK_ALLOC_RESERVE) is that same rule; what our own statements need below a frame.
