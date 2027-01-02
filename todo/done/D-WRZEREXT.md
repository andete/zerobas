- [x] **D-WRZEREXT — WRZER past 16 KB leaves +12 0 and RR's low byte in +32; references split RR**
      ➕ 2026-11-22: WRRND too (docs/bdos/BLOCKS.md R-BK-PAST255FCB, evidence/XRRND1_run1.out XRR 3 / 4): after
      WRRND 300 the references hold +12 2, zerobas 0; after WRRND 44 they point +28 / +30 at its cluster, zerobas not.
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/bdos/BLOCKS.md R-BK-ROUND7 (evidence/XBBLK7_run1.out, run2.out XK7 2 / 7): WRZER
      ($28) through $F37D at RR 156 and RR 300: the VG-8020 + NMS 1200 and the CF-3300 leave +12 1 / 2 (RR / 128)
      and +32 28 / 44 (RR mod 128); zerobas leaves +12 0 and +32 156 / 44 (RR AND $FF). Size, clusters and +33 ..
      agree. Round 8 (R-BK-ROUND8, evidence/XBBLK8_run1.out, run2.out XK8 4 .. 9): the same on L.TXT, and WRZER
      below the end points +28 / +30 at the cluster holding RR on the references (round 9, XK9 3: $1B / $19 at RR
      200; zerobas keeps the last). Round 10 (R-BK-ROUND10, evidence/XBBLK10_run1.out, run2.out XKA 15): after a
      growing WRZER with a gap the references point +28 / +30 at the cluster the zero fill ended in (before RR's);
      zerobas at RR's own; round 11 (XKB 7, evidence/XBBLK11_run1.out) the same, and round 9 (XK9 10, growing to
      RR 600: $72 / $4A on the references, $73 / $4B on zerobas -- D-WRZER64K's remainder). WRBLK and
      RDBLK ignore +12 / +32 on all three. A program mixing random and sequential access past 16 KB (RDSEQ after WRZER) reads from another
      place. Check WRRND / RDRND / SETRND past 16 KB too (RECORDS.md measured only below it). disk/ (WRZER's
      FCB update: the extent / record split).
      🔨 **THE EXTENT / RECORD SPLIT FIXED (2026-12-03):** wrrnd_ok -- WRRND's, WRZER's (wz_done) and now RDRND's success
        tail -- stores CR := r0 MOD 128 and calls rdrnd_ex (+12 EX := RR >> 7, +14 := 0, +28..31 the record's cluster),
        RDRND's own tail since D-RNDFCB; RDRND jumps there (-11 B), net -6 B (evidence/rndex_edit.py@56ad77fd1). XRRND1 on the
        CF-3300 row: all nine cases the CF-3300's FCB byte for byte -- WRZER past 255, WRRND 44 (its cluster fields too)
        and WRRND 300 included ([`XRRND1_wz.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XRRND1_wz.out); predicted: hit). BLOCKS.md's runs refreshed live (tools/spec_live.py
        --refresh, zerobas's side only): R-BK-PAST255FCB and R-BK-ROUND7 hold now ([`AE_wz_speclive.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_wz_speclive.out)).
      ➡️ LEFT: rounds 8-11 -- below the end WRZER keeps +28 / +30, and a growing WRZER with a gap points them at RR's
        cluster where the references hold the one the zero fill ended in. The refusal (wrrnd_ext) is unchanged.
      ✅ **CLOSED 2026-12-28**: a growing WRZER leaves +28 / +30 at the cluster its zero fill ended in, and a refused RDRND, WRRND or WRZER still sets +12, +14
        and +32, as five original machines do (evidence/seqpos_probe.out, `make seqpos-acceptance`). HL afterwards differs (D-F37DREGS).
