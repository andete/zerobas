- [x] **D-CFNODISKHIMEM — The CF-3300 with our disk ROM and no disk keeps HIMEM $F380; its own ROM lowers it**
      🎚️ TIER 4 — power-on without a disk on the CF-3300 swap machine; with a disk every suite agrees.
      🤖 **AUTONOMOUS** — measure first: the screen and the boot's progress at 20 / 30 / 45 s on both.
      (Filed 2026-12-19, seen while closing D-INITSLOT.)

      📏 **MEASURED (work-area RAM only):** National_CF-3300, no disk: DRVTBL 02 87, HIMEM $DF93 at 20 s.
        National_CF-3300_ZEROBASDISK, no disk: DRVTBL 02 87, HIMEM $F380 at 20, 30 and 45 s, the same on
        cbios-disk-rom-5 and on the D-INITSLOT build (evidence/AE_initslot.out's header). The C-BIOS hosts and
        the MSX1 / MSX2 cartridge hosts lower it to $DF93 with no disk too.
      ❓ Not yet known: whether ours is still waiting in the boot (a not-ready drive retried) or BASIC started
        and HIMEM was never lowered.
      ✅ **FIXED (2026-12-20, evidence/CFNODISK_run.out):** not a missed HIMEM write but a reset loop. The CF-3300's
        BIOS leaves $FF in all RAM and its disk ROM's INIT zeroes DISKVE / BREAKV ($F323-$F326) before any disk
        read; ours never wrote them, so INIT's first failed read (no disk) took DISKVE's $FF high byte for a set
        handler, called it at $FFFF, got Abort, and Abort's jump to $0000 reset the machine (4243 times in 15 s).
        INIT now zeroes the four cells first, as the CF-3300. evidence/initslot_probe.py@3934b4f4d: all eight hosts DF93.
