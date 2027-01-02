- [x] **D-MAIN7D31 — A reference disk ROM on our main ROM calls BASIC at $7D31 and $4173, landing mid-code**
      🎚️ TIER 1 — a common disk interface (the NMS 1200) on the diskless target boots to a broken screen; a happy-path boot.
      🧭 FILED 2026-12-03 (Joost: "yes" to filing it; out of D-FOREIGNBASIC's scope, which is OUR disk ROM on a foreign BASIC).
      🤖 **AUTONOMOUS** — measured, two published-interface-shaped entries to pin; no ruling outstanding.
      📏 **WHAT THE REFERENCE DISK ROMS CALL (D-FOREIGNBASIC, measured under Joost's rulings of 2026-12-03 -- one host-BASIC
        target each, no bytes / stepping / trace):** at the end of their H.RUNC work they start BASIC's stack at STKTOP,
        clear the screen (OUTDO, CHR$(12)), **CALBAS IX = $7D31** -- the host BASIC's version line (+ "Bytes free" on MSX1),
        which RETURNS -- print their own line, then **ENASLT + a jump to $4173** with BUF+10 holding `RUN"AUTOEXEC.BAS` / `RUN`,
        which BASIC crunches and runs. The $7D31 call is the same on the VG-8020 + NMS 1200, the National CF-2000 + NMS 1200
        and the NMS 8250's own disk ROM (evidence/AE_banner_target2_ref.out, AE_banner_target_cf2000.out,
        AE_banner_target_nms8250.out); the $4173 hand-back the same on all three (AE_banner_handback_ref.out, AE_banner_handback_cf2000.out,
        AE_banner_handback_nms8250.out).
        Joost: unofficially $7D31 is known as the routine that prints the version line.
      📏 **ON ZEROBAS (2026-12-03, evidence/AE_banner_nms1200_on_zb.out@a5bdd1314; C-BIOS_MSX1_EU_REPACK_NODISK + the NMS 1200):**
        H.RUNC at 3.44 s, the reference's "Disk BASIC" line on screen by 12.13 s, then 3600+ H.FINI calls and at 25 s a
        screen of `in 2523` and the function-key row -- no READY. In our main ROM $7D31 is inside other code
        (`call_sdfscr` = $7D39, `unk7D17_text` = $7D22 in build/cbios_main_msx1_eu-repacked.sym); $4173 not looked up yet.
        Cause UNMEASURED beyond that: the two entries are the obvious suspects.
      ➡️ FIRST: confirm the two entries are what breaks it (a breakpoint on our $7D31 / $4173 in that run). Then: pin a
        "print the version line and return" routine at $7D31 and a "crunch and run BUF+10" entry at $4173 in main -- page-1
        room, read the wall first (`make basic-reloc`). The pin at $7D31 would also let our disk ROM use ONE banner path on
        every host and retire main's $7F7C CALSLT (basic/interp.asm, `ld ix,$7F7C`). Related: D-FOREIGNBASIC.
      ✅ **CLOSED 2026-12-15 (fixed 2026-12-09 by 953f6280b, left open):** main pins $7D31 (init_ceil: the ceiling,
        heap, control pool, title, key row; returns) and $4173 (boot_run: the BUF+10 line, then the prompt), both
        in tools/pin_plan.py's PINS. ZB_NMS_1200 with an empty disk boots to the prompt and runs `PRINT 1+1` (2) on
        tree 197627da5. File statements under the NMS 1200 are D-IFACEVALID's.
