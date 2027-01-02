- [x] **D-DISKRUN — The disk collection on both machines: 18 system disks reach MSX-DOS on the CF-3300**
      (Run 2026-10-21; Joost: "Disk test run".)
      🎚️ TIER 1 — happy path: booting a disk is the first thing a disk machine does.
      🤖 **AUTONOMOUS** — the CF-3300 settles every row; triage is black box (screens,
      CURLIN, PC, our own ROM's breakpoints), the software is RUN, never decoded.
      📏 [`diskcorpus_run.py`](../../probes/disk/diskcorpus_run.py) boots every image of the `disks`
      collection (Joost 2026-10-20: never `my_disks`, which is private; the tool refuses
      it; the collection's location is passed in, never written here) on the National
      CF-3300 and on zerobas's disk machine from a /tmp copy, 45 s throttle-off, then types
      FILES. 143 images (130 .dsk, 10 .di1/.di2, 3 .xsa; one "*.dsk" entry is a directory):
      | class | n | meaning |
      |---|---|---|
      | BOTH-RUN | 92 | both machines run the disk's program (NOT compared further: a Japanese and a European machine draw different screens) |
      | ZB-NOBOOT | 27 | the CF-3300 runs something, zerobas sits at its prompt |
      | FILES-SAME | 8 | both at the prompt, the same FILES listing |
      | FILES-DIFF | 9 | mostly NOISE (the banners' version numbers, 32- vs 40-column wrapping); real candidates: no-waste.dsk (zerobas lists none), facdemo3.di2 (1 against 41), kq.dsk (two missing at the end) |
      | ZB-ONLY | 6 | zerobas runs a program where the CF-3300 sits in direct mode (BREAKER: zerobas at line 10) -- read each |
      | FILES-EMPTY | 1 | |
      📏 **RE-RUN 2026-11-04, CACHED** ([`diskcorpus_20261104.out`](../../evidence/diskcorpus_20261104.out); Joost: *"Cache
      it, then re-run"*): diskcorpus_run.py's launches now go through the reference store
      (`cached_run`, the disk keyed by its bytes) and its JSON lives in ~/.cache/zerobas, not /tmp
      (the 10-21 one was lost there). 143 images in 123 s: **BOTH-RUN 118 (was 92), ZB-NOBOOT 1
      (was 27)**, FILES-SAME 11, FILES-DIFF 8, ZB-ONLY 4, FILES-EMPTY 1. Every non-match is a filed
      one: ZB-NOBOOT is GAUNT (closed 10-27, written for RAM in slot 3-2); ZB-ONLY are BREAKER
      (MSX2), TestameB and calculus (the CF-3300 crashes, 10-23) and ss-final (flips run to run);
      FILES-DIFF are mostly one listing line apart. 🔮 "close to 10-21 minus the 18 D-BOOTDATE
      disks" -- MISSED: 26 of the 27 ZB-NOBOOT now boot.
      📏 **RE-RUN 2026-12-23** ([`diskcorpus_20261223.out`](../../evidence/diskcorpus_20261223.out)), 144 images: no disk that
      the CF-3300 starts stays at our prompt. It found Fdd22 not starting: its program reads the BASIC ROM's byte at $401C
      and wants $90 or more ([`byte401c.out`](../../evidence/byte401c.out)); ours is pinned now. The two MemMan disks and Multiple end
      where the CF-3300 does. f1sp3d-2 is UNSETTLED by the sampling moment only (the same loop before and after).
      🔴 **CLASS A (18 of the 27 ZB-NOBOOT): the CF-3300 reaches MSX-DOS's `Enter date` and
      zerobas BASIC** -- including disks whose root directory holds NO system file at all
      (empty.dsk has no entries; almost_real.dsk's "directory" is art text). zerobas reads
      those directories CORRECTLY (FILES lists exactly what is there), and the BPBs are the
      test disk's (720 KB, F9) -- so it is not the FAT layer. Both machines enter the disk's
      boot code twice at $C01E (CF=0, then CF=1) identically (a breakpoint on our own call).
      ⚖️ The differential that places it: empty.dsk on the CF-3300 HARDWARE with zerobas's
      disk ROM fitted (`National_CF-3300_ZEROBASDISK`) ends in BASIC with `Type mismatch in
      0`; with the stock disk ROM, `Enter date`. So the divergence is in disk.rom's BOOT path
      (what the boot code is given, or calls, after step 7), not in C-BIOS or BASIC.
      📏 **PLACED (2026-10-21, black box, same CF-3300 hardware, stock disk ROM vs ours):**
      the boot code's BDOS $0F (open, FCB at $C0AB) fails identically (A=$FF; only HL
      differs, 00FF vs E46A -- and forcing HL=00FF on ours changes NOTHING, so not HL); no
      DSKIO beyond sector 0, no BDOS through $0005, nothing executed at $0100. Then the
      boot code jumps to **$4022** on both (page 0 already RAM) -- the published entry
      zerobas implements as BASENT ("start BASIC", D-DOSBASIC). 🔭 **A SECOND REFERENCE
      AGREES WITH THE FIRST** (Joost 2026-10-21: "Check another reference"): the VG-8020
      with a Philips NMS 1200 disk interface prints `Enter date (M-D-Y):` from empty.dsk
      too (🔮 "a CF-3300 quirk" MISSED). CHPUT is called, through an inter-slot call, with
      page 0 = the BIOS and page 1 = the disk interface (slots $F4): the DISK ROM prints
      it, in the BASIC environment. Answered with `1-1-90`, the NMS 1200 then starts Disk
      BASIC normally (banner, `Ok`, `PRINT 7*6` -> 42). **So: a stock disk ROM's $4022,
      entered by a boot loader that could not open MSXDOS.SYS, ASKS THE DATE (no clock on
      an MSX1) and then starts BASIC; zerobas's starts BASIC without asking.** The CF-3300
      prints the same prompt with Japanese text in the brackets.
      ➡️ D-BOOTDATE (filed above, measured) is the fix. After that: the other ZB-NOBOOT rows (DiscStation #32 A-D's own "Loading DS"
      loader, ROBOCOP, SirDan, xak2eng2, senigma), the FILES-DIFF candidates (facdemo3
      DONE: D-MEDIAID; facdemo1 DONE: D-COLOREQ; kq.dsk is the APPARATUS -- the CF-3300's
      FILES is slower and the T+6 capture caught it half done; given time it lists the same
      ([`kq_files_slow.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/kq_files_slow.out))), and the six ZB-ONLY.
      📏 **RE-RUN 2026-10-21 after D-BOOTDATE / D-MEDIAID / D-COLOREQ / D-RAMAD / D-SIDES** (zerobas
      only, against the first run's reference rows: `diskcorpus_run.py --reuse-ref`;
      [`diskcorpus_rerun.out`](../../evidence/diskcorpus_rerun.out), the 43 non-BOTH-RUN rows): BOTH-RUN
      19 (the 18 date-question disks, now asking on both), ZB-NOBOOT 8, ZB-ONLY 7, FILES-DIFF 7,
      FILES-SAME 1 (facdemo3), FILES-EMPTY 1. 🔮 "class A -> BOTH-RUN" HIT. ⚠️ Two of the BOTH-RUN
      are the HEURISTIC, not agreement: ROBOCOP (zerobas at the date question, the CF-3300 in the
      game -> D-BDOSBASIC) and xak2eng2 (zerobas CURLIN $4003, junk). And most FILES-DIFF rows are
      the CLASSIFIER: files_listed() reads the banners' version numbers (`1.0`, `0.1`) as file
      names. BREAKER is an MSX2 game (`SET PAGE`, SCREEN 8 pictures): both fail, not ours.
      📏 **ROBOCOP after D-BDOSBASIC slice 1 (2026-10-21):** the loader now matches the CF-3300
      call for call; the game it loads resets ~4 s later on zerobas (the boot code runs again),
      where the CF-3300 shows `TECLE [CONTROL] !` first and resets ~15 s on. ➡️ What the loaded
      game calls (published BIOS entries, the slot state) on both, registers only.
      📏 **THE MEMMAN CLASS (no-waste, megadoom, modedit; 2026-10-21):** the references stop
      in MemMan's installer (`No free segment for MemMan`; megadoom `Illegal function call
      in 8`). D-RAMAD fixed two documented cells it found unset, and the three STILL part
      ways ([`ramad_zb_after.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/ramad_zb_after.out)). ➡️ NEXT for this class:
      what memman.bin's BLOAD ,R reaches -- a breakpoint on the published BIOS / disk-ROM
      entries it calls (CALSLT, RDSLT, WRSLT, ENASLT, EXTBIO) on both machines, registers
      in and out; the software is never decoded.
      📏 **DONE (2026-10-22) -> D-MASTERS + D-BASENTRUN (fixed), D-HSTKE (filed).**
      [`slotcalls_probe.py`](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/slotcalls_probe.py)
      ([`slotcalls_nowaste.out`](../../evidence/slotcalls_nowaste.out)): no-waste's installer makes
      the SAME EXTBIO / ENASLT slot scan on both machines, then CALSLTs $4022 (BASENT) in the
      slot it reads from $F348 -- $87 on the CF-3300, C-BIOS's $C9 fill here (🔮 "the first
      difference is slot 3's expansion" MISSED: the scan agreed; the BC=$0300 / $0000 on the
      first EXTBIO did not matter). Filled ($F348 = this ROM's slot on every host), the call
      reached zerobas's BASENT, which re-ran disk INIT and AUTOEXEC.BAS: the same loop. Own
      disk ([`basent_autoexec.out`](../../evidence/basent_autoexec.out), an AUTOEXEC.BAS that
      counts its runs in RAM and calls $4022): CF-3300 1, zerobas 4. Planted hooks
      ([`basent_hooks.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/basent_hooks.out)): the CF-3300 keeps all four across
      $4022, zerobas wiped them. Text at HL ([`basent_ref1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/basent_ref1.out),
      [`basent_ref2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/basent_ref2.out), four forms): never run -- 🔮 MISSED
      twice. 🔧 basent_body: a third mark, 'B','B' (neither DOS_SIG nor DOS_TRY = a running
      program): no date question, hooks kept (the trampoline's second entry), and hk_auto
      skips AUTOEXEC.BAS once and clears it. Hosts: tests/test_bootdate.py (5 rows; knives
      K1-K3 cut 2 / 2 / 3), tests/test_ramad.py ($F348 row; knife cuts 4 of 5 -- the $FF host
      builds the table anyway). no-waste on zerobas now lands at a prompt once
      ([`basentrun_nowaste.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/basentrun_nowaste.out)); the CF-3300 also prints
      `No free segment for MemMan` -- through H.STKE ([`stke_memman.out`](../../evidence/stke_memman.out):
      memman points $FEDA at its own code just before the call), a hook zerobas never calls
      -> D-HSTKE.
      📏 **AFTER D-HSTKE (2026-10-22)**, the three disks
      ([`memman_class_after.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/memman_class_after.out),
      [`stke_when_zb.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/stke_when_zb.out)): no-waste and modedit print `No free
      segment for MemMan` and stop at the prompt, as on the CF-3300. megadoom still parts:
      the CF-3300 `Illegal function call in 8`, zerobas still RUNNING in line 7 at T45.
      ➡️ NEXT for megadoom: what its line 7 waits on (CURLIN stays 7) -- list lines 1-10 on
      zerobas (the screen only, never into the repo) and the slot calls it makes
      (slotcalls_probe.py), both machines.
      📏 **megadoom TRIAGED (2026-10-22) -> D-TXTTAB.** Listed on the CF-3300 (screen only):
      line 7 is the classic loader trick -- if PEEK(&HF677) is not &HD0, POKE it (and &HD000)
      and RUN its own loader file, so the program text moves to $D001. zerobas resets TXTTAB
      to $8001 at every NEW / LOAD, so the test never comes true and line 7 RUNs the loader
      for ever (CTRL+STOP cannot land; PC in READ / RESUME). The game itself is MSX2 (line 8
      `SCREEN7`): the CF-3300's `Illegal function call in 8` is the right end.
      📏 **UR-1 TRIAGED (2026-10-21): an MSX2 demo; both machines fail it, differently.**
      Its AUTOEXEC.BAS RUNs UR.BAS, whose line 30 is `BLOAD "...",R` of a machine-code
      loader; on the CF-3300 the machine then RESETS and boots again, round and round
      (the boot logo at T25, line 30 again at T40); on zerobas the loader comes back
      with `Missing operand in 30` and the program area is damaged (LIST hangs). The
      disk's files are MSX2-era (VDP / NPC / FM-PAC); not a BASIC divergence. 🎚️ TIER 6
      at most -- not pursued. (It did find the AUTOEXEC.BAS rule, D-BOOTDATE's addendum.)
      📏 **FULL RE-RUN 2026-10-22 after the day's disk fixes** (zerobas only, against 10-21's
      reference rows; [`diskcorpus_rerun2.out`](../../evidence/diskcorpus_rerun2.out)): BOTH-RUN 92 ->
      108, ZB-NOBOOT 27 -> 11, FILES-SAME 8 -> 10, ZB-ONLY 6 -> 5. Up: SirDan, megadoom, modedit.
      🔮 "nothing regresses" MISSED -- four rows BOTH-RUN -> ZB-NOBOOT, each read:
      **facdemo5** a REAL regression of D-BASENTRUN -- its boot code falls back to $4022 from the
      FIRST (Cy = 0) call, outside dos_handoff's DOS_TRY window, so $4022 took it for a running
      program and asked no date. Fixed: boot_call0 (disk/driver.asm) runs that call under DOS_TRY
      too; the date question is back. **f1sp3d-1** -> D-BDOSABS: its loader SETDTAs, then BDOS
      $2F RDABS 8 sectors; the CF-3300 reads them, the BASIC-side door answered $FF
      ([`f1sp3d_slotcalls.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/f1sp3d_slotcalls.out)). Fixed: $2F / $30 in
      bdos_more2's table (rdabs_body / wrabs_body). It now HANGS inside that call instead ->
      D-F37DSLOT. 10-21's "BOTH-RUN" for it was a hang the classifier read as running.
      **elite** gets FURTHER than on 10-21 (then: stuck at the DOS banner at T45; now: the game
      starts, then jumps to $0000 at T17.4 with RAM in page 0 -- MSX-DOS's warm boot -- and
      zerobas has none there, so it slides into $4022 and BASIC); **starsh2** unchanged at the
      prompt. ➡️ elite's warm boot and starsh2 after D-F37DSLOT.
      Hosts: tests/test_bdosbasic.py ($2F / $30 dispatch rows; the "not answered" row now uses
      $31), tests/test_bootdate.py (boot_call0's mark); knives cut both
      ([`bdosabs_knife.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/bdosabs_knife.out)).
      📊 **RE-SCORED 2026-10-23 after D-TPAP1 / D-TPAPTAIL / D-BOOTREGS** ([`diskcorpus_rerun4.out`](../../evidence/diskcorpus_rerun4.out)):
      BOTH-RUN **118**, ZB-NOBOOT **1**, ZB-ONLY 4, FILES-DIFF 8, FILES-SAME 10, FILES-EMPTY 2.
      elite, starsh2, f1sp3d-1, UR-1, senigma, facdemo5 and DiscStation #32 A-D now run (details
      in D-BOOTREGS). The one ZB-NOBOOT left is mania111_starquake.dsk, and the image is ALL
      ZEROS (no boot sector, FAT or directory -- the only image without $EB / $E9 at byte 0).
      The CF-3300 asks `Enter date ( - - ):` for it; zerobas starts BASIC. Not a program: filed
      here, not chased. ➡️ If it is ever taken up: does the VG-8020 + NMS 1200 ask too (the
      style split's authority), and what does the CF-3300 do with a blank but FORMATTED disk?
      📊 **RE-SCORED 2026-11-01, FULL (both machines; [`diskcorpus_full_1101.out`](../../evidence/diskcorpus_full_1101.out))**:
      BOTH-RUN 118, ZB-NOBOOT 1, ZB-ONLY 4, FILES-DIFF 8, FILES-SAME 11, FILES-EMPTY 1 -- every one of
      the 143 images in the class it had on 10-28 (🔮 HIT), across D-REREAD batches 7-11, D-G8OPCLOB,
      D-LPRTAB, D-BRKFRESH and D-USRSTRRES. 🔧 Apparatus: a `--reuse-ref` run wrote rows WITHOUT the
      reference fields, so every re-run leaned on the first full run's /tmp file; it was cleaned and
      the chain broke (`KeyError: 'ref_curlin'`). Re-run rows now carry ref_curlin / ref_pc /
      ref_mode / ref_files forward (probes/disk/diskcorpus_run.py), and this full run is the new base.
      📏 2026-10-23 (D-STEP7DATE's re-run, [`diskcorpus_rerun5.out`](../../evidence/diskcorpus_rerun5.out)):
      ss-final.dsk went FILES-EMPTY -> ZB-ONLY between re-run 4 and HEAD, independent of the ROM
      half (today's ROM does the same). The CF-3300 and re-run 4's zerobas stop at its own
      `FATAL ERROR  Not enough free memory found (at least 32kB)` under MSX-DOS; HEAD's zerobas
      passes that check and loads on. 📏 **BISECTED (2026-10-23, [`ssfinal_bisect.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/ssfinal_bisect.out)):**
      0b417fb3 stops at the error, 1c884267 -- D-TPAPTAIL (b), P1_BLIT made atomic -- runs on.
      Both return from the copy with the caller's interrupt state; the only change is that no
      interrupt lands INSIDE the page-1 copy now. So the program's outcome hangs on interrupt
      timing inside a BDOS transfer. [`ssfinal_probe.py`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/ssfinal_probe.py)
      ([`ssfinal_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/ssfinal_run.out); RAM and work area only, page 0 read only
      while it is the RAM slot RAMAD0 names): under the program, the CF-3300's page-0 RAM holds
      `00 00 00` at $0005, zerobas's still `JP $DEB2` -- different code paths from 10 s on.
      The program misdetects the CF-3300 itself ("Turbo-R", "V9958"). 🎚️ TIER 6 latent, not
      chased: what it measures is inside third-party code, and the black-box route is a
      reference measurement of interrupts DURING a BDOS disk transfer into page 1 (our own
      test program on a DOS disk: count JIFFY across a long random-block read with EI).
      📏 **calculus and TestameB (2026-10-23): THE CF-3300 CRASHES ON BOTH -- not ours.**
      [`screen_timeline.py`](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/screen_timeline.py) ([`calculus_timeline.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/calculus_timeline.out),
      [`testameb_timeline.out`](../../evidence/testameb_timeline.out)) and register samples
      ([`calculus_regs.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/calculus_regs.out), [`testameb_cf_regs.out`](../../evidence/testameb_cf_regs.out)):
      ~1-2 s after its program starts, the CF-3300's SP runs down through all of RAM, JIFFY and
      SCRMOD read $FF (the work area wiped), interrupts off, PC sweeping -- its "picture" was
      the name table read during the wipe. zerobas fails differently (calculus: the program's
      own loop at $0D73 with interrupts on, JIFFY moving, hooks untouched; TestameB: a loop at
      $06BE), so there is no reference behaviour to match. Noted on the way: calculus loads
      MSX-DOS + the program by ~11 s on the CF-3300 and by ~20 s on zerobas -- disk read speed,
      TIER 5 (the LOAD speed item).
      Next by class: ZB-ONLY BREAKER (MSX2, both fail) / mb (🙋), FILES-DIFF (mostly noise, see
      the first table).
      📏 **mb.dsk is not ZB-ONLY, it is a BOOT LOOP** (read 2026-10-23, already so on 10-22 --
      diskcorpus_rerun2.out has the same row): zerobas sits on C-BIOS's start-up screen ("Init
      ROM in slot: 0") and our INIT runs again every 208 ms -- the boot code is entered at
      $C01E with Cy = 0 each time with the same SP / AF, the floppy controller polled in
      between, no step 7, no $4022, no RAM clear (so not a reset). Not D-BOOTREGS: a build of
      9f818938 loops too, and so does HEAD without the step-5 DE / HL. The disk holds a
      standard-looking boot sector, AUTOEXEC.BAS and MOONBLAS.* (no MSXDOS.SYS); the CF-3300
      ends at its prompt.
      📏 **READ FURTHER (2026-10-23, [`mb_stack.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/mb_stack.out)):** the step-5 call
      NEVER comes back -- not to boot_call0, not to dos_handoff, not to C-BIOS's return
      address $F392 -- yet C-BIOS's ROM scan calls our INIT again for slot $87 page 1 (DE =
      $8704) with the SAME stack (SP $F2DC: $F392 / $F043 / $2467 / $8704 ...), every 208 ms.
      The boot code's only RAM write is one push (the instruction at $C04E). The stacks
      differ: the CF-3300 runs the boot code on SP = $C1FC with two returns into its ROM
      ($59FE, $5B35) and nothing above $C200; ours SP = $F2D6 with [boot_call0][the saved
      BASENT mark][boot_disk][C-BIOS's $F392]. 🔮 A build with the CF-3300's stack shape
      (SP := $C200, two returns into boot_call0, the mark in RAM) STILL LOOPED -- MISSED,
      reverted, not shipped. ➡️ Next: where the call at $C04E goes. A write-watch-armed
      `set_condition` fired 7 ms late, so log the PC at the call's own return address
      instead, or watch which of OUR entries (or C-BIOS's) runs between the push and the
      INIT re-entry.
      📏 **NARROWED (2026-10-23, [`mb_a8.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/mb_a8.out)):** 230 µs after the boot
      code's entry, code at **$E47E** (RAM, inside our SECTOR_BUF) writes $A8 := $F0 (pages 0 /
      1 = slot 0) on a stack unwound to C-BIOS's scan frame (SP $F2EC, return $F392); then our
      main ROM's cold start (init, $4010) runs and C-BIOS re-scans every slot. None of our
      disk-ROM labels and no page-0 BIOS entry runs in between. REFUTED, one run each, all by
      overriding at the $C01E entry: DE / HL, the CF-3300's stack shape, DRVINF ($FB21 / $FB22
      := 02 / $87) and a reference-shaped $F349..$F356 (its words are BUFFER POINTERS on the
      CF-3300 -- $DF93, 0, $EF95, $ED95, $EB95, 0, $F195 -- not the trampolines our gated
      build_drvtbl writes; that reading is worth a note on build_drvtbl either way).
      ➡️ Next: who CALLS $E47E -- a write watch on page 1 / page 2 RAM for a fake "AB" header
      (a boot loader that lets the BIOS's own ROM scan start it), and what the CF-3300's scan
      does after this boot code's step 5.
      ✅ **ANSWERED (2026-10-23, [`mb_5e10.out`](../../evidence/mb_5e10.out), [`mb_nms1200.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/mb_nms1200.out)):
      the boot code CALLs a FIXED DISK-ROM ADDRESS, $5E10** (breakpoints on every address
      $5DF8..$5E14, its return $C051 on the stack; DE = $7368, HL = $E646 on both machines). In
      our ROM $5E10 is the middle of basent_body, so it reaches bb_mark with L = 'F' (HL =
      $4246, not a mark), copies the restart trampoline to $E470 -- the "$E47E" above -- and
      restarts; INIT does not recognise the mark and boots again, for ever. And the REFERENCES
      DISAGREE about $5E10: on the CF-3300 it never returns either and the screen stays blank
      (SCREEN 1, a BIOS wait loop); on the VG-8020 + NMS 1200 BASIC starts and AUTOEXEC.BAS
      runs, ending `Illegal function call in 20`. The disk's boot sector is written for one
      disk ROM's internals; neither reference runs its program.
      🙋 **FOR JOOST:** zerobas's reboot loop is the worst of the three. Options: (a) pin a
      $5E10 entry that starts BASIC as the NMS 1200 does (AUTOEXEC.BAS runs), (b) as the
      CF-3300 does (a blank hang -- faithful to the disk reference, useless), (c) leave it and
      make only bb_mark robust (any entry there restarts BASIC once instead of looping). Not a
      style split, so not covered by the VG-8020 ruling.
      🏗️ **RULED BY JOOST 2026-10-27: (a), *"Start BASIC (NMS 1200)"*** -- pin a $5E10 entry
      in disk.rom that starts BASIC as the NMS 1200 does (AUTOEXEC.BAS runs). ➡️ Next:
      measure the NMS 1200's state at BASIC's start after that call (registers, the work
      area, which disk is current) black-box, then the pin -- price the $5E10 neighbourhood
      against check_disk_walls first.
      ✅ **SHIPPED 2026-10-27.** 📏 [`mbtime_probe.py`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/mbtime_probe.py) -> [`mbtime_run.out`](../../evidence/mbtime_run.out): the NMS 1200 shows
      its banner at T6 and AUTOEXEC.BAS's `Illegal function call in 20` by T9 -- NO date
      question; the CF-3300 a blank screen; zerobas C-BIOS's start-up screen, looping. 🔮 HIT
      on all three. Nothing new was needed: under boot_call0's DOS_TRY mark basent_body is
      the boot-loader restart ('B','D'), which asks the date only with no AUTOEXEC.BAS. So
      $5E10 is pinned (disk/kernel.asm, `ds $5E10 - $` + `mb_5e10: jp basent_body`, 22 B
      of the free run before $5FE5; disk free 799 -> 796 B). After: zerobas ends where the
      NMS 1200 does ([`mbtime_after.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/mbtime_after.out)). Gate: boot5e10-acceptance ([`disk_probe_5e10.py`](../../probes/disk/disk_probe_5e10.py):
      our own disk, boot code `CALL $5E10`, AUTOEXEC.BAS `10 PRINT "AX";5`; EU / ZB `AX 5`,
      [`boot5e10_gate.out`](../../evidence/boot5e10_gate.out)). 🔪 K-MB1 ([`mbpin_knife.py`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/mbpin_knife.py)): kernel.asm back to HEAD -> ZB `no AX`,
      DIVERGES, all five restored ([`mbpin_knife.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/mbpin_knife.out)). Docs: concepts/disk.md.

      📏 **UR-1.dsk, MEASURED 2026-11-07 -- IT DEPENDS ON WHAT THE REFERENCE'S H.READ HL POINTS AT**
      (sdsboot_probe.py SDS_IMG / SDS_TRANS / SDS_ENTRY / SDS_STACK: PC values, registers and
      stack words only -- no ROM byte, no game byte; [`ur1_trans_zb.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/ur1_trans_zb.out), [`ur1_trans_cf90.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/ur1_trans_cf90.out),
      [`ur1_8500_cf.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/ur1_8500_cf.out), [`ur1_8507_cf.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/ur1_8507_cf.out), [`ur1_8507_zb.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/ur1_8507_zb.out), [`ur1_rst8_zb.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/ur1_rst8_zb.out)). Its BLOAD,R code ($8500)
      installs a handler at $8507 on **H.READ ($FF07, the prompt hook)** and returns. The
      CF-3300 calls it at each prompt (~24 / 50 / 75 s) with HL = $7685 / $7683 / $7680 and DE =
      $6FB6 / $7612 / $7346 -- ADDRESSES IN ITS OWN BASIC ROM -- and the handler's `RST 08h`
      (SYNCHR) on HL succeeds. zerobas calls it with HL = DE = BC = $000B: SYNCHR fails, the
      error prints the prompt, H.READ calls the handler again, a stack word leaks per round,
      and the stack runs over the hooks at 33 s (H.TIMI -> $6132, H.ERRO -> $7801, mid-routine
      here) -- the reset the collection saw. (The "BOTH-RUN" before 2026-11-07 was the
      classifier, diskcorpus_rescore.out.)
      ✅ **AND IT IS AN MSX2 TITLE -- OUT OF SCOPE (Joost, 2026-11-07: "isn't UR-1 MSX2
      anyway?").** On the Philips NMS 8250 (MSX2) it runs in **SCREEN 8** -- an MSX2-only mode
      -- at line 30, stable at 45 and 90 s ([`ur1_nms8250_45.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/ur1_nms8250_45.out), [`ur1_nms8250_90.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/ur1_nms8250_90.out)). The CF-3300
      does NOT run it either: it jumps to $0000 at 24 s and comes back every ~25 s
      ([`ur1_trans_cf90.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/ur1_trans_cf90.out), TRANS 0000 from FFB7) -- an MSX1 rebooting on an MSX2 program,
      which the collection's one-sample class read as "running". ~~🙋 the H.READ HL question~~
      withdrawn: there is no MSX1 behaviour to match. Same standing as BREAKER (MSX2, both
      fail). 🔴 Lesson: run a NOBOOT disk on an MSX2 too before tracing it.
      📏 **GAUNT.DSK, THE SAME DAY: THE CF-3300 DOES NOT RUN IT EITHER.** At 15, 20, 45 and 90 s
      the CF-3300 shows its BOOT LOGO ("MSX system version 1.0", SCREEN 1) with CURLIN = 0
      ([`gaunt_cf_45.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/gaunt_cf_45.out), [`gaunt_cf_90.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/gaunt_cf_90.out)) -- it never reaches the game; the collection's "ref
      RUNNING" was CURLIN = 0 during the logo (not $FFFF: a SECOND blind spot of the one-sample
      class, beside the hook-PC one fixed today). The NMS 8250 (MSX2) runs it: a BASIC loader in
      SCREEN 2 at 30 s, the game's own code by 60 s ([`gaunt_nms8250_30.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/gaunt_nms8250_30.out)). zerobas resets after
      the boot code's `$4022`. With no MSX1 disk reference that runs it, GAUNT is not a
      divergence to chase here; same standing as UR-1 and BREAKER. 📏 So the collection's
      ZB-NOBOOT rows (2026-11-07) are both disks the CF-3300 cannot run.
      ✅ **THE LOGO HALF, DONE (2026-11-07):** diskcorpus_run.py's is_logo() -- every non-blank
      row one of the boot logo's -- makes a row "booting", not RUNNING, live and in the stored-row
      re-score. Re-scored ([`diskcorpus_rescore2.out`](../../evidence/diskcorpus_rescore2.out)): Seedofda, UZIX and quinpl BOTH-RUN ->
      ZB-ONLY (the CF-3300 on its logo at the sample). ➡️ NOT settled: a BLANK text screen
      with CURLIN 0 still reads RUNNING (zerobas's Seedofda / quinpl rows, the CF-3300's GAUNT
      row) -- CURLIN 0 is also the work area before BASIC sets it. Settle it with a later
      sample per row or a published "BASIC is up" cell, not a guess.
      ✅ **SETTLED AS A CLASS OF ITS OWN (2026-11-11): UNSETTLED** ([`diskcorpus_unsettled.out`](../../evidence/diskcorpus_unsettled.out)).
      diskcorpus_run.py's is_unsettled() -- a blank S0/S1 screen, CURLIN 0, the PC in ROM --
      is reported as itself, never RUNNING; a row that kept NO screen is never read as blank.
      🔴 **AND THE REFERENCE'S SCREEN HAD BEEN LOST FROM EVERY RE-RUN:** rerun_zb carried the
      reference's CURLIN / PC / mode / files but not ref_text, so is_logo / is_unsettled saw no
      reference screen at all in diskcorpus_f37.json; now carried, and `--rescore JSON
      [--rescore-ref FULL_JSON]` re-classifies stored rows offline. The latest run re-scored:
      **BOTH-RUN 117 -> 97, UNSETTLED 20** -- twenty "both run" rows rested on a blank screen.
      Re-run with a third sample at 120 s (predicted: most settle -- MISS): 18 still
      UNSETTLED, 2 ZB-ONLY (TestameB, quinpl). Most of the 18 sit with BOTH PCs in their disk
      ROMs for 120 s on a blank screen (the ic* set: $761B on the CF-3300, $7AAC here) --
      agreement on waiting, likely data disks of multi-disk sets, not a program running.
      ➡️ Next: per row, what a USER sees (a key, a disk swap) -- not another sample. The PC
      rule's own gap, filed here: under MSX-DOS page 0 is RAM, so a PC of $0005 (the BDOS
      jump) is a running DOS program, not ROM (the xak rows of the older full run).
      📏 **ZEROBAS-ONLY RE-RUN AFTER D-ROBOREG (2026-11-13, [`diskcorpus_20261113b.out`](../../evidence/diskcorpus_20261113b.out), against
      the same day's reference rows):** BOTH-RUN 92 -> 97, ZB-NOBOOT 3 -> 1 (UR-1 alone, 🔮 HIT),
      UNSETTLED 22 -> 19 (xak2eng3 / 4 / 5 now BOTH-RUN -- the page-1 bounce fix), and ONE row
      worse, facdemo3 FILES-SAME -> ZB-ONLY (🔮 "no row worse": MISS) -- filed under
      D-BD2FRAGILE, a layout-sensitive program, not a wrong value. 🔴 **WRONG -- IT WAS A WRONG
      VALUE (D-DRVCOUNT, fixed the same day):** DRVINF ($FB21) read 3 under Disk BASIC, the
      CF-3300 2. D-DRVINT (11-08) made our disk INIT write the drive count there, and main's
      slot scan then `inc`ed the same cell (it is also main's DISKSLOT_OK): 2 + 1. Main now
      turns 0 -> 1 and $FF -> 0 and keeps a count the disk ROM wrote (basic/islands.asm; every
      reader tests nonzero only). facdemo3 FILES-SAME again ([`facdemo3_run5.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/facdemo3_run5.out), 🔮 HIT, and
      DRVINF 02 87, [`facusr_run9.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/facusr_run9.out)). D-DRVINT was measured under MSX-DOS only; the new
      **`make drvinf-acceptance`** ([`disk_probe_drvinf.py`](../../probes/disk/disk_probe_drvinf.py)) reads it from Disk BASIC: unfixed 3 vs 2
      FAIL ([`drvinf_run1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/drvinf_run1.out)), fixed PASS ([`drvinf_run2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/drvinf_run2.out)).
      📏 **RE-RUN AFTER THE DAY'S FIXES (2026-11-13 evening, after D-IFFREAD; zerobas only against
      the morning's reference rows, [`diskcorpus_iffread.out`](../../evidence/diskcorpus_iffread.out)):** BOTH-RUN 98, **ZB-NOBOOT 0**,
      FILES-SAME 11, UNSETTLED 19, ZB-ONLY 5 -- two rows up, none down (🔮 "no row worse": HIT):
      **UR-1.dsk ZB-NOBOOT -> BOTH-RUN** (ZB-NOBOOT since 11-07; which of the day's fixes did it is
      not isolated -- D-ROBOREG's bounce / SAVSTK / USR, D-DRVCOUNT, D-TAPEBIOS, D-IFFREAD all
      landed before this run) and facdemo3 ZB-ONLY -> FILES-SAME (D-DRVCOUNT).
      - [x] **diskcorpus_run.py's "last sample" sorts tags as STRINGS** -- 🎚️ APPARATUS — `sorted(t
            for t in caps)` puts `T120` before `T45`, so the 2026-11-11 third sample at 120 s was
            never the one read as last: that row set's UNSETTLED reading rests on the 45 s sample.
            Sort by the number. ✅ 2026-12-24: sorted by the number.
      📏 2026-11-25 (after D-DISKROMHOST step 4 (b) HOOK_SLOT and (c) the H.RUNC claim, 0f5e72f1f;
      [`AE_s4_diskcorpus.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s4_diskcorpus.out)): BOTH-RUN 99, FILES-DIFF 8, FILES-EMPTY 2,
      FILES-SAME 11, UNSETTLED 17, ZB-ONLY 6 -- no row down; YOUMAKOR, xak2eng3 / 4 / 5 UNSETTLED -> BOTH-RUN; TestameB
      UNSETTLED -> ZB-ONLY (the CF-3300 crashes on it, above).
      📏 2026-11-26 (D-DISKREREAD slice B, after a89a93d15; [`AE_apB_diskcorpus.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_apB_diskcorpus.out)):
      every class as slice A's ([`AE_apA_diskcorpus.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_apA_diskcorpus.out)) but **YOUMAKOR BOTH-RUN -> UNSETTLED**,
      re-run twice: deterministic. A 10..90 s timeline, both builds and the CF-3300 (modes only): zerobas sits at
      `A>M` in SCREEN 0 and moves to a blank SCREEN 1 loop between 45 and 50 s on slice A
      ([`AE_apA_youm_zb.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_apA_youm_zb.out)), between 40 and 45 s on slice B
      ([`AE_apB_youm_zb.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_apB_youm_zb.out)) -- the same loop, so the flip is the 45 s sample's
      PHASE; the CF-3300 is in SCREEN 2 from 20 s on ([`AE_apB_youm_ref.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_apB_youm_ref.out)).
      - [x] **YOUMAKOR.DSK: M.COM takes ~45 s to start under zerobas's MSX-DOS and then stays on a blank SCREEN 1**
            -- 🎚️ TIER 1 — the CF-3300 shows its SCREEN 1 stage at 10..15 s and SCREEN 2 from 20 s. Both the load
            time and the stall are zerobas's; where it waits (which BDOS call, which file) is not measured yet.
            📏 **MEASURED (2026-12-02, after D-COPYSLOW, zerobas only -- BDOS / BIOS-call watches, no reference PC):**
            (1) THE LOAD: COMMAND.COM reads M.COM with ONE random block read (BDOS $27, DTA $0100) from 7.56 to 25.29 s --
            17.7 s, the whole of the wait at `A>M` (it ended at ~45 s before D-COPYSLOW). (2) THE STALL: M.COM then calls
            CHGMOD with **A = 5** (25.552 s, through CALSLT) -- an MSX2 mode number -- and zerobas lands in SCRMOD 3, a
            screen of "D" cells, its PC in a loop; the CF-3300 is in SCREEN 2 from 20 s. M.COM reads neither $002D nor
            EXBRSA ($FAF8) around that call. SCRMOD 3 for CHGMOD 4..$80 is the VG-8020's table (D-INITEDGES part 2,
            docs/bios/TOTEXT.md) and zerobas EU follows it; what the CF-3300's CHGMOD does with A = 4..7 is NOT measured
            (a first try typed a POKE'd LD A,n / CALL $005F / JR $ at 16 s and changed nothing on any machine, A = 3
            included -- the probe failed, nothing read from it). Next: CHGMOD 4..7 on the CF-3300 and the VG-8020 through
            the probes/bios/spec harness (a CHGMOD contract row, D-BIOSCONTRACT2), then whether YOUMAKOR's SCREEN 2 is
            the CF's answer to A = 5; and the 17.7 s load against the CF's (its FDC command count, no PC). The VG-8020 +
            NMS 1200 shows a blank SCREEN 0 for this disk at 10..60 s (screen only).
            📏 **CHGMOD MEASURED ON THE CF-3300 (2026-12-02, XINIG on the `cf3300` row,
            [AE_xinig_cf.out](../../evidence/AE_xinig_cf.out)):** SCRMOD and R#0-R#7 after CHGMOD are the VG-8020's and
            zerobas's for A = 0..4, $7F, $80 (SCREEN 3), $81, $FE, $FF (SCREEN 0). 🔮 "the CF maps 4+ to SCREEN 2": MISS.
            So the CF-3300 would give SCREEN 3 for A = 5 too, and its SCREEN 2 means M.COM passes ANOTHER value there:
            what it bases A on differs between the machines. Not $002D / EXBRSA (unread); one known machine difference
            is the VDP -- TMS9929A (50 Hz) in zerobas's machine, TMS99X8A (60 Hz) in the CF-3300's. Next: which RAM
            cells / ports M.COM reads between its load (25.29 s) and the call (25.55 s), zerobas only.
            📏 Its work-area reads in that window (zerobas only): the CALSLT helpers, SCNCNT, EXPTBL, JIFFY, H.TIMI,
            $F771 / $F772, slot 0's subslot flag -- none a version or VDP test; A = 5 then comes from its own data, which
            the corpus runs as a black box (not decoded). 🅿️ Parked there. The LOAD's 17.7 s is filed on its own:
            [D-COMLOAD](../done/D-COMLOAD.md) (a 53 KB .COM: CF-3300 7.75 s, zerobas 19.26 s).
            ✅ **FIXED 2026-12-24.** The screens agree with the VG-8020 and the CF-3300 from 12 s on; R#0 was $01 here and $03 there. The
            program calls WRTVDP with values it takes from $FFE7 (RG8SAV). An MSX1 writes nothing above $FFD8 at start-up: the hooks are
            filled to $FFC9 on the VG-8020, to $FFD8 on the CF-3300 and three MSX2 machines. Ours filled $C9 to $FFE7 and cleared to $FFFD.
            The fill in cbios/src/main.asm (`init_ram`) now ends at $FFD8, and an MSX1 leaves the cells above it alone. Probe:
            [hookfill_probe.py](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/hookfill_probe.py).
      📏 2026-11-26 (D-CONCOL, the BDOS console column rule): **calculus.dsk ZB-ONLY -> FILES-DIFF**, reproduced alone
      ([AE_concol_calc.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_concol_calc.out)). It NEVER ran on zerobas: before the change zerobas was still at "Loading CALCULUS ..." at
      45 s (the CF-3300 has loaded by 20 s and waits at its program's prompt) and FILES then showed a garbage SCREEN 1;
      after it, zerobas passes the loading sooner and lands on a garbage SCREEN 0. Bisected to the column RULE (not the
      DIRIO path, not the stack depth -- a JP-tail with the old depth reads the same).
      - [x] **calculus.dsk: its own boot loader (no MSXDOS.SYS -- the boot sector loads CALCULUS.COM through $F37D
            under BASIC) fails on zerobas, and the BDOS column counter changes HOW** -- 🎚️ TIER 1 — a lead: the
            column rule was measured under MSX-DOS (BDOSXL); under BASIC's $F37D it is not measured. Measure $F237 and
            the $F37D console calls this loader makes (RAM cells, the calls' registers) on both machines.
            📏 SAME DAY, after D-DSKIOCYL (DSKIO answers 2 past the last cylinder): back to ZB-ONLY, and now FURTHER
            than ever -- zerobas loads the program, which prints its own "* FATAL ERROR *  Not enough TPA-memory (at
            least #0000)  press any key to retry" ([AE_dskiocyl_calc.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_dskiocyl_calc.out)). So the loader also reads past the disk's end
            (it took 8 as something else), and the program then judges the TPA by a cell zerobas fills differently
            under this boot (no MSXDOS.SYS: $0006? the disk ROM's $4030 / HIMEM?). Next: read which RAM cells it
            consults (RAM reads only) on both machines.
            📏 2026-12-02 (the batch's disk corpus after D-CTLOUTPUT + D-WRBLK0STALE, [AE_ctlw0_diskcorpus.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_ctlw0_diskcorpus.out), against this
            morning's [AE_cs4_diskcorpus.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_cs4_diskcorpus.out)): every row the same but **calculus.dsk FILES-SAME -> ZB-ONLY** (🔮 "no row
            worse": MISS). Bisected in an isolated instance: 21df0429b FILES-SAME (twice), 6d41e1e72 (D-CTLOUTPUT) ZB-ONLY.
            NOT the new check running: guarding the call with DISKVE's high byte, then with page 0's slot (no call at all
            under BASIC), left it ZB-ONLY -- both reverted. The SCREEN is the same on both builds -- "Loading CALCULUS ..."
            at 10 / 20 / 45 s (evidence/screen_timeline.py@3934b4f4d, zerobas only): the program never loads on either; only where
            zerobas sits when the corpus types FILES moved (the RAM program, not BASIC's prompt). A class change of a row
            that already fails, not a new failure; the row has flipped between these two classes before (diskcorpus_full_1101,
            _dskib, _bootctrl ZB-ONLY; _bp0 .. _cs4 FILES-SAME). Left with the loader's own item above.
            📏 2026-12-02, later (the batch's disk corpus after D-WPFILE S4, D-EMPTYDRV, D-DISKCARVE, cc_basic and
            D-FULLWRITE, [AE_fw_diskcorpus.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fw_diskcorpus.out), against [AE_wps123_diskcorpus.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_wps123_diskcorpus.out)): every row the same but
            **calculus.dsk ZB-ONLY -> FILES-SAME** -- back again (🔮 "the same tally": MISS by this row). Not a fix: the
            same class flip as above, on a program that never loads; the loader item stands.
            📏 **2026-12-24, the screens and the BDOS calls**: the loader's calls are the VG-8020's (block read $27, DTA $0100). Then the
            CF-3300 ends with SCRMOD 255 and a garbage screen, as ours does; the VG-8020 + NMS 1200 restarts once and then shows the
            program's own start text. So ours is as one reference and not as the other. ss-final.dsk has the same loader text and is
            the clearer case (below): take that one first.
      - [x] **ss-final.dsk: restarts for ever at its "Loading" line; both references get to the program's start text** -- 🎚️ TIER 1 —
            📏 2026-12-24: BDOS $09, $0F, $1A (DTA $0100) and $27 are the references' on ours, with the same registers. The references go
            on in the loaded program without another BIOS or BDOS call for 7 s. Ours calls $0000 0.8 s after the read (SP $D804, page 0
            in the main ROM), restarts and does it all again, every 4.2 s.
            With the parts swapped: our BIOS and BASIC with a real disk ROM reach the start text, a real CF-3300 BIOS with our
            disk ROM does not. So the disk ROM is the half to look at. PARKED: following the loaded program up to its reset
            (its registers, code or calls) is not allowed, in small steps either.
      📏 **2026-12-02 (after D-COPYSLOW steps 2-4, 7dfde361d; [AE_cs4_diskcorpus.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_cs4_diskcorpus.out), against the 11-28 row set
      [AE_s1a_diskcorpus.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s1a_diskcorpus.out)):** BOTH-RUN 101 -> 99, two rows down, none up (🔮 "no row worse": MISS) --
      frayeng2.xsa BOTH-RUN -> ZB-NOBOOT and f1sp3d-2.dsk BOTH-RUN -> UNSETTLED, each reproduced alone and both still so
      with step 4 reverted (not step 4).
      - [x] **frayeng2.xsa: crashes after its last disk read; both references run it** -- 🎚️ TIER 1 —
            bisected over the ROM commits since 3893d563e in an isolated instance (tools/agent_wt.py; last good 5d91961d4).
            Black box, zerobas only ([AE_fray_s3race.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fray_s3race.out), [fray_calls_probe.py](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/fray_calls_probe.py)): both builds make the SAME 146
            BDOS / DSKIO calls with the same registers in and out and the same timestamps, and the same 140 FDC commands, to
            14.276 s; RAM then differs only by timing. The PC traces split at the return from the last absolute read
            (P1_BLIT -> the caller) by a few instructions -- S3's added work on the way out -- and the game's own code then
            takes another branch: on c25c9cb97 it goes on (SETDTA $F400, ABSREAD sector 0 twice, SETDTA $5000), writes
            $EFEE / $EFEF and calls $4010 with garbage registers (return address $FFFF), SCRMOD 255 -- a crash; on 5d91961d4
            it sits in a loop at $D0xx in SCREEN 0. NEITHER is the CF-3300's: it is in SCREEN 1, running from RAM, at 10..45 s
            (evidence/screen_timeline.py@3934b4f4d). So the loader measures something time-dependent (an interrupt or JIFFY count
            across the load?) and zerobas's disk path is far enough from the CF's speed that one side of the race is
            missed either way; the 11-28 BOTH-RUN was the classifier's, not the CF's state. Next: which RAM cells the game
            reads between 14.27 and 14.30 s (read watchpoints on $FC9E JIFFY, the VDP status reads -- RAM / I/O only), on
            zerobas; the CF-3300 side only as screen and RAM, never a PC.
            📏 **MEASURED (2026-12-02, zerobas only, both builds in an isolated instance):** the window 14.25..14.40 s
            reads the SAME things with the SAME values -- the slot register, the VDP status ($84 at each interrupt, $04 at
            the game's poll at 14.3143) -- and NOT JIFFY, not $EFEE, not any of the bytes the 14.3 s RAM dumps differ in
            ($F076, $F082, $F1D1, the hook-area bytes). What differs is WHERE the interrupt lands: 14.29132 vs 14.29131 s,
            a few instructions apart, after which the good build keeps polling at its RAM $4F65 and the other leaves the
            loop on the first poll. A cycle-level race inside the game's own code, not a value zerobas returns. Its
            crash path ends in a runaway stack (descending $E3E4 words from $F040 down through $EFE0 at 19.52 s, the
            game's PC $E4E2) -- P1_BLIT at $EFFE is overwritten AFTER the crash, not its cause. 🅿️ No zerobas defect
            found; the CF-3300 runs it in SCREEN 1 and neither zerobas build does, so the row stays a D-DISKRUN failure
            to revisit when the disk path's timing moves closer to the CF's. 📏 SAME DAY, after D-DOSDRVBX (82c1923e6;
            [AE_dbx_diskcorpus.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_dbx_diskcorpus.out)): frayeng2 ZB-NOBOOT -> BOTH-RUN again, every other row as AE_ctlw0 -- the race's other
            side, a few cycles moved by an unrelated change; not a fix (🔮 "no row changes": MISS by this one). Probes: [fray_race_probe.py](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/fray_race_probe.py) /
            [fray_write_probe.py](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/fray_write_probe.py) (read / write watchpoints, zerobas only).
            🔴 **2026-12-24: NOT A RACE.** With a reset 13..168 ms after power-on, which moves the disk's phase, the CF-3300 and the VG-8020 +
            NMS 1200 run the game in 8 of 8 tries each and zerobas crashes in 8 of 8. All three make the same BDOS and DSKIO calls to the
            last one (function $2F, sectors $B5-$BA to $6C00), and the blocks the game loaded and the registers at its return are the
            CF-3300's. After that ours goes into the game's loop at $624E-$62AC, which neither reference reaches in 12 s, and leaves
            it through `ret z` at $62AC with 0 on the stack. So the game decides differently in the first 0.3 s after that read.
            Next: on zerobas only, which cells and ports it reads there. Logging those reads on the references is out: the range
            holds their slot-switching code.
      - [x] **f1sp3d-2.dsk: BOTH-RUN -> UNSETTLED** -- 🎚️ TIER 1 — reproduced alone (zb S0 pc=$2447). ✅ **NOT A
            REGRESSION (2026-12-02): A SAMPLING PHASE.** Bisected (isolated instance) to 5d91961d4 (step 3 S1 + S2); but
            the SCREEN 1 name table ($1800) on the last good build 8c2d30de3 AND on 5d91961d4 holds the program's own
            "PLEASE SET DISK A / AND PUSH SPACE KEY" at 10 / 20 / 45 s -- the CF-3300's screen -- and both wait for the key;
            only the sample's PC moved (the game's RAM loop on one build, the BIOS key wait on the other), which is what
            the classifier reads. The corpus row's blank screen is the classifier reading SCREEN 0's table: SCRMOD is 0 on
            zerobas, 1 on the CF-3300, because hrunc_h CALSLTs the host's start-up-screen routine (INITXT on zerobas EU,
            as the VG-8020 + NMS 1200; SCREEN 1 on the Japanese machines -- D-DISKROMHOST step 2b) and the game then sets
            its SCREEN 1 on the VDP directly. By design; nothing to fix. (evidence/screen_timeline.py@3934b4f4d with the $1800
            table forced; a zerobas-only BIOS-call watch: CALSLT IX = $006C from calbak, called by hrunc_h.)
            📏 2026-12-02, later ([`AE_b2_diskcorpus.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_b2_diskcorpus.out), the batch D-FULLWRITE (3)/(4) .. D-SETRNDR36): UNSETTLED again,
            twice alone (zb PC 9287 both times) -- the same sampling phase; every other row as the last run (🔮 "no row
            worse": MISS by this known flipper only).
      📏 **CORPUS AFTER D-FOREIGNBASIC's PINS (2026-12-03)** -- [`AE_fb_diskcorpus.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fb_diskcorpus.out) against [`AE_b5_diskcorpus.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_b5_diskcorpus.out): BOTH-RUN
        100 -> 99, UNSETTLED 15 -> 16. Three rows moved: f1sp3d-2 UNSETTLED -> BOTH-RUN; FSA1GT2.DSK and UR-1.dsk
        BOTH-RUN -> UNSETTLED (zerobas now ends on a blank SCREEN 0), deterministic ([`AE_fb_dc_recheck.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fb_dc_recheck.out)). Bisected in an
        isolated instance ([`AE_fb_dc_bisect.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fb_dc_bisect.out)): NOT D-CALSLTSTACK (0e4731ec runs) -- D-FOREIGNBASIC step 1a,
        NEWSTT pinned at $4601 (49659099), which moved var_name_key and what follows by 14 B.
          FSA1GT2.DSK -- the FS-A1GT's (turbo R) system disk: its loader CALBASes $4601 (NEWSTT) 414 times on two RAM texts,
            `:CALL KANJI0:...` and `:CALL SYSTEM` (a breakpoint on our own $4601: [`AE_fb_gt2_newstt.out`](../../evidence/AE_fb_gt2_newstt.out)), and expects
            it to RETURN. Before the pin $4601 was the middle of var_name_key and the run was luck (zerobas then ended in
            SCREEN 2 where the reference is in SCREEN 1); now it is our NEWSTT, which assumes SP at statement level
            (SAVSTK) as a handler's exit has it. ➡️ OPEN: what MS-BASIC's NEWSTT does when CALLED on a RAM text
            (returns at its end? on CALL's error?) -- measure on the VG-8020 before changing ours. A turbo R title.
          UR-1.dsk -- no NEWSTT call (an empty breakpoint log); the MSX2 demo ruled out of scope (above, 2026-11-07),
            whose run depends on an address H.READ's HL points at -- any code shift moves it.
      📏 **RE-RUN 2026-12-20** (zerobas against the 11-13 reference, 144 images): BOTH-RUN 97, FILES-DIFF 7, FILES-EMPTY 2,
        FILES-SAME 11, UNSETTLED 17, ZB-NOBOOT 1, ZB-ONLY 8 (11-13: 97 / 8 / 2 / 10 / 19 / 1 / 6). Better: SNATCHE1-3
        UNSETTLED -> BOTH-RUN, calculus and facdemo3 ZB-ONLY -> FILES-SAME. Worse, each to be read: Fdd21.dsk BOTH-RUN ->
        ZB-NOBOOT; FSA1GT2 and SirDan BOTH-RUN -> UNSETTLED; modedit FILES-SAME -> ZB-ONLY; no-waste FILES-DIFF -> ZB-ONLY;
        Seedofda and TestameB UNSETTLED -> ZB-ONLY; UR-1 ZB-NOBOOT -> UNSETTLED (the MSX2 demo, out of scope).
      - [x] **Fdd21.dsk: BOTH-RUN -> ZB-NOBOOT (reset about every 3.2 s)** -- ✅ **FIXED in C-BIOS's RAM probe**
            (cbios-repack/chkram-keep.patch; [CHKRAMKEEP_run.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/CHKRAMKEEP_run.out)). The loader reads its
            program to $B000 with DSKIO (both machines alike), then jumps to $7000 and runs up through the empty RAM: each
            $FF is RST $38, so the ISR runs once per byte (a breakpoint at $0038: the interrupted PC climbs $7001, $7002, ...
            on both machines). C-BIOS's chkram had left $F0 at every RAM page start; at $8100 that is RET P, which popped
            $FFF0 and ran into C-BIOS's zeroed $FFxx, then $0000. The CF-3300 and VG-8020 leave those cells $FF. Now ours
            reaches $B000 and sits in SCREEN 3 as the CF-3300 does. ❓ Why it ran on 11-13 is not known: v0.31's chkram
            has the same probe, so the rebase is not it.
      - [x] **modedit.dsk FILES-SAME -> ZB-ONLY, no-waste.dsk FILES-DIFF -> ZB-ONLY: one bug, a regression of D-MOTORTIMI**
            -- ✅ **FIXED** ([TIMIRERUN_run.out](../../evidence/TIMIRERUN_run.out)). Both AUTOEXECs BLOAD MemMan's installer,
            which calls $4022 on a machine with no mapper. BASENT from a running program keeps the hooks, then main reruns
            every cartridge INIT; since the motor's switch-off chains H.TIMI (8c847a42b), that INIT copied H.TIMI -- its own
            claim by then -- into TIMI_SAVE, and the first interrupt after the restart recursed through ms_timi until SP
            reached $F3xx. INIT now leaves TIMI_SAVE alone when H.TIMI already names ms_timi. Both disks print MemMan's
            "No free segment" line after the restart, as the CF-3300 does. (openMSX's get_screen throws on the cursor cell
            the repack machine shows at that prompt; the probe reads the name table from VRAM.)
      - [x] **SirDan.dsk BOTH-RUN -> UNSETTLED: the program's own fault, which the CF-3300 survives by its ROM's bytes** --
            🔭 NOT FIXABLE CLEAN-ROOM (read 2026-12-20). The program runs with all four pages in RAM and its own $0038 handler,
            stack at $235C in page 0. Its handler switches pages 0 / 1 to the BIOS and calls H.TIMI there (SP $2342): the
            RST $30's return address goes onto ROM and is lost, so CALLF takes its inline bytes from whatever the BIOS ROM
            holds at $2340. Both machines take this path once (a breakpoint at H.TIMI with SP < $4000: CF-3300 36.879 s,
            ours 21.170 s); neither comes back to the program's return address $DCA7. Ours lands on $00F8 and resets; the
            CF-3300 carries on (CURLIN 170, SCREEN 3) on what its own ROM bytes there make of it. Matching that would mean
            reading reference ROM bytes. Before D-MOTORTIMI our H.TIMI was RET, so the call did nothing: the 11-13 BOTH-RUN.
      - [x] The rest of the 12-20 re-run, each already understood: FSA1GT2 BOTH-RUN -> UNSETTLED is the turbo R disk whose
            loader CALLs NEWSTT (above, 12-03); TestameB UNSETTLED -> ZB-ONLY is a disk the CF-3300 crashes on (10-23);
            Seedofda UNSETTLED -> ZB-ONLY: the CF-3300 sits at its boot banner (CURLIN 0); ours ends in SCREEN 1 with a full
            name table (not read further: the reference shows no program to compare with).
      📏 **2026-12-24 (after the start-up fill fix, [diskcorpus_20261224.out](../../evidence/diskcorpus_20261224.out), against
      [diskcorpus_20261223.out](../../evidence/diskcorpus_20261223.out)):** YOUMAKOR and f1sp3d-2 UNSETTLED -> BOTH-RUN; UR-1 BOTH-RUN -> UNSETTLED
      and ss-final FILES-EMPTY -> ZB-ONLY. UR-1 restarts the CF-3300 too, so its class depends on the sample; ss-final is the item above.
      📏 **2026-12-26, MSX1 again ([diskcorpus_20261226.out](../../evidence/diskcorpus_20261226.out)):** 100 BOTH-RUN (f1sp3d-2 depends on the sample); nothing lost to the
      rewrite of BASIC. BREAKER, UR-1 and UZIX fail on both machines; ar4 is an MSX2 disk that calls an unpublished address in the BIOS.
      📏 **2026-12-26, the first run on MSX2 ([diskcorpus_msx2_20261226.out](../../evidence/diskcorpus_msx2_20261226.out), the Sony HB-F700P
      beside zerobas_MSX2_EU_DISK):** 105 BOTH-RUN, 16 FILES-DIFF, 4 FILES-SAME, 12 UNSETTLED, 3 ZB-NOBOOT, 4 ZB-ONLY. It was 94 BOTH-RUN
      before four repairs: a file that starts in cluster 1 is read from the directory's last sectors ([cluster1.out](../../evidence/cluster1.out),
      facdemo2); $4022 keeps the reserved top at $F349 ([basent_return.out](../../evidence/basent_return.out), the MemMan disks no-waste and
      modedit) and the hooks a boot loader planted ([basent_boothook.out](../../evidence/basent_boothook.out), almost_real); `RST $30` to slot
      $80 pages the BIOS in ([bootcallf_gen.out](../../evidence/bootcallf_gen.out), the eight fray images; the CF-3300 alone calls the RAM).
      Not ours: ROBOCOP stops at its title on the Sony too; calculus crashes there too; Seedofda is a turbo R game whose CHGCPU call returns on
      no MSX2 ([newer_entries.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/newer_entries.out)); quinpl-save is a save disk: the Sony prints its boot code's "Boot error".
      - [x] Multiple: `Type mismatch in 10` here, `Disk I/O error in 10` on the Sony; both fail. 2026-12-27: ours loses its stack,
            and so does the CF-3300; the NMS 8250 ends in a screen full of one character.
      📏 **2026-12-27, after the MSX-DOS 2 merge, 145 disks (seven more than before):** MSX1 ([diskcorpus_20261227.out](../../evidence/diskcorpus_20261227.out)):
      101 BOTH-RUN, 18 FILES-SAME, 14 UNSETTLED, 7 ZB-ONLY, 2 FILES-DIFF, 2 ZB-NOBOOT, 1 FILES-EMPTY. MSX2
      ([diskcorpus_msx2_20261227.out](../../evidence/diskcorpus_msx2_20261227.out)): 107 BOTH-RUN, 20 FILES-SAME, 11 UNSETTLED, 3 ZB-NOBOOT, 3 ZB-ONLY, 1 FILES-DIFF.
      relax runs since `$4029` is there ([mtoff4029_probe.out](../../evidence/mtoff4029_probe.out)). ROBOCOP on MSX1 crashes on the VG-8020 with the NMS 1200 as it does here.
      📏 The whole collection again, 2026-12-29 (144 disks). MSX1: BOTH-RUN 101, FILES-SAME 19, UNSETTLED 13, ZB-ONLY 5, FILES-DIFF 3, ZB-NOBOOT 2,
      FILES-EMPTY 1. MSX2: 105, 21, 12, 3, 1, 2, 0. Ours to repair:
      - no-waste and modedit, MSX1: FIXED the same day. MemMan holds H.STKE and starts BASIC anew, and our start-up called the hook too early
        ([stkerestart_probe.out](../../evidence/stkerestart_probe.out)).
      - facdemo2, MSX1: a file whose chain of clusters links to 0 goes on in cluster 0 (sectors 10 and 11) on four originals; ours stops there.
        Links to 1, `$FEF`, `$FF0` and `$FF7` agree.
      - ar4: calls `$0F36` in the BIOS ([game-internal-addresses.md](../../docs/game-internal-addresses.md)); on MSX2 it starts again without end.
      Not settled: ss-final and frayeng2 on MSX1 (only the screen may be looked at), ic1 and ic1a on MSX2 (ours starts again for up to a minute, then
      shows the originals' picture), mb on MSX1 (`Illegal function call in 20`, the CF-3300 an empty screen).
      The counts can hide a fault: our start-up logo counts as running, and FILES-SAME compares names only.
      ✅ **CLOSED 2026-12-29**: the run is done; what it left has items of its own: [D-LINKZERO](D-LINKZERO.md), [D-BIOS0F36](D-BIOS0F36.md), [D-SSFINAL](D-SSFINAL.md), [D-FRAYENG2](D-FRAYENG2.md),
      [D-IC1RESTART](D-IC1RESTART.md), [D-MBLINE20](D-MBLINE20.md), [D-NEWSTTCALL](D-NEWSTTCALL.md). The next run is [D-COLLAGAIN](D-COLLAGAIN.md).
