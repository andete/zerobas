- [x] **D-CONINCTLC — Ctrl-C at BDOS 01h (CONIN) under MSX-DOS returns the key; the CF-3300 breaks**
      (Reported 2026-12-18 by the DOS companion: COMMAND's PAUSE in a batch, then Ctrl-C.)
      🎚️ TIER 3 — a batch can't be stopped at PAUSE, and any program waiting in CONIN misses the break.
      🤖 **AUTONOMOUS** — measured; the fix is small but needs disk-ROM room (a carve first).
      📏 [AE_dosctl_pause.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_dosctl_pause.out) (`make dosctl-acceptance`, rows mkbat .. pausey):
        the CF-3300 shows `Strike a key when ready ^C` / `Terminate batch file (Y/N)?`. Ours echoes $03 raw, returns
        it as a key, and the batch goes on. The rows pausec, pausey and printer are pinned KNOWN in
        probes/disk/disk_probe_dosctl.py until the fix lands.
      ➡️ THE FIX: CONIN (conin_body, disk/kernel.asm) takes BUFIN's Ctrl-C exit (cinl_ctl -> cc_break: `^C`, the
        warm boot) under MSX-DOS. Cheapest: `cp 3 / jp z,cinl_ctl` (5 B in the region of the $4E4B pin), or a 6-B
        `call innoe_body / cp 3 / ret nz` placed right before cinl_ctl (R2, the $75A5 pin's region). Both regions
        are full since the cross-drive COPY carve; the ROM has about 16 B left, all in 3-5 B pads.
        Under BASIC (a $F37D call) CONIN with Ctrl-C is unmeasured: measure it on the CF-3300 before deciding
        whether cinl_ctl's BASIC arm (cc_basic, back to `Ok`) applies.
      📏 **MEASURED ALL THREE (2026-12-18):** [AE_dosctlc_fns.out](../../evidence/AE_dosctlc_fns.out) (MSX-DOS, our
        own K1/K7/K8.COM) and [AE_basctlc_fns.out](../../evidence/AE_basctlc_fns.out) (BASIC, a USR routine calling
        $F37D). On the CF-3300, 01h and 08h break on Ctrl-C: under MSX-DOS `^C` and A>, under BASIC the program ends
        at `Ok` with no echo, exactly cinl_ctl's two arms for BUFIN. 07h returns $03. Ours returned $03 from all three.
      ✅ **DONE (2026-12-18), for almost no bytes:** the $544E INNOE entry's six bytes (a jump and three spare) became
        `call innoe_hold / jp cc_chk`, and cc_chk (`cp 3 / ret nz`) falls into cinl_ctl. CONIN already reads its key
        through INNOE, so it needs no change. DIRIN's table slot and $5462 entry go to innoe_hold, the raw key.
        So do the internal key reads (FORMAT's dialogue, the swap prompt, BUFIN's loop and ^X, the console's ^S
        wait), so they behave as before. The 3 bytes came from moving a 3-byte string into the $5474 pad.
        After: both probes match the CF-3300 for all three functions.
        Not covered here: in a batch, the CF-3300 then asks "Terminate batch file (Y/N)?" through COMMAND's break
        handler, while our break does the warm boot. That is D-CTLCBREAKV, and it affects every ^C path.
