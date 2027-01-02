- [x] **OUTDLP on a non-MSX printer (NTMSXP $F417 != 0): the hiragana to katakana transform is unmeasured**
      🎚️ TIER 6 — every edge (docs/bios/OUTDLP.md measures the graphic characters and NTMSXP's held $01;
      🤖 **AUTONOMOUS** — lifted from D-ENTRYTIERS; picked up by tier.
      the kana transform is not measured).
      katakana and graphic -> 1-byte transform, measured on the VG-8020.
      (Lifted out of D-ENTRYTIERS on 2026-11-23 when that umbrella closed.)
      ✅ **CLOSED 2027-01-02**: it was measured already, on the three Japanese originals, and ours does the same: every code from 32 to 255 ([printer_kana.jp.out](../../probes/basic/answers/printer_kana.jp.out)). A European machine changes none of them.
