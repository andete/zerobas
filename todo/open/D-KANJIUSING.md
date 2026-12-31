- [ ] **D-KANJIUSING — Turbo R: PRINT USING in the kanji mode takes both halves of a kanji in the format as text**
      🎚️ TIER 4 — a kanji in a format, such as one with `\` as its second half, spoils the output.
      🤖 **AUTONOMOUS** — measured on the FS-A1GT and the FS-A1WSX; the MSX2+ originals do as ours does.
      - Only on the turbo R and only after `CALL KANJI`: a byte of $81–$9F or $E0–$FC in the format is printed with the byte behind it, whatever that is (`#`, `!`, `\`, `_`, `@`).
      - `PRINT USING CHR$(132)+"#";5` prints both characters and is then error 5, as there is no field. $80, $A0–$DF and $FD are single. A kanji in the string of a `!` or `\ \` field is cut as always.
      - To look at first: room in the turbo R's main ROM (some 120 bytes), and how BASIC can ask there whether the kanji mode is on (`kanji_mode` in cbios/src/sub.asm).
