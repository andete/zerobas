- [ ] **D-DOSSTANDIN — A non-Microsoft MSXDOS.SYS is entered repeatedly; its first call resets the machine**
      🎚️ TIER 6 — re-tiered 2026-12-03 (was TIER 1): every reported difference needs `CALL $0005` into an empty page 0,
      which no correct MSXDOS.SYS makes; the published calls agree with the CF-3300 (filed 2026-12-03): the boot's published contract -- MSXDOS.SYS loaded at $0100 and entered
      (MSX2 TH ch.3 1.3) -- with a program that calls before it builds a page 0 of its own.
      🤖 **AUTONOMOUS** — reported 2026-12-03 (measured outside this repo): on a copy of an
      MSX-DOS 1 disk whose MSXDOS.SYS is replaced by a small program assembled for $0100, on C-BIOS_MSX1_EU_REPACK_DISK:
      (1) zerobas loads it at $0100 and enters it, but a breakpoint on $0100 fired every ~3.5 s, 7 times in 25 s (the
      CF-3300: once); (2) the program's first call resets the machine and it boots again -- RDSLT ($000C, a byte of page
      3's RAM slot) in one order, CALL $F37D (C = $0C) in the other. On the CF-3300, the VG-8020 + HBD-F1 and the NMS 8250
      both calls return (RDSLT A = $5A; $F37D A = $22, HL = $0022), and CALL $0005 too, before any MSXDOS.SYS code runs.
      Microsoft's MSXDOS.SYS boots on zerobas because it lays its own page 0 before calling anything. A follow-up: with
      CALL $F37D (C = $0C) first, zerobas entered it once at 3.3 s and page 0 then showed slot 1 (an empty slot) for the
      rest of the minute. Two later runs entered without the record surviving -- not one reproducible behaviour yet.
      Entry state, CF-3300: BC = HL = the file length, DE = 0, IX = $F195, IY = $C0AB, SP = $F51F, DI, page 1 = the disk
      ROM (3-1), pages 0 / 2 / 3 = RAM 3-0. zerobas: the same BC / HL / IX / IY / SP and slots, DE = 1, AF = $0144 (CF
      $0142).
      ➡️ FIRST: reproduce here with our own tiny $0100 program (a probe that writes a marker, then calls RDSLT / $F37D /
      $0005 and writes the result) -- what page 0 holds at the entry (zerobas's boot page 0: p0_env_tab, BR_CALLF) and
      why a call from it lands in an empty slot. Related: D-F37DNODISK, D-SYSBOOTERR, X-2-TIER2-A-DOS-BOOT-STEPS.
      📏 **FIRST MEASUREMENT (2026-12-03, evidence/dosstandin_probe.py -> evidence/AE_dosstandin.out; the build of
        D-FOREIGNBASIC step 3b):** our own $0100 program as MSXDOS.SYS on a copy of an MSX-DOS 1 disk, one call per row,
        markers in RAM ($C000..: an entry count behind a signature -- RAM is not zeroed at power-on, a first cut read
        236 "entries" from garbage). **NOT REPRODUCED for `$F37D` and RDSLT:** zerobas enters it ONCE, and both calls
        return as on the CF-3300 ($F37D C = $0C: A = $22, HL = $0022; RDSLT: A = $5A), page 0 = RAM 3-0 on both. Entry
        state the same but DE (zerobas 1, CF 0) and F ($44 / $42) -- the report's own residual. Hypothesis for the
        reports (UNMEASURED): "C-BIOS_MSX1_EU_REPACK_DISK as installed" is the machine this repo's `make repack-machine`
        re-installs many times a day, so a run can meet a half-built ROM of a slice in progress.
        🔍 **`CALL $0005` (C = $0C) is not finished on EITHER machine at 25 s:** page 3 = slot 1 (an empty slot) on both,
        so the markers read $FF; page 0 differs -- zerobas slot 0 (the BIOS ROM), the CF-3300 RAM 3-0. The report says
        $0005 returned on the CF-3300 with its program; with this one it does not, so the row needs a sampling probe
        (the slot state over time, a marker written by a page-3-independent path) before anything is concluded.
        📏 **SAMPLED (2026-12-03, `--sample`, evidence/AE_dosstandin_bdos.out -- the markers read through slot 3-0's
        'slotted memory', so a switched page 3 cannot hide them):** `CALL $0005` (C = $0C) NEVER RETURNS on EITHER
        machine within 30 s -- called, no done marker, page 3 = slot 1 (empty) from the call on, on both; page 0 slot 0
        (the BIOS ROM) on zerobas, RAM 3-0 on the CF-3300. So for this program zerobas has the CF-3300's OUTCOME on all
        three calls; the reported resets / repeated entries / "$0005 returns on the CF-3300" need the reporting side's
        own program. ⏳ **ASKED (2026-12-03, through the reporting side's private channel):** a re-run against a machine
        installed from a pushed commit with nothing rebuilding meanwhile, and the program's shape. Until the answer
        this stays open with TIER 1 only on the report's word; the page-0 difference after `$0005` (slot 0 vs RAM 3-0) is the one
        divergence measured here.
      📏 **THE REPORTING SIDE'S RE-RUN (2026-12-03, a machine built from pushed commit 91afb407, not the installed one):**
        the re-entry REPRODUCES: with the order $F37D, then `CALL $0005`, then RDSLT, zerobas enters the stand-in at
        $0100 17 times in 60 s (every 3.55 s), the CF-3300 once; with RDSLT or $0005 first, once on both. Their
        "$0005 returns on the CF-3300 with HL = $0022" is RETRACTED: page 0's $0005..$0007 read 00 00 00 at entry on both
        machines (no BDOS entry is installed when MSXDOS.SYS is entered); the $0022 was the preceding $F37D's HL.
        🎯 **NOT A PUBLISHED CALL'S DEFECT (checked against this item's own readings, 2026-12-03):** after `$F37D` alone and
        after RDSLT alone zerobas has page 0 = RAM 3-0, as the CF-3300 (evidence/AE_dosstandin.out, the done markers).
        Every row with page 0 left on the BIOS ROM includes a `CALL $0005`, and in the order RDSLT, $F37D, $0005 it is
        the LAST call, the one that never returns -- so it is the state AFTER jumping into page-0 RAM at $0005: zeros
        there, then zerobas's own page-0 vectors from $0008 (p0_env_tab), where the CF-3300's page 0 holds what it holds.
        No correct MSXDOS.SYS calls $0005 before laying its page 0 (Microsoft's does, and boots). ➡️ TIER 6: what an
        execution into an unprepared page 0 meets; and the entry's DE = 1 / F = $44 (CF 0 / $42). Not pursued further
        unless a program is found that depends on it. (A first note this afternoon called it a published call's
        defect, TIER 3 -- wrong, corrected before it was committed.)
      📬 **RE-REPORTED 2026-12-13 (measured outside this repo), against the hypothesis above:** on a pinned build of
        tag cbios-disk-rom-4 -- not the live re-installed machine -- a stand-in MSXDOS.SYS calling $F37D, then $0005
        (with zeros at the entry, the reporter's own fault), then RDSLT is entered every 3.6 s (16 times in 60 s); on
        C-BIOS 0.34's disk build, with a byte-identical disk ROM, once. So the half-built-ROM hypothesis does not
        explain it, and the difference is on the main ROM / BASIC side. Still TIER 6: the $0005 call into an empty
        page 0 is the trigger; the reporter calls it low priority.
