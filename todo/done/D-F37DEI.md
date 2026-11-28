- [x] **D-F37DEI — THE $F37D BDOS LEAVES INTERRUPTS ON; BOTH REFERENCES LEAVE THEM OFF**
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/bdos/SYSTEM.md R-BS-DI: after each of the 15 calls (entered with interrupts off) the
      references' interrupts are off, zerobas's on. Where it enables them is disk/ (the $F37D path's exit).
      ✅ **FIXED 2026-11-28 by D-COPYSLOW step 2.1** (the $F37D door is the CF-3300's 5-byte CALLF at $F331; the old
      28 B stub ended in `ei`): docs/bdos/SYSTEM.md R-BS-DI holds on zerobas -- `tools/spec_live.py` flagged the page
      STALE in step 2.1's FULL gate, the xbsys run files refreshed, the rule now ✓ / ✓.
