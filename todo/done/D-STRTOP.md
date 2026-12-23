- [x] **D-STRTOP — A string's text lies one byte lower than on the VG-8020**
      🎚️ TIER 4 — seen only through PEEK and VARPTR; found 2026-12-22 with D-CARTCLAIM.
      🤖 **AUTONOMOUS** — measurable by a BASIC program on both machines; needs no ruling.
      `A$=STRING$(50,"X")` after start-up: the text is at $F137-$F168 on the VG-8020 and at $F136-$F167 on zerobas; MEMSIZ is $F168 on
      both and FRE("") agrees. The VG-8020 uses the byte at MEMSIZ, zerobas leaves it empty. The published FRETOP cell, which zerobas
      does not keep yet (docs/concepts/strings-and-string-space.md), is the same subject: do both together.
      ✅ **CLOSED (2026-12-23):** FRETOP is the last free byte now, as on the VG-8020; 19 programs print the same addresses
        (`make strtop-acceptance`). CLEAR with an address differs by one byte until a collection: D-CLEARTOP.
