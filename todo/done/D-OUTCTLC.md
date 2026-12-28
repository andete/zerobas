- [x] **D-OUTCTLC — Ctrl-C during BDOS 09h output is ignored; the CF-3300 breaks, as it does during 02h**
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
      🔨 **FIXED (2026-12-18):** the rule is now "every console output makes the checks, except an echo of a key just
        read". The echoes call conout_echo (disk/kernel.asm), which takes the waiting key into the hold as any output
        does and skips co_ctl. The echoes are BUFIN's key and CR, CONIN's echo (bb_echo), CON read as a file (its
        LF, COPY CON's ^Z line), and $5183's CR LF after a disk-error answer. $F37D's DIRIO output stays raw (bb_echo).
        co_ctl lost its caller-address test, so STROUT (rp_rom), a device write to CON (dw_char), $F37D's CONOUT under
        MSX-DOS and the kernel's own messages printed through $F1C9 are now checked.
        Bytes: the 8-byte test out; conout_echo 7 and bb_echo 5 in its place, with NAME's hkn_nf moved to the $75A5
        pad to make room.
        MEASURED ([AE_outctlc_fix.out](../../evidence/AE_outctlc_fix.out)): Ctrl-C 4 s into 09h output now stops ours
        (`^C`, A>). bufinctl 11 SAME (^S still stored at the prompt), ctlout SAME, dosctl 14/14, dosctlc 6/6,
        dossession 31/31, BDOS acceptance 53/53, Disk BASIC acceptance 35/35, dosbasic, BASIC's Ctrl-C rows, unit 111
        (test_fcbdev stubs conout_echo too).
        🔍 Not settled: where in a line the `^C` lands. Ours landed once between a CR and its LF ("^CNE"), the CF-3300
        once after the LF. One sample each; the key's time decides. evidence/strout_probe.py@75c35e018 no longer gets its keys
        in during the string on either machine (every row FULL-CLEAN), so it cannot settle this as it stands.
        Not measured on the CF-3300: whether CONIN's echo, COPY X CON and $F37D's DIRIO output check. Ours keeps the
        first and last unchecked as before, and now checks COPY X CON.
