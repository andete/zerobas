- [x] **D-CALLGRAPH — A graphic character in a CALL name leaves its letter behind**
      🎚️ TIER 6 — nobody types one there (filed 2026-12-26).
      🤖 **AUTONOMOUS** — `10 CALL A`, CHR$(1), `B`: the CF-3300 leaves out the 1 and the `B`, ours only the 1 ([`tokraw_probe.py`](../../probes/basic/tokraw_probe.py), its `OWN`).
      The repair is 12 bytes behind `tk_nameskip` in [basic/tokenise.asm](../../basic/tokenise.asm); no piece has them in every machine's ROM (2026-12-26).
      ✅ **CLOSED 2026-12-27**: kept as it is: nobody types a graphic character in a CALL name, and no piece has the 12 bytes. On the page of CALL.
