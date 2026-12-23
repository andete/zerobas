- [ ] **D-Z80FLOWADDR — `make z80flow-report` stops: its hand-written addresses are old**
      🎚️ TIER 6 — a report by hand, no build or gate uses it.
      🤖 **AUTONOMOUS** — take the addresses from the symbol files.
      `program_zerobas` says pad_font is not where the adapter has it; the tables in tools/z80flow/annotations/cbios-in-zerobas.ann are old too, and
      inlin_table no longer exists. Best: let both name labels, so that they can't get old.
