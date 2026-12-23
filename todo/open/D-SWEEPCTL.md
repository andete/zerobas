- [ ] **D-SWEEPCTL — `make sysvarsweep` stops at its own control: it watches a cell that is not there any more**
      🎚️ TIER 4 — a measuring tool; no program runs differently.
      🤖 **AUTONOMOUS** — a tool repair.
      WHAT: C-PRIV shows that the sweep reads zerobas's private cells, by one that moves when variables are made. It
      reads `CTLLIM` at `$E056`; that cell had moved away long before it was removed (2026-12-23), so the run ends
      `APPARATUS FAILURE: C-PRIV did not fire`. No gate runs the sweep, so nobody saw.
      DO: list where zerobas's private cells are now (`docs/ram-map.md`), correct PRIV_SEGS and the "private" column of
      the table in [`basic_probe_sysvarsweep.py`](../../probes/basic/basic_probe_sysvarsweep.py), take a control that moves with the
      variables (`CSP`'s neighbours do not; `PRGEND` moves with the program), or drop the private half if no row needs it.
      With the next `kwknife --all`: the CSAVE row's note in probes/basic/kwsweep_rows_4.py says CSAVE "ends the program"; it goes on
      (evidence/pagemeasure.out). Any edit of that file voids the knife pin, so it waits for that run.
