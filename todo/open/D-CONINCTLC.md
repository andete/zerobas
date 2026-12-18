- [ ] **D-CONINCTLC — Ctrl-C at BDOS 01h (CONIN) under MSX-DOS returns the key; the CF-3300 breaks**
      (Reported 2026-12-18 by the DOS companion: COMMAND's PAUSE in a batch, then Ctrl-C.)
      🎚️ TIER 3 — a batch can't be stopped at PAUSE, and any program waiting in CONIN misses the break.
      🤖 **AUTONOMOUS** — measured; the fix is small but needs disk-ROM room (a carve first).
      📏 [AE_dosctl_pause.out](../../evidence/AE_dosctl_pause.out) (`make dosctl-acceptance`, rows mkbat .. pausey):
        the CF-3300 shows `Strike a key when ready ^C` / `Terminate batch file (Y/N)?`. Ours echoes $03 raw, returns
        it as a key, and the batch goes on. The rows pausec, pausey and printer are pinned KNOWN in
        probes/disk/disk_probe_dosctl.py until the fix lands.
      ➡️ THE FIX: CONIN (conin_body, disk/kernel.asm) takes BUFIN's Ctrl-C exit (cinl_ctl -> cc_break: `^C`, the
        warm boot) under MSX-DOS. Cheapest: `cp 3 / jp z,cinl_ctl` (5 B in the region of the $4E4B pin), or a 6-B
        `call innoe_body / cp 3 / ret nz` placed right before cinl_ctl (R2, the $75A5 pin's region). Both regions
        are full since the cross-drive COPY carve; the ROM has about 16 B left, all in 3-5 B pads.
        Under BASIC (a $F37D call) CONIN with Ctrl-C is unmeasured: measure it on the CF-3300 before deciding
        whether cinl_ctl's BASIC arm (cc_basic, back to `Ok`) applies.
