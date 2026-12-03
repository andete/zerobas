- [ ] 🧭 **THE DISK ROM PAIRED WITH A FOREIGN BASIC -- a goal, at LOWER priority (Joost 2026-11-26: "this is a goal,
      but definitely lower priority now") (D-FOREIGNBASIC).**
      🎚️ TIER 1 — RE-TIERED (Joost 2026-12-03): the NEXT BIG TARGET, first of two (the second: D-MSX2STAGE) --
      "bring the disk rom basic abi to a finish so the disk rom extension can also run disk basic with e.g. a vg8020".
      🧭 **JOOST 2026-12-03:** this target FIRST, then D-MSX2STAGE; **the disk ROM STAYS 16 KB** -- room comes from
      carves, never a bigger or banked ROM. This lifts the 2026-11-27 "disk basic with zerobas only, for now".
      (Was: TIER 6, "a goal, at lower priority", 2026-11-26.)
      🤖 **AUTONOMOUS** — the first steps are measurements and a small guard; the large step needs a ruling.
      WHAT IS KNOWN (2026-11-26): every Disk BASIC handler in the disk ROM (hook_tab: DSKF, MKI$/MKS$/MKD$, CVI/CVS/CVD,
      NAME, KILL, FILES, LSET/RSET, FIELD, DSKO$/DSKI$, COPY, the error messages, CALL FORMAT) speaks zerobas BASIC's
      PRIVATE calling convention -- values crossing in work-area cells (STRSCR+1 ...), and hk_mkfloat / hk_cv CALLing
      six routines of zerobas's main ROM by address (disk/basic-resident-abi.inc). The hooks are the STANDARD cells, and
      install_basic_hooks claims them with no check of which BASIC is there. Microsoft's BASIC calls the same hooks
      with ITS convention, so on a VG-8020 these handlers would misbehave (by reading).
      MEASURED: a VG-8020 with zerobas's disk ROM in slot 1 (composed from openMSX's VG-8020 config + the zerobas-disk
      extension) never reaches a usable prompt -- it sits at "Enter date (M-D-Y):" and answers every line, a valid
      `1-1-84` included, "Invalid date" (by hand, 2026-11-26).
      STEPS: (1) why the date prompt never accepts on that host; (2) a guard -- INIT tells zerobas's BASIC from a
      foreign one and, on a foreign one, installs NO Disk BASIC hooks: MSX-DOS only (small; needs disk-ROM room);
      (3) Disk BASIC on BOTH BASICs -- 🧭 JOOST 2026-11-26: "The disk rom can still assume presence of _a_ basic." So
      not two handler sets: ONE set written against the interface both BASICs present, MICROSOFT'S -- each hook called
      with its convention, the published cells (DAC, VALTYP, FBUFFR ...; zerobas uses these already), and the published
      entry points. zerobas, faithful to MS-BASIC anyway, moves toward that interface where it differs: today it calls
      the hooks with a PRIVATE convention (STRSCR+1 ...) and does NOT serve the published Math-Pack entries at their
      standard addresses (checked 2026-11-26) -- which is why hk_mkfloat / hk_cv call zerobas-private routines.
      STEPS: (a) MEASURE each Disk BASIC hook's entry convention on the VG-8020 (registers / RAM at the hook, black box);
      (b) zerobas BASIC calls the hooks that way; (c) the few routines the handlers need (float conversion ...):
      served by zerobas at the published addresses (main-ROM room, also tight) or done inside the disk ROM. Size only
      after (a); plausibly hundreds of bytes over both ROMs, not kilobytes.
      🎯 THE GOAL (Joost 2026-11-26): "Given that a real disk rom manages to work this way, ideally we should be able to as
      well." -- zerobas's disk ROM should depend on exactly what a REAL disk ROM depends on: MS-BASIC's published
      interface PLUS the fixed internal addresses a real disk ROM relies on (MSX1 MS-BASIC is identical across machines;
      one met already: the routine at $7D2F the disk ROM calls from H.RUNC, docs/concepts/disk-rom-host.md item 4, which
      zerobas serves). The same interface makes the reverse work -- zerobas BASIC hosting a STOCK disk ROM (MSX-DOS
      sessions already do). ⚠️ CLEAN ROOM: those addresses are learned only at the boundary (registers, RAM, slot / port
      traffic, which hook fires in what state), never by tracing a reference ROM's code or recording its PC -- the way
      the host contract (D-DISKROMHOST) mapped $7D2F.
      🧭 JOOST 2026-11-27: "we'll only do disk basic with zerobas for now, which is fine. The more broad compatibility
      can be a later step." Disk BASIC = a zerobas BASIC host only, for now. The same day C-BIOS integration step 1
      added zerobas BASIC's host marker (ZB_HOST, $FD09 -- slot 0's own SLTWRK entry -- "ZB", written before the scan;
      Joost chose the marker cell): H_FORM's handler refuses without it (D-BIOSFORMAT). A first step here, when this
      item comes up: skip installing the Disk BASIC hooks when the marker is absent, so a foreign BASIC host gets
      plain MSX-DOS instead of the VG-8020's date-prompt hang.
      🧭 **JOOST 2026-12-02, asked whether the VG-8020 steps (the date-prompt hang + the no-hooks guard) should move ahead
        of D-DISKCONTRACT's remaining gaps: "not necc. these gaps we've fixed today are very good"** -- this item keeps
        its tier and place; D-DISKCONTRACT goes on first. (Status told him: MSX-DOS boots on a VG-8020 with our disk ROM
        as a cartridge -- D-DISKROMHOST step 2, not re-measured since; BASIC there hangs at the date prompt; Disk BASIC
        under MS-BASIC needs this item's interface work.)
      📏 **BASELINE (2026-12-03), black box, the screen only** (scratchpad/xfbvg.py; `--disk` = an image
        written by tools/make_test_dsk.py, no system files): the same lines -- `PRINT 1`, `PRINT FRE(0)`, `FILES`,
        `PRINT DSKF(0)` -- on the Philips VG-8020 with a STOCK disk interface (openMSX's Philips_NMS_1200 extension) and
        with zerobas's (`-ext zerobas-disk`, build/disk.rom in slot 1):
          REFERENCE ([`AE_fb_vgref1.out`](../../scratchpad/AE_fb_vgref1.out)): the NMS 1200 asks "Enter date (M-D-Y):" at the BASIC boot (no clock; a
            bare RETURN passes -- the earlier "Invalid date" was BASIC lines typed AT that prompt, 2026-11-26's note
            likely too), then "23432 Bytes free" / "Disk BASIC version 1.0"; FILES lists the six files; DSKF(0) 706.
          ZEROBAS ([`AE_fb_vg1.out`](../../scratchpad/AE_fb_vg1.out)): no date prompt (the CF-3300 has none either), "23430 Bytes free", NO "Disk BASIC
            version" line; FILES -> "Type mismatch"; DSKF(0) -> "Illegal function call". From the MSX-DOS disk with
            MSXDOS.SYS deleted ([`AE_fb_vg1dos.out`](../../scratchpad/AE_fb_vg1dos.out)): "Type mismatch in 0" at the boot, FILES / DSKF "Illegal function call".
          (Predicted "FILES Illegal function call": missed -- Type mismatch on the plain disk.) MSX-DOS itself works on
          this host: D-P1NONEXP's COPY ran there byte-identical.
        ➡️ NEXT: per Disk BASIC hook, its entry state on the reference (registers, the text pointer and the cells it
          names -- NO stack word that is a ROM address: that is a reference PC), against what our handler assumes.

