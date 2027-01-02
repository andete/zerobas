- [x] **D-DSKCHGTIME — DSKCHG's unchanged window is about 3 s here, under 2 s on the reference**
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/disk/DSKCHG.md R-DC-RECENT / R-DC-READ (evidence/XDENT3_run1.out XE3 3-5): the
      reference reads again 96 timer interrupts after its last read (B 1 at 48), zerobas answers B 1 at 96 and reads
      only later (XE3 4, 144 interrupts after its last read -- its GETDPB at XE3 1 -- so its bound is 97-144). Both count from a READ (a B 1 answer restarts neither); but a FAILED read restarts zerobas's count, not the reference's (XDENT6_run1.out: with drive A empty the reference fails twice, zerobas answers B 1 twice). Measure zerobas's limit, then
      match the reference's (between 48 and 96: one more probe narrows it).
      📏🔨 **THE WINDOW, MEASURED AND SET (2026-12-03):** probes/bios/spec/xdent8.asm (DSKCHG at 64 / 72 / 80 / 88
        interrupts after a read) and xdent9.asm (56 twice, 48 as the control), each on the CF-3300 row and the VG-8020
        + NMS 1200 row: the NMS 1200 reads at 56 (49 .. 56), the CF-3300 answers B 1 at 56 and reads at 64 (57 .. 64)
        -- ~1 s at each machine's 50 / 60 Hz ([`XDENT8_cf3300.out`](../../evidence/XDENT8_cf3300.out), [`XDENT8_run1.out`](../../evidence/XDENT8_run1.out), [`XDENT9_cf3300.out`](../../evidence/XDENT9_cf3300.out), [`XDENT9_run1.out`](../../evidence/XDENT9_run1.out)).
        Predicted "both read from ~75": MISSED (64 already). XDENT3 on the CF-3300 row matches the NMS 1200 on every
        B ([`XDENT3_cf3300.out`](../../evidence/XDENT3_cf3300.out)). One count cannot be both; the disk ROM follows the CF-3300 (D-COPYSLOW's "as the
        CF"): dsk_aged 100 -> 60 interrupts, 0 B. After: XDENT8 / XDENT9 B for B the CF-3300's, XDENT3's XE3 3 / XE3 4
        too ([`XDENT3_cf3300_fix.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XDENT3_cf3300_fix.out), [`XDENT8_cf3300_fix.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XDENT8_cf3300_fix.out), [`XDENT9_cf3300_fix.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/XDENT9_cf3300_fix.out); predicted: hit). mnt_keep's skip shares the
        window: the suites green, the 32 KB WSEEK 20.25 s (0.7x), test_mnt_keep's boundary 59 / 60.
        🧭 JOOST 2026-12-10: keep the CF-3300's 60. The NMS 1200's count stays a difference on DSKCHG's page.
      ➡️ LEFT: XE3 7 -- a GETDPB restarts zerobas's count (its boot-sector read stamps DSK_STAMP), not the CF-3300's
        or the NMS 1200's; and a FAILED read restarts it (XDENT5 / 6). Then re-run xdent1-7's row D and re-render
        DSKCHG.md / GETDPB.md (xdent_common.py keys its steps by run-file name).
      🔨 **THE GETDPB HALF (2026-12-03):** gdp_ext, the $4016 entry, keeps DSK_STAMP across getdpb (DSKCHG's own read
        through dc_unk still restarts the count). XDENT3 on the CF-3300 row: every B now the CF-3300's, XE3 7 included
        ([`XDENT3_cf3300_gdp.out`](../../evidence/XDENT3_cf3300_gdp.out); predicted: hit). 14 B in front of $7F7C (evidence/gdpstamp_edit.py@56ad77fd1). LEFT: a FAILED
        read restarts zerobas's count (XDENT5 / 6), and the re-render of DSKCHG.md / GETDPB.md from new row-D runs.
      ✅ **CLOSED 2026-12-30**: a read that fails no longer starts the count: with an empty drive each call fails with B 1, as on the references (R-DC-NOTREADY). The registers that differ then are in [D-DSKCHGREGS](../open/D-DSKCHGREGS.md).
