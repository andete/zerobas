- [ ] **D-IFACEVALID — Validate the BASIC <-> disk BASIC interface once it is complete, beyond the screen**
      🎚️ TIER 6 — every edge (filed 2026-12-09 on Joost's "we need a short extra validation step").
      🤖 **AUTONOMOUS** — phase A after D-FOREIGNCHAN's last hook (BAKU, POSD, SETS, MERGE); phase B after main
        drives the MS chain.
      🧭 **JOOST 2026-12-09:** validate phase A against the foreign BASIC (not zerobas), then the disk ROM can be
        released to C-BIOS ahead of main's side. The release itself is Joost's.
      🧭 **JOOST 2026-12-09: "I'd add a disk rom extension cartridge as a new output of cbios."** `make release`
        produces the disk ROM as an extension cartridge beside the main-ROM patch pair (zerobas-main-eu.ips / .bps),
        with an openMSX extension config for it; only the main ROM is shipped today.
      ❓ WHY: the foreignbasic rows compare screens. BSAVE agreed on all 39 rows while the reference's BSAVE fired
        H.NULO / H.GETP / H.NTFL and ours fired none ([`AE_pardtarget_ref.out`](../../scratchpad/AE_pardtarget_ref.out)),
        and a sentence saying the reference returned through H.PARD's own cell was written without a run and was
        false. The screen cannot see either.
      ➡️ Each check run, its output committed as evidence. Phase A (the disk ROM alone): 1, 2, 3's disk half, 5,
        and 6. Phase B (zerobas BASIC): 3's main half and 4.
        1. **Claim census:** the hook cells this ROM claims after boot equal the reference's
           ([`AE_hookclaim.out`](../../scratchpad/AE_hookclaim.out)), no more and no fewer.
        2. **Hook-trace diff:** every foreignbasic row run under `xchanload.py --exits --slots` on both machines; the
           sequence of hooks fired, and per hook the exit registers a caller can use and the changed slot INDEXES,
           diffed. A difference is a DIFF row, as on the screen.
           📏 **PHASE B, FIRST LOOK (2026-12-09, [`AE_getpseq.out`](../../scratchpad/AE_getpseq.out)):** OPEN / PRINT # /
           INPUT # / EOF / LOC / LOF / CLOSE give the same screen on the VG-8020 and on zerobas, but zerobas main
           enters no H.GETP, H.SETF or H.SAVD: the reference has GETP + SETF after OPEN's NULO, GETP before CLOSE's
           NTFL, and SAVD + GETP before EOF / LOC / LOF (none per byte in PRINT # / INPUT #). Zerobas's INPUT # reads
           6 INDS with 2 BAKU where the reference reads 4 and gives none back. Not built: GETP in main's ms_blk
           fires it on every byte (tried and reverted); the calls belong at those statement sites, ~3 B each plus
           a shared ~11 B frame (push the block, HL + 4, A = 0, call, pop), and main's segments are near full.
           Our disk ROM's GETP has no side effect, so this is a sequence difference, not a function one.
           📏 With --exits (same file): SETF is entered with HL = the block, A = its mode, PTRFIL = the block, right
           after GETP's exit. SAVD is BASIC's function dispatch (A = twice the function's index, HL / DE BASIC's own
           routine addresses), so main cannot fire it with the reference's registers. The reference's LOC and LOF
           handlers enter GETP themselves (inside the hook, IX in BASIC): a phase A row for our disk ROM, not main's.
           GETP at OPEN (+ SETF), CLOSE and EOF / LOC / LOF costs ~30-40 B of main (OPEN's path has dropped the
           file number when NULO returns), for hooks our disk ROM answers without side effects.
           ✅ **Ruled (Joost 2026-12-09):** build them only where the NMS 1200 is measured to need them; otherwise
           the sequence difference stays listed.
        3. **No private crossings:** every call from main into the disk ROM is a hook cell or a header entry ($4004
           STATEMENT, $4006 device, ...), and every call from the disk ROM into BASIC is a published entry through
           CALBAS; a grep plus a breakpoint run (page 1 in the disk ROM's slot, entered from anywhere but those).
        4. **The other direction:** zerobas BASIC with the reference disk interface (VG-8020 BASIC replaced, NMS 1200
           kept), the same rows. If the interface is the MS one, it runs.
           🔴 **FIRST RUN (2026-12-09, Joost asked "Zerobas should also work with another disk ROM?"):** the machine
           is ZB_NMS_1200 (tools/install-foreign-machines.py: the diskless repack + the NMS 1200 in slot 1). zerobas
           does not reach the prompt: the screen fills with an empty error line "in 2523"
           ([`AE_zbnms_boot.out`](../../scratchpad/AE_zbnms_boot.out), breakpoints on main's own addresses only).
           The NMS 1200's INIT never returns to main's init (show_title, the banner CALSLT and autoexec_run never
           run); after its date prompt it enters main at $7D31 (MS-BASIC's version-line routine, here the middle of
           eon_seek_nth's loop), then reaches raise_error with the hand-over's BC = $00F3 / DE = $000C (the JP
           $4173, here inside es_disp). The fix is spec-main-mschain item 6's ❓: main implements MS-BASIC's three
           boot locations (the $7D2F word = the start-up-screen routine, $7D31 = the version line, $4173 = run
           BUF+10, then the prompt; contract in docs/archive/disk/disk-basic-hooks.md "The hand-over at boot"), and the
           banner CALSLT to $7F7C (our disk ROM only) goes.
           ✅ **BOOT FIXED (2026-12-09, Joost: "Yes"):** main implements $7D31 (init_ceil) and $4173 (boot_run); our
           disk ROM takes the same hand-over on zerobas. zerobas boots with the NMS 1200 to its prompt, the NMS
           1200's "Disk BASIC version 1.0" under zerobas's title, BUF+10 = RUN"AUTOEXEC.BAS (the quote zeroed with no
           file) ([`AE_zbnms_boot.out`](../../scratchpad/AE_zbnms_boot.out)).
           🔴 **NEXT: a file statement resets the machine (2026-12-09).** SAVE and OPEN reach PARD, NODE, SAVE / NOFO
           and NULO with registers like the reference's; the NMS 1200's NULO handler returns through its cell with
           nothing opened, and H.RUNC fires again (a reset: the date prompt comes back). Likely the handler CALBASes a
           BASIC location zerobas does not have. Next: log OUR BIOS's CALSLT / CALBAS entries during the statement
           (IX = the target in zerobas's own main ROM; no disk-ROM byte or PC).
           📏 **MEASURED (2026-12-09, [`AE_zbnms_nulo.out`](../../scratchpad/AE_zbnms_nulo.out)):** not a BASIC location.
           The NMS 1200's NULO tests two things BASIC hands it. (1) The flags: the reference enters NULO with
           AF = $009B every time, zerobas with $0048; with ours the handler returns at once and main's frame then
           returns into RAM (the reset). With F = $9B it takes the call. (2) Stack slot 1, the word under the
           hook's return address: with F fixed it raises Bad file number (CALBAS $406F, E = 52, no call into main
           before it); with OUR slot 1 set to 0 it gets further (Syntax error). On the reference slot 2 is the
           text and slot 1 equals none of 0000 / 0001 / 0002 / 0080 / 0100 / 0102 / 0280 / the text / the block:
           likely a BASIC ROM return word. Registers, MAXFIL / FILTAB / PTRFIL / FILNAM, $F300-$F37F (but RAMAD0-3,
           a machine difference, and $F30E, both tried) are the reference's.
           ✅ **Ruled (Joost 2026-12-09, "yes") and measured ([`AE_nuloret_ref.out`](../../scratchpad/AE_nuloret_ref.out)):**
           slot 1 is not an address but BASIC's pushed AF: A = the file number (0 for SAVE / LOAD / RUN / MERGE).
           The NMS 1200 takes NULO only with CF set. main's ms_nulo now pushes AF with A = the file number and
           calls the hook with CF set: NULO opens the file on the NMS 1200 (PTRFIL = the block, 4 bytes dropped);
           our own disk ROM unchanged (SAVE / LOAD / SAVE ,A / MERGE / OPEN / FILES rows as before).
           ✅ **SAVE / LOAD WORK (2026-12-09, [`AE_nmscalbas_ref.out`](../../scratchpad/AE_nmscalbas_ref.out)):** the
           NMS 1200's BINS / BINL call four more MS-BASIC locations (CALBAS), measured on the reference as a black box:
           $6B24 close file A (HL kept), $6C1C PTRFIL := 0, $4253 relink (VARTAB as the disk ROM set it), and BINL
           ends at NEWSTT ($4601) on BUF+10 = `:CLEAR`. main now has $6B24, $6C1C, $4253 pinned and NEWSTT ends a
           direct line at the prompt. On ZB_NMS_1200: SAVE, LOAD, LIST, RUN, SAVE ,A, ASCII LOAD as the reference.
           $54F7 (walks the program before SAVE, writes nothing) is not pinned: ours happens to return harmlessly.
           ✅ **FILES WORKS (2026-12-09).** The NMS 1200's FILES calls four more locations (black box,
           scratchpad/AE_nmscalbas_ref.out): $6A0E the file-name parse (a string expression; FILNAM, D = the drive),
           $7323 / $7328 a newline (unless at column 0 / always), $4AFF `xor a / ret`. main pins all four. On
           ZB_NMS_1200 as the reference: FILES, FILES"*.TXT", FILES A$, FILES "a:t*.*", FILES "NONE", FILES "",
           FILES 3, each followed by a working statement.
           🔴 **KNOWN DIFFERENCE:** FILES "A:" / FILES "B:" (a drive, no name): the reference lists the disk (B:
           asks for the diskette first); ours answers Bad file name. Our $6A0E runs parse_disk_fcb, which refuses
           an empty name; the reference's parse gives FILNAM blanks. The fix needs ~25 B in main, which has none
           near $6A0E. It also keeps the name's case and a `*` where ours upper-cases and expands to `?`; FILES
           lists the same either way.
           🟡 **FILE I/O (2026-12-09):** OPEN (OUTPUT / INPUT / APPEND, #1 and #2), PRINT #, CLOSE, INPUT$, EOF and
           reading three fields back match the reference. INPUT # reset the machine: the NMS 1200's H.BAKU handler
           drops its return word and jumps to MS-BASIC's own address past its BAKU call, $6E41 (not "the return
           + 8"; HL = the block + 3, C = the byte); main now pins `jp din_bk` there, and INPUT # / LINE INPUT # read
           the line.
           ✅ **EOF WORKS (2026-12-09):** the Syntax error was not the peeks: at the end the NMS 1200's EOF CALLFs
           MAKINT ($2F99, slot 0) with HL = -1, which sat inside MID$. Main pins MAKINT (page 0: a CALLF maps only
           page 0). EOF after INPUT #, after INPUT$ and in a two-line file now match.
           ✅ **LOF / LOC WORK (2026-12-09).** The NMS 1200's LOF / LOC call five MS-BASIC locations (black box,
           [`AE_nmscalbas_ref.out`](../../scratchpad/AE_nmscalbas_ref.out)): $521F CONINT, $6A6D (A = file -> HL =
           its block, A = its mode), $46FF (unsigned HL -> single), and three it CALLs directly in page 0, the math
           pack: $325C (DAC single x BC:DE single -> the double product, ARG = BC:DE as a double), $3042 (DAC+4..7
           zeroed, VALTYP 8) and $269A (DADD: DAC += ARG). Their contracts are measured with
           `scratchpad/mathpack_bb.py`; the bodies are basic/pubent-math.inc. Room (Joost, 2026-12-09: "okay, go",
           then "yes" to the logo ROM): C-BIOS's boot banner moved to the logo ROM (cbios-repack/banner-in-logo.patch),
           so BASIC starts 98 B lower; $269A is a `ret` stub in C-BIOS's INLIN (cbios-repack/dadd-slot.patch) that
           main overlays with `jp ms_dadd`. LOF and LOC at the start and after INPUT$ match the reference
           (203 203 / 203 611), and later float output is right.
           ✅ **CVI / CVS (2026-12-09):** the NMS 1200's H.CVI handler frees the string (FRESTR, $67D0) and CALLs
           $2F08 directly: VALTYP bytes from (HL) into DAC (+2 for VALTYP 2 / 3). Main pins it at $2F08 (a `jr`
           bridge in str_arg_open steps over it). CVI("AB") 16961 and CVS("ABCD") 4.24344, as the reference.
           ✅ **MKI$ / MKS$ / MKD$ (2026-12-09, Joost: "lets go the last mile"):** the NMS 1200's H.MKI handler
           CALBASes $517A (a check; a `ret` in ours) and $6627 (STRINI: A bytes of string space, DSCTMP = our RVDESC
           holds [len, body]), then CALLs $2F10 (DAC into the body) and $2EF3 (DSCTMP onto the temp stack) directly.
           Main pins all four; $2EF3 / $2F08 / $2F10 are one block of VALTYP moves in str-engine.asm. Room: str_arg_open
           and LEFT$ / RIGHT$ / MID$ moved into island 1 (C-BIOS's page 0, before the font); WAIT and COPY moved from
           page 1 to the low region; bload_sub moved to the end of cload.asm. `MKI$(-2)`, MKS$, MKD$, their CVx
           round trips, a 300-pass MKD$ loop through collections, and `CLEAR 5:A$=MKD$(1)` (Out of string space)
           match the reference. Our FRETOP is the body; the reference's sits one byte below it.
           📌 **For our own disk ROM (Joost asked 2026-12-09):** these rows test main, but they also show what a
           real MS-compatible disk ROM does: it jumps to fixed MS-BASIC addresses ($6E41) and errors where ours
           is lenient (main's extra peeks). Our disk ROM computes "return + 8", which is $6E41 with the reference
           BASIC, so it is not wrong; docs/archive/disk/disk-basic-hooks.md should name the address. Direction 4 (our disk
           ROM with the reference BASIC) should check our disk ROM against the NMS 1200's answers, not only accept
           what main sends.
        5. **Unrun claims:** every "the reference does X" in disk/docs and the disk sources cites an evidence file
           that shows X; one that does not is measured or deleted.
        6. **C-BIOS:** C-BIOS has no BASIC, so none of the above runs there; what a C-BIOS machine uses is the
           MSX-DOS boot, DSKIO and the BDOS. The release build boots MSX-DOS on a C-BIOS machine and passes the
           BDOS acceptance there: `make bdos-nobasic-acceptance` (the pinned CBIOS2_CUR_MSX1_EU_NOBASIC_DISK) on the
           shipped cartridge, plus one run with the cartridge inserted as the extension a user would install.
      📏 **PHASE A, CHECK 1 (2026-12-09):** over all 112 cells, ours claims 33, every one also claimed by the
        reference; the reference's other three: $FEAD H.BAKU (claimed since, D-FOREIGNCHAN),
        $FEBC H.POSD (patched code, first byte $33; no MSX1 statement seen to call it), $FD9F H.TIMI (the timer
        interrupt, the motor-off count: filed as D-MOTORTIMI). H.SETS ($FDF9) is claimed by both
        ([`AE_ifacecensus.out`](../../scratchpad/AE_ifacecensus.out)).
      📏 **PHASE A, CHECK 2 (2026-12-09):** 20 rows run the same hook sequence, 20 differ, every screen agrees
        ([`AE_ifacetrace.out`](../../scratchpad/AE_ifacetrace.out), scratchpad/xifacetrace.py). The classes: (1) KILL /
        NAME / COPY / FILES with a name: the reference runs BASIC's name parse (PARD, NODE, POSD for `*`), ours
        parses in its own handler; (2) LOAD, LOAD ,R, tokenised SAVE: the reference returns into BASIC, which closes
        file 0 (GETP, NTFL), ours closes in the ROM; (3) EOF / LOC / LOF / FIELD / an error on an open file: one GETP
        more on the reference; (4) BSAVE / BLOAD (D-FOREIGNCHAN, known); (5) bakucr (BAKU, blocked). One cause
        under most: the reference continues inside BASIC at points no stack word holds (RET<- in the traces), ours
        drops frames and returns further up, so the BASIC code between never runs. Only a program chained on these
        hooks can see it. ✅ Joost 2026-12-09: "I don't mind 1 and 2 unclaimed as long as all basic commands work
        fine": the hook-order classes stay as the documented difference; every BASIC statement must still work.
      📏 **PHASE A, CHECKS 1 + 2 RE-RUN (2026-12-11)**, after H.BAKU, the BSAVE / BLOAD conversion and H.POSD:
        (1) ours claims 35 cells, the reference 36; every one of ours is the reference's too, and the first bytes
        agree (H.POSD `33` on both). The one left: $FD9F H.TIMI (D-MOTORTIMI)
        ([`AE_ifacecensus3.out`](../../scratchpad/AE_ifacecensus3.out)). (2) 22 rows run the same hook sequence,
        20 differ, every screen agrees (acceptance 48/48) ([`AE_ifacetrace2.out`](../../scratchpad/AE_ifacetrace2.out)).
        bakucr agrees now; the differences are the 12-09 classes and nothing new: (1) FILES with a name, KILL, NAME,
        COPY: BASIC's name parse (PARD, POSD, NODE) on the reference, ours in the handler; (2) LOAD, LOAD ,R,
        tokenised SAVE, prefix: the reference closes file 0 back in BASIC (GETP, NTFL), ours in the ROM; (3) eofloc,
        eofbig, randio, field, fielderr, openkill: one GETP more on the reference (its LOC / LOF / FIELD handlers
        and an error on an open file enter GETP themselves); (4) bsave, bloadr, bsvvram, bsverr, wildname: the
        reference opens and closes the BSAVE / BLOAD file through NULO, GETP, NTFL, ours in disk/kernel-binio.asm.
        Classes 1 and 2 are the accepted hook-order difference; 3 and 4 are the same kind (no screen sees them).
      ✅ C-BIOS release: Joost 2026-12-09, "I'll drive this from c-bios when I have time later myself, that is not
        zerobas's job". zerobas's part ends at `make disk-ext` and phase A.
      📏 **PHASE A, CHECK 3, THE DISK HALF (2026-12-09):** clean. The disk ROM reaches BASIC through CALBAS to
        ERROR, CHRGTR, FRMEVL, FRMQNT, PTRGET, FRESTR and GETBYT, READYR by CALSLT, FRCSNG, the BIOS and the BDOS;
        no instruction uses any of zerobas main's code entries in disk/basic-resident-abi.inc (comments still name
        some) ([`AE_ifacecross.out`](../../scratchpad/AE_ifacecross.out)). $7F7C (main into the disk ROM) is
        phase B's half.
      📏 **PHASE A, CHECK 6 (2026-12-09):** green. `make bdos-nobasic-acceptance` 39/39 converged
        ([`AE_cbios_bdos.out`](../../scratchpad/AE_cbios_bdos.out)); the new `make disk-ext` (part of `make release`:
        build/disk-ext/zerobas-disk.rom + .xml, an openMSX extension) boots MSX-DOS and lists the disk on the C-BIOS
        checkout build with no disk of its own ([`AE_cbios_ext.out`](../../scratchpad/AE_cbios_ext.out)). The stock
        openMSX C-BIOS 0.29 refuses any non-cartridge ROM, so the release needs the current C-BIOS. Its disk-less
        machine, CBIOS2_CUR_MSX1_EU_NOBASIC, is installed beside the _DISK one by tools/install_cbios_msx2.py.
      📏 **PHASE A, CHECK 5 (2026-12-09):** a keyword scan finds ~624 lines stating a reference behaviour with no
        evidence path beside them, most `as the CF-3300` / `measured` comments in disk/*.asm
        ([`AE_uncitedclaims.out`](../../scratchpad/AE_uncitedclaims.out), approximate). ➡️ Not a release blocker:
        work it per touched file (cite or re-run each claim), the five sharpest first (disk/driver.asm@a5a782cb3:47, disk/fat.asm@a5a782cb3:107,
        disk/kernel-filecmd.asm@a5a782cb3:158, disk/kernel-dskfmt.asm@a5a782cb3:541, disk/init.asm@a5a782cb3:348).
      🏁 DONE WHEN: phase A ran (then the C-BIOS release is Joost's call) and phase B ran, the differences are fixed or filed by name, and the evidence is committed.
