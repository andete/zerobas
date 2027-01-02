- [x] **D-TAPECLOSE — `CLOSE` of a tape file leaves the byte read last and the buffer; the originals clear both**
      🎚️ TIER 6 — every edge: only a program that reads the published cell CASPRV ($FCB1) or the file's buffer sees it.
      🤖 **AUTONOMOUS** — Found by comparing the work area after each statement on machines without a drive. After reading a tape file to its end, `CASPRV` keeps the end mark ($1A) here and is 0 on three originals ([record](../../evidence/tapecells_probe.out)); the 256 bytes of the buffer likewise.
      ✅ **CLOSED 2026-12-29**: `CLOSE` clears both, 8 bytes ([basic/pubent-coord.inc](../../basic/pubent-coord.inc)). [tapecells_probe.py](../../probes/tape/tapecells_probe.py) now looks at every `CLOSE` as well: 33 steps, none differ.
