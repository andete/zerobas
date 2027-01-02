- [x] **A LARGE COPY UNDER MSX-DOS TAKES 4-6x THE CF-3300'S TIME, AND THE RATIO GROWS WITH THE FILE (D-COPYSLOW, found
      2026-11-27 under D-P1WRITE).**
      🎚️ TIER 2 — reasonable time: copying a file at A> is the plainest thing MSX-DOS does.
      🤖 **AUTONOMOUS** — black box: emulated seconds from the typed COPY to the prompt, the CF-3300 the reference.
      MEASURED (evidence/copytime_probe.py@75c35e018 -- disk_probe_dossession's own driver, snapshots stamped by machine time;
      zerobas DISK machine, the copies byte-identical on both, after D-P1WRITE):
        32 KB  (MSXBUNSE.ROM):  CF-3300 21.8 s,  zerobas  86.5 s  (4.0x)  [AE_copytime32.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_copytime32.out)
        128 KB (MSXBUDIC.ROM):  CF-3300 68.8 s,  zerobas 407.3 s  (5.9x)  [AE_copytime128.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_copytime128.out)
      The ratio GROWS with the size: a per-cluster cost that depends on the file's length (a FAT-chain walk from the
      first cluster on each write? a FAT re-read per cluster?) rather than a constant overhead. MEASURE where the time
      goes first (DSKIO calls and sectors per copy, both machines -- the FDC's command traffic is readable).
      Related: D-F37DNODISK's nested note (SEQWRITE writes through: 153 s against 93 s for a SEQREAD/SEQWRITE copy).
      ACCEPTANCE: the 128 KB COPY within ~1.5x the CF-3300's, the copy byte-identical (the session's bigbytes row).
      📏 **WHERE THE TIME GOES (2026-11-27,** evidence/copytime_probe.py@75c35e018 with the FDC's command register watched at every
      mirror of $7F80-$7FBF -- hardware traffic, no PC; [AE_copyslow_fdc32.out](../../evidence/AE_copyslow_fdc32.out), [AE_copyslow_secs.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_copyslow_secs.out)): the 32 KB COPY issues, on
      zerobas, 380 seeks / 241 reads / 139 writes -- ONE SEEK PER SECTOR COMMAND (with verify: the ID it reads lets the
      wanted sector pass) -- against the CF-3300's 5 / 24 / 9 (its counts may miss multi-sector traffic; not relied on).
      And most of zerobas's sector commands are the FAT: track 0 physical sectors 2 / 3 (FAT copy 1) read 49 + 55 times,
      written 8 + 28, and FAT copy 2 (sectors 5 / 6) written 8 + 28 -- for ONE file. The file's cluster entries straddle
      FAT sectors 2 and 3, and the engine caches ONE FAT sector (FAT_MBUF), so every switch evicts the other: a thrash,
      and every FAT change is written through to both copies at once.
      ✅ STEP 1 (2026-11-27): fdc_seek skips the seek when the Track register already holds the track (moved to the
      $75A5 hole for room): 380 -> 128 seeks, 86.8 -> 82.8 s ([AE_copyslow_fdc32_fix.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_copyslow_fdc32_fix.out); 🔮 "25-35 s": MISS -- the seeks
      were not the cost, the 380 sector commands and their rotational waits are).
      ➡️ STEP 2 (a design decision, not done): a FAT cache that holds the whole FAT (720 KB disk: 3 sectors, 1.5 KB) or
      at least two sectors, and FAT writes deferred to FCLOSE / a flush -- the FAT engine is SHARED with the sub-ROM
      (D-FATENG Option 2), and RAM for it is not free.
      🧭 JOOST 2026-11-27: "Size it first" -- write up the options (RAM available, 2 sectors vs the whole FAT, deferred
      writes and when to flush: FCLOSE / disk change / DSKRST, what the CF-3300 does visibly -- its FAT writes per copy,
      measured -- and the expected speed-up), then he chooses. Do not build before that.
      📐 **SIZING (2026-11-27, Joost "Size it first"; zerobas-only call chains, evidence/fatpath_probe.py@75c35e018 --
      [AE_copyslow_fatpaths.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_copyslow_fatpaths.out)).** The FAT commands of the 32 KB COPY come from three paths:
        (a) CHAIN RE-WALKS from the file's first cluster to find the current one -- fat_advance from frs_head (the
            source's reads: 31 + 6) and from wroe_incluster (the copy's writes: 25 + 6): ~68 reads. The cost per sector
            grows with the position in the file -> quadratic: why 4.0x at 32 KB became 5.9x at 128 KB.
        (b) the FREE-CLUSTER SCAN at each extension -- fac_loop from wroe_ext: 26 + 5 + 2 reads.
        (c) FAT WRITE-THROUGH to both copies at each extension -- fwba_loop from wx_out: 25 + 25 + 6 + 6 + 2 + 2 writes.
      OPTIONS (no new RAM for any; the engine is shared with the sub-ROM -- each needs the BASIC side checked too):
        A. keep the RUNNING CLUSTER per open file and continue from it (MSX-DOS FCBs already carry one: +28 the current
           cluster, +30 its index -- zerobas fills them; the CF-3300's FOPEN does too). Removes (a). Biggest win; also
           what makes the time linear in the file size.
        B. DEFER FAT writes to FCLOSE / DSKRST / a disk change, reusing FAT_DEFER (D-WCACHE W3a, today BASIC's chain
           extension only). Removes most of (c): ~66 writes -> 4 (two sectors x two FATs). Risk: a crash or a disk
           swap before close leaves the FAT stale -- the CF-3300's own behaviour on that is NOT measured yet (needs a
           black-box test: pull the disk mid-copy, read the image).
        C. start the free-cluster scan at the last allocated cluster (FAT_ALLOCHINT exists; check why fac_loop still
           reads per extension -- likely the deferred / single-buffer interplay). Removes most of (b).
      ESTIMATE: A + B + C leave ~64 data reads + 64 data writes + ~10 FAT / directory commands ~= 140 commands (380 today)
      -> the 32 KB COPY ~30 s (82.8 s today; CF-3300 21.8 s) and LINEAR -- 128 KB ~120 s (407 s today; CF-3300 68.8 s).
      The rest of the gap is per-sector rotational waits the CF-3300 seems not to pay (its command counts are not
      reliable to us -- multi-sector traffic?). A alone: ~380 -> ~300 commands, but the 128 KB case improves most.
      🧭 JOOST 2026-11-27: "A first" -- build A (the running cluster), re-measure, then decide on B / C.
      🔴 CORRECTION (same day, before building): (a) is NOT a re-walk from the first cluster. frs_head / fat_advance step
      ONE cluster from FAT_CURCLUS (the running cluster zerobas already keeps); the 31 / 25 reads are one per cluster
      (32 KB = 32 one-KB clusters). Read from call-chain labels, not the code -- "quadratic" and option A as written were
      wrong; Joost's "A first" was asked on that premise. What the counts show is the ONE FAT buffer shared by both files:
      the source's next-cluster entries (mostly FAT sector 2) and the copy's free-scan / link / step (mostly sector 3)
      evict each other at every cluster -- ~5 FAT commands per cluster, linear in the size.
      REVISED OPTIONS (no new RAM unless said):
        A'. the writer steps to the cluster it has just allocated without reading the FAT (it knows the number): ~31 reads.
        D.  the reader prefetches its chain's next ~16 cluster numbers whenever it reads a FAT sector (a 32 B table; a
            142 B run is free at $EDBF): most of the ~37 source reads.
        B / C as above (deferred FAT writes; the free-scan start).
      🧭 JOOST 2026-11-27 (asked again on the corrected sizing): "A′ + D" -- both read-side fixes, re-measure, then B.
      ✅ A' BUILT 2026-11-27: wroe_step (disk/kernel.asm, in the $5C11 pad) -- when the writer's cluster is the one this
      BDOS operation allocated last (FAT_CURCLUS + 1 = FAT_ALLOCHINT; the hint is the allocation + 1, reset to 2 by every
      fat_mount), its entry is the end-of-chain just written: no FAT read. No new RAM. 32 KB COPY: reads 241 -> 209,
      82.8 -> 76.5 s, the copy byte-identical (AE_copyslow_aprime.out; 🔮 "~210 reads, ~-7 s": HIT); the copy's step reads
      (wroe_incluster, 25 + 6) gone from the path histogram (AE_copyslow_fatpaths2.out). bdos / bdos-cfhost / seqmix /
      wrblkalt / dossession / nobasic / diskbasic / bdosf37d acceptance, unit tests green; knife re-pinned; disk corpus
      identical. ➡️ D (the source's read-ahead) needs a 32 B table: RAM first -- $EDBF-$EDFC has no name in any ROM but
      sits under BASIC_WS_CEIL, NOT a safe assumption; find atlas-verified free RAM before building.
      📏 **WHAT THE CF-3300 DOES (2026-11-28, Joost "Do we know what reference does?"; [AE_copyslow_byarea.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_copyslow_byarea.out)):** its
      driver issues most commands through the PAGE-2 mirror of the FDC registers ($BFB8-$BFBF; the interface maps
      $4000-$BFFF) -- the page-1-only watch saw 24 reads / 9 writes and was blind. Both mirrors, the 32 KB COPY by area:
                        CF-3300   zerobas (after A')
        data read         128        128
        data write         64         64
        FAT read           12         72
        FAT write           6         72
        track 0 other    10 + 2     9 + 3
      The data traffic is IDENTICAL; the whole gap is the FAT. The reference keeps the FAT in RAM and writes it back
      rarely -- both read caching (D / C) and deferred writes (B). So B is "in line with reference", not a risk we would
      be adding on our own; what the CF-3300 leaves on disk if the disk is swapped mid-copy is still unmeasured.
      ROOM: 269 B free (largest hole 43 B); D alone ~85 B.
      📏 **WHERE THE CF-3300 KEEPS ITS FAT (2026-11-28, Joost "We first need to figure out where reference caches
      this"; [fatdest_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/fatdest_probe.py), [AE_fatdest.out](../../evidence/AE_fatdest.out)):**
      while each FAT-sector read command runs, a RAM write watch records only the ADDRESSES written, as a 64-byte-block
      histogram (no byte read, no PC). Validated on zerobas: its reads land at $E8AD-$EAAC = SECTOR_BUF. The CF-3300's
      12 FAT reads, in time order, during the 32 KB COPY on the 720 KB test disk:
        0      sector 2       -> $EF95-$F194 (the 512 B directly under its DPB at $F195)
        1-3    sectors 2,3,4  -> $E595-$E794, $E795-$E994, $E995-$EB94: THE WHOLE FIRST FAT COPY, 1536 B, read once
        4-5    sectors 2,3    -> $EB95-$ED94 (one 512 B buffer, both times)
        6-11   sectors 2..7   -> nothing stored (<= 111 writes, the stack / interrupt noise): one per FAT sector of
                                 both copies, in order -- matches read-back VERIFIES of its 6 FAT writes (unconfirmed)
      So the reference caches the FAT as ONE CONTIGUOUS 1536 B IMAGE at $E595, inside the claim zerobas also takes
      (both HIMEM $DE77 at DOS); its 512 B buffers sit at $EB95 / $ED95 / $EF95. zerobas's SECTOR_BUF ($E8AD-$EAAC) and
      its FAT state ($ECAD-...) occupy that same span with a different layout: following the reference = MOVING zerobas's
      buffers to the CF's places (a RAM-address move -> FULL gate), not finding new RAM. Unmeasured: whether the image
      size follows the disk's FAT (3 sectors here) or a fixed maximum; whether the 6 no-store reads are verifies.
      🙋 Joost to decide the layout before anything is built.
      🧭 JOOST 2026-11-28: "Measure more, then plan" -- address-only, before any code: (1) does the FAT image follow the
      disk's FAT size (a 360 KB disk, 2-sector FATs) or a fixed maximum; (2) are the 6 no-store reads verifies (the
      command order around each FAT write); (3) when the FATs are written back. Then a cell-by-cell move plan to him.
      📏 **MEASURED MORE (2026-11-28, same probe + every FDC command in order; [mk360_dsk.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/mk360_dsk.py) builds a
      360 KB disk, 2-sector FATs; [AE_fatdest.out](../../evidence/AE_fatdest.out)).** (FDC sector numbers are 1-based per track:
      720 KB FAT1 = sectors 2-4, FAT2 = 5-7; 360 KB FAT1 = 2-3, FAT2 = 4-5, root from 6.)
        (1) THE IMAGE IS FIXED AT $E595, SIZED FOR THE LARGEST FAT: on 360 KB the 2 FAT sectors land at $E595-$E994;
            on 720 KB the 3 at $E595-$EB94, which ends exactly where the next 512 B buffer ($EB95) begins.
        (2) THE NO-STORE READS ARE VERIFIES, PER FAT COPY: the COPY's tail is  E1 D1  W2 W3 W4 R2 R3 R4  W5 W6 W7 R5 R6 R7
            (720 KB; 360 KB: W2 W3 R2 R3 W4 W5 R4 R5) -- the directory sector written and read back, then each FAT copy
            written whole and read back whole. 🔮 "W2 R2 W3 R3 ...": PARTIAL MISS (deferred to the end: hit; per copy, not
            per sector).
        (3) WRITTEN BACK ONCE, AT THE END: no FAT write during the data phase on the CF-3300; zerobas writes R2 W2 W5
            (read, then both copies) at EVERY cluster.
      So the CF-3300's buffers below its DPB: $E595 FAT image (1536 B) · $EB95 sector buffer (directory on 360 KB) ·
      $ED95 file data (D-FATBUF 2026-09-18) · $EF95 the mount's first-FAT-sector read (media check).
      ALSO SEEN, NOT CHASED: the CF-3300 reads the source in runs of 18 sectors per track (r*18 between steps) and all
      64 before any write; zerobas alternates r w r w -- it reads each destination sector before writing it (the
      read-or-extend). Both total 128 data reads, but the reference's runs cost far fewer rotations: likely most of
      the rest of the gap once the FAT is cached.
      ➡️ NEXT: the cell-by-cell move plan to Joost (his ruling), nothing built before he approves it.
      🧭 JOOST 2026-11-28: "Lets make sure we get as much info as possible before we start writing any code to fix
      this" -- NO CODE until every question below is measured (address-only, clean room) or explicitly waived by him:
        Q1  where the CF-3300 keeps its SMALL state cells (clusters, positions, flags) -- a write-address histogram
            over $DE77-$F37F for a whole COPY (zerobas's ~1 KB of cells sit inside the CF's buffer spans)
        Q2  what the CF-3300's 64 data reads AFTER the data writes are (destination re-read? track numbers)
        Q3  when the CF-3300 re-reads its FAT image: a second COPY / DIR straight after; after a disk swap
        Q4  what the CF-3300 leaves on disk when the disk is swapped mid-COPY (the deferred-write risk, option B)
        Q5  whether the same buffers serve other operations: a sequential write, delete, rename, Disk BASIC SAVE / LOAD
        Q6  drive B: on the one drive -- one FAT image shared, or one per drive
      📏 **Q1 + Q2 MEASURED (2026-11-28, [cfcells_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/cfcells_probe.py), [AE_cfcells.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_cfcells.out); every RAM write in
      $DE77-$F37F for a whole COPY, per 16 B block, addresses only):**
        Q1  the CF-3300's small state lives ABOVE its buffers: $F1A0-$F1C8 (after its DPB at $F195) and the fixed area
            $F230-$F35F, plus one 16 B block at $E590 (just under the FAT image). NOTHING in $DE77-$E58F. Its data buffer
            ($ED95) is barely touched in a COPY (data moves straight to the DTA); its $EF95 buffer is busy in every phase.
            🔮 "the fixed area, little below $E595": HIT. zerobas, same COPY: its cells sit INSIDE the CF's buffer spans,
            and $EB95-$ED94 (its BDOS / RDBLK cells) takes 469,420 writes during the data reads -- per-byte bookkeeping
            in RAM, a CPU cost the CF-3300 does not have; a separate item to size.
        Q2  the CF-3300's 64 data reads after the writes are a READ-BACK OF THE DESTINATION: source r15-r18 (64), then
            w37-w41 (64), then r37-r41 (64), same tracks, same order. zerobas reads each destination sector BEFORE
            writing it (r37 w37 r37 w37 ...): equal counts, different reason, and per-sector alternation costs a
            rotation per sector.
      📏 **Q3 MEASURED (2026-11-28, [fatcache_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/fatcache_probe.py), [AE_fatcache.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fatcache.out); COPY, DIR, COPY, disk SWAPPED, DIR, COPY):**
        the CF-3300's FAT image lives for ONE COMMAND, not the session: each of the three COPYs reads it again
        (12 FAT reads + 6 writes, identical every time) and each DIR reads it again (6 reads). 🔮 "read once, kept
        until the swap": MISS. A swap BETWEEN commands is therefore harmless on the CF-3300 -- and on zerobas: both
        said "File not found" on the swapped-in disk and wrote BIG3.ROM onto it correctly. zerobas: 72 / 8 / 67 / 3 / 72.
        So the cache to follow is PER-OPERATION (a COPY's whole run), with the write-back at its end.
      📏 **Q4 MEASURED (2026-11-28, [swapmid_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/swapmid_probe.py), [AE_swapmid.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_swapmid.out); the disk swapped after the COPY's 30th
      and, again, 10th data write, for a copy of the original with DUMP.BIN deleted so a stale write would show;
      baseline: test.dsk already has 31 lost clusters):**
        CF-3300: writes the remaining data sectors onto the new disk, seeks back for its read-back, issues ONE read
          (track 37 sector 8) and then NO FDC command for the rest of the wait (~3000 emulated s), no message, no
          prompt. Its FAT image and directory sector are NEVER written: the swapped-in disk keeps its own FAT and
          directory (31 lost, DUMP.BIN stays deleted); the first disk keeps an empty BIG.ROM entry. Same at write 30
          and 10. Whether that is a real hang or an artefact of openMSX swapping mid-command is NOT decidable without
          tracing the reference (clean room) -- recorded as seen.
        zerobas: "1 file copied"; the first disk +15 lost clusters (empty BIG.ROM entry), the swapped-in disk +18 lost
          clusters and no file -- it writes the FAT through at every cluster onto whichever disk is in.
        🔮 "the CF-3300 writes its stale FAT onto the new disk": MISS -- it writes nothing to track 0 after the swap.
        So deferring the FAT the CF's way adds no risk that zerobas's write-through avoids today: zerobas already
        leaks clusters on both disks and reports success for a file that exists nowhere.
      📏 **Q5 (MSX-DOS part) MEASURED (2026-11-28, [dosops_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/dosops_probe.py), [AE_dosops.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_dosops.out); COPY of a small file, TYPE, REN,
      DEL, DIR; every track-0 read's landing window):** the CF-3300 runs the SAME mount sequence in every operation:
      sector 2 -> $EF95 (media check), sectors 2,3,4 -> the image $E595 / $E795 / $E995, sectors 2,3 -> $EB95 too,
      directory sectors -> $EB95. The FAT is written back (both copies, each read back) only by COPY and DEL; REN
      writes ONE directory sector and NO FAT; TYPE and DIR write nothing -- so the write-back happens only when the
      image has CHANGED (a dirty flag). zerobas: everything through $E8AD / $EAAD. 🔮 "image every op, directory in
      $EB95, FAT written by COPY / REN / DEL": partial miss (REN writes no FAT). Disk BASIC SAVE / LOAD: still open.
      📏 **Q5 (Disk BASIC) + Q6 MEASURED (2026-11-28, [sessops_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/sessops_probe.py), [AE_sessops.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_sessops.out)):**
        Q5  the CF-3300's Disk BASIC (reached by `BASIC` at A>) uses the SAME mount sequence, image ($E595) and
            directory buffer ($EB95) as MSX-DOS: SAVE / LOAD / FILES. SAVE writes data, directory, and both FAT copies
            (each read back) before returning (SESS=basic3: 20 s of quiet after SAVE, every write inside the step).
            🔴 APPARATUS, CAUGHT: SESS=basic / basic2 had put the CF's SAVE writes in the NEXT step -- the driver's
            still-screen test (no prompt test for BASIC steps) fired while the CF's SAVE was silent for over a second;
            "the CF defers SAVE's writes" would have been a false finding. zerobas: SAVE writes one FAT sector per copy.
            🔮 "same buffers, only SAVE writes the FAT": HIT.
            🔴 CORRECTED 2026-11-28: "a disk with MSXDOS.SYS and COMMAND.COM deleted still came up at the MSX-DOS date
            prompt" was MY MISREADING -- the bare `Enter date (--):` / `(M-D-Y):` is the DISK ROM's question before
            Disk BASIC starts (docs/concepts/disk.md), not COMMAND.COM's "Current date is ... / Enter new date:".
            Settled black-box ([bootwho_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/bootwho_probe.py), [AE_bootwho.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bootwho.out); Joost asked "fixed locations?"): MSXDOS.SYS deleted,
            deleted with its sectors zeroed, or merely renamed -> Disk BASIC on both machines; COMMAND.COM renamed ->
            MSX-DOS's "Insert DOS disk" on both. Found BY NAME, not by position; the two machines agree.
        Q6  ONE FAT IMAGE PER DRIVE on the CF-3300: after the drive-B: prompt, B's FAT lands at $DF94-$E593 (1536 B,
            directly below A's at $E595); back on A:, A's is read again into $E595. 🔮 "one shared image": MISS.
            (zerobas's DOS_RESV_TOP is $DF93 -- the byte below B's image.) The same run showed zerobas listing B: with
            NO swap prompt -> filed D-DOSDRVBX (TIER 3).
      ✅ ALL SIX QUESTIONS MEASURED. The reference's design to follow, in one place:
        - per drive, a FAT image sized for the largest FAT (1536 B): A at $E595, B at $DF94;
        - 512 B buffers: $EB95 directory / FAT sectors, $ED95 file data (little used by COPY: data goes to the DTA),
          $EF95 the mount's first-FAT-sector (media) read;
        - small state above them: $F1A0-$F1C8 and the fixed area; nothing in $DE77-$DF93;
        - every operation re-reads the image (media check, then the whole FAT); it is written back -- both copies,
          each read back -- only when changed, at the end of the operation; the directory sector is written and
          read back the same way; data writes are read back after the whole file;
        - a mid-operation swap: the CF never writes its image to the other disk (it stalls; hang or artefact unknown).
      ➡️ NEXT: the cell-by-cell move plan to Joost, from this list. No code before he approves it.
      📏 SIZED 2026-11-28 for the plan: inside the CF-3300's buffer spans zerobas keeps its 2 sector buffers, 73 disk-ROM
      state cells (~350 B: $ECAD-$EDBD, $EFDA-$F022) and 66 zerobas-BASIC Disk BASIC cells (~700 B: $EDB9-$F09D); the
      CF-3300's own state is ~41 B ($F1A0-$F1C8) plus the fixed area, which zerobas already fills. No reference-shaped
      place for our cells exists yet. 🧭 JOOST 2026-11-28: "Measure Disk BASIC first" --
        Q7  where the CF-3300 keeps Disk BASIC channel state (MAXFILES 2, OPEN / PRINT# / CLOSE / INPUT#);
        Q8  whether the CF-3300 ever writes $DE77-$DF93, or drive B's image span, when B: is never used.
      Then a plan that puts each zerobas cell where the CF keeps the same kind of state.
      📏 **Q7 + Q8 MEASURED (2026-11-28, [bfiles_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/bfiles_probe.py), [AE_bfiles.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bfiles.out); Disk BASIC via `BASIC` at A>, MAXFILES=2,
      OPEN / PRINT# 720 B / CLOSE / OPEN for INPUT / INPUT# / CLOSE; every write in $C000-$F37F per 16 B block):**
        HIMEM ($FC4A): $DF93 at boot, $DE77 in BASIC on BOTH machines, MAXFILES=2 does not move it (🔮 "~300 B per
          file": MISS).
        Q7  channel BUFFERS: the SAME addresses on both -- #1 at $DC60-$DD6F (1440 writes each during PRINT#), #2 at
            $DD70-$DE7F (the CF fills it at OPEN, zerobas at the first INPUT#). Channel CONTROL state: the CF-3300 at
            $DEB0-$DEFF, inside the 284 B $DE77-$DF93 that entering BASIC claims; zerobas at $E4B0-$E52F, inside the
            span the CF keeps for drive B's FAT image. The CF also writes $F1B0-$F1CF at CLOSE and the fixed area;
            zerobas neither.
        Q8  under BASIC the CF-3300 DOES use $DE77-$DF93 (channel state; untouched in a COPY); drive B's image span
            is untouched but for the 16 B block at $E590, which it writes in every phase (cells just under A's image).
      ➡️ So zerobas BASIC's channel cells have a reference place: $DE77-$DF93. The plan next.
      📐 **PLAN DRAFT (2026-11-28; for Joost, NOTHING BUILT).** Inventory of zerobas vs the CF-3300's places, by kind:
          kind                         zerobas today                              CF-3300 place
          FAT image, drive A           none (one sector, re-read)                 $E595-$EB94  1536 B
          FAT image, drive B           none                                       $DF94-$E593  1536 B (CTRL boot drops it:
                                                                                  HIMEM $E48D = $DE77 + 1536 + ~22, D-BOOTKEYS)
          dir / FAT sector buffer      WBUF / FWBUF $EAAD                         $EB95  512 B
          file-data buffer             SECTOR_BUF / FSECTOR_BUF $E8AD             $ED95  512 B
          media-check buffer           none                                       $EF95  512 B
          disk-ROM state               73 cells ~350 B ($ECAD-$EDBD, $EFDA-$F022)  ~41 B $F1A0-$F1C8 + the fixed area
                                                                                  (which zerobas already fills)
          Disk BASIC channel state     DSK_ENGTAB 15 x 50 B ~750 B ($E4BF-$E7AC;  inside the 284 B $DE77-$DF93
                                       Joost 2026-09-27 "the reference's shape")   (~80 B seen for 2 channels)
          other Disk BASIC state       66 cells ~700 B ($EDB9-$F09D)              not seen anywhere else
        zerobas keeps ~1.8 KB of disk state where the CF-3300 keeps ~0.3 KB plus its fixed area. Following its layout is
        therefore a REDESIGN that shrinks our state by ~1.5 KB, not a relocation: even A's image alone needs DSK_ENGTAB's
        tail, both sector buffers and BASIC's $E7AD-$E8AC workspace moved out of $E595-$EB94 first.
        Unknowns that would shape a redesign: the CF's per-channel state size at MAXFILES 15 (284 B / 15 ~ 18 B a
        channel, against our 50); what the CF keeps in the $E590 block; what zerobas's $E7AD-$E8AC workspace holds.
        🙋 The shape of the work goes to Joost before anything else.
      🧭 JOOST 2026-11-28: "Full redesign, staged" -- first the last unknowns (U1 the CF's per-channel state at
      MAXFILES 15, U2 its $E590 cells, U3 what zerobas's $E7AD-$E8AC workspace holds), then the steps, each FULL-gated
      and each brought to him: (1) compact the channel table into $DE77-$DF93; (2) the buffers to the CF's places;
      (3) the FAT image(s) with the CF's write-back (dirty-only, both copies, read back); (4) shrink the disk-ROM state.
      📏 **U1 + U2 + U3 MEASURED (2026-11-28, [bfiles_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/bfiles_probe.py) MF15 / MFSTEP / MFHI / MFCRT, [AE_bfiles_u1.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bfiles_u1.out); per-BYTE write
      counts in $DE77-$DF93 and $E580-$E59F):**
        U1  the CF-3300's Disk BASIC keeps a disk channel as a STANDARD 37-BYTE MSX-DOS FCB, SIX of them, at
            $DEB5-$DF92: each OPEN fills the next 37 B ($DEB5-$DED9, $DEDA-$DEFE, ... $DF6E-$DF92). Disk files take #1-#6
            only -- even with MAXFILES=15, OPEN of a disk file AS #7 or #15 (nothing else open) is "Bad file number";
            "CRT:" AS #7 opens. 🔮 "~18 B a channel at a fixed stride": MISS (37 B, six). zerobas: 15 disk channels,
            50 B DSK_ENGTAB rows, nothing in $DE77-$DF93 -> the number limit filed as D-DISKFNUM6.
        U2  the CF's one cell in that block is $E594, the byte under A's image, written in every operation (the other
            bytes written there are the image's own first bytes, re-read).
        U3  zerobas's $E7AD-$E8AC: no named cell and no offset use in any of the four ROMs, no write in these runs --
            256 B that look unused (a computed-offset cell would be invisible to the search).
        Still unknown: what the CF keeps in $DE77-$DEB4 (62 B, never written in these runs).
      📏 **FCB SLOTS + FIELDS (2026-11-28, bfiles_probe.py@75c35e018 MFSLOT / MFWR, appended to [AE_bfiles_u1.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bfiles_u1.out)):** OPEN #3 then #1 ->
        slot 3 ($DEFF) then slot 1 ($DEB5): the slot IS the file number, FCB(n) = $DEB5 + 37*(n-1). While a file is
        WRITTEN (1.3 KB, past one cluster) the CF-3300 updates FCB +16..+24, +26..+31 and +33..+35 -- never +25 or +32;
        CLOSE the same set but +26..+27. So it tracks its clusters INSIDE the standard FCB.
      📐 **STEP 1 DRAFT (the channel table; nothing built):**
          channel n's FCB  : DSK_ENGTAB row n (+0..36, TXTMAX-based, 50 B stride)  ->  $DEB5 + 37*(n-1), n = 1..6 (CF)
          disk OPEN #7+    : opens  ->  "Bad file number" (follows from six slots; D-DISKFNUM6)
          row +37..38      : the channel block's address  ->  no cell: derived from FILTAB as BASIC already can
          row +39          : flags (DOUT_RFULL / DOUT_DEAD)  ->  NO CF PLACE MEASURED -- 🙋 question
          row +40..+44     : first cluster / current cluster / sector index  ->  FCB +26..27 / +28..29 / derived from
                             +30..31 and +33..35, the fields the CF itself updates while writing
          row +45..+48     : directory sector + offset  ->  FCB +25 (the directory entry), set at OPEN
          freed            : DSK_ENGTAB's 750 B ($E4BF-$E7AC) -- needed by step 2 (A's FAT image starts $E595)
          unknown          : $DE77-$DEB4 (62 B) on the CF -- never written in any run
          gates            : FULL (a RAM-address move) + diskbasic suites, knife re-pin, disk corpus, a C-BIOS re-pin
                             note (the disk ROM changes)
      🧭 JOOST 2026-11-28: "Build; measure flags first" -- one more address-only run for the flags byte's two states
      (a full record not yet written; a CLOSE that failed), then build step 1 as drafted (FULL gate, knives, disk corpus,
      a C-BIOS re-pin note).
      📏 **THE FLAGS BYTE'S TWO STATES (2026-11-28, bfiles_probe.py@75c35e018 MFFLAG / MFFULL, appended to [AE_bfiles_u1.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bfiles_u1.out); per-byte $DC00-$DF93):**
      NEITHER EXISTS ON THE CF-3300.
        record full (CLEAR 1000; PRINT #1,STRING$(254,"A") = 256 B): the CF fills $DD77-$DE76 and WRITES THE SECTOR IN
          THE SAME PRINT# (FCB +16.. and $E594 updated in that step); zerobas fills it and writes on the NEXT PRINT#
          (DOUT_RFULL). (Without CLEAR both said "Out of string space" -- the first run reached nothing.)
          🔴 CORRECTED 2026-11-28 (reading dout_put before slice 2): zerobas ALSO writes a full record AT ONCE --
          dout_put falls into dout_write the moment the record fills. "Writes on the NEXT PRINT#" was an INSTRUMENT
          BLIND SPOT: zerobas's FCB sits in its row at $E4BF+, outside the per-byte window ($DC00-$DF93), so its FCB
          updates were invisible and read as "no flush". DOUT_RFULL is "a full record whose WRITE FAILED", retried by
          the next PRINT# (D-DISKFULL: a full disk fails every later PRINT#). Where the CF keeps THAT state is the
          open question (measured next).
        CLOSE failed (the disk swapped for a write-protected copy): both "Disk write protected"; a SECOND CLOSE on the
          CF fails AGAIN (the channel stays open, it retries); on zerobas it succeeds silently (DOUT_DEAD frees it).
        So step 1 DROPS the flags byte and moves both behaviours to the reference's: write a full record at once; a
        failed CLOSE leaves the channel open.
        🔴 CORRECTED 2026-11-28 (before any code): "DOUT_DEAD does not exist on the CF" was TOO STRONG. D-DISKFULL
        measured a FULL disk on the CF-3300: CLOSE "Disk full", channel open, and the SECOND CLOSE FREES IT SILENTLY --
        DOUT_DEAD's face. Today's write-protect case retries instead. The CF's outcome depends on WHY the close failed;
        whether that takes a flag, or only the ORDER (the pending record consumed before the allocation fails), is
        being measured before DOUT_DEAD is touched. The channel BLOCK already matches (header $DD6E: +0 mode, +4 device,
        +6 position; record $DD77, the same bytes written on both). Unknown, not chased: the CF writes $DC61-$DC65 and
        $DC6C in every step, zerobas does not.
        🔮 "a full record shows only as its position byte; the second CLOSE clears the slot": MISS on both.
      🔎 **STEP 1 INVENTORY (2026-11-28, read-only sweep of basic / sub / sub2 / disk):** ONLY the disk ROM computes a
      row, through ONE routine, dout_row (disk/fat.asm `dout_row`; wrapper dout_live, ~14 callers). Row fields past the
      FCB: DOUT_BLK +37 (2 uses), DOUT_FLG +39 (RFULL, DEAD -- and a THIRD bit, DIN_CRPEND: an INPUT row's "a CR was
      handed over, its LF unread", disk/fat.asm@add1742:664), DOUT_FIRST / DIN_LEFT +40 (overlaid), DOUT_CLUS +42,
      DOUT_SECIDX +44, DOUT_DIRSEC / DIROFF +45..48; +49 unused. FCH_CEIL 15 also sizes FCH_MODES / FCH_RECLENS and
      the MAXFILES bound (those stay: non-disk channels open as #7+ on the CF too); hkk_open_check walks 1..15 with a
      hard-coded `cp 16` (kernel-filecmd.asm `hoc_loop`); the HIMEM asserts at kernel-errtext.asm `hrh_him` reserve the old table.
      STILL UNPLACED before building: DIN_CRPEND (the flags byte's third bit), DIN_LEFT (perhaps the block's +6
      position the CF already keeps), and the CTRL boot (HIMEM $E48D sits ABOVE $DEB5 -- are the CF's FCB slots fixed
      or do they follow the claim? $DEB5 = $DE77 + 62).
      📏 **THE LAST THREE PLACED (2026-11-28, bfiles_probe.py@75c35e018 MFCTRL / MFIN, [AE_bfiles_u2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bfiles_u2.out)):**
        CTRL boot (one drive, HIMEM $E48D): the CF-3300's FCB slots FOLLOW THE CLAIM -- slot 1 at $E4CB, slot 2 at
          $E4F0 -- i.e. slot 1 = HIMEM + 62 in both boots ($DE77 + 62 = $DEB5). A 517 B run at $E5A9, straight after the
          six slots, is written at OPEN: its disk area is laid out RELATIVE TO THE CLAIM. 🔮 "follows the claim, $E4CB":
          HIT. So step 1's slots are (the disk claim) + 62 + 37*(n-1), not a hard-wired $DEB5. zerobas: $E4BF / $E4F1.
        INPUT row: the same characters on both (INPUT$(1) 65; INPUT$(2) 66 13; INPUT$(1) 10; INPUT # "CD"). The CF keeps
          NO CR-pending flag: every read writes the channel block's +3 (zerobas never writes it) and +6 (the position,
          which zerobas also keeps). So DIN_LEFT -> the block's +6; DIN_CRPEND -> nothing of ours: the CF's state is in
          block +3 (its meaning unmeasured -- a one-character read-ahead is a guess). 🔮 "no flag; the count is +6":
          HIT, with +3 as the unpredicted part.
      ✅ EVERY ROW FIELD NOW HAS A MEASURED CF PLACE OR HAS NO CF COUNTERPART. Step 1 is buildable as ruled.
      📏 **A FAILED CLOSE ON THE CF-3300 IS A MODE CHANGE, NOT A FLAG (2026-11-28, bfiles_probe.py@75c35e018 MFDFULL + header values,
      appended to [AE_bfiles_u2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bfiles_u2.out); channel #1's block header $DD6E-$DD76 READ after every step -- BASIC's data, a
      work-area read, not code):** block +0 (the mode) is 02 after OPEN for OUTPUT; the failing CLOSE sets it to 04 --
      the RANDOM mode -- on a FULL disk AND on a write-protected one. The second CLOSE is then a mode-4 close (the
      directory entry only): on the full disk it succeeds and +0 goes 00 (freed); on the write-protected disk the
      entry write fails again and +0 stays 04. ONE mechanism gives both faces (D-DISKFULL's and today's). 🔮 "the
      record count is cleared before the allocation fails": MISS.
      ALSO: the CF's block +1..+2 = the FCB's ADDRESS ($DEB5) -- the link runs block -> FCB, the reverse of our
      row -> block (DOUT_BLK); its +3 / +5 / +7 / +8 hold values (00 / FC / 00 / 04 here) where zerobas leaves FF --
      VARPTR(#n)-visible (D-FCBSHAPE's subject).
      📐 STEP 1 MAPPING, REVISED: DOUT_DEAD -> the block's +0 := 4 (and FCH_MODES) on a failing CLOSE, the next CLOSE
      taking the RANDOM path that already exists -- which ALSO fixes the write-protect face; DOUT_BLK -> the block's
      +1..+2 := the FCB address, as the CF; DOUT_RFULL -> gone (write the full record at once); DIN_LEFT -> block +6;
      DIN_CRPEND -> block +3 (the CF's own read-state byte; its exact meaning unmeasured, stated as such).
      ✅ **STEP 1a, SLICE 1 BUILT (2026-11-28): A FAILING CLOSE IS THE CF-3300'S MODE CHANGE.** hk_chclose sets the channel
      block's +0 mode to 4 before an OUTPUT / APPEND close's writes; dwr_fail recognises "+0 = 4 while FCH_MODES is not
      4" as that close (frees the chain as D-PRINTFULLSTAMP measured, then FCH_MODES := 4); a CLOSE that succeeds
      leaves +0 = 00 (hcc_done), as the CF. DOUT_DEAD is no longer read or written (its equate goes with the row in
      1b). New gate: closefail-acceptance ([disk_probe_closefail.py](../../probes/disk/disk_probe_closefail.py)) -- a write-protected and a full disk,
      the messages and block +0 after every CLOSE, against the CF-3300: 2/2 ([AE_s1a_closefail.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s1a_closefail.out)); KNIFE: the
      previous kernel.asm turns both rows red, ROM hash moved and restored ([AE_s1a_closefail_knife.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s1a_closefail_knife.out)).
      🔮 "wp: Disk write protected twice, +0 04 04; full: +0 04 00 04, zerobas the same": HIT (after two parser
      fixes in the new probe -- a wrapped line and repeated CLOSE lines; the machines agreed from the first run).
      Subject suites green: diskfull, nodiskerr, fcbhdr, dout, clearclose, putdir, diskbasic.
      📏 **DOUT_RFULL'S TWO FACES ON THE CF-3300 (2026-11-28, bfiles_probe.py@75c35e018 MFRFAIL / MFAPP, appended to [AE_bfiles_u2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bfiles_u2.out)):**
        (1) full disk: the PRINT# that fills a record says "Disk full" and +6 wraps to 00 -- the record is DROPPED;
            the next PRINT# SUCCEEDS (+6 = 03). zerobas retried it ("Disk full" again). D-DISKFULL's "a full disk
            fails every later PRINT#" had never been measured past the first error (its program stopped there).
        (2) APPEND to a file of exactly 256 B (host-injected): LOC 0, LOF 256 on both; then PRINT #1,"X" + CLOSE --
            the CF-3300's file is 256 B, "X" CR LF ^Z OVER ITS FIRST FOUR BYTES (sha1 6b7d325ca727, checked against the
            constructed bytes): it overwrites the last record from its start. zerobas appended (260 B).
        🔮 "no extra state, +6 wraps": HIT; "the next PRINT# fails again": MISS.
      🧭 JOOST 2026-11-28: "Copy the CF exactly" -- drop DOUT_RFULL outright, both faces as the CF-3300's, gate rows
      against it, the APPEND loss documented as a reference behaviour in the keyword docs.
      ✅ **STEP 1a, SLICE 2 BUILT (2026-11-28): DOUT_RFULL GONE, BOTH FACES THE CF-3300'S.** dout_put no longer retries a
      failed full record (the position has wrapped, the next PRINT# starts a fresh one); hk_fapp's whole last record
      re-loads at position 0, so APPEND overwrites it from its start; dwr_lof no longer clears a flag. AND, found by
      the new app256 row: the CF-3300 writes its WHOLE 256 B record buffer, where dout_write zero-padded past the
      fill (zerobas's first app256 file was "X" CR LF ^Z + 252 zeros, sha1 a1a2dfcb4d4a) -- dout_write now copies the
      whole record; the fill (still the count) moves the random record and the size only. closefail-acceptance
      grew rfail + app256: 4/4 ([AE_s1a_closefail.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s1a_closefail.out)). 🔮 "4/4": HIT only after the unpredicted padding fix.
      Subject suites green: append (differential byte-identical), dout, savetail, loadtail, diskfull, fcbhdr, lof,
      putdir, diskbasic; redundant-load, ramatlas, knife re-pin (verdicts unchanged).
      🧭 JOOST 2026-11-28, on the APPEND overwrite ("that seems a serious bug?"): "Measure first, then decide" --
      which files lose data on the CF-3300: BASIC-written files (ending in its Ctrl-Z) at 256 / 512 B, host files of
      a 256 multiple with and without a final Ctrl-Z. The copied behaviour stays until he decides.
      📏 **THE CF-3300'S INPUT CHANNEL KEEPS A ONE-BYTE READ-AHEAD (2026-11-28, bfiles_probe.py@75c35e018 MFIN2, [AE_bfiles_in2.out](../../evidence/AE_bfiles_in2.out); block
      header values across a record boundary, 363 B file):** +3 = a byte FETCHED but not yet consumed (after OPEN it is
      the file's first byte, $30; after EOF() the byte EOF looked at, $34; $00 when none is held), +6 = the INDEX of the
      last byte fetched from the record (OPEN 00, INPUT$(255) FE, INPUT$(1) FF, the next INPUT$(1) -- a refill -- 00,
      EOF() 01, INPUT$(8) 08). It fetches eagerly at OPEN and at each refill, so +6 = 255 means "record spent": no
      ambiguity. zerobas's +6 counts bytes CONSUMED (FF / 00 / 01 / 09 at those steps). Same characters read on both.
      So DIN_LEFT and DIN_CRPEND fold into the CF's +3 / +6 scheme -- a bigger slice than the others (the end of a
      record and of the file are found differently; LOC may move). Unmeasured: how the CF tells "nothing held" from a
      held $00 byte.
      📏 **WHICH FILES THE CF-3300'S APPEND OVERWRITES (2026-11-28, bfiles_probe.py@75c35e018 MFAPP2, [AE_bfiles_app2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bfiles_app2.out); APPEND "X" to
      each, every result checked against constructed bytes):** ONLY a file WITHOUT a final Ctrl-Z whose size is a
      multiple of 256 -- A256 (256 B) and A512 (512 B: bytes 256-511 overwritten) keep their size and lose their last
      record's start; Z256 / Z512 (ending in Ctrl-Z) and B256 (written by BASIC, which ends every file with one) append
      correctly (259 / 515 / 259 B). zerobas is byte-identical on all five. 🔮 "BASIC-written files append correctly":
      HIT. So the loss hits files from MSX-DOS programs or a PC, never a file Disk BASIC wrote. 🙋 Joost to decide.
      🧭 JOOST 2026-11-28: "Keep it: copy the CF" -- the APPEND overwrite stays, documented with its exact condition
      (no final Ctrl-Z, a 256 multiple) on docs/keywords/OPEN.md, gated by closefail's app256 row.
      📏 **DIN_CRPEND IS A LEAD-IN RULE, NOT STATE (2026-11-28, bfiles_probe.py@75c35e018 MFIN3-6, [AE_bfiles_inlf.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bfiles_inlf.out)):**
        a held $00: the CF returns 65 0 66 13 correctly and keeps no visible "held" flag in +0..+8 (🔮 "+7": MISS).
        After INPUT$ took "AB" CR, INPUT #1,X / Y with what FOLLOWS the LF varied -- CF / zerobas:
          LF "12" CR LF "9"       12 9 / 0 12        LF " 12 " ...  0 12 / 0 12
          LF ",12" ...             0 12 / 0 0         LF CR LF "12"  12 9 / 0 12
        and with no CR before (INPUT$ took "A", "AB" CR LF, "AB"; or none): BOTH agree, blanks skipped. ONE rule fits
        every CF result, D-INPLF's old cases A and H included: AN LF MET IN INPUT #'s LEAD-IN IS SKIPPED BUT TURNS
        BLANK-SKIPPING OFF for the rest of that lead-in (a space or comma then ends an EMPTY item; CR / LF still
        skipped). An item-ending CR takes its LF with it, so ordinary files never meet one. INPUT$ leaves no state.
        🔮 "a multi-byte INPUT$ holds the LF in +3": MISS (no LF held after either). zerobas's D-INPLF (A) rule -- a
        CR taken by INPUT$ makes a following LF an empty item -- coincided with the CF only when a blank followed the
        LF (two-rules-that-coincide). Step 1a's INPUT slice: the lead-in rule replaces DIN_CRPEND.
      ✅ **STEP 1a, SLICE 3 BUILT (2026-11-28): DIN_CRPEND GONE, THE CF-3300'S LEAD-IN RULE IN ITS PLACE.** din_num: an LF
      in the lead-in is taken and the rest of that lead-in skips only CR / LF (dnm_lf), so a blank or comma ends the
      item empty; hk_chin's INPUT$ no longer marks a CR, din_take no longer clears it, the equate is gone.
      closefail-acceptance grew `inlf` (the nine files, each by its own line; its parser now reads every step from its
      own snapshot -- the long session scrolled the first ones off): 5/5 ([AE_s1a_closefail.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s1a_closefail.out)). KNIFE: the
      previous fat.asm gives P1 0 12 / P3 0 0 / P4 0 12 again, ROM hash moved and restored ([AE_s1a3_knife.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s1a3_knife.out)).
      🔮 "5/5, P1 / P3 / P4 now the CF's": HIT. docs/keywords/INPUT.md's D-INPLF paragraph corrected. Subject suites
      green: diskbasic, fcbhdr, lof, readflt, diskascii, dout, inputdn; redundant-load, ramatlas; knife re-pinned
      (verdicts unchanged).
      🔁 **SLICE 3 REFINED (2026-11-28; its first gate RED on tests/test_seqin.py, which pinned "blanks only = the end" --
      zerobas's own guess, never measured):** the CF-3300 on four blanks files ([AE_bfiles_bl.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bfiles_bl.out)) -- " " CR LF " "
      reads 0 with EOF 0, " " CR LF reads 0 with EOF -1, CR LF " " CR LF 0 / 0, LF " 5" 0 / 0. So (a) a BLANK after the LF
      ends an empty item and stays UNREAD (a comma is taken), and (b) the END reached after skipping is an empty item,
      not "Input past end" -- that error is only for a channel already at its end (zerobas raised it, a divergence
      older than slice 3). din_num reworked; the unit test corrected from the readings (+ the " " CR LF row);
      closefail grew `inbl` (B1-B4): inlf and inbl both agree with the CF-3300 ([AE_s1a3_inbl.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s1a3_inbl.out)). unit-test and the
      INPUT subject suites green.
      📏 **+3 = $00 IS THE CF-3300'S "NOTHING HELD" (2026-11-28, bfiles_probe.py@75c35e018 MFIN7, [AE_bfiles_in7.out](../../evidence/AE_bfiles_in7.out); file "A" 00 "B" "C"):**
      INPUT$(1) 65, EOF(1) 0 -- it fetched the NUL into +3 ($00, +6 01) -- then INPUT$(1) gives 66 and the next 67: A
      NUL READ AHEAD IS LOST. zerobas keeps it (0, then 66). 🔮 "the held NUL is lost": HIT. So the CF's read-ahead needs
      no flag: +3 non-zero = a held byte; +6 = the last fetched index; OPEN fills and reads one ahead; a fetch at the
      record's last index (255, or (size - 1) mod 256 on the file's last record) refills.
      📐 SLICE 4 (next): din_peek / din_take / din_fill onto that model -- DIN_LEFT gone, the NUL-after-EOF loss copied
      (Joost's "copy the CF exactly"); LOC / LOF stay on the FCB (+33 / +16).
      📏 Disk corpus for this batch ([AE_s1a_diskcorpus.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s1a_diskcorpus.out), per-image JSON kept as [AE_s1a_diskcorpus.json](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s1a_diskcorpus.json) so the next batch can
      diff images, not tallies): BOTH-RUN 102 -> 101, FILES-SAME 11 -> 12, nothing worse. The moved image cannot be named
      (no earlier JSON was kept). 🔮 "no class changes": MISS, in the good direction.
      ✅ **STEP 1a, SLICE 4 BUILT (2026-11-28): THE CF-3300'S ONE-BYTE READ-AHEAD, DIN_LEFT GONE.** block +3 = the byte
      fetched and not consumed ($00 none -- a NUL read ahead is LOST, as on the CF), +6 = the index of the last byte
      fetched. din_peek fetches into +3 when nothing is held; din_take clears it; din_fetch (pageenv.asm, for room)
      refills at the record's last index -- 255, or (size - 1) mod 256 once the random record reached the size
      (rr_at_size, kernel.asm, shared with din_fill's end); hk_finp sets +3 = 0 / +6 = 255 and reads one ahead, as the
      CF's OPEN (hfr_size split: hfr_copy). The INPUT region went 34 -> 55 B free (din_fetch moved out).
      tests/test_seqin.py's rig starts from that OPEN state (42/42). closefail grew `inra` -- +3 / +6 after every step
      from the first OPEN, across a record boundary and through the lost NUL: 7/7 against the CF-3300. Subject suites
      green: unit-test, diskbasic, fcbhdr, lof, readflt, diskascii, inputdn, dout. 🔮 (the model's) "+3 / +6 match
      from OPEN on": HIT, the only difference before OPEN being the block's unwritten RAM (D-FCBSHAPE's header).
      📏 **AN OUTPUT CHANNEL'S FCB +25..+35 ON BOTH (2026-11-28, bfiles_probe.py@75c35e018 MFFCB, [AE_bfiles_fcb.out](../../evidence/AE_bfiles_fcb.out); the CF's slot 1 $DEB5,
      zerobas's DSK_ENGTAB row 1 $E4BF -- work-area values):** the CF-3300 after OPEN +25 = 2B (the root index), the rest 0;
      after 330 B +26 = 0150 (first cluster), +28 = 0150 (last cluster), +30 = 0000 (its index), RR 0100; after 1430 B
      +28 = 0151, +30 = 0001, RR 0500; CLOSE +32 = 97. zerobas: +25..+31 stay 00 (its DOUT_* hold them), RR the same,
      +32 97 the same. So the CF's +28 / +30 are exactly the running cluster + index zerobas's BDOS engine already keeps
      (wrblk_fcb_keep / k47b2_seek), and +25 the root index fcb_dirloc writes.
      📐 SLICE 5: DOUT_FIRST -> +26, DOUT_CLUS -> +28 (+30 kept as its index), DOUT_SECIDX -> derived from the random
      record, DOUT_DIRSEC / DIROFF -> +25 (wrblk_fcbstate's sector / offset arithmetic).
      ✅ **STEP 1a, SLICE 5a BUILT (2026-11-28): THE DIRECTORY POSITION IS THE FCB'S +25 ROOT INDEX.** dout_dirpos stores
      dir_index(FWR_DIRSEC, FWR_DIROFF) in +25; hcc_stamp gets them back through root_pos -- the arithmetic the BDOS path
      already had (fcb_dirloc / wfs_geom); 10 B smaller. zerobas's FCB +25 now reads 2B after OPEN, as the CF-3300's
      (MFFCB re-run). Subject suites green: dout, putdir, clearclose, closefail, diskbasic, savetail, unit-test, append
      (differential byte-identical). The DOUT_DIRSEC / DIROFF equates stay only for dout_open's zero count (1b).
      ✅ **STEP 1a, COMMIT 5b BUILT (2026-11-28): THE CLUSTERS LIVE IN THE FCB.** DOUT_FIRST = +26, DOUT_CLUS = +28 (equates),
      +30 = its index in the chain (APPEND's resume stores it; dwr_keep moves it on when the engine takes a new cluster);
      the sector in the cluster is DERIVED, (random record >> 9) - (+30) x secPerClus (dwr_secidx, fat.asm), and the
      half-sector step-back is gone (10 B). zerobas's FCB +25..+35 is now BYTE-IDENTICAL to the CF-3300's at every step
      of MFFCB (2B / 0150 / 0150 -> 0151 / 0000 -> 0001 / CLOSE +32 97). 🔮: HIT. Subject suites green: unit-test, dout,
      putdir, diskfull, closefail, savetail, clearclose, diskbasic, lof, fcbhdr, append (byte-identical).
      📏 **FILTAB'S TABLE (2026-11-28, bfiles_probe.py@75c35e018 MFTAB, [AE_bfiles_tab.out](../../evidence/AE_bfiles_tab.out); work-area reads):** the CF-3300 FILLS MS-BASIC's
      per-channel pointer table and rewrites it at MAXFILES -- after MAXFILES=2, FILTAB = DB56 -> DB5C DC65 DD6E (blocks
      #0-#2, 265 apart). zerobas has it right after boot but leaves it stale after MAXFILES (8CFC D49F 2217 ...).
      🧭 JOOST 2026-11-28: "Fill FILTAB, read it" -- BASIC fills the table wherever the blocks move (MAXFILES, CLEAR, boot),
      the disk ROM reads block n from it (DOUT_BLK goes), and each block's +1..+2 gets its FCB's address, as the CF.
      ✅ **STEP 1a, COMMIT 6 BUILT (2026-11-28): THE BLOCK LINK, THE CF-3300'S WAY (Joost "Fill FILTAB, read it").** BASIC
      fills MS-BASIC's file table at every clear_vars (basic/files.asm filtab_fill, page 1 -- heap_cells' tail; the sub-ROM
      had 0 / 25 B, too little): the word at FILTAB + 2*i = FCB #i's block. The disk ROM's dout_blk reads it, the channel
      taken from the row's ADDRESS (FIELD / GET / PUT address other channels' rows); dout_open writes block +1..+2 := the
      FCB, as the CF, and no longer calls fch_ctx_addr in main (its CALSLT DI workaround went with it). The row's DOUT_BLK
      pointer is gone. 🔴 FIRST BUILD WRONG: dout_blk clobbered DE under dout_pos / rnd_rec's "Clobbers A" contract --
      din_fetch keeps its index in DE -- and every suite that reads a file read the wrong bytes (a-scratch-register-that-
      was-the-callers-value, again); dout_blk now saves DE. Three unit-test rigs (seqin, rand_extend, rand_straddle) put
      the row at the real dout_row address and name the block in a rig FILTAB table. closefail grew `ftab` (the table
      PEEKed after MAXFILES=2: DB5C DC65 DD6E on both). Subject suites green: dout 16/16, clearclose, closefail, diskbasic,
      fcbhdr, putdir, lof, badfnum, nodisk, diskfull, savetail, readflt, diskascii, inputdn, the three rig tests, append.
      ➡️ STEP 1a DONE once this gates: every row field past the FCB has left the row. Step 1b next.
      ✅ **STEP 1b BUILT (2026-11-28): THE CHANNEL ROWS ARE THE CF-3300'S SIX 37 B FCB SLOTS.** dout_row: slot n = the
      disk claim + 62 + 37*(n-1), the claim derived from cells this ROM already keeps -- CLAIM_D (GETWRK_AREA - N, so a
      foreign claim moves it as on the CF) + DISK_HIMEM's offset, or CTRL_HIMEM's with one logical drive (DRVCNT 1)
      (dout_slot0, fat.asm for room); dout_blk takes the channel back from (IX - slot 0) / 37; dout_open zeroes +12..+36
      only; hkk_open_check walks #1-#6; the HIMEM asserts became "six slots end at DOS_RESV_TOP" ($DE77 + 62 + 222 =
      $DF93 exactly). A disk OPEN of #7+ is 52 "Bad file number" (hk_fmake's dsk_chan_ok; the other three in
      hk_openfind -- the first build overran the $5C11 region by ~2 B, so the check moved into their common start):
      D-DISKFNUM6's divergence closed. MEASURED: the slots at $DEB5-$DED9 / $DEDA-$DEFE / $DEFF-$DF23 ... $DF6E-$DF92, and
      with CTRL held $E4CB-$E4EF / $E4F0-$E514 -- the CF-3300's ranges byte for byte; #7 / #15 "Bad file number" and
      PRINT #15 "File not OPEN", as on the CF ([AE_s1b_slots.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s1b_slots.out)). 🔮 "the CF's slots and its refusal": HIT. The unit
      rigs moved to the slot formula. DSK_ENGTAB's ~750 B ($E4BF-$E7AC) are free for step 2.
      ⚠️ DISK ROM ROOM: check_disk_walls now says 88 B usable in all (largest hole 24 B) -- step 3's FAT image code will
      need a carve first.
      🧭 JOOST 2026-11-28 (step 2's ordering problem -- zerobas's ~1 KB of state cells sit in the CF's buffer spans, the
      CF keeps the same kinds at $F1A0-$F1C8 + the fixed area, which zerobas fills, and step 1b's freed $E4BF-$E7AC is
      the CF's FAT-image span): "Measure per kind first" -- where the CF keeps EACH KIND of zerobas state (mount geometry,
      the FAT engine's scratch, the BDOS / RDBLK / WRBLK cursors, the FDC cells, P1_BLIT, Disk BASIC's GET / PUT / FIELD /
      COPY cells); each cell follows its CF counterpart, the rest goes back to him as a short list.
      📏 **THE CF-3300'S STATE BY KIND (2026-11-28, bfiles_probe.py@75c35e018 MFKIND, [AE_bfiles_kind.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bfiles_kind.out) + [AE_bfiles_kindb.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bfiles_kindb.out); one
      Disk BASIC statement kind per step, the CF's writes outside its buffer spans, per byte in $F195-$F37F):** every kind
      writes the same places, nothing else -- $F196-$F1A7 (the DPB's +1..+18: the MOUNT GEOMETRY lives IN THE DPB; zerobas
      keeps FAT_* copies at $ECAD+), $F1BF-$F1C0 / $F1C6-$F1C7, $F23C-$F246 (the fixed-area cells zerobas already shares),
      $F2B8-$F2C4 + $F2DC-$F2FF + $F302-$F30C (~60 B: the CF's KERNEL WORKING CELLS, used per kind -- zerobas never writes
      them in these statements), $F33D-$F33F, $F355-$F356; and SAVE / LOAD write $DE90-$DEB4 -- FCB #0, a 7th 37 B slot
      just below slot 1 (the claim + 25). zerobas: nothing outside the CF's buffer spans (its cells all sit inside them).
      ➡️ Next: the zerobas side -- its cells per kind, and what it keeps in $F2B8-$F323 today -- then the mapping.
      📏 **THE MSX-DOS SIDE BY KIND (2026-11-28, [doskinds_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/doskinds_probe.py), [AE_doskinds.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_doskinds.out); DIR / TYPE / COPY / REN /
      DEL, the writes in $F195-$F37F per byte):** the CF-3300 writes the same places as under BASIC -- the DPB +1..+18,
      $F1BF-$F1C0 / $F1C6-$F1C7, $F237-$F246, the kernel working cells $F2B8-$F30C, $F336, $F33F, $F355-$F356 -- and NO
      separate cursor store: its BDOS cursors live in the USER's FCB (TPA). 🔮 "no separate cursor store": HIT. zerobas
      writes only $F237, $F23B, $F23D-$F23E, $F304-$F308 there. So the CF's whole per-operation disk state is ~140 B (the
      DPB + a few dozen fixed-area cells) where zerobas spends ~1 KB. ➡️ The zerobas side next: its cells per kind and
      what it keeps in $F2B8-$F30C today.
      📏 **WHAT THE CF'S KERNEL WORKING CELLS HOLD (2026-11-28, doskinds_probe.py@75c35e018 VALUES=1, [AE_doskinds_val.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_doskinds_val.out); work-area values read
      after each MSX-DOS command):** $F2B8-$F2C4 = a WORKING NAME, a lead byte + the 11-byte 8.3 name (DIR B*.* left
      "B??????????", TYPE "README  TXT", COPY "X       SYS") + a byte; $F2DC-$F2FF = a WORKING ENTRY / FCB copy (the
      current file's size, cluster words, its root index 2B / 2C at +34); $F302-$F30C = pointers and flags ($F308 = $F195,
      the DPB pointer; $F306 the dispatcher flag zerobas already shares; a $D5xx pointer). zerobas today keeps in
      $F2B8-$F322 only $F306 (that flag), $F30D-$F30E (the date format) and INIT's stack (SP $F2EC, start-up only).
      So the homes by kind: zerobas's search-name cells (FAT_NAMEPTR, BASIC's DISK_FCB) -> $F2B8; its directory /
      cursor cells (BDOS_DIRSEC / DIROFF, the WRBLK / RDBLK cursors) -> the working entry $F2DC; the geometry -> the DPB.
      🧭 JOOST 2026-11-28: "the one with no counterparts should be investigated further" -- a zerobas cell with no CF
      counterpart is not just listed: each is investigated for WHY (the CF recomputes it / keeps it somewhere not yet
      watched -- the user FCB, the stack -- / a zerobas-only mechanism such as P1_BLIT or the $F37D stub / real design
      debt the CF does not need), and only those that are truly zerobas's own choice go to him, with the evidence.
      📏 **THE ZEROBAS SIDE, INVENTORIED (2026-11-28, a read-only sweep of disk / basic / sub / sub2 against the three sym
      files: 151 names in $E4BF-$F194, none unresolved).** By kind, against the CF homes measured above:
        MATCHED -- the 2 sector buffers (-> $EB95 / $ED95, step 2); mount geometry, 7 cells (-> the DPB's own fields);
        the search name and scan (FAT_NAMEPTR / DIRSEC / DIRREM, BDOS_SRCHIDX, BASIC's DISK_FCB -> $F2B8 + the working
        entry); the directory position (BDOS_DIRSEC / DIROFF -> FCB +25); an open file's state (BDOS_WR*, -> the FCB).
        TO INVESTIGATE (Joost: "investigated further") -- the FAT engine's transients (PARITY, BYTEIDX, B0 / B1,
        WRTMP*); the RDBLK_* / WRBLK_* cursors (~20: within one call, or carried across calls?); FAT_ALLOCHINT,
        FAT_DEFER / FCACHE, RND_HSEC (step 3's image may remove them); the FDC cells and DSK_MEDIA / CURDRV / STAMP
        (partly $F237-$F239 / $F336 / $F33F); the RAM code P1_BLIT / F37D_STUB / DRV_TRAMP; the Disk BASIC statement
        cells (GP_*, FLD_*, COPY_*, FILES_*, DSV_*, SCAN_*). The decisive question for most: does the value have to
        SURVIVE between calls, or is it set and used within one -- a within-call cell needs no home of its own.
        ALSO FOUND: basic/sysvars.inc declares a second, DEAD copy of the FAT / FREAD / FWR block at $EDFD-$EE37 (~59 B,
        no code reads it -- the shared FAT bodies assemble only into disk.rom); FMT_GEOMSEL / FMT_SEC / FMT_DESC,
        RRND_RECSEC / CLUSSEC, WRBLK_MULOP / MULN are declared and never used.
      📏 **WHICH UNMATCHED CELLS MUST SURVIVE A CALL (2026-11-28, a read-only analysis of every read / write path, ~94 cells):**
      60 PER-CALL (set and used within one call -- no home needed: registers, the stack, or the CF's kernel working cells
      $F2B8-$F30C); 27 PERSISTENT; 5 BOOT-SET (DRV_TRAMP / F37D_STUB / P1_BLIT, and DBUF_PTR / MBUF_PTR -- written at INIT,
      NEVER READ: dead); 2 UNCLEAR (WRBLK_CURVALID / CURSEC: a likely bug, filed D-WRBLK0STALE). The 27 persistent are almost
      all an open file's state, which the CF keeps in the FCB: the BDOS SEQREAD / WRSEQ iterators (FAT_CURCLUS / CLUSSEC /
      FIRSTCLUS, BDOS_RECIDX / BYTESLEFT / SEQREC, BDOS_WR*) -> the user's FCB +26..+35; SAVE ,A's writer + its entry
      (FWR_*, FAT_FATSEC, FAT_DEFER's hold) and ASCII LOAD / MERGE's reader (FREAD_OFF / LEFT) -> FCB #0 at $DE90 (the CF's
      LOAD / SAVE slot); FCH_RECLENS[ch] -> the FCB's record size (+14). Still to place: BDOS_SRCHIDX (SNEXT), FAT_ALLOCHINT,
      DSK_STAMP / DSK_MEDIA / DSK_CURDRV, DK_FCB_DRV (the CF's fixed-area cells, or recomputed); RND_HSEC / FAT_DEFER's
      dirty bit may go with step 3's image. The three RAM-code stubs are zerobas's C-BIOS mechanisms (DRV_TRAMP: MSXDOS.SYS
      calls the driver while the disk ROM is unmapped; F37D_STUB: BDOS from BASIC; P1_BLIT: the page-1 RAM copy) -- next,
      against what the CF does in the same situations.
      📏 **DRVTBL ON BOTH (2026-11-28, [drvtbl_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/drvtbl_probe.py), [AE_drvtbl.out](../../evidence/AE_drvtbl.out); the published table $F348-$F357 at A>, data cells):**
        CF-3300: +0 87, +1 DF93 (DOS_RESV_TOP), +3 DD0E, +5 EF95, +7 ED95, +9 EB95, +11 0000, +13 F195 (DPBLIST), +15 AA --
          +5 / +7 / +9 are the ADDRESSES OF ITS THREE 512 B BUFFERS (media check, data, directory), not driver entries.
        zerobas (C-BIOS host): +0 87, +3 DD0E, +13 F195, +9 EAAD (WBUF) -- and C9 (power-on RAM) at +1..2, +5..8, +11..12,
          +15: build_drvtbl runs only behind set_ramad's gate, not on this host.
        So DRV_TRAMP rests on a WRONG GUESS (drvtbl_tmpl, disk/init.asm: "+5 DSKIO trampoline ...") -- on the CF nothing
        can call through those entries (they point at buffers): no counterpart, case 4 (design debt). Step 2 publishes the
        buffer addresses at +5 / +7 / +9 as the CF does (and +1 / +11 / +15), and DRV_TRAMP's 20 B go. The unwritten
        fields are a published-table divergence today (a program reading DRVTBL sees $C9).
      📏 **THE PUBLISHED VECTORS AND THE CF'S RAM-CODE SPANS (2026-11-28, [vectors_probe.py](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/vectors_probe.py), [AE_vectors.out](../../evidence/AE_vectors.out); the spans from [docs/ram-atlas.md](../../docs/ram-atlas.md)'s CF columns -- vector cell values and written ADDRESSES only, no code byte read):**
        CF-3300, at A> and at Ok alike: $F37D JP $F331; $F371 JP $F327; $F374 JP $F32C. The atlas has $F327-$F335 (15 B)
          written once at boot (H) and never again: THREE 5-BYTE STUBS in the fixed area -- the size of an inter-slot
          CALLF + RET (zerobas's own DRV_TRAMP shape, F7 slot lo hi C9). zerobas: $F37D JP $EFDA (F37D_STUB, 28 B, in
          the CF's media-check buffer span); $F371 / $F374 left C9 (power-on RAM) -- a published-vector divergence.
        CF-3300 at A>: $F368 JP $DF57, $F36B JP $DF59, $F36E JP $DF70 -- DOS-only RAM code under DOS_RESV_TOP (the atlas:
          $DF55-$DF93 written at boot); at Ok the opcodes are C9 (BASIC disables them, the same RAM is FCB slots 5 / 6
          once BASIC claims $DE77). zerobas at A>: $F368 JP $DEB2, $F36B JP $DEB8 (WA_SEG, the same KIND of DOS-only
          code under $DF93, at another address -- INT_H_HIRAM / BR1 / BR2 / WA_SEG span $DDAE-$DEC?); $F36E left C9.
        So, by Joost's four cases:
          F37D_STUB -- HAS a counterpart (the CF's $F331 door), case 1 by place: it belongs at $F331 in the fixed area,
            not in the buffer span. Its SIZE is zerobas's choice: 28 B because zerobas's door tests page 0 (BIOS ->
            CALSLT, else the page-3 bridge BR_BDOS: D-SDSBOOT, a boot code on all-RAM). The CF does it in 5 B, so
            either its page 0 always offers a CALLF the stub can use, or its stub's target does the test -- which
            is not observable without its code; a 5 B door + the test moved into the ROM side is a design option.
          $F371 / $F374 -- no zerobas counterpart at all: two published vectors left unwritten (who calls them is
            unmeasured).
          DRV_TRAMP -- no CF counterpart (the DRVTBL finding above), design debt.
          P1_BLIT (page-1 RAM byte store, every host, D-P1RDBLK) -- the CF's page-1 transfers under MSX-DOS can go through
            the $F368 / $F36B segment hooks (its $DF57 code); under BASIC those hooks are RET, and the only other
            boot-written code span in the fixed area is the 15 B above. How the CF stores a sector into page-1 RAM from
            a BASIC-hosted loader (starsh2's case: the CF HAS the record at $4000) is unmeasured -- the next probe:
            which addresses it writes in page 3 during that read (a code span written per call would show).
      📏 **A PAGE-1 SECTOR READ FROM BASIC (2026-11-28, [p1wa_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/p1wa_probe.py), [AE_p1wa.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_p1wa.out); p1multi's own USR code -- a 2-sector DSKIO into $7E00 through CALSLT -- with marker stores around the call; written ADDRESSES and the $A8 write COUNT only):**
        both land the data (the second sector's pattern at $8000: 07 .. EA, Cy 0).
        CF-3300: 15 056 writes, $A8 written 558 times; outside the destinations: the stack ($CCC3-$CD0C, 74 B),
          $BFB8 / $BFBA, its media-check buffer $EF95-$F17C (488 B: the BOUNCE), $F1BF-$F1C0, $F1C7. No RAM-code span
          laid per call, and the only boot-written code span in the fixed area is $F327-$F335's three 5 B stubs: the CF
          stores page-1 bytes through slot switches ~once a byte (558 for one 512-byte sector), from code that already exists.
        zerobas: 1 669 writes, $A8 written 6 times: its sector buffer as the bounce ($E8AD, 512 B), P1_DEST, the FDC
          cells; P1_BLIT copies the whole sector in one page-1 switch.
        So P1_BLIT is case 3 -- a zerobas-only MECHANISM, and the faster one; it has no CF counterpart to sit at. Its
        27 B (+ the WA_SEG bodies the same LDIR lays) sit in the CF's media-check buffer span ($EF95-$F194), which is
        also the CF's BOUNCE buffer -- the place step 2 puts zerobas's own bounce.
        (Instrument note: the CF-3300 writes $D3F0 / $D3F1 in pairs during boot -- SP $3000, $F374 -- so the probe
        takes the LAST marker window; the first cut took the first and read "2 writes".)
      🙋 **FOR JOOST -- THE RAM-CODE CELLS WITH NO PLACE OF THEIR OWN ON THE CF-3300 (the investigation's short list):**
        1. F37D_STUB (28 B): the CF's door is a 5 B stub at $F331 (fixed area, $F327-$F335). Move it to $F331? It only
           fits if it shrinks to 5 B (the page-0 test moving into the ROM side), else it needs another home.
        2. P1_BLIT + WA_SEG (zerobas-only; the CF stores page-1 bytes one by one through the slot): keep the fast blit
           and give it a home outside the CF's buffer spans, or copy the CF's per-byte way and drop the 27 B?
        3. $F371 / $F374 (JP $F327 / $F32C on the CF, at A> and at Ok): zerobas leaves them C9. Publish them? (what
           calls them is unmeasured.)
        DRV_TRAMP needs no question: it rests on a wrong reading of DRVTBL, and step 2 drops it.
      🏗️ **JOOST 2026-11-28, ON THE SHORT LIST:** (1) F37D_STUB -- *"Shrink to 5 B at $F331"*: copy the CF, a 5-byte door
        in the fixed area, the page-0 test moved into the disk ROM side (D-SDSBOOT's all-RAM boot case must still pass).
        (2) P1_BLIT -- *"Keep blit, new home"*: the fast blit stays, moved out of the CF's buffer spans to RAM the CF
        leaves idle. (3) $F371 / $F374 -- *"Measure callers first"*: which software calls them, before publishing.
      📏 **WHO CALLS $F371 / $F374 (2026-11-28, Joost "Measure callers first"; [f371_probe.py](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/f371_probe.py), [AE_f371.out](../../evidence/AE_f371.out); READS of each vector counted per step of the standard 24-step MSX-DOS session -- counts only, no PC):**
        $F371 / $F374: read only DURING BOOT (CF 3 / 5, zerobas 1 / 1 -- the power-on RAM check reads every address once,
          so the CF's own boot reaches them ~2-4 times); NOT ONCE by any of the 23 DOS commands nor by `BASIC`. Nothing
          in MSXDOS.SYS / COMMAND.COM's use of the session calls them -- the same software runs on both machines.
        $F36E (found on the way): the CF reads it in the boot and in the big COPY (3 each), zerobas never (C9 there) --
          a caller that is the CF's OWN code (MSXDOS.SYS / COMMAND.COM would read it on zerobas too), so nothing a
          program sees.
        $F368 / $F36B: both read in every step on both machines (MSXDOS.SYS's segment hooks), the CF ~1.1-3x as often.
      🏗️ **JOOST 2026-11-28, $F371 / $F374: *"Leave unwritten, file it"*** -> [D-F371VEC](../open/D-F371VEC.md) (TIER 6).
        So step 2's RAM-code plan: F37D_STUB -> a 5-byte door at $F331 (the CF's place; $F327-$F330 stay unwritten);
        P1_BLIT + WA_SEG -> a new home outside the CF's buffer spans; DRV_TRAMP dropped, DRVTBL +5 / +7 / +9 the buffers.
      📏 **THE LAST PERSISTENT CELLS (2026-11-28, [drvswap_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/drvswap_probe.py), [AE_drvswap.out](../../evidence/AE_drvswap.out); VALUES of the CF's per-command cells after each step of a session that idles -- REM, no disk -- and swaps drives -- DIR B:, a key, DIR A:, a key):**
        DSK_CURDRV ($F022, the logical drive the one physical drive holds) -> **$F33F** on the CF: 00 -> 01 when the
          "drive B:" prompt comes up, 01 -> 00 at the A: prompt; $F1C5 follows it at the same moment, $F246 once the key
          is struck. zerobas's $F022 does NOT move for `DIR B:` at all -- D-DOSDRVBX's missing prompt, seen from RAM.
          (Also: the working entry's $F2FE reads FF while the prompt is up.) Case 1: a CF home, $F33F.
        DSK_STAMP ($EDBD, JIFFY at the last sector command, DSKCHG's clock) -> NO CF cell among the per-command spans
          changes across an idle step or holds a JIFFY-like value: case 4 for these spans -- the CF's disk-change
          decision does not keep a timestamp here (a counter elsewhere is not excluded; the hooks area was not read).
        DSK_MEDIA ($EFF6) -> the DPB's media byte ($F196, DPB +1), which the CF rewrites on every command (the
          per-kind sets: $F196-$F1A7 each step). Case 1.
        BDOS_SRCHIDX (SNEXT's directory cursor) -> the working entry's root index at $F2FE (= $F2DC + 34: 2B / 2C as
          the session goes on, FF during the prompt). Case 1.
        FAT_ALLOCHINT -> a candidate: $F302-$F303, 00 00 until the first COPY, then CA 02 ($02CA, one past test.dsk's
          last cluster) -- the allocator's scan end or hint. Step 3 (the FAT image) settles whether a hint stays.
        DK_FCB_DRV is DISK_FCB +0, BASIC's search FCB: it goes with DISK_FCB to $F2B8 (above). Case 1.
        So every persistent cell now has a CF home or a reason, and nothing more goes to Joost from this sweep.
      🔴 **A SNAG IN RULING (1), FOUND PLANNING STEP 2 (2026-11-28):** a 5-byte RAM door can enter the disk ROM only by CALLF
        (`RST 30h` / slot / address / `RET`), and CALLF needs a working $0030 in page 0. zerobas's 28 B door tests page 0
        precisely because of a boot code running with page 0 = RAM (SDSNAT1C, D-SDSBOOT: there `jp $0005` sent every BDOS
        call into the weeds) -- so "the page-0 test moved into the ROM side" cannot be reached from 5 B in that case.
        The CF-3300 does run that disk; HOW its 5 B door copes is not observable without its code (and SDSNAT1C's page-0
        RAM may hold copied BIOS bytes, so it is not read either). Back to Joost with options (below).
      🧭 **STEP 2, THE PLAN (commits, in order; each a RAM-address move, so each FULL-gated):**
        2.1 the door: $F37D -> $F331 (per Joost's answer to the snag); F37D_STUB's 28 B leave $EFDA.
        2.2 P1_BLIT + WA_SEG to their new home (outside $DF94-$F194; a span the CF leaves idle on both boots).
        2.3 the cells in $EF95-$F194 (the FDC cells, DSK_MEDIA -> DPB +1) leave; zerobas's bounce becomes $EF95.
        2.4 the cells in $EB95-$EF94 (RDBLK / WRBLK / BDOS cursors -> FCB / $F2DC; DSK_STAMP; P1_DEST) leave; then
            WBUF -> $EB95 and SECTOR_BUF (main's FSECTOR_BUF, through the ABI) -> $ED95.
        2.5 DRVTBL published as the CF does on EVERY host (+1 DF93-N, +5 / +7 / +9 the three buffers, +11 0000, +15 AA),
            above set_ramad's gate; DRV_TRAMP and drv_targets go.
      📏 **THE SNAG MEASURED AWAY (2026-11-28, Joost: *"Is there no way to figure this out correctly?"* / *"the bdos region does not have the RST 30 entry?"*; [door_probe.py](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/door_probe.py) + [door_probe.asm](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/door_probe.asm), [AE_door.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_door.out)):**
        our own code calls $F37D (BDOS 12) from BASIC twice -- page 0 the BIOS, then page 0 switched to RAM holding OUR
        trap at $0030 and an interrupt acknowledger at $0038 -- recording the ADDRESSES read in $0000-$003F and the VALUES
        written to $A8 (no reference byte, no PC).
        CF-3300, page 0 = BIOS: reads $0030-$0032, $A8 := F0 F0 FC F0 F0 F0, returns HL = 0022.
        CF-3300, page 0 = RAM: reads $0030-$0032 and OUR TRAP RUNS -- the BDOS is never reached.
        So the CF's 5-byte door is a plain CALLF (RST 30h) through whatever page 0 holds at $0030, with no page-0 test:
        under MSX-DOS the BDOS region's page 0 carries the CALLF entry; a boot code on all-RAM must leave one too (and
        SDSNAT1C runs on the CF, so it does -- D-SDSBOOT broke on $0005, not $0030). Ruling (1), "Shrink to 5 B at
        $F331", IS the CF's behaviour; the snag is gone, step 2.1 is a CALLF door.
        zerobas, page 0 = BIOS: reads $001C-$001E (CALSLT), the same $A8 values, HL = 0022. zerobas, page 0 = RAM: NEVER
        RETURNED (no window, no row) -- its BR_BDOS bridge path hung in this setup; moot once 2.1 replaces the door,
        but re-run the probe after 2.1 (the zerobas row must then match the CF's: the trap runs).
      ✅ **STEP 2.1 BUILT (2026-11-28): the $F37D door is the CF-3300's -- F37D_DOOR at $F331, `RST 30h` / HOOK_SLOT /
        bdos_entry / `RET`** (install_f37d, disk/kernel.asm); F37D_STUB's 28 B at $EFDA are free (the ROM template went
        too). door_probe.py now gives the CF's rows on zerobas: $0030-$0032 read both times, our trap runs with page 0
        = RAM.
        🔴 IT NEEDED A SECOND FIX, IN THE CALLER'S CALLF: zerobas's page-0 BR_CALLF served an expanded slot through the
        BIOS's CALLF, which maps the BIOS into page 0 for the call -- the MSX-DOS boot code's RDBLK of MSXDOS.SYS into
        its DTA at $0100 wrote into the BIOS, and the boot was lost. It now goes to BR_CALS (D-CALSLTP0's page-0-RAM
        CALSLT; a page-0 / page-3 target still takes the BIOS's). The old door had hidden this by taking BR_BDOS.
        Subject suites green: test_bdosbasic, bdosf37d, bdos, dossession, bdos-cfhost; SDSNAT1C and frayd1.dsk
        through the disk corpus: BOTH-RUN, rows identical to step 1a's (the two disks the old door was built for).
        Left: br3 (br_bdos_tmpl, BR_BDOS / BR_P1SV) has no caller now -- dead RAM template, removed with 2.2's
        RAM-code move.
        🔴 APPARATUS: an ad-hoc debug run attached ~/Documents/msx/msx/disks/test.dsk DIRECTLY during the broken build
        and destroyed its boot sector; restored from 51 identical temp copies (md5 86e840b8...), and two wrong
        observations retracted (the "no boot code" after the BR_CALLF fix was the damaged image).
      ✅ **STEP 2.2 (2026-11-28): br3 (BR_BDOS), the old door's bridge, removed** -- no caller after 2.1's CALLF door;
        the DOS bridges after WA_SEG close up by 10 B (BR5_RAM $DECD, BR6_RAM $DF02), under DOS_RESV_TOP. frayd1.dsk
        (br3's reason) and SDSNAT1C BOTH-RUN with step 1a's screen hashes.
        🔴 **P1_BLIT'S MOVE TO $F24F WAS WRONG AND IS UNDONE: $F24E-$F2B7 IS THE CF-3300's RET-STUB TABLE.** The RAM
        atlas shows it as INIT writes only ("I:D"), which read as "a clear" -- but INIT writes $C9 there, and the
        MSX-DOS kernel CALLs ~18 entries in it (disk/init.asm's RES_STUBS, the same fill zerobas makes). The blit
        overwrote stubs: diskbasic's GET(RDBLK) round-trip (rdblk_rt, an MSX-DOS program) never reached its anchor;
        bisected (2.1 green, 2.2 red) and green again with P1_BLIT back at $EFFE. SECOND time today: $F1AB-$F1BC,
        "idle" the same way, is drive B's DPB. **An INIT-only span is not free RAM -- read its VALUES first.**
        The other INIT-only spans hold zeros at every step (span_vals, CF: boot / date / mode / DIR / BASIC):
        $F2C5-$F2D9 (21 B -- but $F2B8-$F2DC is 37 B, an FCB: likely the CF's working FCB's unused tail) and
        $F313-$F322 (16 B). Neither holds the 27 B blit. P1_BLIT's home goes back to Joost.
      🔨 **STEP 2.3 (2026-11-28): DSK_CURDRV -> $F33F**, the CF-3300's own current-drive cell (drvswap_probe.py@75c35e018); was
        $F022. The FDC block (DSK_MEDIA, FDC_*) STAYS at $EFF6-$EFFD: the first cut put it at $F26A, inside the same
        stub table. Its home goes back to Joost with P1_BLIT's.
      🏗️ **JOOST 2026-11-28: P1_BLIT -- *"Keep $EFFE until step 3"*** (decided with step 3, which settles whether zerobas
        keeps a drive-B FAT image at $DF94-$E593, the only large idle RAM); **the FDC cells -- *"$F313-$F31A"*** (the
        16 B the CF-3300 clears at INIT and never writes in any measured scenario; zero at every step).
      🔨 **STEP 2.4a (2026-11-28): the dead cells go** -- basic/sysvars.inc's second FAT / FREAD / FWR block ($EDFD-$EE37,
        30 names: no main code assembles against it -- proved by deleting it and building, every ROM byte-identical) and
        what was defined from it (FCH_STATE0 / FCH_STATESZ / DSK_ENGTAB, the old 50-byte channel rows' constants;
        FCH_STATESZ also left the resident ABI); FMT_SEC / FMT_DESC / FMT_GEOMSEL, RRND_RECSEC / CLUSSEC, WRBLK_MULOP /
        MULN (declared, never used); DBUF_PTR / MBUF_PTR and INIT's two stores (written, never read: the disk ROM's only
        byte change, 11 B freed). tools/ram_map.py's selftest re-pointed (A14: FAT_DEFER; A6: no real twin is left, so it
        PLANTS one rather than going vacuous). Leftover prose -> [D-COPYSLOWCLEAN](D-COPYSLOWCLEAN.md) (Joost: *"seems
        like at some point we need to do a cleanup?"*).
      🧭 **STEP 2.4b, THE PLAN (2026-11-28; the per-cell table: [evidence/copyslow_24b_cells.md](../../evidence/copyslow_24b_cells.md), a read-only sweep of our own source -- 87 names / 76 rows):**
        2.4b-1 mount geometry -> the mounted drive's DPB; 2.4b-2 an open file's state -> its FCB (the cursors are caches the
        write-backs already mirror into +16..19 / +26 / +28 / +30 / CR / EX); 2.4b-3 measure where the CF keeps its BUFFER
        TAGS (which sector of which drive each 512 B buffer holds -- the one structural gap: SEQREAD's buffered records,
        SAVE ,A's held FAT sector, PUT's unwritten sector); 2.4b-4 the ~45 per-call cells -> the CF's kernel working cells
        with planned overlays (~100 B into ~50 B); 2.4b-5 LOAD / SAVE's reader / writer -> FCB #0 at $DE90.
      📏 **THE CF's DPBs ARE 21 BYTES, ONE PER DRIVE (2026-11-28, from its boot values, drvswap_probe.py@75c35e018):** drive A $F195-$F1A9
        (+19..20 = $E595, its FAT image), drive B $F1AA-$F1BE (+0 01, +1 F9, +2 0200, +4 0F, +5 04, +6 01 (the cluster mask),
        +7 02, +8 0001, +10 02, +11 70, +12 000E, +14 02CA, +16 03, +17 0007, +19 $DF94, its FAT image) -- the "idle"
        $F1AB-$F1BC of step 2.3's first cut. (This page said "the DPB at $F195-$F1A7, 19 B": corrected.)
      🏗️ **JOOST 2026-11-28, 2.4b-1: *"Per-drive DPBs + pointer"*** -- DPB A at $F195, DPB B at $F1AA, the FAT engine reading
        the MOUNTED drive's through a pointer, so mounting B never disturbs A's published DPB.
      📏 **$F304-$F308 ARE MSXDOS.SYS's, NOT THE DISK ROM's (2026-11-28, zerobas's own machine, PCs readable):** in an MSX-DOS
        session $F304-$F306 are written ~1700x and $F307-$F308 once, all from $D8xx (MSXDOS.SYS / COMMAND.COM in the TPA).
        So the CF's $F308 = $F195 is MSXDOS.SYS's copy of the DPB pointer: the FAT engine's own pointer cannot live there.
        Its home: $F31B (the idle 8 B after the FDC block, $F31B-$F322 -- zero at every CF step).
      💰 **2.4b-1's COST (2026-11-28):** 48 sites -- ~30 reads, 8 mount-time stores, 5 `ld hl, FAT_SECPERCLUS` (the block's
        address: the "mounted" sentinel / a block copy). Via IX: >100 B (word loads 3 -> 6 B, IX set-up per routine) --
        more than the disk ROM's 158 B usable, in holes of <= 27 B bounded by pins. Via a shared helper (`call geo_b` /
        `db offset`, the field from the current DPB, SPC = mask + 1 inside it): +1 B a site + ~25 B once, ~60 B -- but every
        REGION holding a site must have a hole to grow into: not yet checked, region by region. Two encodings differ
        (SECPERCLUS = DPB +6 + 1; SECPERFAT a byte at +16), and the "mounted" sentinel needs a new test (DPB +6 is 0 on a
        1-sector cluster).
      📏 **2.4b-1, REGION BY REGION (2026-11-28; each site's enclosing label in build/disk.sym -> the pin it grows toward,
        and the zero fill in front of that pin):** $4C29: 7 sites / 11 B room; $4E4B: 7 / 9; $544E: 1 / 0; $5C11: 5 / 1;
        $5FE5: 1 / 2; $75A5: 13 / 24; $77B8: 6 / 22; $782B: 1 / 2; $7F7C: 3 / 16. So "+1 B a site" does NOT fit
        ($544E, $5C11). The shape that does: ONE HELPER PER FIELD -- `call geo_root` (3 B) for `ld hl, (FAT_FIRSTROOT)`
        (3 B), smaller than `ld de, (...)` (4 B) -- zero growth at the sites, ~50 B of helpers in the roomy regions
        ($75A5, $77B8); the 8 mount-time stores mostly go (getdpb already builds the DPB). The work: each of ~30 sites
        checked for the registers the helper may clobber. Script: [georegions_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/georegions_probe.py).
      🏗️ **JOOST 2026-11-29, 2.4b-1 (after the new facts -- fat_mount re-reads the boot sector at the start of EVERY file
        operation, so the 7 geometry cells are re-derived per operation; and the pointer plan was bespoke at ~30 sites,
        the DPB encoding SPC-1 / clusters+1 / a 1-byte FAT size): *"DPBs right + per-call cells"*** -- fat_mount fills the
        mounted drive's own DPB ($F195 A, $F1AA B) in the CF's encoding, and the engine keeps its decoded copy as per-call
        cells in the CF's kernel working cells. 2.4b-1a moves the cells (equates), 2.4b-1b fills the DPBs.
      🔨 **STEP 2.4b-1a (2026-11-29): the 7 geometry cells -> $F2B8-$F2C3**, the CF's kernel working cells (equates only, the
        48 sites unchanged; the order kept for fatfits' two-byte read). Subject suites green: test_seqin, test_rand_extend,
        test_rand_straddle, test_bdosbasic, test_sides, bdos-cfhost (the CF-BIOS host, where $F2B8+ was named "kernel
        data"), dossession, bdos, diskbasic, p1dta, fcb0. ram-width-allow lost RES_STUBS_END's pin ($F2B8 now carries a
        declared cell).

      🔨 **STEP 2.4b-1b (2026-11-29): each mount fills the MOUNTED drive's own DPB, in the CF's encoding** -- fat_mount's
        success tail is dpb_mnt: dpb_ptr (A at (DPBLIST) = $F195, B 21 B above at $F1AA, chosen by DSK_CURDRV), +0 = the
        drive, +1..+18 by dpb_fill (getdpb's encoder, unchanged); getdpb now mounts and COPIES the drive's +1..+18 to the
        caller (dpb_copy). Room: dpb_ptr / dpb_copy in front of $553C, dpb_mnt in front of $75A5 (measured per region).
        [dpbb_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/dpbb_probe.py) ([AE_dpbb.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_dpbb.out)), FILES "B:" then
        "A:" from Disk BASIC: zerobas's B DPB now equals the CF-3300's +0..+18 (01 F9 00 02 0F 04 01 02 01 00 02 70 0E 00
        CA 02 03 07 00); +19..20 (the FAT image's address) are step 3's. Two of the probe's runs caught bugs of mine first:
        dpb_ptr chose by DK_FCB_DRV, which is the FCB's numbering (0 default / 1 A: / 2 B:), so an A: mount wrote B's DPB;
        and dpb_copy lost the caller's DE on the B path (test_getdpb, rewritten for per-drive DPBs, caught that one).
        LEFT: (a) on the C-BIOS host B's DPB stays $FF until B: is first used -- the CF builds it at boot; INIT's
        `call nc, dpb_boot_b` covers only the CF-BIOS host's gated path, and a first-mount check costs ~33 B the holes do
        not have: with step 3's carve. (b) Under MSX-DOS a B: operation mounts the drive BASIC named last (DK_FCB_DRV /
        DSK_CURDRV do not follow the FCB's drive byte), so B's DPB fills only from Disk BASIC: D-DOSDRVBX's cause.
      📏 **2.4b-3, THE CF's DATA-BUFFER TAG (2026-11-29, [buftag_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/buftag_probe.py), [AE_buftag.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_buftag.out) / [AE_buftag_hi.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_buftag_hi.out); Disk BASIC reads a file sector by sector, work-area VALUES dumped after each):**
        **the word at $F23F-$F240 is the sector the data buffer holds**: $0044..$0047 for a file at sectors 68-71 and
        $01AC..$01AF for one at 428-431 (FILLER=204800), +1 a sector, exact. (zerobas's FDC_LSEC read one higher: it is
        bumped AFTER each sector, dskio_bump.) It sits right after $F23D-$F23E, the DTA pointer (DOS_DTAPTR). zerobas keeps
        no tag there ($FF). Also moving per sector, in the CF's working FCB copy at $F2DC: $F2E5 / $F2F5 +2 (two 256 B
        records), $F2EE +1, $F2DD 0 / 1 (the record within the sector); $F1BF-$F1C0 toggle 77 3B / 78 3C. The FAT /
        directory buffer's tag (SAVE ,A's held FAT sector) and PUT's held sector are not measured yet -- the same
        probe with a FAT-touching statement.
      📏 **2.4b-3, THE DIRECTORY / FAT SIDE (2026-11-29, [fattag_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/fattag_probe.py), [AE_fattag.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fattag.out): F.DAT at cluster 2 (entry 6, FAT sector 1), G.DAT past a 400 KB filler (entry 28 -> directory sector 8, clusters > 341 -> FAT sector 2), 1100 bytes of each read from Disk BASIC):**
        no cell goes 1 -> 2 or 7 -> 8: the CF has no FAT-SECTOR tag -- it holds whole FAT images in RAM ($E595 / $DF94,
        step 3), so only the directory buffer needs one. Candidates: $F245 0 -> 1 (the directory sector RELATIVE to the
        first, entry 6 -> 0 and 28 -> 1, most likely); $F2B8 and $F30B 06 -> 1C (the directory index, as FCB +25 at $DECE).
        $F23F-$F240 (the data-buffer tag) $001E -> $036A, again exactly the sector zerobas read. $F2B8 is thus per-call
        scratch on the CF too (2.4b-1a's geometry cells live there). Consequence for step 2.4b-2: zerobas's FAT_FATSEC /
        FAT_DEFER tag-and-hold has no CF counterpart until step 3 gives zerobas the FAT images; until then it stays a
        zerobas cell (home: with the kernel cells).
      🏗️ **JOOST 2026-11-29, ORDER: *"Step 3 next, then rest of 2"*** -- the FAT images ($E595 A / $DF94 B) and the CF's
        write-back now; the FAT-cache cells (FAT_FATSEC, FAT_DEFER / FCACHE, FAT_ALLOCHINT, RND_HSEC, the WRBLK FAT-extension
        cells) then go instead of moving; 2.4b finishes on the smaller set, the buffers last. Step 3 needs a disk-ROM carve.
      🔴 **THE ORDER RULING HIT A DEPENDENCY I MISSED (2026-11-29):** drive A's FAT image needs $E595-$EB94, where zerobas's
        two 512 B buffers sit ($E8AD-$ECAC, shared with main BASIC); their CF homes ($EB95 / $ED95) hold the ~90 cells
        2.4b moves -- image <- buffers <- cells, a cycle. ($E595-$E8AC itself is free: only TXTMAX, a NOT-A-CELL marker.)
      🏗️ **JOOST 2026-11-29: *"Non-FAT cells, buffers, then 3"*** -- THE PLAN NOW:
        (1) the ~60 cells step 3 will NOT delete leave $EB95-$EF94 for their CF homes: an open file's state -> its FCB,
            per-call scratch -> the kernel working cells (with overlays), LOAD / SAVE -> FCB #0 at $DE90; main BASIC's
            statement cells there (GP_* / FLD_* / COPY_* / FILES_* / LRSET_* / SCAN_*) likewise (main-ROM commits);
        (2) the ~30 FAT-cache cells (FAT_FATSEC, FAT_DEFER / FCACHE, FAT_ALLOCHINT, RND_HSEC, the WRBLK FAT-extension
            cells) PARK in $E595-$E8AC -- free now, A's image later, and step 3 deletes them;
        (3) the buffers move: WBUF -> $EB95, SECTOR_BUF (main's FSECTOR_BUF, through the ABI) -> $ED95, the bounce ->
            $EF95; then 2.5 (DRVTBL);
        (4) step 3 at the CF's addresses: the images at $E595 / $DF94, the dirty-only write-back of both copies.
      🔨 **PLAN STEP (2) BUILT (2026-11-29): the FAT-cache cells PARK at $E595-$E5A0** -- FAT_FATSEC, FAT_WRTMP / WRTMP2,
        FAT_ALLOCHINT, FAT_DEFER / FCACHE (the word store kept), RND_HSEC; DSK_STAMP (no CF counterpart, not a FAT cell)
        -> $F31B (after the FDC block). main BASIC's three duplicate declarations moved too; main / sub ROMs
        byte-identical. Subject suites green: test_getdpb, test_rand_extend, test_rand_straddle, test_seqin,
        test_bdosbasic, test_sides, diskbasic, dossession, bdos, wcache, diskfull, geteject, dskib.
        ⚠️ An edge, noted, not guarded (the CF has the same exposure there): CLEAR takes HIMEM up to $F380 on the disk
        build too, and the heap's ceiling is then min(HIMEM, TXTMAX $E7AD) -- `CLEAR 200,&HE600` gives string space over
        $E595 (the CF's FAT image; zerobas's FCB slots since step 1b, and now these). RND_HSEC is the one that persists
        between statements.
      🔨 **STEP 2.4b-4 BUILT (2026-11-29): the disk ROM's 28 PER-CALL cells (51 B) -> the CF's kernel working cells
        $F2C4-$F2FC** -- Plan A of [evidence/copyslow_overlay_plan.md](../../evidence/copyslow_overlay_plan.md) (a
        read-only call-graph sweep: the 51 B fit with NO new overlay; the "~100 B" of the inventory counted the Disk
        BASIC statement cells too). RDBLK_* / WRBLK_* (COPY_STAMP / DPSAVE_SP aliases kept), FAT_PARITY / BYTEIDX / B0 /
        B1 / NAMEPTR / DIRSEC / DIRREM, P1_DEST, BOOT_SV_*, BDOS_DTA; $F2C4-$F2EB lies below INIT's SP ($F2EC), none of
        them live in INIT. FREAD_LEFT / OFF (persistent: ASCII LOAD / MERGE) were aliases of RDBLK_REQ / BUFPOS: now
        plain addresses at their old homes ($ED79 / $ED81), retiring an overlay whose "never collides with BASIC" was
        false since INPUT# uses k47b2_seek. New asserts: FAT_B1 = FAT_B0 + 1, WRBLK_RECSEC = WRBLK_REC + 3. Free after:
        $F2E6-$F2EB, $F2FD, $F300-$F303, $F309-$F30C, $F31D-$F322 (23 B) -- the statement cells' share, with overlays.
        Subject suites green: 12 unit tests (test_bdosbasic, test_p1rdblk, test_rdblk_randrecord, test_wrblk_*,
        test_seqin, test_rand_*, test_getdpb, test_sides) + bdos, dossession, diskbasic, p1dta, p1multi, wcache,
        bdos-cfhost, bootkeys.
      📏 **2.4b-2's FOUR PREDICTED BUGS, RUN (2026-11-30, [seqbugs_probe.py](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/seqbugs_probe.py), [AE_seqbugs.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_seqbugs.out); our stub calls $F37D from Disk BASIC; the design: [evidence/copyslow_fcbstate_plan.md](../../evidence/copyslow_fcbstate_plan.md), from reading the source):**
        R1 SEQREAD, FSIZE, SEQREAD: CF 66 ('B', record 1); zerobas 80 -- the stale-buffer fast path. 🔮 HIT.
        R2 4 x (SEQREAD A / SEQWRITE B): CF CR 4, size 512, ABCD; zerobas CR 5 (512, ABCD) -- the shared SEQREC. 🔮 HIT.
        R3 two FMAKE writers alternating: CF X = ac, Y = bd; zerobas X = ab, Y "Input past end" after 'a'. 🔮 HIT.
        R4 SEQWRITE, PRINT# to another file, SEQWRITE: CF W = "pQ" (its 2nd record is BASIC's 'Q': BASIC's OPEN moved
          the shared DTA cell $F23D -- the reference's behaviour); zerobas W = "p" + an unprintable 2nd record. Diverges;
          the clobber and the DTA effect are not separated yet.
        These are the red rows steps S2 (SEQREAD per call) and S3 (SEQWRITE per call) must turn green.
      🔨 **2.4b-2 S1 (2026-11-30): DBUF_TAG at $F23F** (the CF's data-buffer tag cell), cleared to $FFxx by every dskio
        transfer (dbt_clr, in front of $4EDE -- dskio's region had 4 B, so a 3 B call); no reader yet. NOT cleared in
        bb_mark (its region had 2 B): reasoned at dbt_clr. Subject suites green (bdos, dossession, diskbasic, p1dta,
        p1multi, fdcmasked, seqmix, five unit tests); seqbugs_probe's four rows unchanged on zerobas, as predicted.
      🔨 **2.4b-2 S2 (2026-11-30): SEQREAD per call, from the FCB** -- srd_pos: R = EX * 128 + CR (fcb_rec), O = R x 128,
        O >= size is end of file with nothing changed, then k47b2_at (k47b2_seek reordered at no cost; its BUFPOS prime is
        RDBLK's / INPUT#'s alone), RECIDX := R & 3, srd_load fetches the sector unless DBUF_TAG names it and sets the tag
        after a good read. Gone: srd_same, wrseq_writeback, srd_size0, the SEQREAD refill, bsr_borrow's RECIDX ++, OPEN's
        read-iterator seeding (+ its SEQREC := 0). ~51 B of disk ROM freed. Implemented by an agent in a worktree from
        the plan (it could not run the emulator: the machine config names this tree's build), reviewed and applied here.
        [AE_seqbugs_s2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_seqbugs_s2.out): R1 now 66 and R2 CR 4 -- the CF-3300's. 🔮 HIT (R3 / R4
        unchanged, S3's). Subject suites green: bdos, seqmix, dossession, diskbasic, wcache, bdosunop, inpquote; test_seqin,
        test_bdosbasic, test_p1rdblk, test_rdblk_randrecord, test_wrblk_body_e2e, test_wrseq_position. Side effects the
        agent named: an OPEN no longer resets an FMAKE'd writer's record count; B on SEQREAD's EOF paths may differ.
      🔨 **2.4b-2 S3 (2026-11-30): SEQWRITE per call, from the FCB** -- bdos_seqwrite_body: wrblk_fcbstate + swr_pos (WRFIRST /
        WRBYTES / WRBLK_CURSEC := n = size >> 9, wrblk_seek to it), WRCLUS / WRSECIDX / WRBUFLEN (= size & $180: an odd size
        WRBLK left cannot run a record past the buffer) derived; the write-back CR / EX := this FCB's R + 1, +28 / +30..31 by
        wfk_cache. BDOS_SEQREC has no user (seq_k_adv's counter, seq_k30, seq_dirty / sd_read, CREATE's store gone); wr_reset
        stays in CREATE until S4 (bcw_own needs WRFIRST = 0). ~41 B freed. An agent in a worktree, reviewed and applied here.
        seqbugs_probe ([AE_seqbugs_s3.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_seqbugs_s3.out)): R3 X = ac, Y = bd -- the CF-3300's. 🔮 HIT. R4 W =
        "pq" (the agent predicted "pp": MISS -- 'q' is what the program put at its own DTA); the CF writes "pQ" because its
        BASIC moves the shared DTA cell $F23D -- a D-F37DDTA case, noted there; the clobber half of R4 is gone. Subject suites
        green: bdos, seqmix, wcache, diskfull, bdosunop, dossession, diskbasic; test_wrseq_position (rewritten: per-FCB CR /
        EX, +30/31), test_seqin, test_bdosbasic, test_wrblk_body_e2e / cursor / extend, test_rdblk_randrecord.
      🔨 **2.4b-2 S4 (2026-11-30): NO WRITE MODE; SEQWRITE AT THE FCB'S RECORD.** Measured first, both machines
        ([AE_s4wrmode.out](../../evidence/AE_s4wrmode.out), evidence/s4wrmode_probe.py@75c35e018): the CF-3300 takes SEQWRITE on an
        FCB that FOPEN opened -- W1 FOPEN A.DAT (4 records) + 2 SEQWRITEs + FCLOSE = "abCD", 512 B; W2 FMAKE E / FCLOSE /
        FOPEN E / 2 writes = "ef", 256 B; W4 a reader FOPEN'd and FCLOSE'd between a writer's records changes nothing.
        Ours: $FF for each (BDOS_WRMODE: 1 after FMAKE, 0 after ANY FOPEN -- 🔮 MISS on W4: I predicted only its second
        write would fail; the reader's FOPEN already cleared the cell). And the CF writes AT THE RECORD (EX * 128 + CR),
        not at the size: W1 kept 512 B. So S4 is wider than the plan's "delete WRMODE": BDOS_WRMODE ($ED53), bcw_own /
        bdos_close_wm (D-SEQMIX2), wrbytes_add_recsize, CREATE's wr_reset + store, OPEN's and create_err's stores are
        gone; FCLOSE is close_read for every FCB. swr_pos positions at n = R' >> 2 with R' = swr_r = min(R, size >> 7) --
        a record PAST the end still goes at the end (the gap fill is D-FCBEXTENT's, noted there); swr_have (in front of
        $75A5) is the file's bytes in sector n, the sector is read when it is not 0, and the record lands at
        (R' AND 3) * 128; swr_grow (in front of $553C) moves the pad start and the size to (R' + 1) * 128 only when the
        record ends past the file's bytes in its sector -- the same test as the size's. Room: the body's region ($7F7C)
        had 4 B, so the three helpers went to $75A5 / $553C / $5FE5. Zerobas after: all nine lines the CF-3300's 🔮 HIT;
        the rows are seqwmode-acceptance now (probes/disk/seqwmode_acceptance.py, pinned to the CF's lines; the
        pre-S4 ROM's lines are the knife).
      🔨 **2.4b-2 S5 (2026-11-30): THE PER-CALL FILE CELLS INTO THE CF'S KERNEL WORKING CELLS** -- equates only:
        FAT_FIRSTCLUS + FAT_FILESIZE $ECB9-$ECBE -> $F31D-$F322 (contiguous, as the copy's assert needs), BDOS_BYTESLEFT
        $ED4F -> $F309-$F30C, BDOS_RECIDX $ECCC -> $F2FD; the dead BDOS_SEQREC ($EDB3) equate deleted. Main BASIC declares
        none of them (checked). Left free among the kernel cells: $F2E6-$F2EB and $F300-$F303. ram-map-check green (after
        BDOS_RECIDX's comment stopped reading "128-byte" as its width); the RAM atlas re-measured: the four cells now show
        at their new homes in the DOS / BASIC runs, and $ED53 (S4's WRMODE) is no longer written. Subject suites green:
        13 unit tests, seqbugs (R1..R4 unchanged), seqwmode, bdos, seqmix, bdosunop, wrblkalt, wcache, diskfull,
        dossession, diskbasic, copy, catcopy, bdosf37d, bdos-cfhost, p1dta, p1multi, inpquote, ramatlas.
      📏 **2.4b-5 S6a (2026-11-30): SAVE ,A, ASCII LOAD, MERGE, BSAVE, BLOAD -- MEASURED ON BOTH, ADDRESSES ONLY**
        ([bfiles_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/bfiles_probe.py) MFKIND2 / MFKIND3, [AE_bfiles_kind2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bfiles_kind2.out), [AE_bfiles_kind3.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bfiles_kind3.out); the plan:
        [copyslow_fcb0_plan.md](../../evidence/copyslow_fcb0_plan.md), which found that only tokenised SAVE / LOAD had been measured).
        CF-3300: EVERY one of the five writes FCB #0 ($DE90-$DEB4), as tokenised SAVE / LOAD -- 🔮 HIT. And with a
        ~600 B program, SAVE ,A and ASCII LOAD fill BLOCK #0's whole record buffer: $DB5C-$DB60 / $DB62-$DB63 (the
        header: mode, device +4, position +6) and $DB65-$DC64 = exactly 256 B (+9 .. +264); tokenised SAVE writes the
        header only. So the CF runs these statements as CHANNEL #0 -- block #0 + FCB #0, the shape of an OPENed file
        (the plan's Q1: answered yes). zerobas: none of them writes $DE90-$DEB4 or block #0 (🔮 HIT); its state is the
        FWR_* / FREAD_* / FAT_CURCLUS cells and the shared sector buffer. The kernel cells per kind match what
        MFKIND measured (SAVE-like: $F302-$F303 / $F30B-$F30C; LOAD-like: $F309-$F30C).
      🏗️ **RULED (Joost 2026-12-01), 2.4b-5:** (1) *"Channel #0, measure FDC"* -- SAVE ,A, ASCII LOAD and MERGE run through
        zerobas's channel engine (dout / din) on block #0 + FCB #0, as on the CF-3300; FIRST count the CF-3300's FDC
        commands for SAVE ,A and ASCII LOAD against ours (the plan's ~3 per 512 B vs 1 today is a speed risk). (2) *"Yes,
        match footprint"* -- tokenised SAVE / LOAD, BSAVE, BLOAD fill FCB #0 too (the plan's S6f), no behaviour change.
        The plan's Q3 (field layout) is moot under (1): the channel engine's FCB is the CF's shape. Q4 (homes of the
        per-call cells) is derived, not asked: an overlay sweep.
      📏 **2.4b-5 S6a, THE FDC COUNT JOOST ASKED FOR (2026-12-01, [fdcchan_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/fdcchan_probe.py), [AE_fdcchan.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fdcchan.out); a ~10 KB ASCII
        program, the WD2793 command register's values per phase -- R = read sector, W = write sector, O = seek / other --
        and the emulated span from the phase's first to its last command):**
          phase                      CF-3300 R / W / O   span     zerobas R / W / O   span
          ASCII LOAD                 25 / 0 / 25         18.7 s   35 / 0 / 21         12.1 s
          SAVE ,A                    33 / 28 / 31        26.5 s    4 / 26 / 4          4.7 s
          MERGE                      25 / 0 / 25         79.3 s   35 / 0 / 21         36.6 s
          PRINT # x 200 (channel)    33 / 28 / 31        26.2 s   34 / 64 / 21        24.3 s
          LINE INPUT # x 200         25 / 0 / 25         16.2 s   54 / 0 / 19         23.1 s
        The CF's SAVE ,A is EXACTLY its PRINT# channel (33 / 28 / 31) and its ASCII LOAD / MERGE EXACTLY its LINE INPUT#
        (25 / 25): a second, independent proof that it runs them as channel #0. Our channel engine (dout / din) costs
        1.6x the CF's commands writing (98 vs 61) and 2.2x reading (54 vs 25); in time it is on par writing (24.3 vs
        26.2 s) and 1.4x reading (23.1 vs 16.2 s). So routing SAVE ,A / ASCII LOAD / MERGE through it (the ruling)
        makes SAVE ,A ~5x slower than today and about the CF's speed, and ASCII LOAD slower than today and ~1.4x the CF:
        the read side of din is the speed debt to fix with it (54 reads for 20 sectors: ~2.7 per sector, the CF ~1.25).
        🔮 scored: LOAD ~25 both -- CF HIT, ours 35 MISS; SAVE ,A ~25 both -- ours HIT (30), CF MISS (61: it reads as
        much as it writes); channel write CF ~40 MISS (61), ours ~60 MISS (98).
      🔨 **2.4b-5 S6b (+ S6f, 2026-12-01): FCB #0 FILLED BY EVERY LOAD / SAVE-FAMILY STATEMENT** (Joost "Yes, match
        footprint"). dop_fill (the FCB half of dout_open: drive, name, +12.. zero, RS = 1) moved out of dout_open's full
        $5C11 region into the hole in front of $4E4B; f0_fill (beside dout_slot0, the $4C29 fill: every register kept
        but AF) fills FCB #0 with it plus +25, the entry's root index (dout_dirpos -- fat_find and fat_dir_create both
        leave FWR_DIRSEC / DIROFF). Called after the find / create in hk_dpload (LOAD), hk_aopen (ASCII LOAD / MERGE),
        hk_dpbload (BLOAD), hk_asav (SAVE ,A) and disk_write_begin (SAVE, BSAVE). No reader yet: size and clusters come
        with the channel #0 reader / writer. [AE_s6b_kind2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s6b_kind2.out): zerobas now writes
        exactly $DE90-$DEB4 in all six statements, as the CF-3300 (🔮 HIT). Subject suites green: diskascii, asavechan,
        asavedev, diskfull, savedate, diskbasic, programs, dossession (the MSX-DOS round trip over $DE90), bootkeys
        (CTRL: slot 0 at $E4A6), fcb0, loadtail, savetail, bloadofs, bsavevar, loaddi, copy, catcopy, wcache, seqwmode,
        bdos, ramatlas, ram-map-check, diskdep; test_hk_dpbload / dpbsave, test_loadrun, test_save_fathold,
        test_hk_auto_name, test_seqin, test_bdosbasic.
        ➡️ NEXT (the plan's S6c / S6d, re-cut for the ruling): ASCII LOAD / MERGE as channel #0's READER (din on block
        #0 + FCB #0) and SAVE ,A as its WRITER (dout); din's read side first or with it (54 reads for 20 sectors vs the
        CF's 25); D-LOADCLOSE's close-all sits in the same place.
      🏗️ **RULED (Joost 2026-12-01): *"yup, focus on the non-basic bits"*** -- asked whether the BASIC-only rest of 2.4b-5
        (S6c-S6e: SAVE ,A / ASCII LOAD / MERGE as channel #0) should wait behind what a BASIC-less C-BIOS meets. PARKED
        after S6b; next: re-measure the COPY time (not run since the redesign began), then the buffers ($EB95 / $ED95 /
        $EF95), then step 3 (the FAT images + write-back -- the COPY-speed fix this item was filed for), step 4,
        D-COPYSLOWCLEAN. S6c-S6e (and D-LOADCLOSE with them) resume after.
      📏 **THE COPY TIME RE-MEASURED (2026-12-01, after 2.4b-5 S6b; [copytime_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/copytime_probe.py) -- MSX-DOS COPY of a
        32 KB / 128 KB file, the WD2793's command register counted by class on both machines; the CF-3300 also reaches
        its FDC through the page-2 mirror ($BFB8: the "1xx" keys), so its totals are the sum):**
          copy     CF-3300  time   read / write / seek     zerobas  time   read / write / seek     was (11-27)
          32 KB             21.8 s  150 / 72 / 16                    76.5 s  209 / 139 / 128      86.5 s
          128 KB            68.8 s  572 / 281 / 50                  369.3 s 1104 / 530 / 520     407.3 s
        ([AE_copytime32_cf.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_copytime32_cf.out), [AE_copytime128_cf.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_copytime128_cf.out), [AE_copytime32_s6b.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_copytime32_s6b.out), [AE_copytime128_s6b.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_copytime128_s6b.out).) ~10 % better since the redesign
        began; still 3.5x / 5.4x. zerobas issues ~1.9x the CF's reads and writes but 8-10x its SEEKS: the head travels
        between the FAT and the data per cluster -- what step 3's in-RAM FAT image with a write-back removes. 🔮 "little
        change, ~85 / ~400 s": roughly HIT (76.5 / 369.3).
      📐 **STEP 2 (THE BUFFERS) PLANNED (2026-12-01, a read-only agent: [copyslow_buffers_plan.md](../../evidence/copyslow_buffers_plan.md)):** 57 declared addresses + the
        2 buffers in $E595-$F194 (23 reached by a BASIC-less C-BIOS under MSX-DOS, 29 Disk-BASIC-only, 4 boot-only, 1
        CF-host-only: DRV_TRAMP). Moving the buffers is EQUATES-ONLY (no main / sub code assembles a buffer access):
        WBUF -> $EB95, SECTOR_BUF -> $ED95 (DSKBUF_PTR then holds the CF's own $EB95). Steps B1-B6 + B4b (2.5, DRVTBL /
        DRV_TRAMP). New hazard found: zerobas's boot / H.RUNC stack is measured at $F048-$F09F.
      🏗️ **RULED (Joost 2026-12-01), step 2:** (Q1-Q3) *"No buffer; BASIC cells there"* -- no 512 B buffer at $EF95;
        the 87 B of Disk-BASIC / boot cells move to $EF95-$EFEB; DRVTBL +5 publishes no buffer. (Q4) *"S6c-e first"* --
        the BASIC channel #0 reader / writer (2.4b-5 S6c-S6e) BEFORE the FWR_* block's move, which then needs no
        overlay proof: an exception to "non-BASIC first", for this block. (Q5) *"Yes, until step 3"* -- FAT_CURCLUS /
        CLUSSEC at $F300-$F302; step 3 revisits $F302 (the CF's allocation-hint candidate).
        ORDER NOW: B1 (BDOS_SRCHIDX -> $F2FE, FAT_CURCLUS / CLUSSEC -> $F300-$F302; FREAD_* left for S6c-e) -> S6c-S6e
        -> B3 (the FWR block's per-call home) -> B4 / B4b / B5 / B6 -> step 3.
      🔨 **STEP 2 B1 (2026-12-01): BDOS_SRCHIDX $ED6B -> $F2FE-$F2FF (the CF's working-entry root index), FAT_CURCLUS /
        CLUSSEC $ECB6-$ECB8 -> $F300-$F302** -- equates only, out of the CF's directory-buffer span. FREAD_* left for
        S6c-e (which retires them). ram-map-check, diskrom-abi-check, walls green; the RAM atlas re-measured. Subject
        suites green: nobasic, bdos, bdos-cfhost, bdosf37d, dossession (SFIRST / SNEXT), copy, catcopy, wcache, p1dta,
        p1multi, fdcmasked, bootkeys, diskguard, diskbasic, programs, seqwmode, fcb0, diskascii, ramatlas acceptance;
        test_fat_read_file_sector, test_wrblk_extend / body_e2e, test_rdblk_randrecord, test_wrseq_position, test_seqin,
        test_bdosbasic, test_getdpb; seqbugs R1..R4 unchanged.
      🔨 **2.4b-5 S6c (2026-12-01): ASCII LOAD / MERGE READ THROUGH CHANNEL #0** (Joost "Channel #0, measure FDC", then
        "S6c-e first"). hk_aopen: after the find, IX := FCB #0 (dout_slot0) and din_open -- OPEN FOR INPUT's own open,
        factored out of hk_finp (+26, the size, one byte read ahead into block #0's header); hk_agetb: a0_getb (in
        front of $75A5) -- din_peek / din_take on FCB #0, B kept, CF = the end. IX is set from dout_slot0, never from
        FCH_ACTIVE (a stale channel number would have read channel 1's row). fat_io_getbyte stays for LOAD / BLOAD;
        FREAD_* / FAT_CURCLUS lose ASCII LOAD's cross-call use. Room: f0_fill moved in front of $8000, fmt_err in front
        of $4FB8. [AE_s6c_kind3.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s6c_kind3.out): zerobas's ASCII LOAD now fills block #0's record $DB65-$DC64 -- the CF-3300's 256 B
        exactly (🔮 HIT). [AE_s6c_fdcchan.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s6c_fdcchan.out): ASCII LOAD 57 reads / 23.9 s (was 35 / 12.1 s; CF 25 / 18.7 s), MERGE
        55 reads / 48.0 s (was 36.6 s; CF 79.3 s) -- 🔮 "~54 reads, slower": HIT. So ASCII LOAD is now 1.3x the CF:
        din's read side (57 reads for 20 sectors vs 25) is the speed debt, the channel engine's own -- filed as the
        next speed step, not fixed here. Subject suites green: diskascii, programs, diskbasic, loaddi, fcb0, asavechan,
        seqmix, bdos, seqwmode, dossession, nobasic, copy, diskfull, asavedev, savedate, inpquote; test_seqin,
        test_loadrun, test_hk_dpbload / dpbsave, test_bdosbasic, test_wrseq_position, test_save_fathold.
      🔨 **2.4b-5 S6d (2026-12-01): SAVE ,A WRITES THROUGH CHANNEL #0** -- hk_asav links block #0 to FCB #0 (dop_link,
        factored out of dout_open; a0_ix = IX := FCB #0); hco_byte stores through dout_put (dout_write writes 256 B
        records at FCB #0's random record); hk_chclose_e: the partial record, then the held FAT (frl_flush, D-ASAVEEND's
        order), then the entry (hcc_entry, factored out of hk_chclose). Disk full: dwr_fail stamps channel #0's entry
        with what was written before raising 66 (D-ASAVEFULLSTAMP, the CF's face; diskfull `astamp` green). Gone:
        hco_byte's own FWR_BYTES - BUFLEN stamp; SAVE ,A's use of fat_io_putbyte / sdw_end (tokenised SAVE keeps them).
        [AE_s6d_kind3.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s6d_kind3.out): SAVE ,A fills block #0's record $DB65-$DC64 (🔮 HIT). [AE_s6d_fdcchan.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s6d_fdcchan.out): SAVE ,A of
        ~10 KB 24 R / 45 W / 13.9 s (was 4 / 26 / 4.7 s; CF-3300 33 / 28 / 26.5 s) -- 🔮 "~34 / 64, ~24 s": MISS low
        (the held FAT saves the PRINT# path's FAT writes); still ~2x faster than the CF. Subject suites green:
        diskascii, asavechan, asavedev, diskfull, savedate, diskbasic, programs, catcopy, copy, wcache, fcb0, seqmix,
        bdos, dossession, nobasic; test_save_fathold, test_hk_dpbsave, test_loadrun, test_seqin. Walls, dead code OK.
        ➡️ S6e: the now per-call cells' homes (FWR block, FREAD_*, FAT_CURCLUS) -- equates, with step 2's B3.
      🔨 **2.4b-5 S6e (2026-12-01): THE NOW PER-CALL CELLS LEAVE THE CF's BUFFER SPAN** -- equates only, from a read-only
        overlay sweep ([copyslow_s6e_overlay.md](../../evidence/copyslow_s6e_overlay.md)): every entry seeds the writer block before reading it (SAVE ,A
        reloads its cursor from FCB #0 at each crossing since S6d), so BDOS_WR* / FWR_* (11 B, contiguous) +
        BDOS_DIRSEC / DIROFF OVERLAY the per-call RDBLK block $F2CD-$F2DB, reordered for it (RECSIZE, CNT, RRSTART,
        BUFPOS, REQ, DONE, DST); DIRSEC / DIROFF lie over DONE / DST only -- OPEN FOR INPUT keeps the entry across
        din_fill, which writes RECSIZE / CNT / BUFPOS (the sweep's one new constraint). FREAD_LEFT / OFF (per call since
        S6c) -> $F2E6-$F2EB, the free kernel cells. Three new disk.asm asserts hold the layout. Only $F303 stays free
        among the kernel cells. ram-map-check / diskrom-abi-check / walls green, atlas re-measured. Subject suites green:
        18 unit tests; nobasic, bdos, bdos-cfhost, bdosf37d, dossession, copy, catcopy, wcache, p1dta, p1multi,
        fdcmasked, bootkeys, diskguard, diskbasic, programs, seqwmode, fcb0, diskascii, asavechan, asavedev, diskfull,
        savedate, loaddi, seqmix, bdosunop, wrblkalt, ramatlas; seqbugs unchanged.
        ✅ 2.4b-5 DONE (S6a-S6e). ➡️ NEXT (step 2): B4 WBUF -> $EB95, B4b DRVTBL / DRV_TRAMP, B5 the 87 B of BASIC /
        boot cells -> $EF95-$EFEB, B6 SECTOR_BUF -> $ED95 (copyslow_buffers_plan.md); then step 3.
      🔨 **STEP 2 B4 (2026-12-01): WBUF / FWBUF $EAAD -> $EB95, the CF-3300's directory / FAT sector buffer** -- equates
        only (WRBLK_MULACC = WBUF + 500 moves with it; DSKBUF_PTR, set from FWBUF at INIT, now reads the CF's own $EB95).
        disk.asm: the adjacency assert becomes "WBUF = $EB95" + "the buffers do not overlap" until B6. Main ROM and sub ROM
        BYTE-IDENTICAL (🔮 HIT: no main / sub code assembles a buffer address); basic-resident-abi.inc regenerated.
        ram-map-check, diskrom-abi-check, walls green; atlas re-measured. Subject suites green: dskio (DSKI$ / DSKO$
        through $F351), nobasic, bdos, bdos-cfhost, bdosf37d, dossession, copy, catcopy, wcache, p1dta, p1multi,
        fdcmasked, bootkeys, diskguard, diskbasic, programs, seqwmode, fcb0, diskascii, asavechan, diskfull, seqmix,
        wrblkalt, ramatlas; 15 unit tests (test_fat_write_fat_entry, test_rand_*, test_save_fathold, test_loadrun, ...).
      🔨 **STEP 2.5 = B4b (2026-12-01): DRVTBL AS THE CF-3300's ON EVERY HOST; DRV_TRAMP GONE.** The +1..+12 / +15 fill moved
        above set_ramad's $FF gate (it ran only on the CF-3300-BIOS host): +1 DOS_RESV_TOP - N, +3 the work area, +5 0
        (Joost: no buffer at $EF95), +7 SECTOR_BUF, +9 WBUF (= DSKBUF_PTR), +11 0, +15 $AA. The four CALLF trampolines
        (DRV_TRAMP $ED9F-$EDB2), drv_targets and build_drvtbl are deleted -- on the CF those words are buffer addresses,
        nothing calls through them (AE_drvtbl.out). [AE_b4b_drvtbl.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_b4b_drvtbl.out), zerobas on C-BIOS: 87 / DF93 / DD0E / 0000 / E8AD /
        EB95 / 0000 / F195 / AA -- every field defined (+1..+8, +11..+12, +15 were power-on $C9); 🔮 HIT, every field.
        Tools: probes/disk/omsx_session.py OWN_RAM_RANGES re-read from build/disk.sym (P1_BLIT / WA_SEG were stale, the
        $F331 door missing, RES_PRINT 13 B); tools/ram_map.py's A4 self-test arm uses P1_DEST. Subject suites green:
        nobasic, bdos-cfhost, bdos, dossession, bootkeys, diskguard, dskio, diskbasic, programs, copy, p1dta, p1multi,
        fdcmasked, diskfull, ramatlas (re-measured); test_getdpb, test_bdosbasic, test_p1rdblk; ram-map-check (self-test
        incl.), diskrom-abi-check, walls, dead code.
      🔨 **STEP 2 B5 (2026-12-01): THE 87 B OF DISK-BASIC / BOOT CELLS -> $EF95-$EFEB** (Joost "No buffer; BASIC cells
        there") -- main's equates (basic/sysvars.inc), each group's layout kept: SCAN_* $EF95-$EF9A, DISK_FCB (+ name)
        $EF9B-$EFA6, FCH_RECLENS $EFA7, GP_SRC / LEFT / RECNO $EFC7-$EFCE (the 2 B gap before RECNO dropped), FLD_CUROFF
        $EFCF, LRSET_* $EFD1-$EFD4, COPY_SRC / CLUS / LEFT $EFD5-$EFE5, DSV_PTR / END $EFE6-$EFE9, FMT_RESULT $EFEA,
        FILES_ENTIDX $EFEB. $ED95-$EF94 (SECTOR_BUF's target) now holds no declared cell. Main / sub / disk operands
        change (the ABI regenerated); the diskless floor holds (38 DISK-ONLY names in [TXTMAX, TXTMAX_NODISK)). Subject
        suites green: nodisk, floorcensus, wszero, nobasic, bdos, bdos-cfhost, bdosf37d, dossession, copy, catcopy,
        wcache, p1dta, p1multi, fdcmasked, bootkeys, diskguard, diskbasic, programs, seqwmode, fcb0, diskascii, asavechan,
        diskfull, dskio, savedate, loaddi, ramatlas (re-measured); test_open_len, test_field, test_loadbase, test_wildcard,
        test_bootdate and 11 more; ram-map-check, diskrom-abi-check, walls.
      🔨 **STEP 2 B6 (2026-12-01): SECTOR_BUF / FSECTOR_BUF $E8AD -> $ED95, the CF-3300's file-data buffer** -- equates
        only (BD_LINE / BD_DAY / BD_MON move with it). disk.asm: WBUF + 512 = SECTOR_BUF (the CF's order), SECTOR_BUF + 512
        <= P1_BLIT. Main and sub ROMs BYTE-IDENTICAL (🔮 HIT). DRVTBL +7 now reads $ED95 -- with +9 $EB95 both published
        buffer words are the CF's (87 DF93 DD0E 0000 ED95 EB95 0000 F195 AA); the atlas's
        zerobas D:DR rows under MSX-DOS moved to $ED95+, where the CF's are (🔮 HIT). Subject suites green: 20 unit tests
        (test_bootdate, test_getdpb, test_p1rdblk, test_fat_*, ...) and nobasic, bdos, bdos-cfhost, bdosf37d, dossession,
        copy, catcopy, wcache, p1dta, p1multi, fdcmasked, bootkeys, diskguard, diskbasic, programs, seqwmode, fcb0,
        diskascii, asavechan, diskfull, dskio, savedate, loaddi, nodisk, seqmix, wrblkalt, ramatlas; seqbugs unchanged.
        ✅ STEP 2 DONE: both buffers at the CF's places; A's FAT image span $E595-$EB94 holds only the 7 parked
        FAT-cache cells (step 3 deletes them). ➡️ NEXT: step 3, the FAT image(s) + the CF's write-back.
      📐 **STEP 3 PLANNED (2026-12-01, a read-only agent: [copyslow_fatimage_plan.md](../../evidence/copyslow_fatimage_plan.md)).** Why COPY seeks: the engine holds
        ONE FAT sector (WBUF, FAT_FATSEC); per destination cluster a WRBLK copy reads a FAT sector for the free scan,
        patches it, and writes BOTH copies at once (frl_flush); the source side reads one FAT sector per cluster; every
        mounting BDOS call reads sector 1 -- each a trip to track 0 (128 seeks / 32 KB vs the CF's 16). The CF (recorded):
        one 1536 B image per drive (A $E595, B $DF94, DPB +19), loaded at a mount (media check, then all FAT sectors),
        kept while DSKCHG says unchanged, written back only when dirty (dir sector written + read back, then each FAT
        copy written whole + read back), never onto a swapped disk. Design: the image at DPB +19, all FAT access in RAM,
        a state byte at $E594 (the CF's own cell), img_flush at FCLOSE / FDEL / CLOSE / KILL / SAVE's end / DSKRST /
        before a swap; ~808 B of engine replaced by ~288 B (predicted, unbuilt). Steps S0 (measure M1-M3) .. S5;
        prediction 32 KB COPY ~35-45 s after S3 (CF 21.8), 128 KB ~150-180 s -- WRBLK's read-before-write and the
        single-sector source reads remain (a later step). FOUND: D-CTRLSLOT6 (filed), and hdl_direct's TXTMAX+1 bound
        (unconfirmed). Open for Joost: Q1-Q9 in the plan (read-back compare, eager / lazy load, RND_HSEC's home, the
        allocation hint, TXTMAX -> $E595, a FAT over 3 sectors, a dirty image past 2 s -- after M2 --, drive B now).
      🏗️ **RULED (Joost 2026-12-01), step 3:** (Q2) *"Eager, as the CF"* -- the whole image at every non-skipped mount;
        (Q1) *"Read only, as the CF"* -- each written FAT copy read back and discarded; (Q5) *"Move to $E595"* -- the disk
        build's TXTMAX ceiling to $E595, below A's image; (Q3) *"Re-home it for now"* -- RND_HSEC keeps PUT's held-sector
        mechanism in a free cell outside the image (the CF's $F23F tag later). Still open: Q4 (the allocation hint), Q6 (a
        FAT over 3 sectors), Q7 (a dirty image at a > 2 s mount -- after M2), Q8 (drive B now or after D-DOSDRVBX).
        ➡️ NEXT: S0 -- measure M1 (when the CF's write-backs happen in a 128 KB COPY), M2 (a dirty image after > 2 s),
        M3 (where the CF puts A's image with CTRL held).
      📏 **STEP 3 S0, M1 + M3 MEASURED (2026-12-01):**
        M1 ([copytime_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/copytime_probe.py) FDCSEQ=1, [AE_m1_fatwb.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_m1_fatwb.out); the CF-3300's 128 KB COPY, every FDC command in order, by
        area): the FAT is read ONCE (sectors 2-4 at the start, 2-3 again after the first directory reads); then per WRBLK
        chunk (data written 96 / 96 / 62 sectors) ONE write-back at the chunk's end: the directory sector written and read
        back, FAT copy 1 (2-4) written and read back, FAT copy 2 (5-7) written and read back -- three write-backs, at the
        end of each WRBLK call, not only at FCLOSE. 🔮 "at the end of each WRBLK chunk, 3-4": HIT. ALSO SEEN: every data
        write run is followed by an equal data READ run (W 96 then R 96) -- the CF reads back what it wrote (a verify),
        which doubles its data reads; zerobas does not (a speed-faithful choice to decide later, not filed yet).
        M3 ([bfiles_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/bfiles_probe.py) MFCTRL2, [AE_m3_ctrl.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_m3_ctrl.out); CTRL held at boot, MAXFILES=6, six files open, FILES):
        the CF-3300's six FCB slots sit at $E4CB-$E5A8 (slot 6 ending $E5A8) and drive A's FAT image lands at $E5A9 during
        FILES -- right above slot 6 (its boot HIMEM reads $E5A9 too); its DPB +19 at $F1A8 is not the pointer there (reads
        0 / $FFFF: the DPB itself moves, D-DPBMOVE). 🔮 "above $E5A8": HIT. zerobas's slots are the CF's ($E4CB-$E5A8) --
        and the run CONFIRMS D-CTRLSLOT6: OPEN #6 writes over $E595-$E5A0, the parked FAT cells, and FILES then writes
        $E59B-$E59D (FAT_ALLOCHINT / FAT_DEFER) over the slot's bytes. Step 3's CTRL layout: A's image at $E5A9.
        M2 ([m2dirty_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/m2dirty_probe.py), [AE_m2_dirty.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_m2_dirty.out); Disk BASIC: OPEN + PRINT# ~8 KB, no CLOSE, 10 s idle, DSKF(0),
        CLOSE; every FDC command in order): the CF-3300 writes DATA only during PRINT# (each record read back), never
        the FAT; DSKF 10 s later reads ONE sector -- FAT sector 2, the media check -- and KEEPS the dirty image (no
        reload, no write-back); CLOSE writes the last record, then the directory sector (+ read back), FAT copy 1 (+ read
        back), FAT copy 2 (+ read back). Its first mount after idling read [2, 2, 3, 4]: the media check, then the whole
        image. 🔮 "DSKF reads sector 1 + FAT 2-4, no write; CLOSE writes dir + both copies": CLOSE HIT, DSKF MISS (one
        read, image kept). zerobas: writes both FAT copies (sectors 2 / 5) after EVERY cluster during PRINT# (8 times),
        and DSKF reads 6 FAT sectors. So Q7 is measured, not asked: at a mount past the 2 s rule a DIRTY image is kept
        (the media check only); a clean one is reloaded whole.
      🏗️ **RULED (Joost 2026-12-01), step 3 (second round):** (Q4) *"From the caller's last cluster"* -- no allocation
        hint cell: a new cluster is searched from the file's current last cluster (2 for a new file); FAT_ALLOCHINT goes.
        (Q6) *"Measure the CF first"* -- a disk whose FAT exceeds 3 sectors: build one and see what the CF-3300 does before
        deciding (M4). (Q8) *"After D-DOSDRVBX"* -- step 3 caches drive A only. (New, from M1 / M2) *"No, leave it out"*
        -- zerobas does NOT read back its DATA writes (the CF does, roughly doubling its data reads); only the FAT
        write-back gets the CF's read-back. Q7 measured (M2): a dirty image is kept at a > 2 s mount. ➡️ S0 left: M4.
        M4 ([bpbrule_probe.py](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/bpbrule_probe.py) B3F / B4F, [AE_m4_bigfat.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_m4_bigfat.out); 720 KB disks whose FAT starts with $F0 -- no MSX media
        ID -- under a VALID BPB, 3 / 4 sectors per FAT, an AUTOEXEC.BAS in cluster 2): the CF-3300 boots B3F and RUNS its
        AUTOEXEC.BAS (it assumes the standard 720 KB layout there), but FILES then says "Disk I/O error"; B4F's AUTOEXEC
        is not found at all (the date question): a FAT over 3 sectors is NEVER read on the CF. zerobas reads both fully
        (its BPB fallback, own choice since D-MEDIAID). 🔮 "the CF reads neither, zerobas both": B4F + zerobas HIT, B3F
        MISS (the CF's boot found the program). So Q6 is measured, not asked: step 3 REFUSES a FAT over 3 sectors (a disk
        error, as the CF's FILES); zerobas's BPB fallback being more permissive than the CF is a divergence to file.
      🔨 **STEP 3 S1 (2026-12-01): FAT READS FROM THE RAM IMAGE ($E595-$EB94); WRITES STILL GO THROUGH.** Implemented by an
        agent in a worktree from the plan, reviewed and run here. img_load (fat_mount's tail, after the geometry and
        dpb_mnt): one dskio_calslt of SECPERFAT sectors into the image; a FAT of 0 or > 3 sectors refused (the bad-geometry
        exit; FAT_SECPERCLUS zeroed on any refusal / read failure so mount-skipping paths cannot trust another disk's
        image). Every FAT read is an image access (fat_free_from / fcf_count scans; fat_next_cluster; fat_advance);
        fat_write_fat_entry patches the image and img_touch writes the patched image sector to every FAT copy, at the same
        moments as before (deferral / SAVE holds kept). Deleted: fat_locate, rd_fatsec, fat_read_fat_sector,
        fac_entry_from_wbuf, fat_b01, fnc_*, fac_cached_entry, fac_cacheinit / flushdirty, fat_write_fat_entry_hot,
        fat_wclus_x15, frnd_next, wroe_step, LOAD's FCACHE, the kernel's fat_have_free_cluster copy; cells FAT_FATSEC /
        WRTMP / WRTMP2 / FCACHE / BYTEIDX / B0 / B1. RND_HSEC / FAT_DEFER / FAT_ALLOCHINT and a new FAT_WSEC moved to
        $EFEC-$EFF1 (between B5's cells and P1_BLIT). Disk ROM free 57 -> 547 B. Main / sub ROMs byte-identical.
        Retired with it: main's FREE-RAM $EB80..$EB92 (inside the image now; ramfree-acceptance); check_ram_claims' floor
        2 -> 1. MEASURED: 32 KB COPY 76.5 -> 56.8 s (149 R / 139 W / 69 seeks; CF 21.8 s), 128 KB 369.3 -> 220.5 s (570 R /
        530 W / 280 seeks; CF 68.8 s), both copies byte-identical ([AE_s1_copy32.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s1_copy32.out), [AE_s1_copy128.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s1_copy128.out)). 🔮 32 KB
        "60-65 s": slightly better. Subject suites green: dskib, dskfmt, fmtdos, copy, catcopy, diskbasic, bdos,
        dossession, nobasic, bdos-cfhost, bdosf37d, bdosunop, wcache, diskfull, savedate, programs, asavechan, asavedev,
        diskascii, seqmix, seqwmode, p1dta, p1multi, fdcmasked, bootkeys, diskguard, dskio, loaddi, fcb0, wrblkalt,
        nodisk, ramfree, ramatlas; all 101 unit-test files; ram-map / ram-claim / ABI / walls / dead code.
        KNOWN, for S2-S5: a mount-skipping path (WRBLK / RDBLK with geometry present) trusts the image -- a DSKO$ / WRABS /
        FORMAT between mounts leaves it stale (swap prompts happen inside mounts or DSKI$/DSKO$ only, so a swap itself
        reloads); with CTRL held the image load now writes over FCB slot 6 at every mount (D-CTRLSLOT6, S4); TXTMAX $E7AD
        sits inside the image (S5).
      🔨 **STEP 3 S2 (2026-12-01): THE 2-SECOND MOUNT SKIP.** Implemented by an agent in a worktree (static checks and unit
        tests only; no emulator run yet). IMG_ST at $E594 (the CF's cell under A's image): bit 0 = drive A's image loaded
        and valid, set by img_load only with DSK_CURDRV 0. mnt_keep (fat_mount's first act, after the drive select that
        moved there from fat_geom_read): IMG_ST bit 0 AND JIFFY - DSK_STAMP < 100 (dsk_aged, factored out of dskchg_body)
        -> no read, the 7 geometry cells refilled from drive A's DPB (dpb_geo), FAT_DEFER / FAT_ALLOCHINT reset as before;
        else IMG_ST := 0 and the full mount. IMG_ST cleared (img_inval) at INIT, every swap prompt (drv_select's prompt --
        moved to dsl_prompt for room -- and dsel_bdos's DOS arm, before the prompt), FORMAT, WRABS, DSKO$, a write through
        the $4010 entry (dskio_ext; nothing in zerobas calls $4010), and inline on any failed transfer in bdos_dskio.
        wrblk_fcbstate / k47b2_at mount through mnt_if: "never mounted" OR (drive A AND IMG_ST invalid) -- not by zeroing
        FAT_SECPERCLUS, because Disk BASIC's output channel (hk_chout / hk_chclose -> dout_write) mounts only at OPEN and
        uses the cells unchecked (SPC 0 = clus_sec's djnz x256 = a wrong sector written). KNOWN: those channel paths still
        trust image and cells across an invalidation (as in S1); a skipped mount does not restore DSK_MEDIA (an outside
        DSKIO with another media ID within 2 s keeps its seating); DSK_STAMP's 16-bit difference recurs every ~22 min.
        tests/test_mnt_keep.py (new); test_mediaid / test_fat_oddgeo call msxtest's new_disk() between disks;
        test_seqin seeds IMG_ST. ➡️ the emulator battery (S1's suites + dossession swap rows, bootkeys, dskib,
        geteject, dskchg rows; tgtspc f.ctl) is not run.
      🔨 **STEP 3 S3 (2026-12-01): THE CF-3300'S FAT WRITE-BACK.** Implemented by an agent in a worktree (static
        checks and unit tests only; no emulator run). IMG_ST bit 7 = DIRTY: fat_write_fat_entry patches the image and,
        on drive A, sets it -- no disk write per entry (drive B keeps a write-through of the entry's one or two sectors to
        every copy, no read-back, until S4). img_flush (disk/kernel.asm): when dirty, each FAT copy written whole from
        the image (one command per sector) and read back -- read only, into SECTOR_BUF (FAT_MBUF may hold the
        directory sector close_read / hkc_fin patch again, a PUT-held sector, the DSKI$ buffer) -- then bit 7 cleared;
        a failure (write or read-back) keeps bit 7 with the code pending (bdos_dskio: DISKVE under MSX-DOS). Called at:
        fat_dir_update's end (after the entry: CLOSE / SAVE / BSAVE / SAVE ,A incl. its disk-full stamp / COPY / FCLOSE),
        fat_delete's end (KILL, COPY's old destination), fdel_one (BDOS FDEL, per file), rrnd_finish (every WRBLK / WRRND
        / WRZER call's end -- M1; the entry is not written there, D-WRBLKTRUNC's rule), DSKRST (both entries), and
        inside img_inval: every swap prompt, FORMAT, WRABS, DSKO$, a $4010 write -- written back while the disk is still
        in, then dropped whatever it answered. A mount past 2 s with a dirty image keeps it (M2): mnt_keep and a failed
        transfer clear bit 0 only, and img_load skips its read when bit 7 is set (the media sector and the geometry
        only). Deleted: img_touch, fat_write_buf_allfats, frl_defer / frl_flush / frl_xdone / frl_xfail, fdh_rehold,
        ffds_undefer, sdw_end (disk_write_end calls fat_io_close), the SAVE / SAVE ,A holds, cells FAT_DEFER / FAT_WSEC
        ($EFEE-$EFEF free; main's FAT_DEFER declaration retired, main and sub ROMs byte-identical). Disk ROM free (check_disk_walls)
        393 -> 417 B. Tests: tests/test_img_flush.py (new: the order entry -> copy 1 -> read back -> copy 2 -> read back,
        nothing when clean, a failed write / read-back keeps it dirty, the dirty mount, rrnd_finish, img_inval, drive
        B); test_fat_write_fat_entry, test_save_fathold, test_rand_extend, test_wrblk_extend, test_fat_alloc_hint,
        test_loadrun, test_mnt_keep moved to the new contract. 🔮 32 KB COPY ~72 W (64 + one write-back of 6 + FCLOSE's
        2 entry writes) / ~150 R / ~16-25 seeks, ~35-45 s; 128 KB ~275 W / ~580 R / ~20-35 seeks (3 write-backs, one per
        WRBLK call), ~130-170 s. KNOWN: a SAVE / CLOSE now costs 12 FAT commands (6 W + 6 R) where it cost 2 (~0.4 s more,
        the CF's own cost); SEQWRITE's FAT goes out at FCLOSE only; docs/ram-atlas.md still lists $EFEE / $EFEF
        (ramatlas re-measure). ➡️ the emulator battery (S1 / S2's + savedate, asavechan, diskfull, wcache, diskguard,
        dossession, ramatlas) is not run.
      📏 **STEP 3 S3 MEASURED IN THE MAIN TREE (2026-12-01):** 32 KB COPY 55.8 -> **32.8 s** (147 R / 73 W / 11 seeks;
        CF-3300 21.8 s, 150 R / 72 W / 16 seeks -- the writes now the CF's), 128 KB 219.3 -> **117.5 s** (564 R / 41 seeks;
        CF 68.8 s), both copies byte-identical ([AE_s3_copy_MSXBUNSE.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s3_copy_MSXBUNSE.out), [AE_s3_copy_MSXBUDIC.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s3_copy_MSXBUDIC.out)). 🔮 the implementer's
        32 KB "~72 W, 35-45 s": writes HIT, time better. Since the item was filed (86.5 / 407.3 s): 2.6x / 3.5x faster;
        now 1.5x / 1.7x the CF. 36 emulator suites green after two apparatus fixes: wcache's budgets (writes 28 -> 24,
        reads 14 -> 15: the +6 are the CF's FAT read-back) and nobasicreach's byte scan (a jp / call to one of the disk
        ROM's OWN labels is internal -- S3 put cinl_ctl at $72F6, main's field_item address). The rest of the gap: WRBLK
        reads every destination sector before writing it, and the source side reads one sector per command.
      🔨 **STEP 3 S4 (2026-12-01): THE CTRL LAYOUT** -- measured first ([AE_s4_ctrllayout.out](../../evidence/AE_s4_ctrllayout.out), bfiles_probe.py@75c35e018 MFCTRL3, byte by
        byte to $F194): with CTRL held the CF-3300 shifts its WHOLE work area ~20 B up (image $E5A9-$EBA8, directory buffer
        $EBA9-$EDA8, media buffer from ~$EFAA, the DPB beyond $F195). Joost 2026-12-01: *"Move slot 6 under CTRL"* -- the
        image and buffers stay fixed; disk file #6's FCB goes to SLOT6_CTRL $F0A0 on a CTRL boot. D-CTRLSLOT6 closed.
      🔨 **STEP 3 S5 (2026-12-01): TXTMAX $E7AD -> $E595** (Joost "Move to $E595"): the disk build's text ceiling is the FAT
        image's start, so a CLEAR raising HIMEM, or a LOAD bounded by TXTMAX + 1 (hdl_direct), can no longer write BASIC's
        data over the image the disk ROM trusts since S2. Main ROM operands change (a ceiling); the diskless floor holds
        (38 DISK-ONLY names in [TXTMAX, TXTMAX_NODISK)). tests/test_loadrun.py's guard (16 B above TXTMAX untouched) now
        accepts the FAT's own bytes there -- the mount fills them. Suites green: ceiling, floorcensus, ramfree, nodisk,
        clearpool, diskfre, wszero, loadtail, clearclose, diskbasic, programs, loaddi, fcb0, bootkeys, diskguard,
        ramatlas; 103 unit-test files.
        ⏸️ Q4 HELD, NOT BUILT (raised with Joost): "allocation from the caller's last cluster, no hint cell" and today's
        hint (= first free from cluster 2) give the SAME clusters on a fresh disk -- every suite that compares disk
        images with the CF-3300 uses one, so none can tell the two rules apart; if the CF allocates first-free, the
        switch would diverge on a fragmented disk. FAT_ALLOCHINT stays at $EFF0 until the CF's order is measured on a
        fragmented disk ([[two-rules-that-coincide-on-every-row-you-have]]).
      📏🔨 **Q4 MEASURED, THEN BUILT (2026-12-01).** [m5alloc_probe.py](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/m5alloc_probe.py) ([AE_m5_alloc.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_m5_alloc.out); A / B / C in clusters 9 / 10 / 11, KILL
        B, APPEND to C, the disk's FAT read on the host): the CF-3300 extends C 11 -> 12 -> 13 -- PAST ITS OWN LAST
        cluster, B's freed 10 left behind; zerobas (first free from 2) gave 11 -> 10 -> 12. 🔮 "the CF allocates first
        free": MISS -- Joost's Q4 ruling is the CF's rule, and holding it for this measurement found the divergence it
        would have fixed. Built: fat_alloc_cluster takes HL = the file's last cluster (0 / 1 = a new file) and scans
        from HL + 1, wrapping to 2; its five callers pass their last cluster (wroe_ext WRBLK_PREVCLUS, frl_ext /
        frl_alloc GP_CLUS, ffds_alloc FWR_CLUS, bsw_first 0); M30's FAT_ALLOCHINT and its per-operation resets are gone.
        zerobas now 11 -> 12 -> 13 ([AE_q4_alloc_zb.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_q4_alloc_zb.out)); new gate allocorder-acceptance pins it. tests: test_fat_alloc_from_last.py
        replaces test_fat_alloc_hint.py; test_wrblk_extend's extend case now expects 7 after 6 (its header always said
        so). Suites green: bdos, copy, catcopy, diskfull, wrblkalt, seqmix, seqwmode, diskbasic, programs, wcache,
        savedate, dossession, nobasic, bdos-cfhost, asavechan, dskfmt, allocorder; 103 unit-test files.
      🔨 **STEP 4 (2026-12-01): THE WHOLE-SECTOR WRBLK SKIPS ITS PRE-READ.** Implemented by an agent in a worktree (static
        checks and unit tests only; no emulator run). wrblk_read_or_extend_sector's last step is wroe_read
        (disk/runtime.asm, in front of the $7F7C pin, 23 B): when the pass starts on a sector boundary (WRBLK_REC AND
        511 = 0) with WRBLK_CNT >= 512, the sector is not read -- FAT_CLUSSEC + 1 only -- and wrblk_body fills SECTOR_BUF
        from the DTA (dta_chunk, P1_BLIT unchanged) and writes it. A pass starting mid-sector or ending before the
        sector's end reads as before, a freshly allocated sector included (its bytes past the record the disk's). The
        test is the target's, so a multi-step walk (an empty file's head walk, an extension's gap) skips the passed
        sectors' reads too -- nothing used them. DBUF_TAG: a skip leaves it alone, and the write that follows always
        goes through DSKIO, which clears it (dbt_clr) before transferring; WRBLK_CURVALID / CURSEC unchanged (a whole
        pass moves to the next sector; delta = 0 still means SECTOR_BUF holds it); RND_HSEC untouched (the read skipped
        was read_sector_nh into SECTOR_BUF, never FAT_MBUF). Disk full / write-protect paths unchanged (wroe_ext fails
        before wroe_read; a protected disk fails on the write as it did after the read). WRZER / WRRND (one 128 B
        record by wrblk_body) never write a whole sector, so they still read. Disk ROM free 351 -> 328 B; main / sub
        byte-identical. Tests: test_wrblk_wholesec.py (new: 1024 B at a boundary -> 2 writes, no data read, on an
        existing and an empty file; 100 B mid-sector -> read, 412 B kept; 300 + 724 B -> only the first read; 600 B on
        an empty file -> the partly written new sector read); test_wrblk_cursor's 4-record (512 B) call now 0 reads,
        a 3-record one keeps 1. 🔮 32 KB COPY ~85 R / ~73 W, ~20-25 s; 128 KB ~310 R / ~280 W, ~65-80 s (each skipped
        read saves the read and most of a revolution before the write). ➡️ the emulator battery (copy, catcopy,
        wrblkalt, diskfull, wcache's budgets -- reads drop --, dossession, bdos, seqmix, p1write) is not run.
        📏 **MEASURED in the main tree (2026-12-01; [copytime_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/copytime_probe.py), [AE_s4_copy_MSXBUNSE.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s4_copy_MSXBUNSE.out),
        [AE_s4_copy_MSXBUDIC.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_s4_copy_MSXBUDIC.out)):** 32 KB 19.5 s, FDC 83 R / 73 W (step 3: 32.8 s, 147 R; CF-3300 21.8 s);
        128 KB **66.0 s**, 310 R / 284 W (step 3: 117.5 s, 564 R; CF-3300 68.8 s) -- 0.96x the CF's, both copies byte-identical.
        🔮 the agent's reads ~85 / ~310: HIT; my times ~22 s / ~75 s: MISS, both faster (the skipped read also saved the
        revolution it waited for before the write). Suites green: copy, catcopy, wrblkalt, diskfull, dossession, bdos,
        seqmix, p1dta, p1multi, wcache, seqwmode, allocorder, diskbasic, fcb0, programs.
      ✅ **CLOSED (2026-12-01): ACCEPTANCE MET** -- the 128 KB COPY at 66.0 s against the CF-3300's 68.8 s (asked: within
        ~1.5x), byte-identical; 407.3 s at filing. Steps 1-4 and 2.4b-5 S6a-S6e all in; the leftover prose sweep is
        [D-COPYSLOWCLEAN](D-COPYSLOWCLEAN.md) (now unblocked: "once step 4 is in").
