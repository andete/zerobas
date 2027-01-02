- [x] **D-FOREIGNCHAN — Disk file channels under a foreign BASIC (OPEN, PRINT #): measure and price first**
      🎚️ TIER 6 — every edge (filed 2026-12-03): split out of D-FOREIGNBASIC by Joost's scope ruling.
      🤖 **AUTONOMOUS** — measure the whole chain, then build it one hook family per slice (Joost 2026-12-08, below).
      🧭 **JOOST 2026-12-03 ("Verbs now, channels later"):** on a foreign BASIC (the VG-8020 with this ROM as a cartridge)
        D-FOREIGNBASIC delivers the statement / function verbs (FILES, KILL, NAME, COPY, DSKF, DSKI$ / DSKO$, MKx$ / CVx,
        FORMAT), the error texts and MSX-DOS; disk FILE CHANNELS stay zerobas-only until this item has measured the
        MS-BASIC channel chain and priced it against the 16 KB (evidence/disk-rom-budget.md: the ROM is about full).
      📏 WHAT IS KNOWN (D-FOREIGNBASIC's measurements, evidence/xfbhook.py@3934b4f4d): OPEN "A:X" enters H.PARD (HL = the name,
        A = its length); its exit is the function shape (drop 4, A := the device, HL past "A:"), then H.NOFO and H.NULO
        (A = the device, E = the mode, HL = the file block: +0 mode, +4 device); H.NULO's handler must write +0 / +4.
        PRINT # and CLOSE then enter H.GETP, and neither a RAM dispatch table nor the block in HL answers it.
      📏 **LOAD'S CHAIN (2026-12-04, the LOAD-only piece for AUTOEXEC; evidence/xchanload.py@3934b4f4d: hook cells + registers +
        RAM >= $8000 only):** the VG-8020 + NMS 1200, `LOAD"AUTO.BAS"` (ASCII): PARD (HL = the name, A = 8) -> NODE
        (A = $FF: no device in the name) -> MERG (D = **0** = the device, E = 1) -> NULO (HL = the block $DC67, A = 0,
        E = 1 input) -> GETP (A = 0, HL = block+4, DE = 4) -> SETF (A = 1, HL = the block, PTRFIL := the block) -> INDS
        once per byte (HL = the block; +6 counts) -> GETP -> NTFL. The block after the open: +0 the mode (1), +1/+2 a RAM
        pointer ($DE92, the disk ROM's own), +3 the read-ahead byte, +4 the device (0), +6 the position
        ([`AE_chanload1.out`](../../evidence/AE_chanload1.out)). Ours (the VG-8020 + this ROM): PARD, NODE, MERG with D = $FF (no NODE handler:
        nothing supplies the default drive), NULO, then ERRP 51 "Internal error" -- it never reaches GETP
        ([`AE_chanload_zbf.out`](../../evidence/AE_chanload_zbf.out)). So the earlier "stuck past H.GETP" was OPEN "A:X" with OUR PARD's device 1;
        a plain LOAD stops one hook sooner. ➡️ The LOAD piece: NODE (device 0), NULO (open for input, fill +0..+6),
        GETP / SETF (their exits: measure next, from the state at the following hook), INDS (a byte), NTFL (close) --
        under 2026-12-04's ONE MECHANISM ruling these REPLACE zerobas's own LOAD hooks, not sit beside them: design
        and price before building (disk ROM 0 B free).
      📏 **LOAD's EXITS (2026-12-08)**: xchanload.py `--exits` also breaks on each cell's own RET (cell + 4, RAM), so
        a handler that returns normally shows its exit state there ([`AE_chanload_exits.out`](../../evidence/AE_chanload_exits.out); the VG-8020 + NMS 1200).
        NULO's exit: PTRFIL := the block; the block +0 mode 1, +1/+2 $DE92 (the disk ROM's buffer), +3 the first byte
        read ahead, +4 device 0, +5 $FF, +6 position 0. GETP (in: HL = block+4) exits HL = the block, A = its mode (1).
        INDS exits A = the byte, CF = 0, HL = BASIC's line buffer; +3 then holds the next byte, +6 counts; the
        closing Ctrl-Z comes back with CF = 1 (AF $1ABB). NTFL's exit: PTRFIL = 0, A = 0. (An unclaimed hook also
        returns through its RET: the line is what BASIC goes on with, whoever produced it.) Predicted: the byte in A
        with CF clear, CF at the end -- hit. ➡️ Next: design the LOAD handler set on these contracts and price it
        against what leaves the disk ROM (zerobas's own LOAD hooks, by the ONE MECHANISM ruling); building waits for
        Joost's call on the price.
      📏 **WHICH HOOKS A DISK ROM CLAIMS (2026-12-08)** -- each cell's first byte after boot, $F7 claimed / $C9 empty
        ([`AE_hookclaim.out`](../../evidence/AE_hookclaim.out), evidence/xhookclaim.py@75c35e018): the NMS 1200 claims GETP NOFO NULO NTFL BINS BINL FILE DGET
        FILO INDS LOC LOF EOF BAKU PARD NODE; SETF, MERG, SAVE, RSLF, SAVD, FPOS, DEVN, GEND stay BASIC's. Ours claims
        NULO NTFL FILE DGET FILO INDS. (Predicted GETP unclaimed -- MISS: the device answers it.)
      📏 **TODAY'S SIDE (2026-12-08, a Sonnet read of disk/ and basic/, spot-checked here):** zerobas uses four of these
        cells with private conventions. $FE5D (NULO) is a SELECTOR multiplexer -- A = FOPEN_SEL (SAVE, BSAVE, BLOAD,
        AOPEN, GETB, OCHK, MAKE, APND, RAND, INP, AUTO, LOAD; disk/kernel-hooks.asm hk_dpload), status back in
        DISKOP_STATUS, CF = claimed; MS passes HL = the block, A = the device, E = the mode. $FE8A (INDS) takes A = an op
        (0 byte, 1 raw, 2 EOF peek, 6 LOF, 8 LOC) and the channel in FCH_ACTIVE, and already answers MS's way: A = the
        byte, CF = the end. $FE62 (NTFL) takes A = the mode, FCH_ACTIVE; $FE85 (FILO) A = the byte, FCH_ACTIVE. The block
        layout is already MS's (FILTAB words, the 9-byte header: +0 mode, +3 read-ahead, +4 device, +6 position).
        PTRFIL ($F864) is NOT a block pointer here: its low byte is zerobas's PRDEST (0 screen / 1 file), written in
        four places. None of PARD, NODE, GETP, SETF, MERG is touched by zerobas.
      💰 **THE LOAD-ONLY PIECE, PRICED (2026-12-08; estimates, ±30 %):** in MS's convention, on both BASICs (ONE
        MECHANISM): PARD (the "A:" prefix -> A = the device, fb_parse's front, ~15 B), NODE (A := the default drive,
        ~4 B), NULO for mode 1 (HL = the block: mount, find, fill +0 / +3 / +4 / +6, PTRFIL := the block; over din_open
        and fat_io_find, ~40 B), GETP (block + 4 -> the block, A = its mode, ~6 B), INDS (the block -> the channel,
        then op 0, ~15 B), NTFL for mode 1 (PTRFIL := 0, the row freed, ~10 B): **~90 B in the disk ROM.** What leaves
        it: hk_aopen + hk_agetb (ASCII LOAD's two private arms, 34 B) and their two selector tests (~8 B): **net ~+50 B**.
        The disk ROM's free space is pads only (the largest 24 B); ~50 B needs a carve. Main's side: ASCII LOAD
        drives PARD .. NTFL itself, and PTRFIL becomes the block pointer MS-BASIC has -- PRDEST's four writers and
        ISFLIO change with it (main has room to find, Joost 2026-12-04). The rest of the chain (OPEN's modes 2 / 3 /
        4, FILO, NOFO, EOF, LOC, LOF, BAKU, BINS, BINL) is the same move done wide; measure each one's contract first.
      🧭 **JOOST 2026-12-08** (asked: the LOAD piece now, the whole chain in one move, or park): "what is closest to
        reference, and what gets us there in an efficient way?" -- so: MS-BASIC's convention on every channel hook,
        one handler set (closest), reached by measuring the WHOLE chain once (tokenised LOAD / SAVE included), then
        converting one hook family per slice on both BASICs -- LOAD first (AUTOEXEC.BAS), then OPEN for input,
        output, the rest. No transitional second convention on a cell: each slice moves its operation fully.
      ➡️ Measure H.GETP's answer, then each channel hook's (H.FILO, H.INDS, H.NTFL, H.EOF, H.LOC, H.LOF, H.BAKU, H.BINS,
        H.BINL, H.DGET), the file block's layout (MS-BASIC's FILTAB / PTRFIL, published cells), and price the handler
        set against the disk ROM's room.
      ✅ 2026-12-08 MEASURED, the whole chain on the reference (the VG-8020 + NMS 1200;
        [`AE_chanall_ref.out`](../../evidence/AE_chanall_ref.out), evidence/xchanload.py@3934b4f4d --exits):
        - Every file statement: PARD, NODE, then the verb's own hook (NOFO for OPEN, SAVE, MERG for LOAD), then NULO
          with E = the mode: 1 input (OPEN and LOAD), 2 output (OPEN and SAVE ,A), 4 random, 8 append, $80 a
          tokenised SAVE. Close is GETP then NTFL.
        - OPEN for output / append: GETP, SETF, then FILO once per byte. Input: INDS once per byte (24 entries for the one
          LINE INPUT).
        - EOF, LOC and LOF are each preceded by SAVD then GETP; LOC and LOF call GETP again inside and return.
          Prediction MISS: I expected each function to reach its own hook directly. Printed: EOF 0, LOC 41, LOF 41.
        - Random: GETP twice after NULO, then SETF + DGET per PUT / GET.
        - Tokenised SAVE: SAVE, NULO E=$80, BINS; the BINS handler itself calls GETP and NTFL, then returns.
          SAVE ,A: no BINS, FILO per byte of the listing.
        - LOAD (tokenised): MERG, NULO E=1, BINL. BINL never returns to its hook; the handler loads, GETP + NTFL,
          and leaves through NEWSTT (IX = $4601 at its GETP).
        The chain is on [disk-basic-hooks.md](../../docs/archive/disk/disk-basic-hooks.md). ➡️ Re-price the LOAD handler set on
          it: a tokenised LOAD (and AUTOEXEC.BAS) goes through BINL, not INDS, so BINL joins the set.
      💰 **RE-PRICED with BINL (2026-12-08; estimates, ±30 %):** adds: PARD ~15, NODE ~4, NULO mode 1 ~40 (mount,
        find, fill the block, read ahead +3; shared by both LOADs), GETP ~6, INDS adapter ~15, NTFL mode 1 ~10, BINL
        ~25 (the block -> hk_dpload's loop from after its open, the text pointers, close, NEWSTT through RDPRIM; a
        failure through ERROR) = ~115 B. Leaves: hk_aopen + hk_agetb 34, their selector tests ~8, hk_dpload's open
        front once NULO does it ~15 = ~57 B. **Net ~+60 B.** Room after the 16 B carve: 262 B in pads, the three
        largest 24 + 23 + 20 = 67 B (before $436C, $7F7C, $4C29), so it fits only split over three regions and leaves
        nothing for MKx$/CVx. Held for Joost's call on the price (this item's rule above).
      🧭 **JOOST 2026-12-08:** "does it make sense to first remove the bits that have to go, then look for more space,
        and then move in the new code" -- yes: remove (build only), measure where the room opened, carve there if
        short, then add; one slice, one gate, since our ASCII LOAD needs the arms until main drives the MS chain.
      🧭 **JOOST 2026-12-08:** asked where zerobas's private crossings (the $FE5D selector arms, $FE8A's op codes,
        $FE62's close) should live once LOAD takes the MS convention -- a pinned entry, private RAM cells, or shared
        cells for now: "we cannot have private crossings". So no zerobas-only crossing survives: main drives OPEN,
        PRINT #, INPUT #, EOF / LOC / LOF, CLOSE, GET / PUT, SAVE, LOAD / MERGE, BSAVE / BLOAD and AUTOEXEC through
        the MS hooks with MS-BASIC's registers, and the disk ROM keeps one handler set. The families still convert
        one at a time inside the work, but nothing ships with a cell carrying two conventions or a crossing of our
        own. First: measure every contract the hooks page lists as not yet measured.
      🧭 **JOOST 2026-12-08:** "it is okay to temporary break zerobas basic". So the disk ROM converts first, one family
        at a time (LOAD + AUTOEXEC first): its private arms go, the MS handlers come in, and the foreign BASIC gains
        the family at once; zerobas BASIC's same family is broken until main drives the MS chain. Each break is
        listed here with the gate rows it turns red, and those rows are the done test for main's side.
      🧭 **JOOST 2026-12-08:** "lets spend the extra effort to make sure we really fit this correct and optimally as this
        is the end-game for the disk rom". So the conversion is planned whole, not fitted piece by piece:
        (1) every channel contract measured (the hooks page's "not yet measured" list); (2) every span the private
        convention leaves classified ENGINE (kept, reused) or GLUE (deleted): with the private rows dropped, 154
        spans / ~2.2 KB go dead, 15 regions, the largest before $53A7 (625 B), $5C11 (606 B), $75A5 (501 B), $4C29
        (218 B); (3) the complete MS handler set designed on the kept engine, sized per routine; (4) a placement plan
        that packs every routine into the regions between pins (fall-throughs and jr reach kept), built once.
      📏 **STEP 1 MEASURED (2026-12-08, build only, reverted):** hk_aopen, hk_agetb, a0_getb and their two selector
        tests out: `make diskmap` 262 -> 319 B in pads (+57, the estimate), two new runs: 35 B before $5FE5
        (kernel-basent.asm) and 30 B before $75A5 (kernel-errtext.asm). Runs >= 16 B now 35 + 30 + 24 + 23 + 20 =
        132 B against ~115 B of new code (part of it hk_aopen's mount / find / din_open calls again, inside NULO).
        So step 2 (more room) is likely not needed; MKx$/CVx would then have the small pads only.
      ✅ **LOAD FAMILY CONVERTED (2026-12-08):** every channel contract re-measured in seconds once the probe
        watched its cells with breakpoints ([`AE_chanret_ref.out`](../../evidence/AE_chanret_ref.out)): a dropping
        hook's registers are the words BASIC pushed before the call, and the word its `ret` pops is none of them,
        so a handler drops BASIC's return word too (ch_drop, ch_drophl, ch_dropall). The disk ROM now answers
        NODE, NULO (mode 1), GETP, INDS, NTFL and BINL in MS-BASIC's convention, and every private channel arm is
        gone: the dead sweep took 1,348 B (the selector dispatcher, hk_chin, the OUTPUT / APPEND / SAVE ,A / BSAVE /
        BLOAD / AUTOEXEC arms and the engine only they reached; git has the engine back for each family). `make
        diskmap`-class room after: 1,160 B in runs of 16 B or more. On the VG-8020 with this ROM, the same as the
        reference ([`AE_loadfamily_zb.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_loadfamily_zb.out)): LOAD and LOAD ,R of a tokenised
        file, ASCII LOAD ,R, OPEN FOR INPUT + LINE INPUT # + CLOSE, OPEN of a missing file (53). Found on the way:
        +7 = $80 is what sends BASIC's LOAD to BINL; GETP must leave CF clear; LOAD ,R keeps other files open
        (disk-basic-hooks.md, "Hooks that never return").
        - MKD$ widens the single itself (four zero BCD bytes): a call to FRCDBL at $303A rebooted the VG-8020,
          a call to FRCSNG at $2FB2 did not. All 23 foreignbasic rows agree after it
          ([`AE_fbmkd_acc.out`](../../evidence/AE_fbmkd_acc.out)).
        - Residual: our LOAD ,R ends through a `:RUN` direct line, which closes other open files; the reference
          keeps them. The reference's own route back is the word not pushed by BASIC, which the clean-room line
          keeps unread.
          ✅ Gone (measured 2026-12-10, evidence/AE_fix3_before.out row loadr): LOAD "R.BAS",R and an ASCII
          one read the still-open file #1 on both machines; the LOAD family's conversion (79d936670) removed the
          `:RUN` route.
        - Residual: FRE(0) is 2 lower on the VG-8020 with this ROM than with the NMS 1200, from boot on (23430
          against 23432), not from this change.
          ✅ **Explained (2026-12-10, evidence/AE_fre2.out, work-area cells by PEEK):** HIMEM is $DE77 on ours and
          on the CF-3300, $DE79 on the NMS 1200; everything below (MEMSIZ, STKTOP, FILTAB, the blocks) follows it.
          The CF-3300 with its own BASIC shows FRE(0) 23408, as ours. So the 2 B are the disk interface's RAM claim,
          and ours is the CF-3300's (DISK_HIMEM), the interface this ROM implements -- not a defect.
          Why the interfaces differ (evidence/AE_himem_parts.out): the FDC driver's own work area under SLTWRK is
          10 B on the CF-3300 ($F1BF), 8 B on the NMS 1200 ($F1C1); ours claims the CF-3300's 10 B and keeps its
          driver state at fixed cells instead. 🧭 JOOST 2026-12-10: "stick to the CF-3300 layout but document it" --
          disk/docs/overview/work-area.md, "Why the CF-3300's numbers".
        - 🧭 **JOOST 2026-12-09: (A), the disk ROM's hand-over, as the reference.** ✅ **Done (2026-12-09):** the hand-over
          (disk/kernel-errtext.asm hrunc_tail) writes `0,RUN"AUTOEXEC.BAS",0` and the trampoline at BUF+9 on both
          hosts, the quote zeroed when auto_find finds no file, and once after a running program's $4022 ('B','B',
          whose high byte it clears). A foreign BASIC runs BUF+10 itself; zerobas's main (basic/cload.asm
          autoexec_run) hands it to dispatch_line when a disk ROM is there and the quote is in place. auto_find
          builds the name from the template through fb_83, hka_name gone; fdc_seek, ms_node and ldir_11 moved to
          the $5FE5 / $53A7 pads, fch_modes_ptr to main's $4C64 pad. fopen_cross and FOPEN_SEL_AUTO removed.
          Program / ASCII run, empty / none end at Ok, the same on the reference, under the VG-8020's BASIC and
          under zerobas (evidence/AE_autoexec_ref.out); tests/test_bootdate.py's 'B','B' row passes.
          ✅ **Back (2026-12-09):** OPEN (all four modes, `LEN=`) and CLOSE on H.NOFO, H.NULO and H.NTFL, in
          BASIC's frame; MKI$ / MKS$ / MKD$ and CVI / CVS / CVD on the function exit (spec-live's six pages agree,
          their disk groups DMK, DCV, DFX, DFY read again). Then PRINT # on H.FILO, INPUT # / LINE INPUT # / INPUT$
          on H.INDS with H.BAKU for the look-ahead, EOF / LOF / LOC on their hooks (basic/mschan-in.inc); a CR from
          a disk file takes the LF after it in main's reader, as MS-BASIC's does. LOC of an input file is now
          H.LOC's random record, not LOF. Then FIELD, LSET and RSET on their hooks as KILL calls its own (HL past
          the token, out through NEWSTT); GET / PUT in H.DGET's frame (HL = PTRFIL = the block, the text twice over
          the return address).
          ✅ **LOAD, LOAD ,R, RUN "file" AND MERGE BACK (2026-12-09):** file 0 opened with H.NULO, mode 1 (main's
          ms_load_open); a tokenised file (block +7 bit 7) goes to H.BINL with FILNAM+0 = $FF for ,R and RUN, an
          ASCII one is read on H.INDS (dsk_ascii_drive) and closed on H.NTFL; MERGE of a tokenised file closes
          file 0 and is 61. BINL ends in the disk ROM's `:RUN` / `:CLEAR` through NEWSTT, so main's NEWSTT
          ($4601) now adopts a program code outside BASIC loaded (PRGEND := VARTAB - 2, relink) and CURLIN = $FFFF
          as direct mode (basic/cload.asm newstt_go). The private LOAD walk (sub/loadwalk.asm, tenant 36) and
          the AOPEN / GETB / LOAD selectors on main's side are gone. The VG-8020 and zerobas print the same
          screens for `A=5:LOAD"T.BAS":PRINT"NOTHERE"`, LIST, `LOAD"A.BAS",R` (ASCII), a trapped 53 in a program
          (ERL 20) then `LOAD"T.BAS",R` from the program, MERGE of a tokenised file (61) and of an ASCII one,
          `RUN"T.BAS"` (files saved by the VG-8020).
          ✅ **SAVE AND SAVE ,A BACK (2026-12-09):** file 0 opened with NULO's mode $80, then H.BINS (main's
          ms_save_tok); for `,A` mode 2, the listing through H.FILO a byte at a time and H.NTFL, whose close writes
          the Ctrl-Z (main no longer writes its own, nor hands the disk ROM a whole LIST window with A = 0). The
          VG-8020 and zerobas print the same screen for SAVE, SAVE ,A, both LOADed back, `SAVE"T.BAS"x` and the two
          LOFs, and write byte-identical T.BAS and A.BAS, dates included.
          ✅ **THE NAME'S HOOKS BEFORE THE OPEN (2026-12-09):** main's ms_fname now enters H.PARD, H.NODE (no
          device in the name, A = $FF), then H.MERG (LOAD, RUN, MERGE) or H.SAVE (SAVE) with A = D = the drive,
          E = 1, HL = the text past the name; OPEN stops after NODE and goes on to H.NOFO. Order and registers as
          the reference's ([`AE_namehooks.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_namehooks.out)). The boot's AUTOEXEC.BAS
          look-up no longer restarts DSKCHG's count (R-DC-READ).
          ✅ **BSAVE AND BLOAD BACK (2026-12-09):** for a disk name main parses it as MS-BASIC does: H.PARD with HL =
          the name, A = E = its length, a return address in slot 1 (a drive prefix returns there) and the parse's
          own return word in slot 3, which the disk ROM points at its BSAVE / BLOAD (basic/files.asm ms_fname,
          reached as the sub ROM's continuation ms_bsv); FILNAM holds the 8.3 name and HL the text past it when
          that word is taken. The VG-8020 and zerobas print the same screens for BSAVE / BLOAD plain, with an
          offset, `A:` and `,R`, `,S`, BSAVE with one address and none, BLOAD of a missing file and of a text
          file, a wildcard BSAVE, and a trapped 53 in a program; the files are byte-identical. AUTOEXEC.BAS and
          BSAVE / BLOAD in a THEN / ELSE clause, broken then, are fixed below (2026-12-09).
          ✅ **SAVTXT as MS-BASIC keeps it (2026-12-09):** the `:` before the statement, the line before's end
          byte at a line's start, KBFMIN's `:` before the direct buffer; a THEN / ELSE clause keeps its IF's.
          Main's readers step past it (basic/field.asm stmt_start). The VG-8020 and zerobas print the same SAVTXT
          for a direct line, `A=1:`, `A=1:  :`, a THEN clause, an ELSE clause, a line's first statement and its
          second. So GET / PUT take the right verb, and FIELD no longer works by luck.
          ✅ **GET / PUT IN A THEN / ELSE CLAUSE (found and fixed 2026-12-09):** ms_dget took the verb from SAVTXT,
          which names the IF there (on the VG-8020 too: $801E, the IF's `:`), so `IF 1 THEN GET #1,2` read nothing,
          on a foreign BASIC as well. The VG-8020 enters H.DGET with C = $91 for GET and $06 for PUT, plain, in a
          clause, any file number, with or without `#` and a record ([`AE_dget_verb.out`](../../evidence/AE_dget_verb.out));
          no stack slot holds the token. ms_dget keeps C (GP_FLAGS) and mdg_xfer tests its bit 7; main enters with
          the same BC. foreignbasic_acceptance randio, randerr, field, fielderr, bsave, bloadr: SAME.
          🔴 **FIELD AND BSAVE / BLOAD IN A THEN / ELSE CLAUSE (by reading, 2026-12-09; BLOAD now run):** ms_fiel finds its
          text, and mpd_div BSAVE / BLOAD's token, from SAVTXT the same way (disk/kernel-basent.asm ms_stmt), so in a
          clause they read the IF. Measure first what the reference's hooks are entered with there (H.FIEL's
          registers; for BSAVE / BLOAD, which register or slot tells them from other PARD callers).
          📏 **H.FIEL MEASURED (2026-12-09, [`AE_fiel_ref.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fiel_ref.out)):** A = the byte
          after FIELD (CHRGTR's: $12 for `1`, `#`) in both. In the THEN clause HL = the text after the token
          (`#1,4 AS `); in the plain statement HL is a ROM address and no stack slot (16) holds a text pointer
          near it, while SAVTXT is the `:` before FIELD there and the IF's `:` in the clause. So the reference's
          handler finds the plain statement's text some other way: next, the alternate registers and the work
          area's text cells at the hook.
          📏 **H.PARD in a THEN clause (2026-12-09):** zerobas now fails it too (`IF 1 THEN BLOAD "P.BIN"` is 56;
          the VG-8020 loads it). No work-area cell names the statement at H.PARD: across BSAVE, BLOAD and LOAD,
          plain and after THEN, only the text and pointers that follow its length differ; registers are the same
          but HL ([`AE_pardstmt_ref.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_pardstmt_ref.out)). For a literal name HL is on its
          first character in the crunched line and the token is the byte before the quote, in both forms; a name
          given as an expression leaves HL in string space, so that alone does not decide it.
          🔴 **THE ROOT: WE IDENTIFY THE STATEMENT, THE REFERENCE IDENTIFIES THE CALL (measured 2026-12-09).**
          A USR routine called from inside BSAVE's file-name expression enters H.PARD itself with a sentinel
          word in slot 3. The reference leaves the sentinel alone; our disk ROM replaces it (takes over as if
          BSAVE had called). BASIC's own BSAVE call is taken over on both. So the reference decides from the call
          it was entered from, while ours decides from the statement text SAVTXT points at
          ([`pard_caller.py`](../../probes/disk/pard_caller.py),
          [`AE_pardcaller_ref.out`](../../evidence/AE_pardcaller_ref.out)). The THEN / ELSE failure is one
          symptom; any H.PARD from a nested call during BSAVE / BLOAD is another (ours wrongly takes over).
          The same substitute was in ms_fiel (FIELD's text from SAVTXT). ✅ FIXED 2026-12-09: the reference
          continues from H.FIELD's own HL / A (a constant already read included: BASIC resumes it), and so does
          ms_fiel now; main calls the hook on the argument as MS-BASIC does. THEN / ELSE / two FIELDs in one IF /
          the error rows match on the VG-8020 with our disk ROM and on zerobas
          ([`AE_fielhl_ref.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fielhl_ref.out)). ms_stmt and the disk ROM's SAVTXT are gone.
          Knowing "which call" on a foreign BASIC means knowing its return address, which the clean-room
          rules forbid recording. 🧭 Joost 2026-12-09: record the two words once (HO_BSAVE_RET $6E95,
          HO_BLOAD_RET $6EC9, [`AE_pardret_ref.out`](../../evidence/AE_pardret_ref.out)). Measured with
          `pard_caller.py --word`: the reference takes over on exactly those words in any context (PRINT
          included) and on no neighbour, so no work-area state takes part. ✅ The disk ROM's mpd_div now
          does the same (the THEN / ELSE and nested-call rows match the reference on the VG-8020).
          The two words are the same on the CF-2000 (Japanese MSX BASIC 1.0) and the NMS 8250 (MSX2 BASIC), and
          the NMS 8250's own disk ROM also keys on the exact word (Joost asked, 2026-12-09).
          ✅ Main's BSAVE / BLOAD now return through MS-BASIC's own words: ms_bsave / ms_bload push $6E95 /
          $6EC9 for the parse, and two pinned stubs there raise Bad file name when no disk ROM takes over.
          `IF 1 THEN BLOAD "P.BIN"` loads on zerobas as on the VG-8020 (bscmp part 1).
          🔴 **BSAVE's ADDRESS CHECKS (found 2026-12-09, not yet fixed):** the reference raises Illegal function
          call for a RAM BSAVE whose start is below $8000 or whose end is below its start; ours saves the first
          and hangs on the second (a wrapped length). A name with a wildcard and no addresses is Syntax error
          there (arguments first), Bad file name here. bsv_go's, so zerobas and a foreign BASIC alike
          ([`AE_bsvrange_ref.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bsvrange_ref.out)).
          ❓ **BUDGET (2026-12-09): the address checks need ~20 B in bsv_go's segment ($782B..$7F7C, 1 B free).**
          ✅ **Fixed 2026-12-10:** the range checks in 0ac6b8b09 (bsv_chk, moved out of the FDC window by 620189ee7).
          The wildcard rows (Joost 2026-12-10, "lets fix these 3 now"): every open refuses a `?` or `*` name, 56
          (3f50cef97, msn_nowild) -- OPEN FOR OUTPUT, SAVE and SAVE ,A had made files named A?.TXT, B*;
          evidence/AE_fix3_wild_after.out. Left: a name STARTING with `*` and too few BSAVE addresses is Syntax
          error there, Bad file name here. BASIC's parse calls H.POSD for a leading `*`; the NMS 1200 writes
          `inc sp / inc sp / jp $6F1D` into that cell (RAM, read by PEEK), so BASIC goes on to H.NODE and the
          arguments. Matching it needs the cell written at INIT and, for zerobas BASIC, a main pin at $6F1D.
          ✅ **Fixed 2026-12-10 (Joost: "fix it"):** db881ab5f. INIT copies the 5 bytes into H.POSD on every host;
          zerobas BASIC's ms_fname calls H.POSD and pins $6F1D (jp msf_node); its BSAVE no longer refuses a
          wildcard before the arguments. Disk ROM room from three block moves (62 B free after). Row wildname,
          48/48; [`AE_posd_cell.out`](../../evidence/AE_posd_cell.out); page
          [H.POSD](../../disk/docs/hooks/H.POSD.md).
          The check, after the argument count: skip with ,S; start's bit 7 clear -> 5; end - start borrows -> 5
          (two `jp c` to an existing `ld a,5`-raise label, ,S kept in C from bsv_args' `rla`). The ROM has ~73 B
          free in about 45 pads of 1..5 B. No move fits: a chained search (a block out of the segment, the
          target segment first sending its own small blocks to other pads) finds nothing, no `jp` there can be
          a `jr`, and the repeated tails gain 1 B each at best. Options for Joost: name something to drop or
          shrink, or a larger reshuffle of the page-1 tail (runtime.asm / kernel-dirsearch.asm) as its own
          slice. The wildcard ordering costs more again (the name check moves behind the arguments).
          ✅ **BLOAD WITH THE DISK EJECTED MID-FILE IS DISK OFFLINE, AS THE REFERENCE (measured 2026-12-09):** an
          eject partway through an 8 KB BLOAD prints Disk offline on the reference, on our disk ROM under the
          VG-8020's BASIC and under zerobas ([`AE_bloadeject_ref.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bloadeject_ref.out)).
          The "swallowed" reading came from test_hk_dpbload's "eject mid-file" row, which fails the sector read
          with CF and 70 pending; an eject on the machine does not end there.
          ✅ **OPEN OF A FILE ALREADY OPEN IS 54 (found and fixed 2026-12-09):** `OPEN "HI.TXT" FOR INPUT AS
          #1` then the same AS #2 opened it twice: main's private check went with main's side of OPEN, and the
          disk ROM's NULO (msn_open) never checked, on a foreign BASIC too. On the VG-8020 + NMS 1200 a file open
          under another number is 54 in every mode (INPUT twice, INPUT then OUTPUT, OUTPUT then INPUT or APPEND,
          random twice); a closed one reopens. msn_open now runs hkk_open_check before it marks the block open
          (so the row's old name is not looked at), paid for by moving dta_from_dos and ldir_11 into two pads.
          The two machines print the same screens; foreignbasic_acceptance has the row (open54), SAME.
          The rows (static gate on 79d936670): unit-test test_bootdate, test_hk_auto_name, test_hk_dpbload,
          test_hk_dpbsave, test_loadbase, test_loadrun, test_save_fathold, test_seqin (their subjects, the private
          crossings, are gone: each is rewritten on the MS chain or deleted with main's side); test_bootdate and
          test_hk_auto_name are back (2026-12-09: their hk_auto rows went, auto_find's look-up is tested instead; the
          'B','B' skip returns with AUTOEXEC.BAS); the six left test the old LOAD / SAVE / BSAVE / BLOAD / INPUT #
          arms and are rewritten on ms_binl, ms_bins, bsv_go and ms_inds; spec-live KMC (MKI$ /
          MKS$ / MKD$); kwsweep's 28 disk-verb and MKx$ divergences, and tiers-md, which follows kwsweep.
      ✅ **OUTPUT FAMILY + EOF / LOC / LOF CONVERTED (2026-12-08):** NULO modes 2 and 8, FILO, NTFL's Ctrl-Z /
        last record / entry, and EOF / LOC / LOF, on the restored record writer (dout_put / dout_write, hcc_entry).
        FILO's byte is slot 1's high half, BASIC's `push af` (`xchanload.py --byteof`,
        [`AE_filo_ref.out`](../../evidence/AE_filo_ref.out)); APPEND leaves +0 = 2 and +6 on the Ctrl-Z
        ([`AE_append_ref.out`](../../evidence/AE_append_ref.out)). EOF / LOC / LOF leave by dropping BASIC's
        return word. An input file's LOC is its random record (256 after one line of a 1,293 B file), not its LOF
        as main had it. 29 of 29 foreignbasic rows agree ([`AE_outfam_acc.out`](../../evidence/AE_outfam_acc.out):
        openout, append, savea, bigout, eofloc, eofbig new).
        - Residual: a CLOSE that fails (disk full, write-protected) raises with the file still open and its mode
          2; the CF-3300 turns the block to random (+0 = 4) and frees the chain, so the next CLOSE writes the entry
          only. That needs a per-file mark the FCB row has no byte for.
          ✅ **Fixed 2026-12-10 (b51907e14):** no per-file mark needed -- ms_ntfl makes the block random (+0 = 4)
          BEFORE the output flush, so a failing flush leaves it random, as the CF-3300 and the NMS 1200 do; the next
          CLOSE writes the entry only (LOF 0 after). PRINT # to a non-output block is now Bad file mode (ms_filo,
          the reference's H.FILO answer; ours wrote into random files). evidence/AE_fix3_close_after.out.
      ✅ **TOKENISED SAVE CONVERTED (2026-12-08):** NULO $80 makes the file, BINS writes $FF and TXTTAB..VARTAB
        through the record writer and closes it, then drops BASIC's return word as EOF does (the reference's
        exit: [`AE_bins_ref.out`](../../evidence/AE_bins_ref.out); a plain return is Bad file name). Row
        savetok agrees.
      🧭 **JOOST 2026-12-08: "PARD seems like a hook a disk basic should provide?" / "should we look at the other
        hooks to see what others make sense from their description?"** The reference's claim census
        ([`AE_hookclaim.out`](../../evidence/AE_hookclaim.out), confirmed by a work-area diff at NODE's exit,
        2026-12-08) is the target list. Still unclaimed here: PARD (the
        drive prefix: `"A:X"` returns A = 1, HL past `A:`, and NODE is skipped,
        [`AE_pard_ref.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_pard_ref.out)), NOFO (OPEN without FOR), BAKU (INPUT #'s one-byte
        back-up), POSD (patched, not a call), and H.SETS outside the channel range. Each gets its contract measured,
        then its handler; NODE's prefix parse moves to PARD.
      ✅ **BSAVE / BLOAD CONVERTED (2026-12-09):** H.PARD takes the statement as the reference does: for a disk
        name in a BSAVE or BLOAD statement, BASIC's stack slot 3 at H.PARD (the word the name's parse returns
        through; the only one H.PARD changes, and only for these two statements,
        [`AE_pardslot_ref.out`](../../evidence/AE_pardslot_ref.out)) is pointed at a CALLF stub in RAM, so the
        parse returns into disk/kernel-binio.asm with HL on the `,` past the name. The arguments go through FRMQNT;
        the file is file 0's block through ms_nulo's open (msn_open). BLOAD of a file without the $FE marker is Bad
        file mode, as on the reference. Rows bsave, bloadr, bsvvram, bsverr agree, 39 of 39
        ([`AE_binio_ref.out`](../../evidence/AE_binio_ref.out),
        [`foreignbasic_binio_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/foreignbasic_binio_run.out)).
        - The reference's word equals no hook cell (H.PARD $FEB2, $FEB7, NULO, GETP;
          [`AE_pardtarget_ref.out`](../../evidence/AE_pardtarget_ref.out)), so its target is its own and
          unread. What IS observable ([`AE_binhooks_ref.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_binhooks_ref.out)): BASIC's own
          BSAVE / BLOAD carries on after the redirect -- SAVEND / SAVENT are set before H.NULO fires (A = the drive,
          E = 2 or 1, BC = the start or the offset, HL = file 0's block), the bytes move inside NULO, then BASIC's
          close fires GETP and NTFL. Ours fires none of the three. Matching it needs either the point in BASIC the
          reference re-enters (unread, clean-room) or calling our own frame-dropping NULO / GETP / NTFL handlers
          from inside the ROM under fake BASIC frames. ✅ A known difference (Joost 2026-12-09), unless the NMS
          1200 turns out to need it; only a program chained on those hooks during BSAVE can see it.
        - The room came from the disk ROM: about 400 B, by compaction (shared helpers, fat_free_chain reused) and
          by moving small routines into the holes between the pinned DOS entries. 112 B stay free, in holes of 9 B or less.
      ✅ **PRINT # COLUMNS + MERGE (2026-12-09):** PRINT #'s comma zones and TAB went wrong on a disk file: BASIC
        reads the block's +8 for the file's column, and our open left BASIC's $FF there. The reference's open sets
        +5, +7 and +8 to 0 in every mode; dop_link does now. MERGE of an ASCII file already ran the reference's hooks
        and program. Rows printcol, mergea; 43 rows, bakucr OPEN
        ([`AE_printcol_ref.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_printcol_ref.out),
        [`foreignbasic_printcol_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/foreignbasic_printcol_run.out)).
        - Residual: the reference's APPEND leaves +3 = $1A (the Ctrl-Z it stopped on), ours 0; nothing seen reads it.
          ✅ A known difference (Joost 2026-12-10: "this seems an acceptable difference").
        - H.POSD: BASIC's own name parse calls it when a name starts with `*` (FILES "*.BIN" on the reference:
          FILE, PARD, POSD, NODE); `A*.TXT`, `Q?.TXT`, `A:*.BIN` do not. OPEN / LOAD / BLOAD of `*.X` and `*` are
          Bad file name on both machines; ours never reaches BASIC's parse for FILES. No screen difference found.
          The BSAVE one above was found later and is fixed: the cell now holds the NMS 1200's bytes.
      ✅ **H.BAKU (2026-12-09):** INPUT # and LINE INPUT # read past a CR, and a byte that is not an LF goes back
        through H.BAKU (C = the byte, HL = the block). Unclaimed it fell into BASIC's own device code: Internal error.
        The reference keeps the byte at +3 and returns 8 bytes past the hook's return address (RET<s0+8, the same in
        INPUT # and LINE INPUT #; measured as a slot index and an offset only, Joost 2026-12-09: "allowed, go ahead
        with those limits"). Ours does the same (ms_baku); row bakucr agrees
        ([`AE_bakuexit_ref.out`](../../evidence/AE_bakuexit_ref.out), [`AE_baku_ref.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_baku_ref.out)).
        A stack-depth rule in H.INDS that avoided H.BAKU was built first and dropped for this one: it inferred
        BASIC's internals where this measures the contract.
      ✅ **KILL / NAME / COPY OF AN OPEN FILE (2026-12-09):** the reference refuses all three with File still open
        and keeps the file; ours deleted it (the open check read zerobas's channel table). hkk_open_check walks
        BASIC's blocks 1..MAXFIL now. On the way: H.ERRP returned E = the code, and BASIC skips E strings from HL
        before it prints, so a disk error's text was followed by whatever RAM held 64-odd strings on (a COPY's
        source name). The reference returns E = 1; ours does, with HL on two 0 bytes. Row openkill; 40 of 40
        ([`AE_openkill_ref.out`](../../evidence/AE_openkill_ref.out),
        [`AE_errpe_ref.out`](../../evidence/AE_errpe_ref.out),
        [`foreignbasic_openkill_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/foreignbasic_openkill_run.out)).
        - ~~Residual: main prints the disk ROM's line by a CALSLT to $7F7C, a private crossing.~~ Gone 2026-12-09
          (953f6280b): main serves the reference's hand-over ($7D31 / $4173) and the $7F7C entry was removed.
      ✅ **PARD CLAIMED (2026-12-08):** `A:` / `B:` returns A = the drive, HL past the prefix, the length two less,
        BASIC's return word dropped (NODE skipped); other names return plainly. Row prefix agrees.
      ✅ **RANDOM GET / PUT CONVERTED (2026-12-08):** NOFO parses `LEN=` (FRMQNT; 1..256, A kept: it is the
        file number BASIC uses after), NULO mode 4 keeps or makes the file, DGET takes the verb from SAVTXT
        ($F6AF points at the `:` or the line end before the statement; [`AE_dget_ref.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_dget_ref.out))
        and the record from slot 1's text through FRMEVL, and leaves PTRFIL = 0, A = 0 as the reference (with
        PTRFIL left set, the next PRINT went to the file). CLOSE of a random file writes its entry. No main cell is
        touched: the record length goes through GP_RECLEN and FCH_RECLENS (disk work area). Rows randio and
        randerr agree; 33 of 33 ([`AE_randio_acc.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_randio_acc.out)).
        - Measured on the way: FIELD, LSET and RSET are whole statements on the reference (H.FIEL / H.LSET /
          H.RSET fire at the statement, the handler parses it and returns past it, the return word replaced;
          [`AE_rand_ref.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_rand_ref.out)). Ours still parse through calbak: next.
      ✅ **FIELD / LSET / RSET CONVERTED (2026-12-08):** whole statements on published entries only (GETBYT,
        PTRGET, FRMEVL, FRESTR), FIELD's text from SAVTXT, the exit through the statement end; calbak no longer
        reached from them. Rows field and fielderr agree; 35 of 35.
        ➡️ Next: BAKU, BSAVE / BLOAD, MERGE; then main's side.
      🧭 **JOOST 2026-12-03: "as some of the file channel code is also used for the likes of CRT and GRP, quite a bit of it
        belongs in basic rom?"** -- MS-BASIC's shape: the channel layer (file numbers and blocks, PRINT # formatting,
        INPUT # parsing, CLOSE) is the BASIC ROM's, generic over CRT: / GRP: / LPT: / CAS:; a disk ROM supplies the DISK
        DEVICE's operations through the hooks. zerobas's disk ROM took more than that with D-ROMSIZE step (1) ("disk
        BASIC + FAT engine into the disk ROM"). Example, by reading: hk_chin (disk/fat.asm, 311 B exclusive) does the
        disk byte, EOF, LOF / LOC (device) AND one numeric INPUT # item and the CR-swallows-LF line rule (generic).
        ➡️ So this item also: classify each piece of the disk ROM's channel code GENERIC (back to zerobas BASIC: frees
          disk-ROM bytes, and MS-BASIC brings its own) or DEVICE (stays); price both sides (main / sub room is tight
          too). The disk side under MS-BASIC then shrinks to device primitives.
      🧭 **JOOST 2026-12-04 -- ONE MECHANISM:** "no we only should have one mechanism?" (on my reading that the MS-BASIC
        channel handlers would sit BESIDE the zerobas-convention ones). As for the verbs (D-FOREIGNBASIC, 2026-11-26:
        "not two handler sets"): the disk ROM keeps ONE channel handler set, in MS-BASIC's hook convention (H.PARD /
        H.NOFO / H.NULO / H.GETP / H.FILO / H.INDS / H.NTFL ...), doing the disk DEVICE's operations only; zerobas's main
        drives channels MS-BASIC's way (its file blocks through the published FILTAB / PTRFIL, the hooks called with
        MS-BASIC's registers) and today's zerobas-private channel handlers and their calbak glue GO, not stay beside.
        So the disk-ROM price is a DELTA (likely a saving: the generic layer leaves), not the budget's "500-1500?" added.
      ✅ **Fixed 2026-12-09 (Joost's (A), above; evidence/AE_autoexec_ref.out).** Residual: foreignbasic-acceptance
        still has no boot row; the four cases are evidence/autoexec_ref.py@3934b4f4d's.
        ✅ Boot rows added (2026-12-10): autotok, autoasc, autoempty, each on a disk built on the host holding
        AUTOEXEC.BAS alone; SAME on both (evidence/AE_fbautoexec_acc.out@a5bdd1314).
        Was: 🔴 **AUTOEXEC.BAS DOES NOT RUN AT BOOT ON A FOREIGN BASIC (found 2026-12-09, by reading):** hrunc_tail
        (disk/kernel-errtext.asm) copies `0,"RUN",0` to BUF+9 whatever the disk holds; the references write
        `RUN"AUTOEXEC.BAS` when the file is there and cut it to `RUN` when it is not (docs/archive/disk/disk-basic-hooks.md,
        "The hand-over at boot"). foreignbasic-acceptance has no boot row, so its 43 rows did not see it. Fix: find
        AUTOEXEC.BAS in hrunc_tail and append `"AUTOEXEC.BAS` to the template; a boot row in the acceptance
        (VG-8020 + this ROM against VG-8020 + NMS 1200). Costs disk-ROM bytes (the name, the find call).
      🧭 **JOOST 2026-12-04 -- WHERE THE ROOM IS:** "the disk rom is within budget (16k) while main rom is over budget
        (64k vs 32k)"; "as our main rom is almost twice the size of the official ones, I'd think we can find more savings
        there compared to the disk rom". The disk ROM's 16 KB is the hard limit and is already carved byte by byte; main
        + sub, twice the reference for the same language, has fat to find. So price this item as what LEAVES the disk
        ROM; when main's resident page is tight, carve / compact MAIN -- never keep code in the disk ROM for want of
        main room. Placement in main by speed: per-byte paths (INPUT #, PRINT #) resident, cold ones (OPEN's parse, the
        post-LOAD walk) in the sub ROM.
      🧭 **JOOST 2026-12-03: "Yes, all of them"** -- move the GENERIC channel layer back to zerobas BASIC (reversing that part
        of D-ROMSIZE step (1)): the INPUT # item parsers, LSET / RSET + FIELD's parse, GET / PUT's record-number parse
        into main; BSAVE / BLOAD's bodies and the post-LOAD walk into the sub ROM after making sub room. The ranked list
        with its estimates is evidence/disk-rom-budget.md (a read-only review's split, ±15%). And: **"when you move the
        code, perhaps also do a re-read to see if it can also be compacted"** -- each move re-reads the moved code
        against what already lives where it lands (main's read_into_strscr, gp_common, lrset_finish; sub's tape bodies)
        and merges where they do the same work, rather than carrying a copy across.
      🧭 **ORDER (2026-12-03, by reading):** move 2 (LSET / RSET + FIELD's parse) FIRST: disk hk_lrset is mostly calbak glue
        back into main, whose lrset_finish already does the work, and FIELD's prologue repeats main's gp_common -- the
        move removes glue, the disk keeps a small "the channel's record buffer" op, and no byte crosses per character.
        Move 1 (the INPUT # item parsers) needs a DESIGN first: the disk parser leans on din_peek / din_take (a one-byte
        look-ahead only the disk channel has; CAS: has none and keeps a different field rule); moved to main it would
        cross to the disk ROM twice per byte (speed tier). MS-BASIC's shape is getchar + "back up one" (H.BAKU): a
        putback op per device, measured before it is built.
      🧭 **CORRECTED + RULED (Joost 2026-12-03, "Keep them in the disk ROM"):** the review's G class was too wide. By
        MS-BASIC's own split, LSET / RSET / FIELD / GET / PUT and BSAVE / BLOAD to disk are DISK BASIC -- their tokens call
        hooks (H.LSET / H.RSET / H.FIEL / H.DGET / H.BINS / H.BINL) because the disk ROM implements them -- unlike the
        channel layer every device shares (PRINT #, INPUT # / LINE INPUT # item parsing, CLOSE, LOAD's byte stream).
        D-LRSETMOVE's "it is the correct place for it" stands: LSET / RSET / FIELD / GET / PUT / BSAVE / BLOAD STAY in
        the disk ROM; for a foreign BASIC they get MS-convention bodies there later, replacing today's calbak glue in
        place. What moves back: move 1 (the INPUT # item parsers -> main, getchar + putback design first) and move 4
        (the post-LOAD line walk -> sub). Moves 2, 3, 5 are withdrawn.
      📏 **ONE INPUT # PARSER ON THE REFERENCE, TWO HERE (2026-12-03)** -- evidence/xcasnum.py@75c35e018 (an ASCII tape per row,
        `INPUT #1,X` then `LINE INPUT #1,R$`; [`AE_casnum.out`](../../evidence/AE_casnum.out)): the VG-8020's TAPE ends a number at a blank, as the disk
        does (D-CHANSWITCH, the CF-3300): ` 1  2 ` -> 1 then "2 ", `12 34` -> 12 then "34", `- 5` -> 0 then "5". zerobas's
        tape reads 12, 1234 and -5 (its "field rule": a blank does not split). `1   ,2`, `5,6`, `   7` agree. (Predicted:
        hit.) So zerobas's CAS: numeric INPUT # is itself a divergence, and move 1 is "ONE parser for every device", as
        MS-BASIC: the disk rules (disk/fat.asm din_num / din_str) into main, over each device's byte source and a
        per-device "back up one" (disk: an H_CHIN op over din_peek's buffer; tape: CAL_SAVE; the console: the cursor) --
        the cassette fixed and ~240 disk-ROM bytes freed in one move.
      🧭 **MOVE 1's DESIGN (2026-12-03, by reading):** main gets ONE numeric-item parser -- disk/fat.asm din_num's rules,
        ported -- over two vectors: ARL_GETBYTE (the device's next byte; the disk's op 0 already applies the CR-LF rule)
        and a new unget (put one byte back). Unget per device: tape -- CAL_SAVE + CAL_NEEDFILL bit 7 (read_into_strscr's
        ris_putback already does it); disk -- a new H_CHIN op storing A in the channel's held byte (din_held: block+3,
        what din_peek fills; ~5 B); the console keeps its line parse. Steps, each on the INPUT suites (casquote, castype,
        inpnum, inpquote, inplf ...): (1) tape numeric items through it -- fixes AE_casnum.out's rows; (2) the disk
        channel through it, din_num (~130 B) out of the disk ROM; (3) the string item likewise (din_str, ~88 B).
      ✅ **MOVE 1 STEP 1 DONE (2026-12-03):** a TAPE numeric INPUT # item goes through main's `ni_numitem`
        (basic/vars.asm, before the $475A pin; helpers `ni_peek` / `ni_put` / `dev_cas_item` in the $6CF3 pad) --
        din_num's rules over `arl_getbyte`, the peek through cal_getbyte's own held byte (CAL_SAVE + CAL_NEEDFILL bit 7):
        no RAM added. evidence/xcasnum.py@75c35e018: all six rows SAME against the VG-8020 (evidence/AE_casnum_fix.out@a5bdd1314; before:
        evidence/AE_casnum.out). Subject suites green: unit, casquote, castype, cas-ascii, eofcas, castail, casrbrk,
        casbrk, input, inputary, inpquote, programs. The disk channel keeps H_CHIN op 4 until step 2.
      ✅ **MOVE 1 STEP 2 DONE (2026-12-03):** the DISK channel's numeric item is ni_numitem too. disk.rom answers
        it with hk_chin op 1 (the next byte RAW -- op 0's CR-LF rule would undo the measured LF lead-in) and op 2
        (din_peek, EOF's test); main's ni_take / ni_peek pick by ARL_GETBYTE (files.asm ni_isdisk). din_num's lead-in
        and body are out of the disk ROM (a 93 B run, 88 B after op 1's fix); dnm_tail / dnm_delim / dnm_eat stay for
        din_str (step 3). 🔴 **THE EMULATOR SUITES WERE GREEN ON A BROKEN op 1** (it tested C after din_peek, which
        clobbers BC, so a CR's LF was swallowed): tests/test_seqin.py's new op-1 row caught it, and its numeric rows
        now run the REAL ni_numitem in a main-ROM Machine trapped into the disk rig (evidence/seqin_test_edit.py@75c35e018).
        End to end, evidence/xdisknum.py@75c35e018 (CF-3300 vs zerobas DISK, the LF lead-in rows): 8 of 9 SAME
        (evidence/AE_disknum.out@a5bdd1314). 🔍 **The 9th, `bl_sp` (" " CR LF " "), is a PRE-EXISTING divergence** -- the same
        on 7d5922cd, before step 2 (evidence/AE_disknum_head.out@a5bdd1314): when only blanks are left, the CF-3300's next
        numeric INPUT # is 55 Input past end, zerobas's an empty item (0). " " CR LF then the end reads 0 on both, so
        the rule that separates them is unmeasured: blanks-then-end vs a skipped CR / LF. Next rows: " " alone, CR
        alone, CR " ", LF " " -- and the VG-8020's tape, which shares the parser now. 🎚️ TIER 6 (an error edge).
      🔍 **THE SEPARATING ROWS (2026-12-03, evidence/AE_disknum_end.out@a5bdd1314; [X Y EOF ERR], one INPUT # then a second
        if not EOF):** CF-3300 `" "` / `"  "` / CR `" "` / `" "` CR LF `" "` -> X 0, **EOF 0**, then **55**; `" "` CR,
        CR, CR LF, LF, `" "` CR LF -> X 0, EOF -1; LF `" "` -> X 0, **EOF -1**. zerobas: 0 and EOF -1 for all of them,
        except LF `" "` (0, then an empty Y = 0). So on the CF the lead-in reaching the end with a BLANK as the last
        byte it skipped leaves EOF() false and the next read 55 -- and after an LF the blank is TAKEN (EOF -1), which
        contradicts din_num's "a blank after the LF ends an empty item and stays unread". 🔴 **TWO RULES COINCIDED**:
        the row that pinned "stays unread" (AE_bfiles_bl.out, `" "` CR LF `" "`: EOF 0) is just as well this
        end-after-a-blank effect, and LF `" 12"` reads 0 then 12 under both "left" and "taken". Next: LF `" "` `"5"`
        (taken: X 0, Y 5; left: the same -- find a row that separates them, e.g. LF `"  5"`), and the tape side.
      ✅ **MOVE 1 STEP 3 DONE (2026-12-03) -- MOVE 1 COMPLETE:** the STRING field is main's `ni_stritem` (basic/files.asm,
        after read_into_strscr), disk.rom's din_str ported over ni_take / ni_peek and ending through ni_numitem's tail
        (`nnm_tail` / new `nnm_crlf` / `nnm_eat`). It serves the tape too: the VG-8020's tape rules (D-INPQUOTE /
        D-INPQUOTE2) are the CF-3300's, so read_into_strscr's two tape-only arms died with the move (it keeps the
        console's fields and every LINE INPUT). Out of disk.rom: din_str, dst_body, dst_put, dst_quoted, dnm_tail /
        dnm_delim / dnm_eat, hk_chin's op 5 -- disk free 88 -> 224 B (4 runs; evidence/AE_ni3_walls.out@a5bdd1314). Main: +18 B
        net, taken by the stmt_table alignment pad (field.asm `ds 256 - (low $)`), which the pin-pad readout does not
        count. Subject suites green (unit incl. 5 new tests/test_seqin.py string rows, inpquote, casquote, castail,
        cas-ascii, eofcas, input, inputary, inpredo, inputdn, seqmix, diskascii, input-devices, programs).
        docs/keywords/INPUT.md: its "cassette drops what follows the quote" Difference was stale since 2026-11-07
        (casquote: all 9 rows SAME) -- removed. **Move 4 is moot (2026-12-10, by reading): the LOAD family's conversion (79d936670) left the line walk to BASIC itself; the disk ROM holds no post-LOAD walk or tok_payload. Remaining from the classification: the `bl_sp` / LF-blank rows above.**
      ✅ **CLOSED 2026-12-15:** every hook family is converted (the "Next: BAKU, BSAVE / BLOAD, MERGE" line above
        was done 2026-12-09), the channel calbak glue is gone (calbak remains for the key wait and the error text
        only), and foreignbasic-acceptance on tree c32513f2b: 48 rows SAME, 0 OPEN, 0 wrong, PASS.
