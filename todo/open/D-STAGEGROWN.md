- [ ] **D-STAGEGROWN — Seven rows of the MSX2 BIOS check differ in more bytes than when they were recorded**
      🎚️ TIER 6 — every edge.
      🤖 **AUTONOMOUS** — `make msx2stage-acceptance` compares our BIOS calls with originals; more differing bytes are reported there, but do not turn it red. These grew at some time before 2026-12-29: on the MSX2 of Japan `xsubpmt` 170 to 581, `xwv` 692 to 1106, `xsubbeep` 4703 to 7476, `xsubpads` 1548 to 1859 and `xf4reset` 3 to 14; on all generations `xsubset` by about 175; on the turbo R `xva16` 652 to 1336.
      Left: find for each which commit did it (`python3 probes/bios/msx2stage_acceptance.py --only NAME` in a copy of an older commit), and whether a call got worse or only what the probe carries along.
