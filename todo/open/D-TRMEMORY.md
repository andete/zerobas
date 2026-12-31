- [ ] **D-TRMEMORY — Turbo R in MSX-DOS 2: 64 KB of the memory is not offered to programs and the RAM disk**
      🎚️ TIER 4 — reason: 18 free segments of 16 KB, 22 on the FS-A1GT with the same 512 KB.
      🤖 **AUTONOMOUS** — the variable table must say 32 segments, 22 free, 10 for the system, as [2.31](../../evidence/dos2k_map_231.out) does.
      The start switches the R800 to its fastest mode, which takes the last 4 segments, before it counts; then the count takes off those 4 again.
