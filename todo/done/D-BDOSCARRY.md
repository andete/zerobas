- [x] **D-BDOSCARRY — SNEXT / SFIRST ANSWER "NOT FOUND" (A $FF) WITH THE CARRY CLEAR; BOTH REFERENCES SET IT**
      🎚️ TIER 6 — every error (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/bdos/FILES.md R-BF-CARRY (evidence/XBFILE1_run1.out, run2.out, cases 4 and 10): through
      $F37D every A $FF answer carries the carry SET on the VG-8020 + NMS 1200 and the CF-3300 (F $45); zerobas's
      FOPEN does too, its SNEXT and SFIRST do not (F $44). A caller testing `jr c` after a search misses the end on
      zerobas. disk/ (snext_body / sfirst_body's exit).
      Round 3 (XBFILE3 XB3 13): FDEL of a missing file -- A $FF, carry SET on both references -- carry clear on
      zerobas too; FREN / FSIZE of a missing file agree.
      📏 **Reaches .COMs (2026-12-02, D-DISKCONTRACT gap 6):** through $0005 -- not only $F37D -- SFIRST of a missing
        file returns F $45 on the CF-3300 and F $44 on zerobas ([`AE_g6_sfirst.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g6_sfirst.out)).
      🔨 **SNEXT / SFIRST / FDEL FIXED (2026-12-02):** ds_none (disk/kernel.asm, moved in front of sfirst_body: its
        five `jp`s are `jr`s there) is `ld hl,$00FF` / `jp fren_miss` -- A $FF, F $45, HL $00FF, the CF-3300's after an
        SFIRST that finds nothing ([`AE_carry_sfirst2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_carry_sfirst2.out); the carry alone first left HL $EBB5 where both had
        $00FF, [`AE_carry_sfirst.out`](../../evidence/AE_carry_sfirst.out)); fdel_body sends its miss there (`inc a` / `jp z,ds_none` / `dec a`; `or a` had
        cleared fren_miss's carry) -- F $45 HL $00FF on both ([`AE_carry_fdel2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_carry_fdel2.out)). Predicted: hit, both. XBFILE1..5 re-run
        on both rows: R-BF-CARRY 8 -> 2 cases (XB2 13), R-BF-MISS holds, R-BF-WORK 52 -> 38; docs/bdos/FILES.md rendered.
      ➡️ LEFT: FREN refusing a name that exists -- A $FF with the carry SET on zerobas, CLEAR on both references (XB2 13).
      🔨 **FREN'S REFUSAL FIXED, THE SAME DAY:** fw_refuse (disk/fat.asm) answers through a new fren_refuse (clr_f306,
        then fren_miss's `ld a,$FF` / `ret` -- no `scf`): F $44, both references' (XB2 13). Room: lsec_chs's second
        DSK_MEDIA load (3 B) and fr_entry's bound against FAT_FIRSTDATA (2 B), the reviewer pass's rows. XBFILE1..5
        re-run: **R-BF-CARRY, R-BF-RENEX and R-BF-MISS hold on zerobas**, R-BF-WORK 38 -> 36 (D-F37DREGS's); FILES.md
        rendered, its D-BDOSCARRY row gone (predicted: hit).
      ✅ **CLOSED 2026-12-02.**
