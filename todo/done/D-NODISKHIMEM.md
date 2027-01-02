- [x] **BOOTED WITH NO DISK IN THE DRIVE, ZEROBAS GIVES BASIC 116 B LESS THAN THE CF-3300 (D-NODISKHIMEM, found 2026-11-26 by the
      cartridge survey).**
      🎚️ TIER 1 — happy path (Joost 2026-12-02, was 4): a disk machine switched on with no disk -- its date prompt.
      🤖 **AUTONOMOUS** — measured; the guard gate covers the data-disk and DOS boots, not this one.
      MEASURED (evidence/cartsurvey.py@75c35e018, [AE_cartsurvey2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_cartsurvey2.out), sampled at 25 and 40 s): with NO disk the CF-3300 reads
      HIMEM $DF93, MEMSIZ $DD7B, STKTOP $DCB3 at the prompt; zerobas $DE77 / $DC5F / $DB97 -- the CF-3300 does not take
      the last piece ($DF93 -> $DE77, which it takes when Disk BASIC starts with a disk -- D-DISKROMHOST step 4) when
      the drive is empty; zerobas always does. With a data disk both read $DE77 (diskguard-acceptance's rows).
      NEXT: measure the rule -- what decides it on the CF-3300 (a disk at boot? at the first disk access? does the
      claim come later, at the first FILES / LOAD?) -- by sampling HIMEM after each step; then make zerobas follow.
      📏 **MEASURED -- AND THE FILED DIFFERENCE WAS THE SAMPLE'S, NOT THE LAYOUT'S (2026-12-02;
      [nodiskhimem_probe.py](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/nodiskhimem_probe.py), [AE_nodiskhimem1.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_nodiskhimem1.out), [AE_nodiskhimem_fix1.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_nodiskhimem_fix1.out)):** started with the drive EMPTY, the
      CF-3300 stops at its DATE PROMPT ("Enter date ( - - ):") -- every line the probe typed became "Invalid date" --
      and HIMEM is $DF93 only while it waits; after Enter it starts Disk BASIC with HIMEM $DE77, exactly zerobas's
      (a screen + HIMEM timeline at 10 / 20 / 26 s). The VG-8020 + NMS 1200 the same: "Enter date (M-D-Y):" at
      $DF95, then BASIC at $DE79. The cartridge survey sampled the references AT the prompt. 🔮 first fix (keep
      HIMEM at $DF93 when no disk: bd_nodisk) matched the three cells -- and was WRONG: built, measured, reverted.
      So the real divergence: **zerobas skipped the date prompt with no disk** (init.asm boot_disk_go's `ret c`).
      🔨 **BUILT, MEASURED, NOT SHIPPED:** an empty drive (or a read error) at boot going to the date prompt -- init.asm
      boot_disk_go `jp c, bd_ask_date`, a label after auto_find's `ret nc` in disk/fat.asm (past the AUTOEXEC.BAS
      search) -- gives exactly the references': "Enter date (M-D-Y):" at $DF93, then BASIC at $DE77 (the VG-8020's
      wording, the presentation ruling). 107 unit files, bootkeys, diskguard, savedate, diskbasic, dossession, dosmode,
      bdos, fcb0, nobasic green -- but **the apparatus boots the DISK machine with NO disk and types BASIC at once**:
      nodisk-acceptance read every line as "Invalid date" (an APPARATUS FAILURE, as it should), programs-acceptance 47
      divergent runs, bootkey-acceptance no reading. Reverted, so no gate goes red on a correct change.
      ➡️ NEXT: the harness sweep FIRST -- every runner that boots C-BIOS_MSX1_EU_REPACK_DISK with no `-diska` answers the
      date prompt (an Enter, as both references accept) or attaches an empty disk -- then the two-line fix, then the
      FULL battery. Find them: grep the probes / tools for the disk machine without a drive argument, and the FULL
      battery's reds with the fix in (the list above is only what the subject suites showed). The re-tier question: the
      RAM difference is gone (an artifact); the boot divergence is a happy-path one (a disk machine switched on with no
      disk) -- 🎚️ PROPOSED TIER 1 -> leave at 4 until Joost says, it was filed as 4.
      📏 SWEEP SCOPE (2026-12-02): 231 Python runners under probes/ and tools/ name the disk machine
      (C-BIOS_MSX1_EU_REPACK_DISK / ZEROBAS_BASIC_MACHINE); 93 of them never pass `-diska`. A per-runner edit is the
      wrong shape -- look first for ONE place (probes/lib's launcher: omsx_preflight / omsx_repl / the session drivers)
      that can answer the date prompt or give the disk machine an empty data disk when no drive is named, and decide
      which keeps the BASIC suites' timing (a data disk also asks the date: they would need the same answer).
      🏗️ **RULED (Joost 2026-12-02): "Harness first, then fix"** -- the central probes/lib answer (or empty disk) first,
        the runners green with it, then the two-line fix, then the FULL battery. And **RE-TIERED TO TIER 1** (Joost:
        "Tier 1") -- switching a disk machine on with an empty drive is the happy path.
      ✅ **FIXED 2026-12-02 -- harness first, then the fix, as ruled.** HARNESS: probes/lib/omsx_preflight.isolate()
        (every launch goes through guarded()) adds DATE_ANSWER to a launch of OUR disk-ROM machines
        (C-BIOS_MSX1_EU_REPACK_DISK, National_CF-3300_ZEROBASDISK) with no `-diska`: a Tcl poll of the name table
        (VRAM) every 0.1 emulated s types ONE Enter when "Enter date" shows, and gives up after 60 s;
        ZEROBAS_DATE_PROMPT=keep turns it off (nodiskhimem_probe.py sets it). Selftest arms 5-7. FIX: the two lines
        (init.asm boot_disk_go `jp c, bd_ask_date`; the `bd_ask_date` label after auto_find's `ret nc`, disk/fat.asm).
        🔮 "the three suites that went red go green": HIT -- nodisk-acceptance PASS, programs-acceptance 52 programs /
        0 divergent, bootkey-acceptance PASS ([`AE_ndh_nodisk-acceptance.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_ndh_nodisk-acceptance.out), [`AE_ndh_programs-acceptance.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_ndh_programs-acceptance.out),
        [`AE_ndh_bootkey-acceptance.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_ndh_bootkey-acceptance.out)). 🔮 "zerobas now reads as the CF-3300 with an empty drive": HIT --
        [`AE_nodiskhimem_after.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_nodiskhimem_after.out): both at the date prompt with HIMEM $DF93 / MEMSIZ $DD7B / STKTOP $DCB3,
        every typed line "Invalid date". Gate: FULL (the ruling's last step).
