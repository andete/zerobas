- [x] **D-DSKCHGDOS — DSKCHG under MSX-DOS stopped a program with a disk-error question**
      🎚️ TIER 5 — reason: a program that looks for a disk swap itself, with an empty drive or an unformatted disk.
      🤖 **AUTONOMOUS** — The six originals hand the error back to the caller of `$4013`; ours called MSX-DOS's handler first. And with a value below $F8 in C the originals refuse; ours read the disk.
      ✅ **CLOSED 2026-12-30**: `dc_unk` ([disk/fat.asm](../../disk/fat.asm)); twelve cases as on the originals ([diskentry_probe.py](../../probes/disk/diskentry_probe.py)).
