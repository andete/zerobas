- [x] **D-DOS2DOTNAME — MSX-DOS 2's Disk BASIC and a name that starts with a point**
      🎚️ TIER 3 — edge case.
      🤖 **AUTONOMOUS** — Originals (FS-A1GT) and ours: `KILL".X"` and `COPY".X"TO"C"` 56 and 53; `NAME"A"AS".X"` with A open 56 and 64; `COPY"A"TO"B:.X"` 56 at once, ours first asks for the disk for B: (`setname` in [disk2/basic.asm](../../disk2/basic.asm)).
      ✅ **CLOSED 2026-12-29**: both give error 56. Ours reads the file before it looks at the destination, which saves changes of the diskette on one drive, so its question for B: comes first. It stays so.
