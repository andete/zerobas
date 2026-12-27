- [x] **D-Z80FLOWADDR — `make z80flow-report` stops: its hand-written addresses are old**
      🎚️ TIER 6 — a report by hand, no build or gate uses it.
      🤖 **AUTONOMOUS** — take the addresses from the symbol files.
      `program_zerobas` says pad_font is not where the adapter has it; the tables in tools/z80flow/annotations/cbios-in-zerobas.ann are old too, and
      inlin_table no longer exists. Best: let both name labels, so that they can't get old.
      ✅ **CLOSED 2026-12-27**: the tool is gone (Joost: "I think this tool is obsolete and can go?"). Its instruction decoder stays, as
      `tools/z80_decode.py`: `check_diskrom_reach.py` uses it. The three `z80flow:` comments left in `disk/` go with the next change there.
