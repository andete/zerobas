- [x] **D-DISKMSENT — The disk ROM's final shape: MS-BASIC's own entries where it builds results by hand**
      🎚️ TIER 6 — every edge (filed 2026-12-09).
      🤖 **AUTONOMOUS** — slice by slice, each one checked on three machines.
      🧭 **JOOST 2026-12-09:** our disk ROM may call MS-BASIC's fixed entries, the ones a real MS-compatible disk ROM
        (the NMS 1200) is measured to call: "I think this makes total sense." Then: "let's bring the disk rom to it's
        final shape".

      **Rule.** Use only an entry the NMS 1200 is measured to call (evidence/AE_nmscalbas_ref.out) and main pins
      (tools/pin_plan.py). Each slice prints the same on REF_VG_8020_NMS_1200 (the reference), ZB_FOREIGN_VG_8020
      (our disk ROM under the reference BASIC) and C-BIOS_MSX1_EU_REPACK_DISK (zerobas), through evidence/xchanload.py@3934b4f4d.
      Why it matters: a result built by hand follows one BASIC's conventions. MKI$ built its string by zerobas's
      FRETOP rule, and the reference BASIC overwrote it (evidence/AE_fbmki_fretop.out).

      ✅ **0. MKI$ / MKS$ / MKD$ (2026-12-09):** STRINI ($6627), $2F10, $2EF3. The disk ROM gained 82 B.
      ✅ **1-3. CVI / CVS / CVD, EOF, LOF / LOC (2026-12-09):** $2F08; MAKINT ($2F99); $46FF twice, $325C, $3042, $269A.
         The disk ROM has 107 B free. Two main fixes came out of it: MAKINT now sets VALTYP and A to 2 as the
         reference's does, and $46FF keeps ARG (our float scratch shares ARG's last bytes, so the NMS 1200's LOF
         of a file over 64 KB printed 68041.000015757). A file over 64 KB also showed D-SEQ64K.
         Evidence: evidence/AE_diskmsent_r123.out@a5bdd1314.
      ✅ **4. The file-name parse (2026-12-10): scouted, ours kept.** $6A0E keeps the name's case and leaves `*`
         as `*`, so the disk ROM would still map `*` to `?`, check characters and raise 56 itself; the switch would
         save about 40-60 B at the risk of the errors. Joost 2026-12-10: "divergence on the name parser is fine". The scout (KILL, NAME, COPY, FILES, OPEN, SAVE, BSAVE, BLOAD on
         the NMS 1200, the CF-3300, our disk ROM under both BASICs) found three differences, now fixed: a one-letter
         drive other than A: / B: (`Q:`, `1:`, `C:`) is Bad drive name in OPEN / SAVE / BSAVE / BLOAD, not Bad file
         name; KILL "" is Bad file name, not Bad drive name; BSAVE refuses an end below the start, and a RAM save
         starting below $8000, with Illegal function call (a `,S` VRAM save may start anywhere).
         Evidence: evidence/AE_namescout.out.
      ✅ **5. SAVE / LOAD (2026-12-09):** LOAD now relinks through $4253, as the NMS 1200's: under the reference
         BASIC a program saved with other line links (another TXTTAB) listed garbage. $54F7 (SAVE's walk to the end)
         and $6B24 / $6C1C (BASIC's close of file A) are not needed: ours writes TXTTAB..VARTAB and closes the file
         itself, with the same output. Evidence: evidence/AE_diskmsent_r5.out.
      ✅ **6. H.BAKU's return (2026-12-09):** the return word := $6E41, as the NMS 1200's, instead of "+ 8"; named in
         docs/archive/disk/disk-basic-hooks.md. Evidence: evidence/AE_diskmsent_r6.out@a5bdd1314.
      ✅ **DONE (2026-12-10):** rows 0-3, 5 and 6 call MS-BASIC's entries as the NMS 1200's disk ROM does; row 4 (the
      name parse) stays ours, with Joost's OK, after its scout fixed three error answers. Pushed with 3d259b85c.
