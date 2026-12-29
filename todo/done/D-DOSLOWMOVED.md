- [x] **D-DOSLOWMOVED — our MSX-DOS 2 kernel lost its own RAM when a program lowered `$F349`**
      🎚️ TIER 1 — happy path: MemMan started from MSX-DOS hangs.
      🤖 **AUTONOMOUS** — A program lowers that word to keep memory for itself and calls `$4022`. The kernel found its cells in page 3 by the same word.
      ✅ **CLOSED 2026-12-29**: it finds them by the address behind `$F368`, and Disk BASIC's 512 bytes go below the lowered word. A program that does the same gives the ten screens of kernel 2.20: `lower` in [dos2dos1.py](../../probes/dos2/dos2dos1.py).
