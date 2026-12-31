- [x] **D-KANJIAGAIN — Every `CALL KANJI` clears the variables on ours; on the originals only the first one does**
      🎚️ TIER 2 — a program that goes from kanji to ANK and back loses its variables, loops, GOSUBs and ON ERROR.
      🤖 **AUTONOMOUS** —
      FS-A1WX, FS-A1WSX, FS-A1GT and FS-A1FX: the first `CALL KANJI` after the start takes its memory and clears, as `CLEAR` does. Every later one, with whatever number, after `CALL ANK` or not, keeps everything, and the line on the printer goes on. `CALL MUSIC` does clear each time, there and on ours.
      ✅ **CLOSED 2026-12-31**: only the first `CALL KANJI` goes through CLEAR; a later one changes the mode and keeps the variables, the stack and the printer's line. Checked in evidence/kanjiprint_probe.out and probes/basic/answers/kanjiagain.msx2p.bas.
