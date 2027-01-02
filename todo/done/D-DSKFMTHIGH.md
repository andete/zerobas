- [x] **D-DSKFMTHIGH — DSKFMT TAKES CHOICE $81 AS A SUCCESS AND FORMATS NOTHING; THE REFERENCE REFUSES IT**
      🎚️ TIER 6 — every error (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/disk/DSKFMT.md R-DF-BAD (evidence/XDFMT3_run1.out XF3 0): DSKFMT ($401C) with A = $81
      on the CF-3300 returns A 12, carry set, E $80, the disk untouched (as 0, 5-8, $80, $FF); zerobas returns A 0
      with the carry clear and formats nothing -- a caller is told the disk is formatted. Its range test lets a high
      bit through; fix in disk/ (the choice check).
      🔬 **RE-READ 2026-12-02: the CODE refuses $81; the PROBE's first call does not reach it.** dskfmt_body's head
        (`dec a` / `cp 4` / `ld e,a` / `ld a,12` / `ccf` / `ret c`) called directly in the unit harness with A $81, HL
        $8000, BC $2000: A $0C, Cy 1, B $20, E $80, HL $8000 -- the CF-3300's record but for F's unpublished bits ($0D vs
        $87). XDFMT3 re-run (`--row cf3300`): zerobas's case-0 record is ALL ZERO -- A, F (carry clear), B .. L --
        which no exit of dskfmt_body produces (case 1's registers come back normally). So the reading is the
        apparatus's: the FIRST CALSLT to $401C from the cartridge's H.STKE on the repack machine returns without
        running the body (zerobas's boot-time date prompt, D-STEP7DATE, is the first suspect: the probe answers it at
        t=20 by typing). ➡️ Find where that first call lands (a case 0 that is choice 1, then $81, would show it) before
        any fix; the item's "formats nothing, answers A 0" is not the code's behaviour.
      📏 **SEPARATED, the same day** (evidence/xdfmt3_first.asm@a5bdd1314: XDFMT3 with the cases reordered, choice 1 first, $81
        second; [`AE_xdfmt3_first.out`](../../evidence/AE_xdfmt3_first.out)): zerobas's $81 call, made SECOND, answers A $0C, Cy 1, B $20, E $80, HL
        $8000 -- the CF-3300's, but for F's unpublished bits ($0D vs $87); and choice 1 made first answers normally. So
        only "$81 as the very FIRST call" read zeros -- an instant return while the boot's date prompt (answered by the
        probe's typing at t=20) is still pending is the likely cause. **There is no DSKFMT bug here.** ➡️ An apparatus
        item now: XDFMT3's case 0 (cited as XF3 0 by DSKFMT.md) needs a case before it, or a later start, and the page's
        citations renumbered; and whether R-DF-BAD reads F beyond the carry.
      🔧 **APPARATUS FIXED -- CLOSED (2026-12-03):** probes/bios/spec/xdfmt3.asm's cases reordered, the two formats first
        and $81 LAST (run 2, [`XDFMT3_run2.out`](../../evidence/XDFMT3_run2.out), `--row cf3300`): zerobas's $81 answers A 12, carry set, B $20, E $80, HL
        $8000 and leaves the disk, as the CF-3300 -- only F's unpublished bits differ ($0D / $87, R-DF-BADF, which is
        D-DSKFMTREGS's). docs/disk/DSKFMT.md re-rendered from run 2: R-DF-BAD holds on zerobas now (it failed on run
        1's XF3 0); the XF3 citations renumbered (XF3 0 / 1 the formats, XF3 2 the $81), the D-DSKFMTHIGH row and the
        status line's "$81 as a success" gone. Predicted "only F differs on the $81 case": hit. Why the very first
        call read zeros on the repack machine was not run down further (the item's own suspect: the boot's pending
        date prompt).
