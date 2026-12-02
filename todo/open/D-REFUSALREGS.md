- [ ] **THE REGISTERS AND FCB AFTER A REFUSED DISK OPERATION: FCB +24, WRRND'S L / CR, DSKFMT'S B (D-REFUSALREGS,
      split 2026-12-02 from D-FULLWRITE and D-DSKFMTWP when their damage was fixed).**
      🎚️ TIER 6 — every error: the residue of an error answer, nothing on the disk.
      🤖 **AUTONOMOUS** — black box against the CF-3300; the rows exist (BDOSXG, dskfmt.asm `--waitkey` / read-only).
      (1) A WRBLK / WRRND refused for room on a file FMAKE made: zerobas's FCB keeps +24's $40, the CF-3300's is 0
      ([`AE_fw_wrblk.out`](../../scratchpad/AE_fw_wrblk.out), [`AE_fw_wrrnd.out`](../../scratchpad/AE_fw_wrrnd.out), [`AE_fw_grow_fix.out`](../../scratchpad/AE_fw_grow_fix.out)) -- wrblk_full is in a region with 3 B (`res 6,(ix+24)` is 4).
      (2) WRRND's refusal: L $28 (zerobas) vs $01, CR 0 vs $28 ([`AE_fw_wrrnd.out`](../../scratchpad/AE_fw_wrrnd.out)) -- wrrnd_ext's region (before $7F7C).
      (3) DSKFMT on a write-protected disk: B $02 (zerobas) vs $09 ([`AE_wp_fix_codes.out`](../../scratchpad/AE_wp_fix_codes.out)).
      (4) No gate compares a written IMAGE yet: disk_probe_diff --keep-disks + probes/disk/img_cmp.py by hand
      (bdos-acceptance's BDOSXG-TWICE row sees registers and the FCB only).
