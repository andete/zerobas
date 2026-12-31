- [x] **D-DRIVEBFAT — A long file on `B:` is deleted or written very slowly**
      🎚️ TIER 3 — reason: `DEL` of a 690 KB file on `B:` takes 138 s, on `A:` 1 s; the NMS 8255 takes 1 s, the FS-5500F2 4 s.
      🤖 **AUTONOMOUS** —
      For `A:` the FAT is changed in memory and written once at the end; for `B:` each changed entry was written at once, to both copies. Found by `random_baddos.py --two`, seed 27.
      ✅ **CLOSED 2026-12-31**: the FAT of `B:` is changed in memory and written once at the end, as for `A:`; the same `DEL` takes 1 s. Checked by `random_baddos.py --two --check` (seed 27).
