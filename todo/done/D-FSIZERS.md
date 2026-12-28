- [x] **D-FSIZERS — FSIZE leaves the FCB's +14; both references clear it (and keep +15)**
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/bdos/BLOCKS.md R-BK-FSIZE (XK 9, 11): FSIZE over a record size 1 / 128 answers the
      records of 128 on all three machines; the references then read +14 0, zerobas keeps the record size.
      Round 4 (R-BK-ROUND4, evidence/XBBLK4_run1.out, run2.out XK4 3 / 5 / 7 / 15): with $0180 going in the
      references leave $0100 -- they clear +14 only, +15 stays; zerobas leaves $0180. WRZER does the same on the
      references (XK4 12: $0180 -> $0100).
      🔨 **FSIZE FIXED (2026-12-02):** fsize_body's found path stores 0 at +14 after its `xor a` (+15 kept), 3 B -- the room
        from a second read-only reviewer pass (wrblk_shrink's round-up through BC, 2 B; the $607B veneer's `jp` to the
        shared `ret` as a `ret`, 2 B). XBBLK1..12 and XBFILE1..5 re-run on both rows: **R-BK-FSIZE and R-BK-RDABS hold
        on zerobas**, R-BK-ROUND4 18 -> 12, ROUND5 4 -> 2, ROUND7 12 -> 8 differing; nothing worse on either page
        (predicted: R-BK-FSIZE holds, ROUND4 loses its FSIZE cases -- hit). BLOCKS.md rendered, its row narrowed.
      ➡️ LEFT: WRZER's +14 (XK4 12: $0180 -> $0100 on the references) -- first measure whether WRZER's own write reads
        the record size before clearing it.
      ⚠️ **WRZER's half is NOT SEPARATED (2026-12-02):** after the FSIZE fix XK4 12's +14 matches on both rows -- but
        XK4 runs an FSIZE before case 12's WRZER, so +14 was already 0 when WRZER ran: the row cannot tell "WRZER clears
        +14" from "FSIZE cleared it first". (A `ld (ix+14),0` at WRZER's end changed no rule and was taken out.) The
        separating case: WRZER over a record size $0180 with no FSIZE before it -- a new XBBLK case.
      ✅ **CLOSED 2026-12-28**: measured with no FSIZE before it (evidence/seqpos_probe.out, cases QA and QC): WRZER clears +14 and keeps +15 on all five
        original machines, and on zerobas.
