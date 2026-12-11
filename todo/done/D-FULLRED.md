- [x] **D-FULLRED — Eight gates red in FULL since 79d936670 (12-08); CALL SYSTEM loses an open file's data**
      🎚️ TIER 1 — correctness: file data lost or wrong, for the disk ROM release.
      🤖 **AUTONOMOUS** — fix each, re-run its gate; FULL when all are done (Joost asks for FULL).
      📏 **MEASURED (2026-12-11)**, FULL on 8c847a42b's parent rev a2527265: 295/305
        (the gate log, not kept). Red on the parent 7ffac57d2's disk ROM too, so not D-MOTORTIMI's:
        1. callsystem dosfile: OPEN FOR OUTPUT, PRINT #1, CALL SYSTEM, then TYPE X.TXT shows nothing (the CF-3300
           shows HELLO): the open file is not flushed on the hand-over.
           ✅ FIXED (2026-12-11): MS-BASIC's $6C1C is close-all on both references (every open file written and
           closed, PTRFIL := 0, HL kept; scratchpad/AE_clsall.out); main's $6C1C did only the PTRFIL half. It now
           jumps to ms_clsall (basic/pubent-ptrget.inc, the bin with room), and CALL SYSTEM calls it through CALBAS
           before the hand-over. callsystem 12/12; bdos 40/40, dossession 25/25, foreignbasic, fmtdos green;
           diskbasic 34/35 (only 6 below).
        2. recbig p1e9 / f1e9: GET # with 1E9 reports 10144255 (the CF-3300 999999999): the record lands one byte off.
           ✅ FIXED (2026-12-11): ms_loc / ms_lof read 3 of the record's (and size's) 4 bytes; they read 4 now and
           u32_dbl converts DE:HL. recbig 25/25.
        3. bsavevar svar: ours `E 2 14 F`, the CF-3300 `E 2 14 N`.
           ✅ FIXED (2026-12-11), with 6: bsv_args refuses anything but the statement's end before the file is
           made (BSAVE and BLOAD). bsavevar 0 divergences, diskbasic 35/35.
        4. diskfull: BSAVE, SAVE, SAVE ,A and PRINT#+CLOSE on a full disk do not all leave the CF-3300's file.
        5. lof, tgtspc: tgtspc's disk rows cannot read zerobas's screen (f.ctl, f.spc).
           ✅ tgtspc FIXED (2026-12-11), an instrument timing: a disk row writes then reads a file, 2.2 s of drive
           work on zerobas (23 FDC commands), 2.4 s on the CF-3300 (33); zerobas's 2.5 s step after RUN captured
           before the end. Disk rows now wait the CF-3300's 4.5 s on every side. 28/28.
           lof: one row, wm_lpt_fld: FIELD on an LPT: channel is 5 on the CF-3300, 61 here (ms_fiel tests only the
           mode). The block's +4 is the device on both ($FE for LPT:, 0 for a disk file); the check needs ~12 B.
        6. diskbasic OPTION(hygiene) NEG3: BSAVE"..",SX with a bad 4th token creates SV2.BIN (refused before create).
        7. nobasic: the reach instrument finds 2 transfer sites (< 40).
           ✅ FIXED (2026-12-11), an instrument floor: the disk ROM reaches BASIC through CALBAS and published entries
           since D-FOREIGNCHAN, so the scan's only transfers left are the two calls of FRCSNG ($2FB2). The floor is
           2 now. 3/3 hosts green.
        8. loaddi: the harness mangled the delivery, nothing measured (perhaps noise).
           🔴 NOT NOISE (2026-12-11): the KILL row is typed 3 s after SAVE"T.BAS" (a 2 KB program), and the SAVE
           still runs. SAVE takes 5.18 s / 37 FDC commands now, 2.23 s / 29 at eeaeb8add, 3.59 s / 43 on the CF-3300:
           a speed regression from the channel conversion (ms_bins writes through dout_put; a sector read before
           each pair of writes).
           Also measured (2026-12-11, FDC command register writes, first to last; ours / CF-3300): BSAVE 4 KB
           51 cmds 8.17 s / 52 cmds 3.59 s; OPEN + 100 x PRINT #1 of 18 B + CLOSE 38 cmds 7.97 s / 31 cmds 4.62 s.
           Every writer goes through dout_write's 256 B record (a second half re-reads its sector), and each
           command of ours costs about a revolution (0.2 s) where the CF-3300's run closer together.
           FIXED (2026-12-11): a channel's first half-sector record is now held in FAT_DBUF (DBUF_DIRTY, the
           BDOS WRSEQ mechanism) and the second half writes the whole sector, so no sector is read back or
           written twice. Measured after (ours / CF-3300): SAVE 2 KB 3.38 s / 3.59 s; BSAVE 4 KB 4.78 s /
           3.59 s; 100 x PRINT # 2.26 s / 4.62 s. loaddi 7/7. BSAVE stays about a revolution per sector: its
           per-byte path (dout_put -> dout_blk's channel division) is slower than a sector passes. BLOAD reads
           show 307 jiffies to the CF-3300's 59 in loaddi's bload row; a read speed, not this item.
           Joost (2026-12-11): only the write speed now; diskfull and FIELD on LPT: stay known differences.
           BLOAD (Joost 2026-12-11: BSAVE fast enough, BLOAD too slow): its bytes now come through the FAT
           stream (fat_io_getbyte) instead of the INPUT channel. 4 KB: 6.06 s -> 2.54 s (CF-3300 1.08 s);
           loaddi's bload row 307 -> 146 jiffies (CF 59). It still loses one revolution per sector; a block
           copy per sector (about 50 B) would close the rest.
        ram-atlas is red too, from D-MOTORTIMI's new cells ($F1BF..$F1C4): re-run and re-render.
      📏 Bisected 1, 2 and 3 (each candidate's disk / basic / sub / tools / Makefile, today's probes): green at
        eeaeb8add, red from 79d936670 (D-FOREIGNCHAN: the LOAD family in MS-BASIC's channel convention). 4..8 not
        bisected.
      🏁 DONE WHEN: every gate above is green and a FULL gate passes.
      ✅ **DONE (2026-12-11).** FULL on 7cd673d0e: 303/305, the two reds the known differences Joost left for the
        release, now filed and pinned in their gates: [D-BLOADSPEED](../open/D-BLOADSPEED.md) (loaddi green; BLOAD and BSAVE
        still one revolution per sector), [D-DISKFULLSTAMP](../open/D-DISKFULLSTAMP.md) (diskfull's FILED rows),
        [D-LPTFIELD](../open/D-LPTFIELD.md) (lof's KNOWN_DIVERGE). The RAM atlas re-measured (7cd673d0e).
