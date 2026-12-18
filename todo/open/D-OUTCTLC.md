- [ ] **D-OUTCTLC — Ctrl-C during BDOS 09h output is ignored; the CF-3300 breaks, as it does during 02h**
      (Found 2026-12-18 by D-CTLCBREAKV's measurements.)
      🎚️ TIER 3 — a program printing with 09h can't be stopped with Ctrl-C (OUTPL.COM below prints forever).
      🤖 **AUTONOMOUS** — measure the in-ROM output paths on the CF-3300 first.
      📏 [AE_breakctx.out](../../evidence/AE_breakctx.out) (SESSION=4): Ctrl-C 4 s into 02h output stops both
        machines (`^C`, A>); 4 s into 09h output it stops the CF-3300 (through the handler, from its console output
        called by its $F1C9) and not ours. Ours checks keys in co_ctl (disk/kernel.asm) only when conout_body's
        caller is outside the ROM, to spare BUFIN's echo (the CF-3300 stores ^S at the prompt). 09h prints through
        RES_PRINT's loop rp_rom, inside the ROM, so it is skipped. So are CONIN's echo (bb_conout), COPY CON's ^Z
        echo, and a device write to CON (dw_char).
      🔍 A REGRESSION, not an old gap: [STROUT.md](../../disk/docs/bdos/STROUT.md)'s evidence (1dc94ecf1a8a) showed the `^C`
        mid-line on both machines. 09h now prints through RES_PRINT's ROM loop rp_rom (disk/driver.asm), whose calls
        the caller test skips.
      ➡️ NEXT: on the CF-3300, Ctrl-C and Ctrl-S during each of those (09h, CONIN's echo, COPY X CON, COPY CON's
        echo). Then likely the rule "check everything except the line input's echoes": the echoes call an entry past
        the check, and the caller test goes. That may save bytes (the test is 8 B).
