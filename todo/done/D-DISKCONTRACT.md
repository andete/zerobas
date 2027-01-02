- [x] **D-DISKCONTRACT — The disk ROM's BIOS-level entries and the BDOS: what is compared, not only called**
      (Filed 2026-11-17; Joost widening the focus: "Widen to BDOS/disk BIOS".)
      🎚️ TIER 1 — the entry surface; the disk ROM's first user is C-BIOS WITHOUT BASIC (Joost 2026-11-14).
      🤖 **AUTONOMOUS** — black box: registers, RAM, the disk image, the FDC's port traffic; the CF-3300 the reference.
      ~~⏸️ DEFERRED (Joost 2026-11-27): "It may make sense to first port to c-bios as is and then start on that, so skip
      that one temporary for now." Resume after the C-BIOS port has landed (docs/archive/disk/cbios-integration.md).~~
      ▶️ **RESUMED (Joost 2026-12-02): "at the handoff point I suggest we tag the code instead and continue with
      D-DISKCONTRACT as we're mid-week"** -- the C-BIOS hand-off is a git TAG on the ready commit (after the
      D-DISKFORCBIOS (e) recipe and the readiness pages), and this item goes on from there, not after the port lands.
      ➡️ FIRST: a contract inventory as D-BIOSCONTRACT2's (evidence/bios_contract_inventory.md@a5bdd1314) -- per published disk-ROM
      entry (DSKIO, DSKCHG, GETDPB, CHOICE, DSKFMT, MTOFF, the pinned kernel entries) and per BDOS function: what a caller
      can observe, which gate DIFFS it against the CF-3300, the gap -- ranked; then the gaps in order. Out of scope:
      BASIC-facing work (Disk BASIC statements), tape. The BDOS speed items stay TIER 5.
      📋 **THE INVENTORY: [`disk_contract_inventory.md`](../../evidence/disk_contract_inventory.md)** (2026-11-17, a read-only agent; headline verified by hand).
      ✅ **(1) CLOSED 2026-11-17 -- the gates ran on the WRONG HOST.** bdos- / dskfmt- / fmtdos-acceptance compared our
      disk.rom under the CF-3300's OWN BIOS (omsx_session.py's OURS_MACHINE default National_CF-3300_ZEROBASDISK), never on
      the shipped C-BIOS machine. Measured there: bdos 25 / 25 converge ([`DKC_bdos_cbios.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DKC_bdos_cbios.out)), dskfmt 4 / 4, fmtdos 3 / 3
      ([`DKC_dskfmt_cbios.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DKC_dskfmt_cbios.out), [`DKC_fmtdos_cbios.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DKC_fmtdos_cbios.out)) -- no bug (prediction "a divergence" MISSED). The three now run with
      `ZEROBAS_OURS_MACHINE=$(REPACK_MACHINE)`; the CF-3300-host BDOS run stays as `bdos-cfhost-acceptance` (gate_wt's
      EXCLUDED5 list). 🔭 TIER 5: some exercisers run much slower on C-BIOS (WRZER 65.8 s vs 42.8, DOSL-D3 155.6 vs 93.0).
      ✅ **(2) / (3) DSKIO PART, 2026-11-17.** New `make phydioerr-acceptance` (probes/disk/disk_probe_phydioerr.py): PHYDIO
      ($0144 -> DSKIO) called directly on the shipped machine against the CF-3300 -- a WRITE (sector 13 then compared in
      both images), a write to a write-protected (read-only) image (Cy, A = 0, nothing written), no disk (A = 2), the
      last sector, sectors past the end, $FFFF: 6 SAME, 3 a REAL DIFFERENCE pinned ([`PE_run1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/PE_run1.out), [`PE_run2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/PE_run2.out), [`PE_run3.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/PE_run3.out)):
      a cylinder past the last (sector 1440 / 1500 / 2000) -> the CF-3300 A = 2 (not ready), zerobas A = 8 (record not
      found); $FFFF wraps in range on both (so a CYLINDER rule, not a sector-count one) -- filed D-DSKIOCYL below.
      Left of (2): the BDOS-level error path (DISKVE / Abort-Retry-Ignore for a .COM program); CRC / seek codes.
      🔴 **(2) BDOS LEVEL, 2026-11-17 -- A REAL DIFFERENCE, FILED D-DISKVE (next).** New exerciser BDOSXE (probes/disk/bdosxe.asm,
      build_bdosxe_disk.py; NOT gated yet -- it would be RED): FMAKE and WRABS on a WRITE-PROTECTED disk with the program's own
      DISKVE handler. The CF-3300 calls it twice (A = 0, C = $01 -- write / write-protect, B = 1), then FMAKE A = 0 and WRABS
      A = $FF after Ignore; zerobas NEVER calls it -- FMAKE A = $FF, WRABS A = 0 (SUCCESS on a protected disk)
      ([`XE_stock.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XE_stock.out), [`XE_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XE_ours.out), [`XE_run1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XE_run1.out)).
      ✅ **(5) DIRIO WITH A KEY WAITING, 2026-11-17 -- SAME, no bug.** BDOSX2 stages a 4th key ('xyzw'); record 11 POLLS
      DIRIO input ($06, E = $FF) until it answers (A = $77 'w' on both), a new record 14 keeps the drained case (A = 0):
      0-byte-diff ([`DK_run4.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DK_run4.out), [`DK_ours2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DK_ours2.out)). TWO APPARATUS TRAPS on the way: record 14 moved `done` to $0205, which
      the CF-3300's BOOT passes through -- a vacuous anchor at t = 14.8 s reading boot RAM ([`DK_stock.out`](../../evidence/DK_stock.out)); `done` is
      now pinned at $0330. And a single DIRIO call agreed on both machines with A = 0 -- 'w' was not yet typed -- so
      it never saw a key ([`DK_ours.out`](../../evidence/DK_ours.out)): a case agreeing for the wrong reason.
      ✅ **(4) THE $F37D DISPATCH, 2026-11-17 -- A REAL DIFFERENCE FIXED (D-SETRNDRS).** New `make bdosf37d-acceptance`
      (probes/disk/bdosf37d_acceptance.py): 25 rows through $F37D -- VERSION LOGIN CURDRV SELDSK GDATE GTIME ALLOC SFIRST
      SNEXT FOPEN FSIZE SETRND RDRND FCLOSE FREN FDEL FMAKE WRRND WRZER CONST DIRIO CONOUT -- every A, the published
      register outputs, 5 FCBs, the DTA, root entries 0..3: all SAME but FCB S's +36 ([`F7_run1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/F7_run1.out)). Tracked per row
      ([`F7_run2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/F7_run2.out), [`F7_run3.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/F7_run3.out)): SETRND set RR's top byte from a 16-bit RS / 2. D-BDOSFCB's rule (11-10) was
      measured with RS = 128 and 1 only, where two rules COINCIDE; [`setrnd_rs_probe.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/setrnd_rs_probe.py) (RS = $0080 $0181 $0200
      $0400 $1234 $FFFF, [`F7_rs2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/F7_rs2.out)) separates them: the CF-3300 sets r2 = RS's LOW byte / 2, r3 = 0. setrnd_body
      (disk/kernel.asm, both $0005 and $F37D) fixed, 4 B shorter: 6 / 6 ([`F7_rs3.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/F7_rs3.out)), bdosf37d PASS ([`F7_run4.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/F7_run4.out)).
      ✅ **(5) THE CONSOLE'S SCREEN OUTPUT, 2026-11-17.** New exerciser BDOSXC (in bdos-acceptance): CLS, TAB, BS, BEL,
      ESC Y and two STROUTs; the program reads its own name table back through the VDP ports (a CALSLT to LDIRMV
      copied NOTHING on either machine -- an all-zero buffer that AGREED: [`XC_stock.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XC_stock.out)) with LINLEN / CSRY / CSRX:
      0-byte-diff ([`XC4_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XC4_run.out)). One real difference, FILED D-CONCOL below: the BDOS's logical column ($F237, which TAB
      counts from) after a control code ([`XC2_stock.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XC2_stock.out), [`XC3_stock.out`](../../evidence/XC3_stock.out), [`XC3_ours.out`](../../evidence/XC3_ours.out)). The gated text places TABs only
      after CR LF / printable text. Left of (5): the echo of CONIN / BUFIN on screen; Ctrl-P / Ctrl-C / Ctrl-S.
      ✅ **(5) BUFIN'S ECHO, 2026-11-17 -- A REAL DIFFERENCE FIXED (D-BUFINECHO).** New exerciser BDOSXK (in
      bdos-acceptance): typed `x` (CONIN) then `Helz` BS `lo` Return (BUFIN), the screen read back. The buffer matched;
      the SCREEN did not: the CF-3300 erases the BackSpaced char (BS, space, BS -- `Helz` BS Return separated it from a
      bare BS) and echoes CR on Return (cursor at column 0); ours showed "Helzlo" / "Helz", cursor after
      ([`XK_stock.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XK_stock.out), [`XK_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XK_ours.out), [`XK2_stock.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XK2_stock.out), [`XK2_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XK2_ours.out)). conin_line_body (disk/runtime.asm): BS un-echoes through fmt_pr,
      Return echoes CR; +12 B net into the 13 B pad before $7F7C. After: 0 diffs on both key sets ([`XK3_1_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XK3_1_ours.out),
      [`XK3_2_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XK3_2_ours.out)). Left of (5): Ctrl-P / Ctrl-C / Ctrl-S at the console.
      ✅ **(9) THE DISK IMAGE AFTERWARDS, 2026-11-17.** bdosf37d now diffs the WHOLE image after its 25 $F37D calls
      (FMAKE / FDEL / FREN / WRRND / WRZER / FCLOSE among them): boot, both FAT copies, the root, the data area -- all SAME
      but one sector ([`IM_run1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/IM_run1.out)): the never-written records of NEWFILE.TMP's reused cluster -- the CF-3300 writes its
      STALE sector buffer around WRRND's record, ours reads-modifies-writes the old sector. Undefined content; excused
      by name and FILED D-SLACK below ([`IM_run2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/IM_run2.out): PASS).
      ✅ **(13) A SECOND GEOMETRY, 2026-11-17.** bdosf37d runs on a 360 KB single-sided image too (media $F8, 2-sector FATs,
      the regions from the image's own BPB; ZB_GEOMETRY=360, both in the gate): all 25 rows, the FCBs, the DTA and the
      whole image SAME (ALLOC 354 clusters on both: [`G3_360.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/G3_360.out); 720 KB still PASS, [`G3_720.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/G3_720.out)). No bug.
      ✅ **(7) A DISK SWAP, 2026-11-17 -- SAME.** The harness can swap drive A mid-run now (disk_probe_diff.py
      `--swap-image` / `--swap-at`, omsx_session.run_job's `swap_at` / `swap_image`: an `after time` `diska`). New exerciser
      BDOSXS (in bdos-acceptance): DSKCHG before the swap (B = 1), after it (B = 0 -- "unknown", NOT $FF, on BOTH), then
      an SFIRST finds SWAPPED.TXT, a file only the new disk holds: 81 B byte-identical ([`XS_stock.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XS_stock.out), [`XS_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XS_ours.out)).
      🔴 **(8) DRIVE B UNDER MSX-DOS, 2026-11-17 -- A REAL DIFFERENCE, FILED D-DOSDRVB.** New exerciser BDOSXB (probes/disk/
      bdosxb.asm; NOT gated yet -- it would be RED): SELDSK 1, CURDRV, SFIRST *.* on the default drive, the screen read back.
      The CF-3300 selects B ($F247 = 1, CURDRV 1), and the SFIRST prompts "Insert diskette for drive B: / and strike a key
      when ready", waits for the key, and leaves the DTA's drive byte 2; zerobas stays on A ($F247 0, CURDRV 0, no prompt,
      DTA drive 1) ([`XB_stock.out`](../../evidence/XB_stock.out), [`XB_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XB_ours.out), [`XB2_stock.out`](../../evidence/XB2_stock.out), [`XB2_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XB2_ours.out)).
      🔴 **(11) SDATE / STIME INVALID INPUT, 2026-11-17 -- STIME's RANGE CHECK MISSING, FILED D-STIMERANGE.** New exerciser
      BDOSXT (probes/disk/bdosxt.asm, in bdos-acceptance): 13 cases, each followed by GDATE / GTIME. SDATE is the SAME on
      every row (valid 0; month 13, Feb 30, 1979, 2100, month 0 all $FF and the date kept; the leap day valid). STIME:
      the CF-3300 answers $FF for hour 25, minute 60, second 60, hundredths 100; ours 0 every time
      ([`XT_stock.out`](../../evidence/XT_stock.out), [`XT_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XT_ours.out)). Those 4 bytes are pinned at ours in the gate. 🔮 "the CF-3300 keeps the time STIME set": MISS --
      its GTIME reads 00:00:00 throughout, as ours (no clock on an MSX1). Left: ~~(12) VERIFY~~, ~~(5) Ctrl-P / C~~ (Ctrl-S, Ctrl-C during output: [D-CTLOUTPUT](../done/D-CTLOUTPUT.md), to measure), ~~(6) > $30~~.
      🔴 **(12) VERIFY'S EFFECT, 2026-11-26 -- A REAL DIFFERENCE, FILED [D-VERIFYREAD](../done/D-VERIFYREAD.md).** New `make
      verifyread-acceptance` (probes/disk/disk_probe_verify.py): a COPY at A> under VERIFY OFF and ON, the FDC's command
      register watched. The CF-3300 reads back each of the 9 sectors it writes; zerobas sends the same commands either
      way. Pinned at both exact values (no disk-ROM room for the fix yet).
      ✅ **(6) FUNCTIONS PAST $30 THROUGH $F37D, 2026-11-26 -- A REAL DIFFERENCE, FIXED (D-F37DHIGH).** bdosf37d-acceptance
      gained six rows: $31, $40, $5F, $6F (MSX-DOS 2's _DOSVER, how a program tells DOS 1 from DOS 2), $7F, $FF. The
      CF-3300 answers A = 0 with Z / P set (F $44) to every one; zerobas answered $FF. bdos_tab's no-row exit is `xor a`
      now -- one byte SHORTER than the `ld a,$FF` it replaces; every row PASS, flags included
      (evidence/AE_f37d_high.out before, AE_f37d_high2.out after). Through $0005 the dispatch is MSXDOS.SYS's
      (Microsoft's, the same file on both machines) -- not measured. The in-range numbers with no function ($1C-$20, $25, $29) answer 0
      on the CF-3300 too (the same exit; they were $FF as well). $00 (TERMINATE) does NOT return there -- it ends the BASIC
      program silently: filed [D-F37DTERM](../done/D-F37DTERM.md); the unit test pins ours.
      🔴 **(5) CTRL-C / CTRL-P AT A>, 2026-11-26 -- A REAL DIFFERENCE, FILED [D-BUFINCTL](../done/D-BUFINCTL.md).** New `make
      dosctl-acceptance` (probes/disk/disk_probe_dosctl.py; CTRL held in the key matrix around the letter): the CF-3300
      echoes `^C` and gives a fresh A>, and Ctrl-P prints DIR's listing too; zerobas's line input stores both as
      characters -- no `^C`, nothing printed, and the stray Ctrl-P later swallows a TYPE. Pinned as KNOWN rows.
      💰 **D-DISKCARVE6 STEP 1 (2026-11-17): a 61 B hole at $7568, in front of the $75A5 pin.** A read-only agent's plan
      (checked against the source): the span [$607B, $75A5) has no pin inside, so any byte freed there lands in front of
      $75A5. Four call-only routines MOVED into exact-fit pads in front of other pins -- wrblk_mul_rr_rs (14 B -> $4FF8),
      wrblk_off24 (11 -> $420C), hl_x128 / hl_x32 (8 -> $445A), fmt_buf (8 -> $5016) -- plus 8 B of savings inside the
      span (the dead `jr dc_result`; jp -> jr to dskio_calslt x2, to sv_load_error x3, sav_fin's). `make basic-reloc`: disk
      free 0 -> 61 B, one run (🔮 61: HIT). All 12 disk suites, knives and unit tests green. Reserve (the same plan): fmt_key /
      fmt_echo (8 -> $5046), fname_ev (7 -> $4365) for 76 B; skip_sp, fmt_err for 89 B.
      💰 **STEP 2 (2026-11-17): 76 B at $7559.** fmt_key / fmt_echo moved in front of $504E, fname_ev in front of $436C
      (🔮 76: HIT). Left in reserve: skip_sp (7 -> $47AB), fmt_err (6 -> $5FDE) for 89 B.
      ➡️ NEXT: ~~D-DISKVE into the hole~~ ✅ LANDED 2026-11-17 (74 of the 76 B); then D-DOSDRVB, D-CONCOL,
      D-DSKIOCYL -- the plan's reserve (skip_sp, fmt_err) first.
      💰 **STEP 3 (2026-11-17): the reserve, 2 -> 15 B at $7596** (🔮 15: HIT). skip_sp moved into the 7 B pad in
      front of $47B2 (disk/fat.asm), fmt_err into the 7 B pad in front of $5FE5; the plan is spent. More exact-fit
      pads stand (zero runs of 7-10 B at $4006, $47B5, $4E93, $4FE4, $5051, $50A2, $50D8, $5532 -- read
      `build/disk.rom`, never this list) for the next call-only moves.
      💰 **STEP 4 (2026-11-17): 2 -> 72 B at $755D** (🔮 72: HIT), for D-DOSDRVB part 2's MSX-DOS prompt. A read-only
      agent's plan, each item checked against the source: fdc_wp_chkrdy -> $553C, fmt_off -> $50E0, fmt_bkey -> $77B8,
      fat_total_clusters -> $544E, fcf_zero -> $43A4, disk_putbyte -> $5058, hkcv_float -> $50A9 (its jr -> jp), and
      four duplicate tails folded (hkdf_done / hkdf_bad -> hk_claim_status, fat_dir_update -> fat_dir_create's write-back,
      fat_advance -> fat_open's). Left out: toupper (needs fat.asm's $47B9 anchor dropped -- unproven), fmt_t_q (its 3 B
      pad's pin line not found). 🔴 tools/check_dead_code.py: `conin` ($50E0) was live only by falling through its pad
      (fix 16's accident); fmt_off in that pad turned it and six callees "dead" -- now a declared DISK_PIN_ROOT.
      🔴 **D-DISKVE's KEY FAILS (measured 2026-11-17):** under BASIC the CF-3300's DISKVE ($F323) holds $72AE (its BASIC's
      handler cell), zerobas's holds $C9C9 -- NOT zero. "Call the handler when DISKVE is non-zero" would make zerobas BASIC
      jump through a garbage pointer on its first disk error. So D-DISKVE also needs: zerobas's disk init leaving a known
      DISKVE under BASIC (~6 B in init), a measurement of what MSX-DOS's boot leaves there, and RDABS / WRABS's A = $FF
      after Ignore (a flag, or their own call). The wrapper itself prices ~66 B (Retry by re-entry, Abort `jp 0`
      -- unmeasured, Ignore = NC): over the 61 B hole, so carve step 2 (the plan's reserve: fmt_key / fmt_echo, fname_ev
      -> 76 B) first.
      📋 **THE GAP LIST REFRESHED (2026-12-02, a read-only agent over the sources, spec pages, rules, gates and done
      items; the 11-17 inventory's 13 gaps: 1, 4, 5, 6, 8, 9, 11, 12, 13 CLOSED, 2, 3, 7, 10 reduced to the rows below).
      STILL OPEN, most harmful first:**
        1. **The BASIC-less host is never DIFFED in a gate** -- nobasic-acceptance runs the MSX-DOS session and the
           reach proof only (disk_probe_nobasichosts.py `main`); nobasicreach checks that no breakpoint fires, not results
           (probes/disk/disk_probe_nobasicreach.py@519cb2e:16-18); the 30/30 BDOS diff there was by hand (evidence/AE_nobasic_bdos.out@a5bdd1314);
           bdos-cbios-selfcheck defaults to a BASIC host and is in no battery. Cheapest: bdos-acceptance with
           ZEROBAS_OURS_MACHINE=zerobas_CBIOS_MSX1_EU_DISK as a gate; a NOBASIC row in biosl_run for xdskio* / xdent*.
        2. Disk errors through the BDOS: only Ignore is gated (BDOSXE); Retry / Abort by hand; an EMPTY drive through
           the BDOS, write-protect on WRSEQ / WRBLK / FCLOSE unmeasured; CRC / seek / RNF at no level (DSKIO.md "Open (not measured)").
        3. DSKIO direct: write-protect / not-ready / wrong media on a WRITE, multi-sector writes inside the disk
           (DSKIO.md "Open (not measured)", PHYDIO.md "Open (not measured)") -- extend disk_probe_phydioerr.py's ROWS.
        4. DSKCHG / GETDPB never run on the CF-3300's spec row (DSKCHG.md "Open (not measured)", GETDPB.md "Open (not measured)"; XDENT* only on the NMS 1200
           / 8250) -- `biosl_run --row cf3300` on xdent1..7.
        5. Drive B edges (D-DOSDRVBX2; DSKIO / DSKCHG / GETDPB / DSKFMT with A = 1 never called; SELDSK / ALLOC E >= 2).
        6. F under $0005 never captured (the exercisers' `snap` stores A..L) -- decides whether D-BDOSCARRY reaches .COMs.
        7. Console residue: BDOSXM (CONOUT / DIRIO / STROUT x 256) in no gate; the STOP key; STROUT per character.
        8. Disk-full / write-protect effects on the image (WRBLK / WRRND / FMAKE full; DSKFMT protected / empty).
        9. Low: $4030's HL; BIOS FORMAT $0147 without BASIC (D-BIOSFORMAT); LSTOUT not ready; MTOFF unobservable.
        10. Compared and pinned, waiting on FIXES: D-BDOSCARRY, D-F37DCONHOLD, D-F37DDTA, D-SETRNDR36, D-FSIZERS,
            D-FMAKERS, D-FCBEXTENT, D-WRZEREXT, D-WRZERHL, D-WRBLKGAP, D-SLACK, D-DSKFMTHIGH.
        Also: tools/entry_table.py credits nothing to spec-live and rates the BDOS functions "exercised" only.
      ➡️ NEXT: gap 1.
      📋 **WHERE THE LIST STANDS, END OF 2026-12-02 (each line's evidence is in its own dated entry below):** 1 CLOSED;
        2 Ignore / Retry / Abort and the empty drive measured (Abort by screen, not yet a gated row), CRC / seek / RNF
        open; 3 CLOSED (D-DSKIOCYLW pinned); 4 measured -- its fixes are the D-DSKCHG* items; 5 OPEN (drive B); 6 CLOSED
        (it found D-BDOSCARRY reaching .COMs -- since FIXED); 7 BDOSXM gated, the STOP key / STROUT per character open;
        8 CLOSED (D-FULLWRITE, D-DSKFMTWP fixed; D-DSKIOMEDIA pinned); 9 open (low). 10's fixes today: D-BDOSCARRY,
        D-FMAKERS, D-SETRNDR36 CLOSED, D-FSIZERS' FSIZE half, D-DSKFMTHIGH found to be the probe's; new: D-REFUSALREGS.
      ✅ **GAP 1 CLOSED (2026-12-02): `make bdos-nobasic-acceptance`** -- bdos-acceptance with OURS = the pinned
        zerobas_CBIOS_MSX1_EU_DISK (this tree's disk ROM, installed by `make machines`): **32/32
        gated differentials converged** against the CF-3300 ([AE_g1_bdos_nobasic.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g1_bdos_nobasic.out); 🔮 "the same as on the BASIC host":
        HIT). In tools/gate_wt.py's EXCLUDED5 (after every FULL battery; it needs the DOS disk, as bdos-acceptance) and
        tools/battery-exclusions.txt. disk_bdos_acceptance now prints the OURS machine first, so a log names the host it
        measured. Left of gap 1: a NOBASIC zerobas row in biosl_run for the xdskio* / xdent* spec probes.
      ✅ **GAP 1's REMAINDER, 2026-12-02: `biosl_run.py --row cf3300nb`** (the CF-3300 vs the pinned
        zerobas_CBIOS_MSX1_EU_DISK, installed by the row first). Its first run (xdskio1) found the port's host
        SKIPPING every DSKIO call -- C-BIOS calls a cartridge's H.STKE before H.RUNC, and our drives came up only in
        phase 2 -> D-STKEDRV, fixed the same day: ours now reads byte-identical across the two hosts. The 54 xdskio1
        differences against the CF-3300 on BOTH rows are gap 4's ([`AE_g1r_xdskio1_cf.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g1r_xdskio1_cf.out)): DSKIO / DSKCHG / GETDPB
        on the CF-3300 row were never compared before. ➡️ NEXT: gap 2 (disk errors through the BDOS); gap 4 is
        partly measured now.
      🟡 **GAP 2, 2026-12-02 -- two rows gated, one real difference filed.** In `bdos-acceptance`: **BDOSXE-R** --
        BDOSXE with the handler answering RETRY first: 0-byte-diff, and not vacuously (the handler entered 4 times on
        both, FMAKE's protected write twice; [`AE_g2_xer_bytes.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g2_xer_bytes.out)). **BDOSXW** (new: FOPEN / WRSEQ /
        WRBLK / FCLOSE on a protected disk): every BDOS return agrees, but the handler is entered twice on the
        CF-3300 and four times on ours -> **D-WPFILE** (tier 3), its 17 bytes pinned. 🔮 "BDOSXE-R converges": HIT;
        "BDOSXW diverges, in the handler's calls": HIT. Left of gap 2: Abort as a gated row (it ends in a warm boot --
        a screen row), an EMPTY drive through the BDOS, CRC / seek / RNF at any level.
      📏 **GAP 2, the EMPTY DRIVE (2026-12-02):** disk_probe_diff's `--swap-image eject` (new: empties drive A at
        --swap-at) + BDOSXW `--waitkey` (CONIN before record 2): SFIRST on the emptied drive -- the CF-3300 calls the
        handler on "not ready" 6+ times in one SFIRST, ours twice and answers $FF -> **D-EMPTYDRV** (tier 3). Left of
        gap 2: the exact count and FOPEN / RDSEQ / WRSEQ there (D-EMPTYDRV), Abort as a gated row, CRC / seek / RNF.
      📏 **GAP 2, ABORT (2026-12-02):** BDOSXE `--answers 2` (the handler answers Abort to the first disk error):
        the screens are IDENTICAL -- the program line, then the warm boot's `A>` twice ([`AE_g2_abort_scr.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g2_abort_scr.out);
        predicted: hit). Not GATED: bdos-acceptance gates capture rows only (its screen rows are skipped unless
        --with-screen). Left of gap 2: a gated screen row for it, CRC / seek / RNF.
      📏 **GAP 3, 2026-12-02:** phydioerr-acceptance gained six rows -- write_nodisk, write_far, write_multi (3 sectors),
        read_multi, write_media (C $F8 on a $F9 disk), read_media: five SAME as the CF-3300 (incl. the multi-sector write
        landing byte-for-byte and the $F8 write NOT hitting logical sector 13 on either); write_far differs -> D-DSKIOCYLW
        (tier 6, pinned). ([`AE_g3_phydio.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g3_phydio.out), [`AE_g3_phydio_all.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g3_phydio_all.out)) Left of gap 3: where a $F8 write DOES land (its
        physical side / track on both), multi-sector writes across a cylinder.
      📏 **GAP 3, the $F8 write's landing (2026-12-02):** disk_probe_phydioerr `--keep DIR` (new: each written image
        kept) with ZEROBAS_REFCACHE=0, then img_cmp over the whole 720 KB image: PHYDIO WRITE sector 13 with C $F8 on
        the $F9 disk lands at **file sector 22 on both** -- track 1, side 0, sector 5 by the one-sided geometry (9 per
        track) -- and nothing else changes; the two images byte-identical ([`AE_g3_f8.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g3_f8.out); predicted "sector 22 on
        both": hit). ✅ **GAP 3 CLOSED, the same day:** rows write_cyl / read_cyl (3 sectors from 16: cylinder 0 side 1,
        then cylinder 1) -- SAME, the CF-3300 writes all three, the images byte-identical ([`AE_g3_cyl.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g3_cyl.out); predicted:
        hit); both rows are in phydioerr-acceptance now. Its one difference stays D-DSKIOCYLW.
      📏 **GAP 4, 2026-12-02: xdent1..7 (DSKCHG / GETDPB / MTOFF) on `biosl_run.py --row cf3300`** -- every probe
        DIVERGES ours vs the CF-3300 (6..80 bytes; evidence/AE_g4_xdent1.out@a5bdd1314 to evidence/AE_g4_xdent7.out@a5bdd1314). xdent7 decoded: the CF-3300 answers
        A $F9 (the disk's media byte), F $B8 (C above it), B $FF (changed), C as entered, HL $7429 -- EXACTLY docs/disk/
        DSKCHG.md's R-DC-READ / R-DC-F as stated for the NMS 1200 (HL $7429 the same working value). So the CF-3300 is a
        THIRD interface confirming those rules; ours' side is what the page's filed items say: D-DSKCHGFF (B 0 for a
        different media byte), D-DSKCHGREGS (A / F / HL working values) -- with D-DSKCHGTIME, D-GETDPBMEDIA, all tier 6,
        open. Not yet attributed byte by byte: xdent1..6's differences (expected the same four items -- check before
        fixing them). Left of gap 4: nothing new to MEASURE; the fixes are those items.
      📏 **GAP 6, 2026-12-02: F under $0005 captured** -- bdosxw's new `op2_ret` anchor (right after record 2's
        `call BDOS`) and `--fcb2name`: SFIRST (FN $11) of `NOSUCH  COM` through $0005, `disk_probe_diff capture --at
        op2_ret`: the CF-3300 A $FF F **$45**, zerobas A $FF F **$44**; BC / DE / HL equal, IX a working value
        ([`AE_g6_sfirst.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g6_sfirst.out)). So $0005 hands the carry through unchanged and
        **D-BDOSCARRY reaches a .COM program** (predicted: hit). Left of gap 6: nothing; the fix is D-BDOSCARRY's.
      📏 **GAP 7, 2026-12-02: BDOSXM is a gated row** (`disk_bdos_acceptance.py`, BDOSXM): re-run since D-CONCOL,
        0 of 5151 bytes differ against the CF-3300 ([`AE_g7_xm.out`](../../evidence/AE_g7_xm.out), [`AE_g7_acc.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g7_acc.out); predicted: the count
        column agrees, a few TAB / DEL rows still differ -- MISS, every row agrees). Left of gap 7: the STOP key, STROUT
        per character.
      📏 **GAP 8, 2026-12-02: what a disk-full write leaves ON THE IMAGE** -- disk_probe_diff gained `--keep-disks DIR`
        (each machine's written copy kept) and probes/disk/img_cmp.py (per-region sectors, FAT entries, directory
        entries); BDOSXG (`probes/disk/bdosxg.asm`) writes once on a disk with 2 clusters free. WRSEQ: SAME, images
        byte-identical. WRBLK and WRRND: **D-FULLWRITE filed (tier 3)** -- the CF-3300 checks first and writes nothing,
        zerobas leaves lost clusters / overwrites a file's cluster. 🔴 Found on the way: an anchor in PAGE 0 also fires in
        the reference's BIOS ROM ($0215 did) -- BDOSXG's `done` runs at $9000 (page 2, RAM for the whole run); the two
        outputs that read the ROM-time hit were deleted unread. Left of gap 8: ~~FMAKE on a full directory's image~~ (2026-12-02: BDOSX5 with `--keep-disks` -- neither machine
        changes a sector, the images identical, [`AE_g8_x5_img.out`](../../evidence/AE_g8_x5_img.out); predicted: hit), ~~DSKFMT on a protected drive~~
        (2026-12-02: zerobas HUNG -- D-DSKFMTWP, filed and fixed), ~~on an empty drive~~ (2026-12-02, dskfmt.asm `--waitkey`
        and an eject: A 2 Cy 1 B 0 on both, predicted: hit -- and D-DSKIOMEDIA found on the way). ✅ GAP 8 CLOSED: every row measured; its differences are
        D-FULLWRITE's residue, D-DSKFMTWP's B, D-DSKIOMEDIA.
      📏 **GAP 7, THE STOP KEY (2026-12-10):** typed while `TYPE BIG.TXT` prints (disk_probe_ctlout.py's harness,
        matrix row 7 bit 4): STOP alone does not pause MSX-DOS's output on either machine (the whole file, a clean A>;
        STOP then `x`: `A>x`; STOP twice: clean), CTRL+STOP stops it like ^C -- 4 / 4 SAME
        ([`AE_stopkey.out`](../../evidence/AE_stopkey.out); the CTRL+STOP row shows the key reaches the machine, so the
        STOP rows do not agree for the wrong reason). stop / stopx / ctrlstop are rows of `ctlout-acceptance` now.
        ✅ **GAP 7 CLOSED (2026-12-10): STROUT per character.** LONGSTR.COM prints 200 lines as ONE `$`-string
        through BDOS $09 (evidence/strout_probe.py@75c35e018): Ctrl-C, Ctrl-S then `x`, a letter, CTRL+STOP -- 4 / 4 SAME.
        Both check the keys at every character: at four key times `^C` lands mid-line on both, the place moving
        with the time ([`AE_strout_ctl.out`](../../evidence/AE_strout_ctl.out); the first run's "DIVERGES" was the classifier missing a `^C`
        split by the 40-column wrap, and the CF-3300's line-start `^C` a coincidence of timing). Seen on the way:
        at the same key time ours had printed about twice as many lines as the CF-3300 (line 62 against 30).
      ✅ **GAP 2, CRC / SEEK / RECORD NOT FOUND (2026-12-10) -- a real difference, FIXED.** evidence/dmk.py@75c35e018 writes the
        720 KB fixture as a DMK image (raw tracks, so a sector can carry a fault); evidence/dmkerr_probe.py@75c35e018 runs
        disk_probe_phydioerr's PHYDIO rows on it. Clean DMK reads and writes: SAME (the control). A data CRC error:
        A 4 on both. A sector missing from its track, and IDs naming another cylinder: the CF-3300 answers a READ
        with 2 (NOT READY) and a WRITE with 8; ours answered 8 to both. So D-DSKIOCYL's track >= 80 rule (2026-11-26)
        was a special case of the CF-3300's general one, the two coinciding on every row measured then.
        disk/driver.asm dr_err: a READ's 8 answers 2; the track >= 80 short-cut is dropped (such a read finds no
        sector), 1 B net. 8 / 8 DMK rows and phydioerr-acceptance's 18 rows SAME
        ([`AE_dmkerr.out`](../../evidence/AE_dmkerr.out)).
      ✅ **GAP 2 CLOSED (2026-12-10): Abort is a gated row.** bdos-acceptance's BDOSXE-A (the handler answers Abort):
        MSX-DOS warm-boots, so it is scored on the screen (SCREEN_ROWS, screen_gate: equal row text, the program's
        command line required on it). PASS on the zerobas machine and on the BASIC-less C-BIOS host
        ([`AE_g2_abort_gate.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g2_abort_gate.out)). The text is the same; the MODE is not: the CF-3300 runs MSX-DOS in
        SCREEN 1 width 29 (its Japanese BASIC's start-up mode), zerobas EU in SCREEN 0 width 37 as the VG-8020 --
        regional, so the gate compares text, not trailing blanks.
      📏 **GAP 5, DRIVE B, 2026-12-22: the direct calls measured** ([`AE_xdrvb.out`](../../evidence/AE_xdrvb.out)): GETDPB and SELDSK agree; DSKIO / DSKCHG
        on drive B ask for the swap there and not here -> D-DRVBDIRECT (tier 3); a drive past B is refused there -> D-DRVRANGE (tier 6).
        ✅ GAP 5 CLOSED, 2026-12-22 ([`phydrv.out`](../../evidence/phydrv.out)): a direct DSKFMT with D = 1 asks for the swap as both references do
        (it formatted the disk that was in). Found with it: a file open on A: was WRITTEN ON B:'s disk after any use of B:; BASIC's
        FCBs now carry their drive (+0, as both references) and COPY's two do as well, so its drive swapping code is gone.
      ✅ **CLOSED 2026-12-24.** Gaps 1 to 8 are closed (each above). Left, all TIER 6: gap 9 ($4030's HL, a printer that is not
        ready, MTOFF: hardly observable) and the fixes that have items of their own: D-DSKCHGREGS, D-DSKCHGTIME, D-GETDPBMEDIA,
        D-F37DDTA, D-FSIZERS, D-FCBEXTENT, D-WRZEREXT, D-SLACK, D-REFUSALREGS.
