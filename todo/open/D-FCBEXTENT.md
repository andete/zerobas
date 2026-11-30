- [ ] **D-FCBEXTENT — SEQUENTIAL WRITES IGNORE THE FCB'S EXTENT AND CURRENT RECORD (THEY WRITE AT ZEROBAS'S OWN POSITION); FOPEN OPENS ANY EXTENT**
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/bdos/FILES.md R-BF-EXTENT (XB2 4-9): with +12 = $FF (left by FMAKE over a pre-filled
      FCB) the references' WRSEQ answers A 1 and writes nothing, FOPEN answers A $FF (no extent 255); zerobas's write
      and open succeed, so FSIZE reads 1 record against 0. disk/ (wrseq_body, bdos_open: the extent).
      Round 3 (XBFILE3, R-BF-SEQ3 / R-BF-OPEN3) WIDENED it: the references' WRSEQ writes at the FCB's current record
      (+32 AND $7F) -- CR $85 writes record 5 (a 768-byte file), CR $FF record 127 (16384 bytes, then extent 1, CR 0)
      -- and FOPEN refuses an extent the file lacks (+12 1 on a 0-record file); zerobas writes record 0 every time and
      opens any extent. A program that positions by CR (or by extent) writes at the wrong place on zerobas: tier 6
      as filed, but read it again when a corpus program writes files.
      📍 **2026-11-30 (D-COPYSLOW 2.4b-2 S4): HALF OF ROUND 3 IS NOW THE CF-3300's.** SEQWRITE writes at the FCB's
      record R = EX * 128 + CR when R is inside the file or at its end (FOPEN A.DAT of 4 records, two SEQWRITEs ->
      "abCD", 512 B, as the CF-3300: probes/disk/seqwmode_acceptance.py). A record PAST the end -- the gap cases this
      item names (CR $85 / $FF on an empty file, extent $FF) -- still goes AT THE END, by an explicit rule now
      (swr_r, disk/kernel.asm: min(R, size >> 7)): the body extends a chain by one cluster only, and the CF-3300
      fills the gap with clusters (R-BF-SEQ3) or answers 1 (R-BF-EXTENT). Fixing the rest means the gap fill
      (WRBLK's wrblk_position_sec does it) and a disk-full answer before any allocation; FOPEN's extent check is
      untouched.
