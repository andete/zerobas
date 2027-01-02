- [x] **D-REFUSALREGS — Registers and FCB after a refused disk operation: FCB +24, WRRND L / CR, DSKFMT B**
      🎚️ TIER 6 — every error: the residue of an error answer, nothing on the disk.
      🤖 **AUTONOMOUS** — black box against the CF-3300; the rows exist (BDOSXG, dskfmt.asm `--waitkey` / read-only).
      (1) A WRBLK / WRRND refused for room on a file FMAKE made: zerobas's FCB keeps +24's $40, the CF-3300's is 0
      ([`AE_fw_wrblk.out`](../../evidence/AE_fw_wrblk.out), [`AE_fw_wrrnd.out`](../../evidence/AE_fw_wrrnd.out), [`AE_fw_grow_fix.out`](../../evidence/AE_fw_grow_fix.out)) -- wrblk_full is in a region with 3 B (`res 6,(ix+24)` is 4).
      (2) WRRND's refusal: L $28 (zerobas) vs $01, CR 0 vs $28 ([`AE_fw_wrrnd.out`](../../evidence/AE_fw_wrrnd.out)) -- wrrnd_ext's region (before $7F7C).
      (3) DSKFMT on a write-protected disk: B $02 (zerobas) vs $09 ([`AE_wp_fix_codes.out`](../../evidence/AE_wp_fix_codes.out)).
      (4) No gate compares a written IMAGE yet: disk_probe_diff --keep-disks + probes/disk/img_cmp.py by hand
      (bdos-acceptance's BDOSXG-TWICE row sees registers and the FCB only).
      🔨 **(1) FIXED (2026-12-02):** wrblk_full (disk/fat.asm) stores 0 at the FCB copy's +24 (`ld (ix+24),h` after its
        `ld hl,0`, 3 B -- the $46E6 pad's last 3). After: the WRBLK and HL-0 grow refusal rows 0 bytes different, WRRND's
        down to its L / CR ([`AE_rr_wrblk.out`](../../evidence/AE_rr_wrblk.out), [`AE_rr_grow.out`](../../evidence/AE_rr_grow.out), [`AE_rr_wrrnd.out`](../../evidence/AE_rr_wrrnd.out); predicted: hit). unit, bdos-, dossession-
        acceptance green ([`AE_rr_unit.out`](../../evidence/AE_rr_unit.out), [`AE_rr_bdos-acceptance.out`](../../evidence/AE_rr_bdos-acceptance.out), [`AE_rr_dossession-acceptance.out`](../../evidence/AE_rr_dossession-acceptance.out)). (2) needs ~11 B where
        there are 2 (wrrnd_ext: CR := r0 and HL := A on a refusal).
      🔨 **(2) FIXED (2026-12-02):** wrrnd_ext (disk/kernel.asm) answers a refused WRRND with HL = A and CR := r0 -- the
        11 B D-BLKIOPERCALL's rrnd_finish freed before $7F7C. BDOSXG's WRRND and WRBLK refusal rows 0 bytes different
        ([`AE_rr2_wrrnd.out`](../../evidence/AE_rr2_wrrnd.out), [`AE_rr2_wrblk.out`](../../evidence/AE_rr2_wrblk.out); predicted: hit). ⚠️ "HL = A" and "HL = 1" coincide on the one row (a full disk,
        A 1); an I/O error's L is unmeasured.
      ➡️ LEFT: (3) DSKFMT's B on a protected disk (unseparable: every choice has 9 sectors a track); (4) an image gate.
      🔨 **(4) DONE (2026-12-02): bdos-acceptance gates the IMAGE.** IMAGE_ROWS (disk_bdos_acceptance.py): the capture keeps
        both machines' written copies (`--keep-disks`) and probes/disk/img_cmp.py must find them byte-identical. Rows
        BDOSXG-TWICE, -WRBLK, -WRRND, -GROW -- all SAME ([`AE_imgrows.out`](../../evidence/AE_imgrows.out)). Left: (3) only.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept: no program is known that sees it. One that does gets an item of its own.
